# KnowledgeEntry Schema V0

**Classification:** `STAGE_E_KNOWLEDGE_ENTRY_SCHEMA`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §2
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D1
**Implementation Review:** [comment 4656524785](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656524785) — PASSED

---

## 1. Schema Definition

```
KnowledgeEntry {
  entry_id:        <UUID>                    // Unique identifier
  entry_type:      <enum>                    // observation | accepted_fact | decision | reusable_knowledge
  status:          <enum>                    // active | superseded | contradicted | expired | archived
  created_at:      <ISO-8601 UTC>
  updated_at:      <ISO-8601 UTC>
  source_artifacts: <string[]>               // Artifact IDs that contributed to this entry
  review_decision: <enum | null>             // accepted | rejected | rework_required (null for observations)
  reviewer:        <string | null>           // GitHub username of reviewer
  reviewed_at:     <ISO-8601 UTC | null>     // Review timestamp
  ledger_refs:     <LedgerRef[]>             // Pointers to Operations ledger entries
  content:         <string>                  // Human-readable knowledge content
  content_hash:    <string>                  // SHA-256 of content field
  attribution:     <string>                  // Original actor(s) from source artifacts
  supersedes:      <string[] | null>         // Entry IDs this entry supersedes
  contradicted_by: <string | null>           // Entry ID that contradicts this entry
  tags:            <string[]>                // Classification tags for retrieval
  governance_profile: <string | null>        // Associated governance profile
}
```

---

## 2. Field Definitions

| Field | Type | Required | Description |
|---|---|---|---|
| `entry_id` | UUID v4 | Yes | Globally unique knowledge entry identifier |
| `entry_type` | enum | Yes | Type of knowledge entry (see §3) |
| `status` | enum | Yes | Current status (see §4) |
| `created_at` | ISO-8601 UTC | Yes | Entry creation timestamp |
| `updated_at` | ISO-8601 UTC | Yes | Last modification timestamp |
| `source_artifacts` | string[] | Yes | List of artifact IDs that contributed to this entry |
| `review_decision` | enum \| null | Conditional | Review result (required for `accepted_fact` and `reusable_knowledge`) |
| `reviewer` | string \| null | Conditional | GitHub username (required if `review_decision` is not null) |
| `reviewed_at` | ISO-8601 UTC \| null | Conditional | Review timestamp (required if `review_decision` is not null) |
| `ledger_refs` | LedgerRef[] | Yes | Pointers to Operations ledger entries (see [SCHEMA_LEDGER_REF_V0.md](SCHEMA_LEDGER_REF_V0.md)) |
| `content` | string | Yes | Human-readable knowledge content |
| `content_hash` | string | Yes | SHA-256 hash of `content` field |
| `attribution` | string | Yes | Original actor(s) from source artifacts |
| `supersedes` | string[] \| null | No | List of entry IDs this entry supersedes |
| `contradicted_by` | string \| null | No | Entry ID that contradicts this entry |
| `tags` | string[] | Yes | Classification tags for retrieval |
| `governance_profile` | string \| null | No | Associated governance profile |

---

## 3. Entry Types

| Type | Description | Review Required? | Promoted From |
|---|---|---|---|
| `observation` | Unreviewed evidence from artifacts | No | — |
| `accepted_fact` | Reviewed and accepted evidence | Yes | `observation` |
| `decision` | Governance or coordination decision | No (self-authoritative) | — |
| `reusable_knowledge` | Cross-task analyzed knowledge | Yes | `accepted_fact` |

---

## 4. Status Values

| Status | Description | Transition Rules |
|---|---|---|
| `active` | Current, valid entry | Initial status |
| `superseded` | Replaced by newer entry | Must have `supersedes` field pointing to this entry |
| `contradicted` | Contradicted by newer evidence | Must have `contradicted_by` field pointing to this entry |
| `expired` | TTL exceeded | Automatic based on `created_at` and configured TTL |
| `archived` | Manually archived | Requires explicit archival action |

