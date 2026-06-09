# Boundary Enforcement Rules

**Classification:** `STAGE_E_BOUNDARY_RULES`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §4
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D4

---

## 1. MAY Permissions (9)

| # | Permission | Description | Rationale |
|---|---|---|---|
| M1 | Consume reviewed artifacts | Accept artifacts from Program/Operations/Protocol/Governance | Core function |
| M2 | Index observations | Create observation entries from ingested artifacts | Evidence capture |
| M3 | Reference ledger entries | Use LedgerRef pointers to Operations | Avoid duplication |
| M4 | Preserve attribution | Carry actor from source artifacts | Audit trail |
| M5 | Produce structured entries | Create KnowledgeEntry objects per schema | Core function |
| M6 | Flag contradictions | Mark entries as contradicted when new evidence conflicts | Knowledge integrity |
| M7 | Consolidate on trigger | Produce reusable_knowledge on STAGE_E_TARGET_COMPLETE | Knowledge lifecycle |
| M8 | Reject invalid artifacts | Log rejection with reason code | Quality control |
| M9 | Expire stale entries | Mark entries as expired based on TTL | Freshness control |

---

## 2. MUST NOT Prohibitions (15)

| # | Prohibition | Rationale |
|---|---|---|
| P1 | Accept direct Runner input | Runners produce evidence via Operations only |
| P2 | Accept direct Adapter input | Adapters normalize to Operations only |
| P3 | Accept chat history | Not GitHub-visible, not durable |
| P4 | Accept local memory | Not authoritative, not durable |
| P5 | Self-generate evidence | Knowledge is a consumer, not a producer |
| P6 | Fabricate artifacts | All entries must trace to real artifacts |
| P7 | Self-promote observations | Review must be external |
| P8 | Modify Operations ledger | Operations is authoritative, immutable to Knowledge |
| P9 | Modify Protocol schemas | Protocol is authoritative, immutable to Knowledge |
| P10 | Modify Governance profiles | Governance is authoritative, immutable to Knowledge |
| P11 | Cross-repo mutations | Knowledge does not modify other repos |
| P12 | Unblock downstream targets | Only Coordinator verification can unblock |
| P13 | Approve work | Only Controller/Coordinator can approve |
| P14 | Close tasks | Only Coordinator can close |
| P15 | Merge PRs | Only Controller/Human can merge |

---

## 3. Cross-System Relationships (7)

| # | Relationship | Description |
|---|---|---|
| C1 | Program → Knowledge | Knowledge consumes decisions and reviews from Program |
| C2 | Operations → Knowledge | Knowledge consumes ledger entries from Operations |
| C3 | Protocol → Knowledge | Knowledge tracks schema versions from Protocol |
| C4 | Governance → Knowledge | Knowledge tracks governance rules from Governance |
| C5 | Knowledge ≠ Runners | No direct communication; Runners report via Operations |
| C6 | Knowledge ≠ Adapters | No direct communication; Adapters normalize via Operations |
| C7 | Coordinator → Knowledge | Coordinator verification can trigger knowledge promotion |

---

## 4. Machine-Checkable Rules

Each rule is verifiable:

```
{rule_id, category, condition, violation_action}
```

| Rule ID | Category | Condition | Violation Action |
|---|---|---|---|
| M1–M9 | Permission | Knowledge action is in MAY list | Allow |
| P1–P15 | Prohibition | Knowledge action is in MUST NOT list | Reject, log violation |
| C1–C7 | Relationship | Cross-system interaction matches table | Reject, log violation |

---

## 5. Self-Test Checklist

- [x] 9 MAY permissions documented
- [x] 15 MUST NOT prohibitions documented
- [x] 7 cross-system relationships documented
- [x] Each rule is machine-checkable (yes/no)
- [x] Violation actions defined for each prohibition
- [x] No self-promotion language in any rule

---

## 6. Cross-Reference

- [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) — Entry types and invariants
- [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) — Source validation rules
- [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) — No self-promotion invariant

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
