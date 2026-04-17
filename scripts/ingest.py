"""Ingest: scan sessions, chunk, embed, upsert to Qdrant, update index."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import requests
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

# Add parent dir to path so `core` is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import (
    Chunk,
    Config,
    IndexState,
    chunk_session,
    load_config,
)

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ---------------------------------------------------------------------------
# Embedding Client (HTTP to local server)
# ---------------------------------------------------------------------------

class EmbeddingClient:
    """HTTP client for the Embedding Service."""

    def __init__(self, url: str = "http://127.0.0.1:8765"):
        self.url = url

    def encode(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        """Encode texts via the remote server."""
        all_vectors = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            try:
                resp = requests.post(
                    f"{self.url}/encode",
                    json={"texts": batch},
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json()
                all_vectors.extend(data["vectors"])
            except Exception as e:
                logger.error(f"Failed to encode batch: {e}")
                # Fallback to zeros on error to keep pipeline going
                all_vectors.extend([[0.0] * 1024 for _ in batch])
        return all_vectors


# ---------------------------------------------------------------------------
# Qdrant
# ---------------------------------------------------------------------------

def ensure_collection(client: QdrantClient, cfg: Config) -> None:
    """Create Qdrant collection if it doesn't exist."""
    name = cfg.qdrant.collection_name
    collections = [c.name for c in client.get_collections().collections]
    if name in collections:
        logger.info("Collection '%s' already exists", name)
        return

    logger.info("Creating collection '%s'", name)
    client.create_collection(
        collection_name=name,
        vectors_config=VectorParams(
            size=cfg.model.dense_dim,
            distance=Distance.COSINE,
        ),
        optimizers_config={
            "memmap_threshold": cfg.qdrant.memmap_threshold,
        },
    )

    # Create payload indexes for common filter fields
    for field_name in ("session_id", "role", "timestamp"):
        client.create_payload_index(
            collection_name=name,
            field_name=field_name,
            field_schema=PayloadSchemaType.KEYWORD,
        )
    client.create_payload_index(
        collection_name=name,
        field_name="topic_tags",
        field_schema=PayloadSchemaType.KEYWORD,
    )
    client.create_payload_index(
        collection_name=name,
        field_name="has_tool_calls",
        field_schema=PayloadSchemaType.BOOL,
    )


def chunks_to_points(chunks: list[Chunk], vectors: list[list[float]]) -> list[PointStruct]:
    """Convert chunks + vectors to Qdrant PointStructs."""
    points: list[PointStruct] = []
    for chunk, vec in zip(chunks, vectors):
        payload = chunk.to_qdrant_payload()
        payload["_content"] = chunk.content  # store full text for retrieval
        point = PointStruct(
            id=chunk.payload_id,  # string ID
            vector=vec,
            payload=payload,
        )
        points.append(point)
    return points


# ---------------------------------------------------------------------------
# Session loading
# ---------------------------------------------------------------------------

def load_session_file(path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Load a .jsonl session file. Returns (session_id, messages)."""
    session_id = path.stem  # filename without extension
    messages: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                messages.append(json.loads(line))
            except json.JSONDecodeError as e:
                logger.warning("Skipping malformed line in %s: %s", path.name, e)
    return session_id, messages


def scan_sessions(cfg: Config, index: IndexState, mode: str) -> list[tuple[Path, str]]:
    """Find sessions to ingest.

    mode="new" → only unindexed sessions.
    mode="rebuild" → all sessions.
    """
    sessions_dir = Path(cfg.paths.sessions_dir)
    if not sessions_dir.exists():
        logger.error("Sessions directory not found: %s", sessions_dir)
        return []

    jsonl_files = sorted(sessions_dir.glob("*.jsonl"))
    results: list[tuple[Path, str]] = []

    for fp in jsonl_files:
        sid = fp.stem
        if mode == "new" and index.is_indexed(sid):
            continue
        results.append((fp, sid))

    logger.info("Found %d sessions to ingest (mode=%s)", len(results), mode)
    return results


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def ingest(
    cfg: Config,
    client: QdrantClient,
    embedder: EmbeddingModel,
    index: IndexState,
    session_path: Path,
    session_id: str,
) -> int:
    """Ingest a single session file. Returns number of chunks indexed."""
    sid, messages = load_session_file(session_path)

    if not messages:
        logger.info("Empty session: %s", session_path.name)
        return 0

    chunks = chunk_session(
        messages,
        session_id=sid,
        source_platform="",
        min_chars=cfg.chunking.min_chars,
    )
    if not chunks:
        logger.info("No qualifying chunks in %s (min_chars=%d)", session_path.name, cfg.chunking.min_chars)
        return 0

    logger.info(
        "Session %s → %d chunks (%d messages)",
        session_path.name,
        len(chunks),
        len(messages),
    )

    # Embed in batches
    vectors: list[list[float]] = []
    for i in range(0, len(chunks), cfg.qdrant.batch_size):
        batch_chunks = chunks[i : i + cfg.qdrant.batch_size]
        batch_texts = [c.content for c in batch_chunks]
        batch_vectors = embedder.encode(batch_texts)
        vectors.extend(batch_vectors)

    # Upsert to Qdrant
    points = chunks_to_points(chunks, vectors)
    collection = cfg.qdrant.collection_name

    for i in range(0, len(points), cfg.qdrant.batch_size):
        batch = points[i : i + cfg.qdrant.batch_size]
        client.upsert(collection_name=collection, points=batch, wait=True)

    # Update index
    index.mark_indexed(sid, len(chunks))
    return len(chunks)


def run_ingest(mode: str = "new", config_path: str | None = None) -> IndexState:
    """Main entry point for ingestion."""
    cfg = load_config(config_path)
    index = IndexState.load(cfg.paths.index_file)

    client = QdrantClient(path=cfg.paths.qdrant_db)
    ensure_collection(client, cfg)

    embedder = EmbeddingClient()

    sessions = scan_sessions(cfg, index, mode)
    if not sessions:
        logger.info("No sessions to ingest.")
        return index

    total_chunks = 0
    for session_path, session_id in sessions:
        try:
            n = ingest(cfg, client, embedder, index, session_path, session_id)
            total_chunks += n
            logger.info("  Indexed %d chunks from %s", n, session_path.name)
        except Exception as e:
            logger.error("Failed to ingest %s: %s", session_path.name, e, exc_info=True)
            continue

    index.save(cfg.paths.index_file)
    logger.info(
        "Done. Total new chunks: %d | Total indexed sessions: %d | Total vectors: %d",
        total_chunks,
        len(index.indexed_sessions),
        index.total_vectors,
    )
    return index


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest session files into Qdrant index")
    parser.add_argument(
        "--mode",
        choices=["new", "rebuild"],
        default="new",
        help="new = only unindexed sessions; rebuild = all sessions",
    )
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--session", default=None, help="Ingest a single session file")
    args = parser.parse_args()

    if args.session:
        # Single Session mode
        cfg = load_config(args.config)
        index = IndexState.load(cfg.paths.index_file)
        client = QdrantClient(path=cfg.paths.qdrant_db)
        ensure_collection(client, cfg)
        embedder = EmbeddingClient()

        sp = Path(args.session)
        sid = sp.stem
        n = ingest(cfg, client, embedder, index, sp, sid)
        index.save(cfg.paths.index_file)
        logger.info("Indexed %d chunks from %s", n, sp.name)
    else:
        run_ingest(mode=args.mode, config_path=args.config)


if __name__ == "__main__":
    main()