---

## 5. Invariants

1. **Append-only:** Knowledge entries are never deleted. Status changes are recorded via `updated_at`.
2. **Evidence ≠ knowledge:** `observation` entries are indexed evidence. Only `accepted_fact` and `reusable_knowledge` are promoted knowledge.
3. **Review required for promotion:** `observation` → `accepted_fact` requires `review_decision = accepted`.
4. **No self-promotion:** An agent cannot promote its own observations. Review must be external.
5. **Ledger references are pointers:** `ledger_refs` point to Operations ledger entries; they are not copies.
6. **Attribution preserved:** Every entry carries attribution from source artifacts.
7. **Content hash integrity:** `content_hash` must match SHA-256 of `content` at all times.

---

## 6. Validation Rules

### 6.1 Required Field Checks

- `entry_id`: UUID v4 format
- `entry_type`: one of `observation | accepted_fact | decision | reusable_knowledge`
- `status`: one of `active | superseded | contradicted | expired | archived`
- `created_at`: ISO-8601 UTC format
- `updated_at`: ISO-8601 UTC format, >= `created_at`
- `source_artifacts`: non-empty array
- `ledger_refs`: non-empty array
- `content`: non-empty string
- `content_hash`: SHA-256 hex string, matches `content`
- `attribution`: non-empty string
- `tags`: non-empty array

### 6.2 Conditional Field Checks

- If `entry_type = accepted_fact` or `reusable_knowledge`:
  - `review_decision` must be `accepted`
  - `reviewer` must be non-null
  - `reviewed_at` must be non-null

### 6.3 Transition Checks

- If `status = superseded`:
  - Another entry must exist with `supersedes` containing this `entry_id`
- If `status = contradicted`:
  - `contradicted_by` must point to a valid entry ID

---

## 7. Example Entries

### 7.1 Observation

```json
{
  "entry_id": "550e8400-e29b-41d4-a716-446655440001",
  "entry_type": "observation",
  "status": "active",
  "created_at": "2026-06-09T06:13:00Z",
  "updated_at": "2026-06-09T06:13:00Z",
  "source_artifacts": ["art_001"],
  "review_decision": null,
  "reviewer": null,
  "reviewed_at": null,
  "ledger_refs": [{"ref_type": "run_event", "ref_id": "evt_123"}],
  "content": "Runner completed task envelope env_456 with exit code 0",
  "content_hash": "a1b2c3d4e5f6...",
  "attribution": "ief-runner",
  "supersedes": null,
  "contradicted_by": null,
  "tags": ["stage_e", "execution", "runner"],
  "governance_profile": null
}
```

### 7.2 Accepted Fact

```json
{
  "entry_id": "550e8400-e29b-41d4-a716-446655440002",
  "entry_type": "accepted_fact",
  "status": "active",
  "created_at": "2026-06-09T06:15:00Z",
  "updated_at": "2026-06-09T06:15:00Z",
  "source_artifacts": ["art_001", "art_002"],
  "review_decision": "accepted",
  "reviewer": "ief-coordinator",
  "reviewed_at": "2026-06-09T06:15:00Z",
  "ledger_refs": [{"ref_type": "run_event", "ref_id": "evt_123"}],
  "content": "Task envelope env_456 completed successfully with all artifacts produced",
  "content_hash": "f6e5d4c3b2a1...",
  "attribution": "ief-runner",
  "supersedes": null,
  "contradicted_by": null,
  "tags": ["stage_e", "execution", "verified"],
  "governance_profile": null
}
```

---

## 8. Cross-Reference

- [SCHEMA_LEDGER_REF_V0.md](SCHEMA_LEDGER_REF_V0.md) — LedgerRef schema
- [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) — How artifacts map to knowledge entries
- [REVIEW_PROMOTION_PROCEDURE.md](REVIEW_PROMOTION_PROCEDURE.md) — How observations are promoted

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
