# IEF Knowledge Consumption v0

**Status:** Draft  
**Version:** 0.1.0  
**Authorization:** NEXT_WORK_AUTHORIZATION_AFTER_GUARDRAIL_AND_CONTRACTS (P0)  
**Related Contracts:**
- `contracts/CONTEXT_PACK_V0.yaml`
- `contracts/RUN_SUMMARY_V0.yaml`

## Overview

This document provides explanatory notes for consuming IEF Knowledge objects (Context Packs and Run Summaries). It clarifies the relationship between Knowledge and upstream systems (Operations, Runners, Adapters) and outlines usage patterns.

## Core Principles

### 1. Knowledge is Append-Only

Both Context Packs and Run Summaries are **append-only**. Once created, they cannot be modified or deleted. This ensures:
- Immutable audit trails
- Traceable evidence chains
- No retroactive changes to knowledge state

### 2. Knowledge Reflects, Never Defines

Knowledge objects **reflect** the state of upstream systems but never **define** authoritative state:

| Knowledge Role | Authoritative Source |
|---|---|
| Task lifecycle state | Operations ledger (RunEvent chain) |
| Task existence | Operations ledger (TaskEnvelope) |
| Artifact metadata | Runners (ArtifactRef) |
| Adapter events | Adapters (HostEvent) |

**Rule:** If Knowledge contradicts Operations ledger, Operations ledger wins.

### 3. Evidence Chains Must Be Valid

Every Knowledge object must reference at least one upstream artifact via `evidence_refs` (Context Pack) or `evidence_refs` (Run Summary). The evidence chain must:
- Trace back to Operations ledger, Runners, or Adapters
- Include valid URIs and hashes for integrity verification
- Not reference non-existent or expired artifacts

### 4. No Auto-Promotion to Reusable Knowledge

Context Packs with `knowledge_type: reusable_knowledge` require **explicit human or Controller review**. There is no automated promotion path from `observation` → `reusable_knowledge`.

Promotion workflow:
1. Create Context Pack with `knowledge_type: observation`
2. Gather evidence refs and validate chain
3. Request review (human or Controller)
4. If approved, create new Context Pack with `knowledge_type: reusable_knowledge` and `promotion_history` entry
5. Original Context Pack remains unchanged (append-only)

## Context Pack Usage

### When to Create a Context Pack

Create a Context Pack when you need to:
- Capture an observation from a run or task
- Record a decision with supporting evidence
- Aggregate multiple evidence sources into a reusable insight
- Document a fact that passed review gates

### Knowledge Type Selection

| Type | Use Case | Review Required? |
|---|---|---|
| `observation` | Raw captured data (logs, metrics, outputs) | No |
| `evidence` | Validated observation with source attribution | No |
| `accepted_fact` | Evidence that passed review gates | Yes |
| `decision` | Human or agent decision with rationale | Yes |
| `reusable_knowledge` | Review-gated knowledge approved for reuse | Yes (mandatory) |

### Evidence Refs Structure

```yaml
evidence_refs:
  - ref_type: run_event
    ref_id: "evt-456"
    ref_uri: "https://ops.example.com/events/evt-456"
    ref_hash: "sha256:abc123..."
    ref_timestamp: "2026-06-25T10:30:00Z"
    ref_context:
      repo: "everwork-ai/IEF-Operations"
      branch: "main"
      commit_sha: "def456"
```

### Freshness and Staleness

Context Packs include a `freshness` field to track evidence validity:

- `fresh`: Evidence is current and valid
- `stale`: Evidence may be outdated (check upstream)
- `expired`: Evidence is no longer valid (e.g., PR was closed)
- `unverified`: Evidence not yet validated

Consumers should check `freshness.freshness_status` before relying on a Context Pack.

## Run Summary Usage

### When to Create a Run Summary

Create a Run Summary when:
- A run completes (success, failure, blocked, cancelled, timed_out)
- You need to capture the outcome for downstream consumers
- You want to aggregate artifacts and errors from a run

### Run State Alignment

Run Summary `run_state` must align with RunEvent lifecycle states:

| RunEvent State | Run Summary run_state | Notes |
|---|---|---|
| `completed` | `completed` | Run finished successfully |
| `failed` | `failed` | Run encountered errors |
| `blocked` | `blocked` | Run paused waiting for input |
| `cancelled` | `cancelled` | Run was cancelled |
| `timed_out` | `timed_out` | Run exceeded time limit |

**Important:** Run Summary does not define these states. It reflects them from the Operations ledger.

### Outcome Structure

```yaml
outcome:
  outcome_type: success
  summary: "Task completed successfully, generated 2 artifacts"
  artifacts_produced:
    - artifact_id: "art-789"
      artifact_type: "markdown"
      artifact_uri: "s3://bucket/art-789.md"
      description: "Generated documentation"
  artifacts_consumed:
    - artifact_id: "art-123"
      artifact_type: "config"
      artifact_uri: "s3://bucket/art-123.yaml"
      description: "Input configuration"
  errors: []
```

### Linking to Operations Ledger

Run Summaries must reference the Operations ledger via `evidence_refs`:

