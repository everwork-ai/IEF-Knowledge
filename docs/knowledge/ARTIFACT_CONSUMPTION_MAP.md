# Artifact Consumption Map

**Classification:** `STAGE_E_ARTIFACT_CONSUMPTION_MAP`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §1.2, §1.4
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D2

---

## 1. Authoritative Sources

Knowledge consumes artifacts from **exactly these authoritative paths**:

| Source | Path | Description |
|---|---|---|
| Program Controller | GitHub comments on `IEF-Program#11` | Decisions, reviews, integration plans |
| IEF-Operations | Ledger (TaskEnvelope, RunEvent, ArtifactRef) | Execution evidence, task lifecycle |
| IEF-Protocol | Schema versions, validation rules | Contract schemas, validation rules |
| IEF-Governance | Governance profiles, review authority | Governance rules, review gates |

---

## 2. Artifact Types and Knowledge Actions

### 2.1 Program Artifacts (12 types)

| Artifact Type | Source | Knowledge Action | Entry Type |
|---|---|---|---|
| `STAGE_E_INTEGRATION_PLAN` | IEF-Program#11 | Index as authoritative decision | `decision` |
| `STAGE_E_CONTRACT_PLAN` | IEF-Program#11 or target repo | Index as draft specification | `observation` |
| `STAGE_E_CONTRACT_REVIEW_RESULT` | Target repo | Link review to draft spec; promote if PASSED | `observation` → `accepted_fact` |
| `STAGE_E_IMPLEMENTATION_PLAN` | Target repo | Index as implementation plan | `observation` |
| `STAGE_E_IMPLEMENTATION_REVIEW_RESULT` | Target repo | Link review to implementation plan | `observation` → `decision` |
| `STAGE_E_EXECUTION_DISPATCH` | IEF-Operations or target repo | Index as authorized execution scope | `decision` |
| `STAGE_E_EXECUTION_REPORT` | Target repo | Ingest as run evidence | `observation` |
| `STAGE_E_EXECUTION_VERIFY_RESULT` | Target repo | Link verification to execution; promote if PASSED | `observation` → `accepted_fact` |
| `STAGE_E_FAILURE_REPORT` | Target repo | Index as failure evidence | `observation` |
| `STAGE_E_RETRY_AUTHORIZATION` | IEF-Operations or target repo | Index as recovery decision | `decision` |
| `STAGE_E_DEDUP_DECISION` | IEF-Operations | Mark item as consumed | `decision` |
| `STAGE_E_TARGET_COMPLETE` | IEF-Operations | Index as target completion; trigger consolidation | `decision` |

### 2.2 Operations Ledger Artifacts

| Artifact Type | Source | Knowledge Action | Entry Type |
|---|---|---|---|
| `TaskEnvelope` | IEF-Operations ledger | Index by task_type, governance_profile, actor | `observation` |
| `RunEvent` | IEF-Operations ledger | Aggregate into run summaries; index by runner, outcome | `observation` |
| `ArtifactRef` | IEF-Operations ledger | Index artifacts by task, runner, type, content_hash | `observation` |

### 2.3 Protocol Artifacts

| Artifact Type | Source | Knowledge Action | Entry Type |
|---|---|---|---|
| Schema versions | IEF-Protocol | Track authoritative schema for validation | `decision` |
| Validation rules | IEF-Protocol | Index validation rules for contract compliance | `decision` |

### 2.4 Governance Artifacts

| Artifact Type | Source | Knowledge Action | Entry Type |
|---|---|---|---|
| Governance profiles | IEF-Governance | Track review authority, governance rules | `decision` |

---

## 3. Consumption Validation Rules

Before any artifact is ingested, Knowledge must validate:

### 3.1 Source Validation

