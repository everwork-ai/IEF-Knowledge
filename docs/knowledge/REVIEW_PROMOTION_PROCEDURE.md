# Review-Gated Promotion Procedure

**Classification:** `STAGE_E_REVIEW_PROMOTION_PROCEDURE`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §3
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D3

---

## 1. Promotion Flow

```
┌────────────────────────────────────────────────────────────────────────┐
│                   REVIEW-GATED PROMOTION PATH                         │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  [1] ARTIFACT INGESTED                                                 │
│       │                                                                │
│       ├─ Validate source, attribution, freshness, dedupe              │
│       ├─ Invalid? ──→ Log as rejected, stop                            │
│       │                                                                │
│  [2] INDEXED AS OBSERVATION                                            │
│       │                                                                │
│       │  KnowledgeEntry(type=observation, review=null)                │
│       │                                                                │
│  [3] REVIEW QUEUE                                                      │
│       │                                                                │
│       ├─ Review authority identified (see §2)                         │
│       ├─ Reviewer inspects evidence                                    │
│       │                                                                │
│  [4] REVIEW DECISION                                                   │
│       │                                                                │
│       ├─ accepted  ──→ Promote to accepted_fact                       │
│       ├─ rejected  ──→ Mark observation as rejected, stop             │
│       ├─ rework    ──→ Flag for additional evidence, stop             │
│       │                                                                │
│  [5] CONTRADICTION CHECK                                               │
│       │                                                                │
│       ├─ Does this fact contradict an existing accepted_fact?         │
│       ├─ YES ──→ Mark older entry as contradicted                     │
│       │          Set contradicted_by on older entry                    │
│       │                                                                │
│  [6] KNOWLEDGE CONSOLIDATION                                           │
│       │                                                                │
│       └─ Triggered by STAGE_E_TARGET_COMPLETE or STAGE_E_CLOSURE     │
│          Cross-task analysis of accepted_facts → reusable_knowledge   │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Review Authority Table

| Review Type | Authority | Promotion |
|---|---|---|
| Contract plan review | Program Controller | `observation` → `accepted_fact` |
| Implementation plan review | Program Controller | `observation` → `decision` |
| Execution verification | Coordinator | `observation` → `accepted_fact` |
| Stage closure | Human Owner | Triggers full consolidation |
| Knowledge consolidation | Program Controller | `accepted_fact` → `reusable_knowledge` |

---

## 3. Promotion Rules

| From | To | Requires | Review Decision |
|---|---|---|---|
| `observation` | `accepted_fact` | External review | `accepted` |
| `observation` | `decision` | Self-authoritative (no review needed) | N/A |
| `accepted_fact` | `reusable_knowledge` | Cross-task analysis + Controller review | `accepted` |

### 3.1 No Self-Promotion

- An agent **cannot** promote its own observations.
- Review must be performed by an external authority (Controller, Coordinator, or Human Owner).
- Self-generated observations remain `observation` type until externally reviewed.

### 3.2 Promotion Procedure

When review decision is `accepted`:

1. Create new `KnowledgeEntry` with `entry_type = accepted_fact`.
2. Set `review_decision = accepted`.
3. Set `reviewer` to the reviewing authority's GitHub username.
4. Set `reviewed_at` to the review timestamp.
5. Set `source_artifacts` to the original observation's artifacts plus the review artifact.
6. Set `ledger_refs` to the original observation's refs plus the review ref.
7. Preserve `attribution` from the original observation.
8. Compute `content_hash` from the new content.
9. Append the new entry (do not modify the original observation).

---

## 4. Contradiction Check

Before promoting to `accepted_fact`:

1. Query existing `accepted_fact` entries with overlapping `tags`.
2. Compare content for logical contradiction.
3. If contradiction found:
   - Set older entry `status = contradicted`.
   - Set older entry `contradicted_by` to the new entry's `entry_id`.
   - Set new entry `supersedes` to the older entry's `entry_id`.
   - Update older entry `updated_at`.

---

## 5. Consolidation Triggers

Consolidation produces `reusable_knowledge` from multiple `accepted_fact` entries.

### 5.1 Trigger Conditions

| Trigger | Scope |
|---|---|
| `STAGE_E_TARGET_COMPLETE` | Consolidate all accepted_facts for the completed target |
| `STAGE_E_CLOSURE_REPORT` | Full consolidation across all Stage E targets |

### 5.2 Consolidation Procedure

1. Collect all `accepted_fact` entries for the scope.
2. Group by `tags` and `attribution`.
3. Identify cross-task patterns, reusable insights, systemic findings.
4. For each reusable insight:
   - Create `KnowledgeEntry(type=reusable_knowledge)`.
   - Set `source_artifacts` to all contributing accepted_fact artifact IDs.
   - Set `ledger_refs` to all contributing refs.
   - Require Controller review before promotion.
5. Submit consolidated entries to review queue.

---

## 6. Self-Test Checklist

- [x] 6-step promotion flow documented
- [x] Entry type transitions defined (observation → accepted_fact, observation → decision, accepted_fact → reusable_knowledge)
- [x] Review authority table with 5 review types
- [x] No self-promotion invariant stated
- [x] Contradiction check procedure defined
- [x] Consolidation trigger conditions defined
- [x] Consolidation procedure defined

---

## 7. Cross-Reference

- [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) — Entry types and status values
- [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) — How artifacts map to entry types
- [BOUNDARY_RULES.md](BOUNDARY_RULES.md) — Promotion boundary rules

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
