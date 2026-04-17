"""Compile: extract knowledge from indexed chunks, create/update Wiki pages.

This is the framework layer — actual LLM-powered compilation is stubbed
for now (marked with TODO), as it requires an LLM API key. The scaffolding
for page creation, index management, and logging is fully functional.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from qdrant_client import QdrantClient

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import Chunk, Config, IndexState, load_config

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ---------------------------------------------------------------------------
# Knowledge entities (rule-based extraction, pre-LLM)
# ---------------------------------------------------------------------------

@dataclass
class KnowledgeEntity:
    """A knowledge unit extracted from a chunk."""
    name: str
    category: str  # "entity" | "topic" | "decision"
    content: str
    sources: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created: str = ""
    updated: str = ""


def extract_entities_rule_based(chunk: Chunk) -> list[KnowledgeEntity]:
    """Basic rule-based entity extraction from chunk content.

    This is a heuristic pass — identifies patterns like:
    - Headings (lines starting with #)
    - Code block filenames
    - [[wikilink]] references
    - Key technical terms (CamelCase, snake_case patterns)

    Production should use LLM-based extraction; this provides a foundation.
    """
    entities: list[KnowledgeEntity] = []
    content = chunk.content
    now = datetime.now().strftime("%Y-%m-%d")

    # Extract heading-like patterns
    heading_pattern = re.compile(r"^(?:#+\s*|[*#]\s+)([A-Za-z\u4e00-\u9fff][^\n]{2,80})$", re.MULTILINE)
    for match in heading_pattern.finditer(content):
        title = match.group(1).strip()
        entities.append(
            KnowledgeEntity(
                name=_slugify(title),
                category="topic",
                content=title,
                sources=[chunk.session_id],
                tags=chunk.topic_tags or [],
                created=now,
                updated=now,
            )
        )

    # Extract code-related terms (class names, function definitions)
    code_patterns = re.compile(
        r"(?:class|def|struct|type|interface)\s+([A-Z][A-Za-z0-9_]{2,40})",
    )
    for match in code_patterns.finditer(content):
        name = match.group(1)
        entities.append(
            KnowledgeEntity(
                name=_slugify(name),
                category="entity",
                content=name,
                sources=[chunk.session_id],
                tags=chunk.topic_tags or ["code"],
                created=now,
                updated=now,
            )
        )

    return entities


def _slugify(text: str) -> str:
    """Convert text to a filesystem-safe slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\u4e00-\u9fff\s-]", "", text)
    text = re.sub(r"\s+", "-", text)
    return text[:80] or "untitled"


# ---------------------------------------------------------------------------
# Wiki page management
# ---------------------------------------------------------------------------

FRONTMATTER_TEMPLATE = """\
---
title: {title}
created: {created}
updated: {updated}
sources: {sources}
tags: {tags}
---

"""

WIKI_STRUCTURE = """\
# {title}

{content}

## Sources

{sources_list}
"""


def ensure_wiki_dirs(cfg: Config) -> None:
    """Ensure wiki directory structure exists."""
    for subdir in ["pages/entities", "pages/topics", "pages/decisions"]:
        Path(cfg.paths.wiki_pages).parent.joinpath(subdir).mkdir(
            parents=True, exist_ok=True
        )


def page_path(cfg: Config, entity: KnowledgeEntity) -> Path:
    """Determine the file path for a wiki page."""
    category_dir = {
        "entity": "pages/entities",
        "topic": "pages/topics",
        "decision": "pages/decisions",
    }.get(entity.category, "pages/topics")

    base_dir = Path(cfg.paths.wiki_pages).parent
    return base_dir / category_dir / f"{entity.name}.md"


def write_wiki_page(cfg: Config, entity: KnowledgeEntity) -> bool:
    """Create or update a wiki page. Returns True if page was updated."""
    fp = page_path(cfg, entity)

    existing_content = ""
    if fp.exists():
        existing_content = fp.read_text(encoding="utf-8")

    sources_str = ", ".join(f"[{s}]" for s in entity.sources)
    tags_str = ", ".join(entity.tags) if entity.tags else ""
    now = datetime.now().strftime("%Y-%m-%d")

    frontmatter = FRONTMATTER_TEMPLATE.format(
        title=entity.name.replace("-", " ").title(),
        created=entity.created or now,
        updated=now,
        sources=sources_str,
        tags=tags_str,
    )

    body = WIKI_STRUCTURE.format(
        title=entity.name.replace("-", " ").title(),
        content=entity.content,
        sources_list="\n".join(f"- [{s}](../../.hermes/sessions/{s}.jsonl)" for s in entity.sources),
    )

    new_content = frontmatter + body

    if new_content.strip() == existing_content.strip():
        logger.debug("Page unchanged: %s", fp.name)
        return False

    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(new_content, encoding="utf-8")
    logger.info("Updated wiki page: %s", fp.name)
    return True


# ---------------------------------------------------------------------------
# Index and log maintenance
# ---------------------------------------------------------------------------

