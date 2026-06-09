# Dedupe Key Specification

**Classification:** `STAGE_E_DEDUPE_KEY_SPEC`
**Status:** DELIVERED
**Contract Plan:** [IEF-Knowledge#3 comment 4646555074](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4646555074) §6
**Implementation Plan:** [comment 4656157659](https://github.com/everwork-ai/IEF-Knowledge/issues/3#issuecomment-4656157659) D5

---

## 1. Key Format

```
stage_e::<classification>::<repo>::<issue_or_pr>::<target>::<canonical_comment_or_commit>
```

---

## 2. Component Definitions

| Component | Description | Allowed Values |
|---|---|---|
| `classification` | Stage E event classification | Any `STAGE_E_*` classification string |
| `repo` | Target repository | `IEF-Program`, `IEF-Knowledge`, `IEF-Runners`, `IEF-Adapters`, `IEF-Operations` |
| `issue_or_pr` | Issue or PR number | Positive integer |
| `target` | Named target (contract name, runner, adapter, etc.) | Lowercase alphanumeric with hyphens |
| `canonical_comment_or_commit` | GitHub comment ID or commit SHA | `comment_<id>` or `commit_<sha>` |

---

## 3. Examples

### 3.1 Contract Plan

```
stage_e::STAGE_E_CONTRACT_PLAN::IEF-Knowledge::3::knowledge-contract::comment_4646555074
```

### 3.2 Contract Review

```
stage_e::STAGE_E_CONTRACT_REVIEW_RESULT::IEF-Knowledge::3::knowledge-contract::comment_4656026204
```

### 3.3 Implementation Plan

```
stage_e::STAGE_E_IMPLEMENTATION_PLAN::IEF-Knowledge::3::knowledge-impl::comment_4656157659
```

### 3.4 Implementation Review

```
stage_e::STAGE_E_IMPLEMENTATION_REVIEW_RESULT::IEF-Knowledge::3::knowledge-impl::comment_4656524785
```

### 3.5 Execution Dispatch

```
stage_e::STAGE_E_EXECUTION_DISPATCH::IEF-Knowledge::3::knowledge-exec::comment_4656000000
```

### 3.6 Execution Report

```
stage_e::STAGE_E_EXECUTION_REPORT::IEF-Knowledge::3::knowledge-exec::commit_96aabf6
```

### 3.7 Execution Verify

```
stage_e::STAGE_E_EXECUTION_VERIFY_RESULT::IEF-Knowledge::3::knowledge-exec::comment_4656100000
```

### 3.8 Target Complete

```
stage_e::STAGE_E_TARGET_COMPLETE::IEF-Knowledge::3::knowledge-target::comment_4656200000
```

### 3.9 Closure Report

```
stage_e::STAGE_E_CLOSURE_REPORT::IEF-Knowledge::3::knowledge-closure::comment_4656300000
```

---

## 4. Collision Resolution

### 4.1 Uniqueness Guarantee

Each dedupe key is globally unique within the Stage E lifecycle. Collisions should not occur under normal operation.

### 4.2 Collision Detection

If a collision is detected (same key, different content):

1. Log as `dedupe_collision` with full context.
2. Compare `canonical_comment_or_commit` values.
3. If both are comments, use the earlier comment as canonical.
4. If both are commits, use the earlier commit as canonical.
5. Report collision to Coordinator for resolution.

### 4.3 Duplicate Handling

If a dedupe key is already present in the evidence store:

1. Acknowledge the duplicate.
2. Do not re-process the artifact.
3. Log as `dedupe_hit` with reference to the original entry.
4. Return the existing entry.

---

## 5. Validation Rules

| Rule | Check | Action on Failure |
|---|---|---|
| Format | Matches `stage_e::<classification>::<repo>::<issue_or_pr>::<target>::<canonical>` pattern | Reject with `invalid_dedupe_key_format` |
| Components | All 5 components present and non-empty | Reject with `missing_dedupe_component` |
| Classification | Starts with `STAGE_E_` | Reject with `invalid_classification` |
| Repo | In allowed repos list | Reject with `invalid_repo` |
| Issue/PR | Positive integer | Reject with `invalid_issue_or_pr` |

---

## 6. Self-Test Checklist

- [x] Key format defined
- [x] All 5 components defined with allowed values
- [x] 9 examples provided (one per Stage E event type)
- [x] Collision resolution procedure defined
- [x] Duplicate handling procedure defined
- [x] 5 validation rules defined
- [x] No collisions in examples

---

## 7. Cross-Reference

- [ARTIFACT_CONSUMPTION_MAP.md](ARTIFACT_CONSUMPTION_MAP.md) — Validation rule R5 (dedupe check)
- [SCHEMA_KNOWLEDGE_ENTRY_V0.md](SCHEMA_KNOWLEDGE_ENTRY_V0.md) — Entry dedupe behavior

---

*Delivered by ief-operator executing one bounded Stage E execution cycle. No code changes, no cross-repo mutations.*
