"""Knowledge base core: config loading, chunking, and shared utilities."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class ModelConfig:
    embedding: str = "BAAI/bge-m3"
    torch_dtype: str = "float16"
    dense_dim: int = 1024
    device: str = "auto"


@dataclass
class QdrantConfig:
    collection_name: str = "hermes_sessions"
    distance: str = "Cosine"
    memmap_threshold: int = 20000
    batch_size: int = 256


@dataclass
class ChunkingConfig:
    strategy: str = "turn"
    max_tokens: int = 2000
    min_chars: int = 50


@dataclass
class PathsConfig:
    sessions_dir: str = "~/.hermes/sessions/"
    wiki_dir: str = "~/.hermes/wiki/"
    wiki_pages: str = "~/.hermes/wiki/pages/"
    qdrant_db: str = "~/.hermes/knowledge/qdrant_db/"
    index_file: str = "~/.hermes/knowledge/index.json"


@dataclass
class CompileConfig:
    llm_api: str = "dashscope"
    max_pages_per_run: int = 15


@dataclass
class LintConfig:
    orphan_threshold_days: int = 14
    report_dir: str = "~/.hermes/wiki/"


@dataclass
class Config:
    paths: PathsConfig = field(default_factory=PathsConfig)
    model: ModelConfig = field(default_factory=ModelConfig)
    qdrant: QdrantConfig = field(default_factory=QdrantConfig)
    chunking: ChunkingConfig = field(default_factory=ChunkingConfig)
    compile: CompileConfig = field(default_factory=CompileConfig)  # type: ignore[name-match]
    lint: LintConfig = field(default_factory=LintConfig)

    def resolve_paths(self) -> None:
        """Expand ~ in all path fields."""
        for attr_name in ("sessions_dir", "wiki_dir", "wiki_pages", "qdrant_db", "index_file"):
            setattr(self.paths, attr_name, os.path.expanduser(getattr(self.paths, attr_name)))
        setattr(self.lint, "report_dir", os.path.expanduser(self.lint.report_dir))


def load_config(config_path: str | Path | None = None) -> Config:
    """Load configuration from YAML, falling back to defaults."""
    if config_path is None:
        config_path = Path(__file__).resolve().parent.parent / "config.yaml"
    config_path = Path(config_path)

    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            raw: dict[str, Any] = yaml.safe_load(f) or {}
    else:
        raw = {}

    cfg = Config()
    if "paths" in raw:
        cfg.paths = PathsConfig(**raw["paths"])
    if "model" in raw:
        cfg.model = ModelConfig(**raw["model"])
    if "qdrant" in raw:
        cfg.qdrant = QdrantConfig(**raw["qdrant"])
    if "chunking" in raw:
        cfg.chunking = ChunkingConfig(**raw["chunking"])
    if "compile" in raw:
        cfg.compile = CompileConfig(**raw["compile"])
    if "lint" in raw:
        cfg.lint = LintConfig(**raw["lint"])

    cfg.resolve_paths()
    return cfg


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Chunk:
    """A single chunk of conversation content."""
    session_id: str
    role: str
    content: str
    timestamp: str
    line_offset: int
    chunk_length: int
    has_tool_calls: bool = False
    content_preview: str = ""
    topic_tags: list[str] = field(default_factory=list)
    source_platform: str = ""
    vector_id: str = ""  # assigned after qdrant upsert

    def to_qdrant_payload(self) -> dict[str, Any]:
        """Convert to Qdrant-compatible payload dict."""
        return {
            "session_id": self.session_id,
            "role": self.role,
            "timestamp": self.timestamp,
            "topic_tags": self.topic_tags or [],
            "line_offset": self.line_offset,
            "chunk_length": self.chunk_length,
            "has_tool_calls": self.has_tool_calls,
            "content_preview": self.content_preview,
            "source_platform": self.source_platform,
        }

    @property
    def payload_id(self) -> str:
        """Unique identifier for dedup in Qdrant.
        
        Qdrant Embedded mode requires UUID-format IDs.
        We generate a deterministic UUID from session_id and line_offset.
        """
        import hashlib
        import uuid
        hash_str = f"{self.session_id}:{self.line_offset}"
        hash_bytes = hashlib.md5(hash_str.encode()).digest()
        return str(uuid.UUID(bytes=hash_bytes))


@dataclass
class IndexState:
    """Tracks which sessions have been indexed."""
    indexed_sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    last_ingest: str = ""
    total_chunks: int = 0
    total_vectors: int = 0

    def is_indexed(self, session_id: str) -> bool:
        return session_id in self.indexed_sessions

    def mark_indexed(self, session_id: str, chunk_count: int) -> None:
        from datetime import datetime
        self.indexed_sessions[session_id] = {
            "chunk_count": chunk_count,
            "indexed_at": datetime.now().isoformat(),
        }
        self.total_chunks += chunk_count
        self.total_vectors += chunk_count
        self.last_ingest = datetime.now().isoformat()

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str | Path) -> IndexState:
        path = Path(path)
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls(
                indexed_sessions=data.get("indexed_sessions", {}),
                last_ingest=data.get("last_ingest", ""),
                total_chunks=data.get("total_chunks", 0),
                total_vectors=data.get("total_vectors", 0),
            )
        return cls()


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def chunk_session(
    messages: list[dict[str, Any]],
    session_id: str,
    source_platform: str = "",
    min_chars: int = 50,
) -> list[Chunk]:
    """Split session messages into chunks by turn (role boundary).

    A "turn" groups consecutive messages of the same role together.
    Each turn becomes one chunk if it meets the minimum length threshold.
    """
    chunks: list[Chunk] = []
    if not messages:
        return chunks

    # Skip session_meta row; process role-based messages
    conv_messages = [m for m in messages if m.get("role") != "session_meta"]

    i = 0
    while i < len(conv_messages):
        role = conv_messages[i].get("role", "unknown")
        turn_messages: list[dict[str, Any]] = []

        # Collect consecutive messages with same role
        while i < len(conv_messages) and conv_messages[i].get("role") == role:
            turn_messages.append(conv_messages[i])
            i += 1

        # Merge content within the turn
        content_parts: list[str] = []
        first_ts = turn_messages[0].get("timestamp", "")
        has_tool_calls = False
        for msg in turn_messages:
            c = msg.get("content", "")
            if c:
                content_parts.append(c)
            if msg.get("tool_calls"):
                has_tool_calls = True

        content = "\n---\n".join(content_parts)
        if len(content) < min_chars:
            continue

        preview = content[:200]
        chunk = Chunk(
            session_id=session_id,
            role=role,
            content=content,
            timestamp=first_ts,
            line_offset=messages.index(turn_messages[0]),
            chunk_length=len(content),
            has_tool_calls=has_tool_calls,
            content_preview=preview,
            topic_tags=[],
            source_platform=source_platform,
        )
        chunks.append(chunk)

    return chunks


def extract_platform(session_id: str) -> str:
    """Heuristic: platform may be encoded in session meta or filename.

    For now returns empty string; can be enhanced by reading session_meta row.
    """
    return ""