| Rule | Check | Action on Failure |
|---|---|---|
| R1: Authoritative source | Artifact originates from §1 source list | Reject with `invalid_source` |
| R2: GitHub-visibility | Artifact is a GitHub-visible comment, issue body, PR comment, or ledger entry | Reject with `not_github_visible` |
| R3: Attribution | Artifact carries an `actor` field | Reject with `missing_attribution` |
| R4: Freshness | Artifact timestamp is within configured TTL (24h active, 7d completed) | Reject with `expired` |
| R5: Dedupe | Artifact dedupe key not present in local evidence store | Acknowledge duplicate, do not re-process |

### 3.2 Validation Flow

```
Artifact received
  ↓
R1: Source validation
  ↓ (fail → reject)
R2: GitHub-visibility check
  ↓ (fail → reject)
R3: Attribution check
  ↓ (fail → reject)
R4: Freshness check
  ↓ (fail → reject)
R5: Dedupe check
  ↓ (duplicate → acknowledge)
  ↓ (new → ingest)
Create KnowledgeEntry(type=observation)
```

---

## 4. Prohibited Sources

Knowledge MUST NOT consume artifacts from:

| Prohibited Source | Reason |
|---|---|
| Chat history | Not GitHub-visible, not durable |
| Direct Runner input | Runners produce evidence via Operations, not directly to Knowledge |
| Direct Adapter input | Adapters normalize to Operations, not directly to Knowledge |
| Local memory | Not authoritative, not durable |
| Prior model context | Not GitHub-visible, not attributable |

---

## 5. Stage E Event Mapping

| Stage E Event | Knowledge Action | Entry Type Before | Entry Type After (if reviewed) |
|---|---|---|---|
| `STAGE_E_INTEGRATION_PLAN` | Index as authoritative stage decision | — | `decision` |
| `STAGE_E_CONTRACT_PLAN` | Index as draft specification; flag as pending review | — | `observation` |
| `STAGE_E_CONTRACT_REVIEW_RESULT` | Link review decision to draft spec; promote if PASSED | `observation` | `accepted_fact` |
| `STAGE_E_IMPLEMENTATION_PLAN` | Index as implementation plan; flag as pending review | — | `observation` |
| `STAGE_E_IMPLEMENTATION_REVIEW_RESULT` | Link review decision to implementation plan | `observation` | `decision` |
| `STAGE_E_EXECUTION_DISPATCH` | Index as authorized execution scope | — | `decision` |
| `STAGE_E_EXECUTION_REPORT` | Ingest as run evidence; flag as pending verification | — | `observation` |
| `STAGE_E_EXECUTION_VERIFY_RESULT` | Link verification to execution evidence; promote if PASSED | `observation` | `accepted_fact` |
| `STAGE_E_FAILURE_REPORT` | Index as failure evidence | — | `observation` |
| `STAGE_E_RETRY_AUTHORIZATION` | Index as recovery decision | — | `decision` |
| `STAGE_E_DEDUP_DECISION` | Mark item as consumed; link to canonical event | — | `decision` |
| `STAGE_E_TARGET_COMPLETE` | Index as target completion; trigger knowledge consolidation | — | `decision` |
| `STAGE_E_CLOSURE_REPORT` | Index as closure decision; trigger full knowledge consolidation | — | `decision` |

---

## 6. Self-Test Checklist

- [x] All 12 Program artifact types mapped (§2.1)
- [x] All 3 Operations ledger artifact types mapped (§2.2)
- [x] Protocol artifacts mapped (§2.3)
- [x] Governance artifacts mapped (§2.4)
- [x] 5 validation rules defined (§3.1)
- [x] Validation flow documented (§3.2)
- [x] 5 prohibited sources listed (§4)
- [x] All 13 Stage E events mapped (§5)
- [x] Entry types before/after review documented (§5)

---

## 7. Cross-Reference

- [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) — KnowledgeEntry schema
- [SCHEMA_LEDGER_REF_V0.md](SCHEMA_LEDGER_REF_V0.md) — LedgerRef schema
- [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) — How observations are promoted
- [DEDUPE_KEY_SPEC.md](DEDUPE_KEY_SPEC.md) — Dedupe key format

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
