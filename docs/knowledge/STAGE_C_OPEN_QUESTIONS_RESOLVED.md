# Stage C Open Questions — Resolved

**Classification:** `STAGE_C_OPEN_QUESTIONS_RESOLVED`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §5
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D6

---

## Q1: What is the boundary between "evidence" and "knowledge"?

**Answer:** Evidence is any artifact ingested by Knowledge and indexed as an `observation`. Knowledge is evidence that has been promoted through the review-gated promotion path to `accepted_fact` or `reusable_knowledge`. The boundary is the external review decision — no self-promotion is permitted.

**Authoritative source:** [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) §1, §3
**Protocol reference:** Governance profiles define review authority per review type.

---

## Q2: How does Knowledge handle contradictions between artifacts?

**Answer:** When a new `accepted_fact` contradicts an existing one, the older entry is marked `status=contradicted` with `contradicted_by` pointing to the new entry's `entry_id`. The new entry sets `supersedes` to the older entry's ID. Both entries remain in the store (append-only). The contradiction is detectable by querying `status` fields.

**Authoritative source:** [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) §4 (status values), [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) §4 (contradiction check)

---

## Q3: What is the TTL for knowledge entries?

**Answer:**
- Active tasks: 24 hours from `created_at`
- Completed tasks: 7 days from `created_at`
- `reusable_knowledge` entries: no TTL (permanent until superseded or contradicted)

Expired entries are marked `status=expired` but not deleted (append-only invariant).

**Authoritative source:** [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) §3.1 rule R4, [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) §4 (status values)

---

## Q4: How does Knowledge reference Operations ledger entries without duplicating them?

**Answer:** Knowledge uses `LedgerRef` pointers — lightweight references that contain the `ref_type`, `ref_id`, `repo`, and optional `issue_or_pr`, `comment_id`, or `commit_sha`. LedgerRefs point to Operations ledger entries; they are not copies. If the Operations ledger entry is updated, the Knowledge entry's `ledger_refs` remain valid (they point to the entry, not a snapshot).

**Authoritative source:** [SCHEMA_LEDGER_REF_V0.md](SCHEMA_LEDGER_REF_V0.md) §1, §6

---

## Q5: How does Knowledge determine the authoritative schema version for validation?

**Answer:** Knowledge tracks schema versions from `IEF-Protocol` as `decision`-type knowledge entries. When validating artifacts, Knowledge uses the schema version referenced in the Operations dispatch comment. If no version is referenced, Knowledge uses Protocol `main` HEAD at time of ingestion. Schema version entries are indexed by `tags: ["protocol", "schema", "<version>"]`.

**Authoritative source:** [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) §2.3, [DEDUPE_KEY_SPEC.md](DEDUPE_KEY_SPEC.md) §3

---

## Q6: What triggers knowledge consolidation?

**Answer:** Two events trigger consolidation:
1. `STAGE_E_TARGET_COMPLETE` — consolidates all `accepted_fact` entries for the completed target.
2. `STAGE_E_CLOSURE_REPORT` — full consolidation across all Stage E targets.

Consolidation produces `reusable_knowledge` entries from cross-task analysis of `accepted_fact` entries. Each consolidated entry requires Controller review before promotion.

**Authoritative source:** [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) §5, [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) §5

---

## Summary

All 6 Stage C open questions are resolved with explicit, traceable answers. Each answer references an authoritative deliverable from this Stage E execution cycle and traces to Protocol, Governance, or Operations as the source of truth.

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
