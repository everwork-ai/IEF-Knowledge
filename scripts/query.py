"""Query: semantic search over session index with payload filtering."""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import torch
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, PayloadField

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import Config, load_config

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


@dataclass
class SearchResult:
    """A single search hit."""
    session_id: str
    role: str
    timestamp: str
    line_offset: int
    content: str
    content_preview: str
    chunk_length: int
    score: float
    topic_tags: list[str]
    has_tool_calls: bool

    def format(self, show_content: bool = False) -> str:
        lines = [
            f"--- Hit (score={self.score:.4f}) ---",
            f"  Session : {self.session_id}",
            f"  Role    : {self.role}",
            f"  Time    : {self.timestamp}",
            f"  Line    : {self.line_offset}",
            f"  Tags    : {', '.join(self.topic_tags) if self.topic_tags else '(none)'}",
            f"  Preview : {self.content_preview}",
        ]
        if show_content:
            lines.append(f"  Content :\n{self.content}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Lazy model loader (ONNX Runtime)
# ---------------------------------------------------------------------------

class QueryEmbedder:
    """Lightweight embedder for query strings using ONNX."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._tokenizer = None
        self._session = None

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            # Reuse the ingest logic to find the model path
            import os
            from transformers import AutoTokenizer
            model_dir = os.path.expanduser("~/.cache/huggingface/models--BAAI--bge-m3/snapshots/5617a9f61b028005a4858fdac845db406aefb181/onnx")
            self._tokenizer = AutoTokenizer.from_pretrained(model_dir)
        return self._tokenizer

    @property
    def session(self):
        if self._session is None:
            import os
            import onnxruntime as ort
            model_dir = os.path.expanduser("~/.cache/huggingface/models--BAAI--bge-m3/snapshots/5617a9f61b028005a4858fdac845db406aefb181/onnx")
            onnx_path = os.path.join(model_dir, "model.onnx")
            self._session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        return self._session

    def encode_query(self, query: str) -> list[float]:
        import numpy as np
        inputs = self.tokenizer(query, return_tensors="np", padding=True, truncation=True, max_length=512)
        outputs = self.session.run(None, dict(inputs))
        dense = outputs[0][0].mean(axis=0)
        norm = np.linalg.norm(dense)
        return (dense / norm).tolist()


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def build_qdrant_filter(filters: dict | None) -> Filter | None:
    """Convert a simple filter dict to Qdrant Filter.

    Supported filter values:
      - str → exact match (keyword)
      - list[str] → any-of (match any)
      - dict with "gte"/"lte" → range
    """
    if not filters:
        return None

    must_conditions = []
    for key, value in filters.items():
        if isinstance(value, str):
            must_conditions.append(
                PayloadField(key=key, match={"value": value})
            )
        elif isinstance(value, list):
            must_conditions.append(
                PayloadField(key=key, match={"any": value})
            )
        elif isinstance(value, dict):
            must_conditions.append(
                PayloadField(key=key, range=value)
            )
        else:
            logger.warning("Unsupported filter value type for key '%s': %s", key, type(value))

    if not must_conditions:
        return None

    return Filter(must=must_conditions)


def search_sessions(
    query: str,
    filters: dict | None = None,
    top_k: int = 5,
    config_path: str | Path | None = None,
) -> list[SearchResult]:
    """Semantic search over session index.

    Args:
        query: Search query string.
        filters: Optional payload filter dict.
        top_k: Number of results to return.
        config_path: Optional path to config.yaml.

    Returns:
        List of SearchResult objects, ordered by descending score.
    """
    cfg = load_config(config_path)
    client = QdrantClient(path=cfg.paths.qdrant_db)
    embedder = QueryEmbedder(cfg)

    query_vec = embedder.encode_query(query)
    qdrant_filter = build_qdrant_filter(filters)

    results = client.query_points(
        collection_name=cfg.qdrant.collection_name,
        query=query_vec,
        query_filter=qdrant_filter,
        limit=top_k,
        with_payload=True,
    ).points

    hits: list[SearchResult] = []
    for hit in results:
        payload = hit.payload or {}
        content = payload.get("_content", payload.get("content_preview", ""))
        hits.append(
            SearchResult(
                session_id=payload.get("session_id", ""),
                role=payload.get("role", ""),
                timestamp=payload.get("timestamp", ""),
                line_offset=payload.get("line_offset", 0),
                content=content,
                content_preview=payload.get("content_preview", ""),
                chunk_length=payload.get("chunk_length", 0),
                score=hit.score,
                topic_tags=payload.get("topic_tags", []),
                has_tool_calls=payload.get("has_tool_calls", False),
            )
        )

    return hits


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Search session index")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results")
    parser.add_argument("--full", action="store_true", help="Show full content")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--filter-session", default=None, help="Filter by session ID")
    parser.add_argument("--filter-role", default=None, help="Filter by role (user/assistant)")
    args = parser.parse_args()

    filters: dict | None = None
    if args.filter_session or args.filter_role:
        filters = {}
        if args.filter_session:
            filters["session_id"] = args.filter_session
        if args.filter_role:
            filters["role"] = args.filter_role

    results = search_sessions(args.query, filters=filters, top_k=args.top_k, config_path=args.config)

    if not results:
        print("No results found.")
        return

    for r in results:
        print(r.format(show_content=args.full))
        print()

    print(f"Total: {len(results)} results")


if __name__ == "__main__":
    main()