def update_index_md(cfg: Config) -> None:
    """Regenerate wiki index.md from existing pages."""
    wiki_base = Path(cfg.paths.wiki_pages).parent
    index_path = wiki_base / "index.md"

    lines = [
        "# Knowledge Base Index",
        "",
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    for category, title in [
        ("entities", "## Entities"),
        ("topics", "## Topics"),
        ("decisions", "## Decisions"),
    ]:
        lines.append(title)
        lines.append("")
        page_dir = wiki_base / "pages" / category
        if page_dir.exists():
            for md_file in sorted(page_dir.glob("*.md")):
                page_content = md_file.read_text(encoding="utf-8")
                # Extract title from frontmatter or first heading
                fm_match = re.search(r"title:\s*(.+)", page_content)
                if fm_match:
                    page_title = fm_match.group(1).strip()
                else:
                    page_title = md_file.stem.replace("-", " ").title()
                lines.append(f"- [[{category}/{md_file.stem}|{page_title}]]")
        else:
            lines.append("_No pages yet._")
        lines.append("")

    index_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Updated index.md with %d categories", 3)


def append_log_md(cfg: Config, message: str) -> None:
    """Append an entry to log.md (append-only)."""
    wiki_base = Path(cfg.paths.wiki_pages).parent
    log_path = wiki_base / "log.md"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"\n## [{timestamp}] {message}\n"

    if log_path.exists():
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(entry)
    else:
        log_path.write_text(
            "# Knowledge Compilation Log\n\n" + entry,
            encoding="utf-8",
        )
    logger.info("Appended to log.md: %s", message)


# ---------------------------------------------------------------------------
# Compile pipeline
# ---------------------------------------------------------------------------

def run_compile(
    config_path: str | None = None,
    max_pages: int | None = None,
) -> int:
    """Run the compilation pipeline.

    1. Load index to find recently added sessions.
    2. Read chunks from Qdrant for new sessions.
    3. Extract knowledge entities (rule-based + TODO: LLM).
    4. Create/update Wiki pages.
    5. Update index.md and log.md.
    """
    cfg = load_config(config_path)
    ensure_wiki_dirs(cfg)

    index = IndexState.load(cfg.paths.index_file)
    if not index.indexed_sessions:
        logger.info("No indexed sessions to compile from.")
        return 0

    client = QdrantClient(path=cfg.paths.qdrant_db)
    collection = cfg.qdrant.collection_name

    # Get recently indexed sessions (last 10 or all if fewer)
    recent_sessions = list(index.indexed_sessions.keys())[-10:]

    total_pages_updated = 0
    max_to_update = max_pages or cfg.compile.max_pages_per_run
    all_entities: list[KnowledgeEntity] = []

    for sid in recent_sessions:
        # Scroll through Qdrant to find all points for this session
        offset = None
        while True:
            result = client.scroll(
                collection_name=collection,
                limit=100,
                with_payload=True,
                offset=offset,
            )
            points, next_offset = result

            for point in points:
                payload = point.payload or {}
                if payload.get("session_id") != sid:
                    continue

                content = payload.get("_content", "")
                chunk = Chunk(
                    session_id=sid,
                    role=payload.get("role", ""),
                    content=content,
                    timestamp=payload.get("timestamp", ""),
                    line_offset=payload.get("line_offset", 0),
                    chunk_length=payload.get("chunk_length", 0),
                    has_tool_calls=payload.get("has_tool_calls", False),
                    content_preview=payload.get("content_preview", ""),
                    topic_tags=payload.get("topic_tags", []),
                    source_platform=payload.get("source_platform", ""),
                )
                entities = extract_entities_rule_based(chunk)
                all_entities.extend(entities)

            if next_offset is None:
                break
            offset = next_offset

    # Deduplicate entities by name
    seen: dict[str, KnowledgeEntity] = {}
    for entity in all_entities:
        if entity.name in seen:
            # Merge sources
            existing = seen[entity.name]
            for src in entity.sources:
                if src not in existing.sources:
                    existing.sources.append(src)
            existing.updated = entity.updated
        else:
            seen[entity.name] = entity

    # Write pages
    for entity in seen.values():
        if total_pages_updated >= max_to_update:
            logger.info("Max pages reached (%d)", max_to_update)
            break
        if write_wiki_page(cfg, entity):
            total_pages_updated += 1

    # Maintenance
    update_index_md(cfg)
    append_log_md(
        cfg,
        f"Compile: processed {len(recent_sessions)} sessions, "
        f"extracted {len(seen)} unique entities, "
        f"updated {total_pages_updated} pages",
    )

    logger.info(
        "Compile complete: %d unique entities, %d pages updated",
        len(seen),
        total_pages_updated,
    )
    return total_pages_updated


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Compile knowledge from indexed sessions into Wiki")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--max-pages", type=int, default=None, help="Max pages to update per run")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without writing")
    args = parser.parse_args()

    if args.dry_run:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.info("DRY RUN mode — no files will be written")
        return

    run_compile(config_path=args.config, max_pages=args.max_pages)


if __name__ == "__main__":
    main()
