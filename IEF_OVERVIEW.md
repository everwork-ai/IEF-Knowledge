# IEF Architecture Context

> This document explains how this repository fits into the IEF (Intelligent Employee Framework) repository family.

## One-sentence role inside IEF

Retains and serves reusable memory, decisions, playbooks, and context packs for all IEF layers.

## What this repository owns

- Raw session archive
- Normalized notes and summaries
- Project memory entries
- Decision records
- Playbooks and reusable patterns
- Indexes and retrieval APIs
- Summarization / memory extraction pipelines
- Context pack generation

## What this repository does NOT own

- Workflow control (IEF-Work)
- Handoff contracts (IEF-Protocol)
- Approval policy (IEF-Governance)

## Dependencies on other IEF repos

| Dependency | Direction | Purpose |
|---|---|---|
| IEF-Work | produced | Context packs for new tasks and runs |
| IEF-Governance | produced | Decision records and playbook references |
| IEF-Workers | produced | Context packs for worker execution |
| IEF-Adapters | produced | Host-environment memory bindings |
| IEF-Protocol | consumed | Artifact and ContextRef schemas |

## Migration notes

This repository was formerly named `llm-knowledge-base`. It was renamed to `IEF-Knowledge` as part of the IEF repository family reorganization (IEF Design Pack v0.2, section 19.2).

- The repository was already the knowledge/memory layer in substance.
- The change is naming clarity, not architectural replacement.
- Reframed from generic knowledge base to IEF knowledge layer.

## Related repositories

| Repository | Role |
|---|---|
| [IEF-Governance](https://github.com/brantzh6/IEF-Governance) | Governance layer |
| [IEF-Knowledge](https://github.com/brantzh6/IEF-Knowledge) | This repo -- memory and knowledge layer |
| [IEF-Work](https://github.com/brantzh6/IEF-Work) | Task and run state layer |
| [IEF-Protocol](https://github.com/brantzh6/IEF-Protocol) | Communication contracts |
| [IEF-Workers](https://github.com/brantzh6/IEF-Workers) | Concrete worker executors |
| [IEF-Adapters](https://github.com/brantzh6/IEF-Adapters) | Host-environment bindings |

## Full architecture reference

See [IEF Design Pack v0.2](https://github.com/brantzh6/IEF-Governance/blob/main/docs/IEF_Design_Pack_v0.2.md) for the complete architecture specification.