```yaml
evidence_refs:
  - ref_type: ledger_entry
    ref_id: "le-1001"
    ref_uri: "https://ops.example.com/ledger/le-1001"
    ref_hash: "sha256:xyz789..."
    ref_timestamp: "2026-06-25T10:35:00Z"
```

## Consumption Patterns

### Pattern 1: Query Context Packs by Subject

```bash
GET /context-packs?subject_type=task&subject_id=task-123
```

Returns all Context Packs related to a specific task. Useful for:
- Understanding task history
- Gathering evidence for decisions
- Building task-level knowledge graphs

### Pattern 2: Query Run Summaries by Run ID

```bash
GET /run-summaries/by-run/{run_id}
```

Returns all Run Summaries for a specific run. Useful for:
- Auditing run outcomes
- Aggregating artifacts produced by a run
- Analyzing failure patterns

### Pattern 3: Verify Evidence Chain

Before trusting a Context Pack or Run Summary:
1. Fetch the object
2. Iterate through `evidence_refs`
3. Verify each `ref_uri` resolves
4. Verify `ref_hash` matches the referenced artifact
5. Check `freshness.freshness_status`

If any step fails, the evidence chain is broken and the Knowledge object should not be trusted.

### Pattern 4: Promote to Reusable Knowledge

1. Identify a Context Pack with `knowledge_type: evidence` or `accepted_fact`
2. Verify evidence chain is valid
3. Request review from human or Controller
4. If approved, create new Context Pack:
   ```yaml
   knowledge_type: reusable_knowledge
   promotion_history:
     - from_type: evidence
       to_type: reusable_knowledge
       promoted_at: "2026-06-25T11:00:00Z"
       promoted_by: "controller-1"
       promotion_rationale: "Validated across 3 runs, approved by Controller"
   ```

## Anti-Patterns

### ❌ Do Not: Modify Existing Knowledge Objects

Knowledge objects are append-only. If you need to update:
- Create a new Context Pack with updated information
- Reference the old Context Pack in `evidence_refs`
- Add a `promotion_history` entry if applicable

### ❌ Do Not: Create Knowledge Without Evidence

Every Context Pack and Run Summary must have at least one `evidence_ref`. If you cannot trace back to upstream artifacts, do not create the Knowledge object.

### ❌ Do Not: Auto-Promote to Reusable Knowledge

There is no automated path from `observation` → `reusable_knowledge`. All promotions require explicit review.

### ❌ Do Not: Override Operations Ledger State

If a Run Summary says `run_state: completed` but the Operations ledger says `failed`, the Operations ledger is authoritative. Do not use Knowledge to "correct" upstream state.

### ❌ Do Not: Invent Missing Evidence

If evidence is missing or unavailable, do not fabricate it. Create a Context Pack with `knowledge_type: observation` and note the missing evidence in `content.summary`.

## Error Handling

### Common Errors

| Error Code | Meaning | Action |
|---|---|---|
| `MISSING_EVIDENCE` | No `evidence_refs` provided | Add at least one valid evidence ref |
| `INVALID_EVIDENCE_REF` | Evidence ref URI does not resolve | Verify the artifact exists and is accessible |
| `BROKEN_EVIDENCE_CHAIN` | Evidence chain cannot be traced to upstream | Check `ref_context` and ensure artifacts exist |
| `REVIEW_REQUIRED` | Attempted to create `reusable_knowledge` without review | Request review first |
| `RUN_STATE_MISMATCH` | Run Summary `run_state` does not match Operations ledger | Verify the correct `run_state` from ledger |
| `MUTATION_ATTEMPTED` | Attempted to modify an existing Knowledge object | Create a new object instead |

### Diagnostics

Both contracts include `evidence_chain_diagnostics` in error responses:

```yaml
evidence_chain_diagnostics:
  total_refs: 3
  valid_refs: 2
  broken_refs:
    - ref_id: "art-999"
      failure_reason: "URI not resolvable"
```

Use this to identify which evidence refs are broken and why.

## Integration with Other Systems

### Operations Ledger

- **Authoritative for:** Task lifecycle, run state, ledger entries
- **Knowledge role:** Reflect and summarize (never override)
- **Integration:** Reference ledger entries via `evidence_refs`

### Runners

- **Authoritative for:** Artifacts produced/consumed, execution logs
- **Knowledge role:** Aggregate and contextualize artifacts
- **Integration:** Reference ArtifactRef objects via `evidence_refs`

### Adapters

- **Authoritative for:** Host events, normalized inputs
- **Knowledge role:** Capture adapter-specific observations
- **Integration:** Reference HostEvent objects via `evidence_refs`

### Verification

- **Authoritative for:** Verification results, review gates
- **Knowledge role:** Record verification outcomes
- **Integration:** Reference verification results via `evidence_refs`

## Versioning

This is v0 of the Knowledge consumption contracts. Breaking changes may occur before v1.0.0.

Consumers should:
- Check `info.version` in the contract YAML
- Validate against the specific version they support
- Handle version mismatches gracefully

## Support

For questions or issues:
- File an issue in `everwork-ai/IEF-Knowledge` (issue #3)
- Reference this document and the specific contract version
- Include evidence chain diagnostics if applicable
