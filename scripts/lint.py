"""Lint: scan wiki for orphans, contradictions, missing cross-refs, generate health report."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import Config, load_config

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ---------------------------------------------------------------------------
# Report data structures
# ---------------------------------------------------------------------------

@dataclass
class LintIssue:
    severity: str  # "error" | "warning" | "info"
    category: str
    page: str
    message: str


@dataclass
class LintReport:
    orphan_pages: list[LintIssue] = field(default_factory=list)
    missing_refs: list[LintIssue] = field(default_factory=list)
    contradictions: list[LintIssue] = field(default_factory=list)
    stale_pages: list[LintIssue] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, issue: LintIssue) -> None:
        mapping = {
            "orphan": self.orphan_pages,
            "missing_ref": self.missing_refs,
            "contradiction": self.contradictions,
            "stale": self.stale_pages,
        }
        mapping.get(issue.category, []).append(issue)

    def total_issues(self) -> int:
        return (
            len(self.orphan_pages)
            + len(self.missing_refs)
            + len(self.contradictions)
            + len(self.stale_pages)
        )

    def format_text(self) -> str:
        lines = [
            "=" * 60,
            "  Knowledge Base Health Report",
            f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60,
            "",
            f"Total pages scanned : {self.stats.get('total_pages', 0)}",
            f"Orphan pages        : {len(self.orphan_pages)}",
            f"Missing references  : {len(self.missing_refs)}",
            f"Potential conflicts : {len(self.contradictions)}",
            f"Stale pages         : {len(self.stale_pages)}",
            "",
        ]

        if self.orphan_pages:
            lines.append("--- Orphan Pages (no incoming [[wikilink]]) ---")
            for issue in self.orphan_pages:
                lines.append(f"  [{issue.severity}] {issue.page}: {issue.message}")
            lines.append("")

        if self.missing_refs:
            lines.append("--- Missing References (linked but page doesn't exist) ---")
            for issue in self.missing_refs:
                lines.append(f"  [{issue.severity}] {issue.page}: {issue.message}")
            lines.append("")

        if self.contradictions:
            lines.append("--- Potential Contradictions ---")
            for issue in self.contradictions:
                lines.append(f"  [{issue.severity}] {issue.page}: {issue.message}")
            lines.append("")

        if self.stale_pages:
            lines.append("--- Stale Pages (not updated recently) ---")
            for issue in self.stale_pages:
                lines.append(f"  [{issue.severity}] {issue.page}: {issue.message}")
            lines.append("")

        status = "HEALTHY" if self.total_issues() == 0 else f"ISSUES FOUND: {self.total_issues()}"
        lines.append(f"Status: {status}")
        lines.append("=" * 60)
        return "\n".join(lines)

    def save(self, cfg: Config) -> None:
        """Save report as JSON to the wiki directory."""
        report_dir = Path(cfg.lint.report_dir)
        report_dir.mkdir(parents=True, exist_ok=True)

        report_file = report_dir / f"health_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        report_data = {
            "generated_at": datetime.now().isoformat(),
            "stats": self.stats,
            "issues": {
                "orphan_pages": [{"page": i.page, "message": i.message} for i in self.orphan_pages],
                "missing_refs": [{"page": i.page, "message": i.message} for i in self.missing_refs],
                "contradictions": [{"page": i.page, "message": i.message} for i in self.contradictions],
                "stale_pages": [{"page": i.page, "message": i.message} for i in self.stale_pages],
            },
        }
        report_file.write_text(
            json.dumps(report_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Report saved: %s", report_file.name)


# ---------------------------------------------------------------------------
# Lint checks
# ---------------------------------------------------------------------------

def find_all_wiki_pages(cfg: Config) -> dict[str, Path]:
    """Find all .md files under wiki/pages/. Returns {slug: Path}."""
    wiki_pages_dir = Path(cfg.paths.wiki_pages).parent / "pages"
    pages: dict[str, Path] = {}
    if not wiki_pages_dir.exists():
        return pages
    for md_file in wiki_pages_dir.rglob("*.md"):
        pages[md_file.stem] = md_file
    return pages


def extract_outgoing_links(content: str) -> list[str]:
    """Extract [[wikilink]] references from markdown content."""
    pattern = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
    return pattern.findall(content)


def check_orphan_pages(cfg: Config, report: LintReport) -> None:
    """Find pages with no incoming [[wikilink]] from other pages."""
    all_pages = find_all_wiki_pages(cfg)
    if not all_pages:
        report.stats["orphan_check"] = "skipped (no pages)"
        return

    # Build set of all targets referenced by wikilinks
    referenced: set[str] = set()
    for slug, fp in all_pages.items():
        content = fp.read_text(encoding="utf-8")
        links = extract_outgoing_links(content)
        for link in links:
            referenced.add(link.strip())

    # Pages not referenced by any other page are orphans
    for slug, fp in all_pages.items():
        # index.md and log.md are excluded from orphan check
        if slug in ("index", "log", "schema"):
            continue
        if slug not in referenced:
            report.add(
                LintIssue(
                    severity="warning",
                    category="orphan",
                    page=slug,
                    message=f"No incoming wikilinks. Consider adding [[{slug}]] references or removing the page.",
                )
            )

    report.stats["total_pages"] = len(all_pages)


def check_missing_refs(cfg: Config, report: LintReport) -> None:
    """Find [[wikilink]] references that point to non-existent pages."""
    all_pages = find_all_wiki_pages(cfg)
    existing_slugs = set(all_pages.keys())

    for slug, fp in all_pages.items():
        content = fp.read_text(encoding="utf-8")
        links = extract_outgoing_links(content)
        for link in links:
            target = link.strip()
            if target not in existing_slugs:
                report.add(
                    LintIssue(
                        severity="error",
                        category="missing_ref",
                        page=slug,
                        message=f"Links to [[{target}]] but no such page exists.",
                    )
                )


def check_contradictions(cfg: Config, report: LintReport) -> None:
    """Detect potential contradictions by finding conflicting statements.

    This is a heuristic: looks for pages in the same category that share tags
    but have very different content patterns. Full contradiction detection
    would require LLM analysis.
    """
    wiki_base = Path(cfg.paths.wiki_pages).parent / "pages"

    # Group pages by tags
    tagged_pages: dict[str, list[tuple[str, Path]]] = {}
    for category_dir in ["entities", "topics", "decisions"]:
        cat_path = wiki_base / category_dir
        if not cat_path.exists():
            continue
        for md_file in cat_path.glob("*.md"):
            content = md_file.read_text(encoding="utf-8")
            tags_match = re.search(r"tags:\s*\[([^\]]*)\]", content)
            if tags_match:
                tags = [t.strip() for t in tags_match.group(1).split(",") if t.strip()]
                for tag in tags:
                    tagged_pages.setdefault(tag, []).append((md_file.stem, md_file))

    # Check pages with the same tag for conflicting keywords
    conflict_patterns = {
        "is": {"is not", "not", "never", "no longer"},
        "should": {"should not", "must not", "avoid"},
        "always": {"sometimes", "never", "depends"},
        "requires": {"optional", "not required", "doesn't require"},
    }

    checked_pairs: set[tuple[str, str]] = set()
    for tag, pages in tagged_pages.items():
        if len(pages) < 2:
            continue
        for i, (slug_a, fp_a) in enumerate(pages):
            for slug_b, fp_b in pages[i + 1 :]:
                pair_key = tuple(sorted([slug_a, slug_b]))
                if pair_key in checked_pairs:
                    continue
                checked_pairs.add(pair_key)

                content_a = fp_a.read_text(encoding="utf-8").lower()
                content_b = fp_b.read_text(encoding="utf-8").lower()

                for pos_word, neg_words in conflict_patterns.items():
                    has_pos_a = pos_word in content_a
                    has_pos_b = pos_word in content_b
                    has_neg_a = any(nw in content_a for nw in neg_words)
                    has_neg_b = any(nw in content_b for nw in neg_words)

                    # Simple heuristic: one page says "X is Y" and another "X is not Y"
                    if (has_pos_a and has_neg_b) or (has_pos_b and has_neg_a):
                        report.add(
                            LintIssue(
                                severity="warning",
                                category="contradiction",
                                page=f"{slug_a} vs {slug_b}",
                                message=f"Potential contradiction on tag '{tag}': "
                                f"one page affirms '{pos_word}', another denies it.",
                            )
                        )

    report.stats["contradiction_pairs_checked"] = len(checked_pairs)


def check_stale_pages(cfg: Config, report: LintReport) -> None:
    """Find pages not updated within the threshold period."""
    all_pages = find_all_wiki_pages(cfg)
    threshold_days = cfg.lint.orphan_threshold_days

    now = datetime.now()
    for slug, fp in all_pages.items():
        content = fp.read_text(encoding="utf-8")
        updated_match = re.search(r"updated:\s*(\d{4}-\d{2}-\d{2})", content)
        if not updated_match:
            # No updated field — check file mtime
            mtime = datetime.fromtimestamp(fp.stat().st_mtime)
            age_days = (now - mtime).days
        else:
            try:
                updated_date = datetime.strptime(updated_match.group(1), "%Y-%m-%d")
                age_days = (now - updated_date).days
            except ValueError:
                continue

        if age_days > threshold_days:
            report.add(
                LintIssue(
                    severity="info",
                    category="stale",
                    page=slug,
                    message=f"Last updated {age_days} days ago (threshold: {threshold_days}). Consider reviewing.",
                )
            )


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_lint(config_path: str | None = None) -> LintReport:
    """Run all lint checks and generate a health report."""
    cfg = load_config(config_path)
    report = LintReport()

    logger.info("Starting wiki health check...")

    check_orphan_pages(cfg, report)
    logger.info("  Orphan check: %d issues", len(report.orphan_pages))

    check_missing_refs(cfg, report)
    logger.info("  Missing refs: %d issues", len(report.missing_refs))

    check_contradictions(cfg, report)
    logger.info("  Contradictions: %d issues", len(report.contradictions))

    check_stale_pages(cfg, report)
    logger.info("  Stale pages: %d issues", len(report.stale_pages))

    # Save report
    report.stats["total_pages"] = len(find_all_wiki_pages(cfg))
    report.save(cfg)

    # Print summary
    print(report.format_text())
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Wiki health check")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--check", choices=["orphan", "missing_refs", "contradictions", "stale", "all"],
                        default="all", help="Run specific check only")
    parser.add_argument("--json", action="store_true", help="Output report as JSON")
    args = parser.parse_args()

    cfg = load_config(args.config)
    report = LintReport()

    if args.check in ("all", "orphan"):
        check_orphan_pages(cfg, report)
    if args.check in ("all", "missing_refs"):
        check_missing_refs(cfg, report)
    if args.check in ("all", "contradictions"):
        check_contradictions(cfg, report)
    if args.check in ("all", "stale"):
        check_stale_pages(cfg, report)

    report.stats["total_pages"] = len(find_all_wiki_pages(cfg))
    report.save(cfg)

    if args.json:
        print(json.dumps({
            "stats": report.stats,
            "total_issues": report.total_issues(),
            "orphan_pages": len(report.orphan_pages),
            "missing_refs": len(report.missing_refs),
            "contradictions": len(report.contradictions),
            "stale_pages": len(report.stale_pages),
        }, indent=2))
    else:
        print(report.format_text())


if __name__ == "__main__":
    main()
