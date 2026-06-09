# LedgerRef Schema V0

**Classification:** `STAGE_E_LEDGER_REF_SCHEMA`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §2.2
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D1b

---

## 1. Schema Definition

```
LedgerRef {
  ref_type:     <enum>           // envelope | run_event | artifact | review | decision
  ref_id:       <string>         // ID in the Operations ledger or GitHub comment
  repo:         <string>         // e.g., IEF-Operations, IEF-Program
  issue_or_pr:  <string | null>  // Issue or PR number if applicable
  comment_id:   <string | null>  // GitHub comment ID if applicable
  commit_sha:   <string | null>  // Commit SHA if applicable
}
```

---

## 2. Field Definitions

| Field | Type | Required | Description |
|---|---|---|---|
| `ref_type` | enum | Yes | Type of ledger reference (see §3) |
| `ref_id` | string | Yes | Unique identifier within the source system |
| `repo` | string | Yes | Repository name (e.g., `IEF-Operations`) |
| `issue_or_pr` | string \| null | No | Issue or PR number if applicable |
| `comment_id` | string \| null | No | GitHub comment ID if applicable |
| `commit_sha` | string \| null | No | Commit SHA if applicable |

---

## 3. Ref Types

| Type | Description | Typical Source |
|---|---|---|
| `envelope` | TaskEnvelope in Operations ledger | `IEF-Operations` ledger entries |
| `run_event` | RunEvent in Operations ledger | `IEF-Operations` ledger entries |
| `artifact` | ArtifactRef in Operations ledger | `IEF-Operations` ledger entries |
| `review` | Review decision comment | GitHub comment on issue/PR |
| `decision` | Governance or coordination decision | GitHub comment on issue |

---

## 4. Validation Rules

### 4.1 Required Fields

- `ref_type`: one of `envelope | run_event | artifact | review | decision`
- `ref_id`: non-empty string
- `repo`: non-empty string

### 4.2 At-Least-One Rule

At least one of the following must be non-null:
- `issue_or_pr`
- `comment_id`
- `commit_sha`

This ensures the reference is traceable to a specific GitHub artifact.

### 4.3 Type-Specific Rules

| ref_type | Required Context |
|---|---|
| `envelope` | `ref_id` must be a valid TaskEnvelope ID |
| `run_event` | `ref_id` must be a valid RunEvent ID |
| `artifact` | `ref_id` must be a valid ArtifactRef ID |
| `review` | `comment_id` must be non-null |
| `decision` | `comment_id` must be non-null |

---

## 5. Examples

### 5.1 TaskEnvelope Reference

```json
{
  "ref_type": "envelope",
  "ref_id": "env_456",
  "repo": "IEF-Operations",
  "issue_or_pr": "3",
  "comment_id": null,
  "commit_sha": null
}
```

### 5.2 RunEvent Reference

```json
{
  "ref_type": "run_event",
  "ref_id": "evt_123",
  "repo": "IEF-Operations",
  "issue_or_pr": "3",
  "comment_id": null,
  "commit_sha": null
}
```

### 5.3 Review Comment Reference

```json
{
  "ref_type": "review",
  "ref_id": "review_789",
  "repo": "IEF-Knowledge",
  "issue_or_pr": "3",
  "comment_id": "4656026204",
  "commit_sha": null
}
```

---

## 6. Cross-Reference Rules

LedgerRefs are **pointers, not copies**:

1. Knowledge entries reference Operations ledger entries via `ledger_refs`.
2. Knowledge does not duplicate ledger content.
3. If the Operations ledger entry is updated, the Knowledge entry's `ledger_refs` remain valid (they point to the entry, not a snapshot).
4. Knowledge may cache ledger content for display, but the authoritative version is in Operations.

---

## 7. Cross-Reference

- [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) — KnowledgeEntry schema (uses LedgerRef)
- [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) — How artifacts are ingested and referenced

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
