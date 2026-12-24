---
type: data_contract
title: "ReSearchOS Primitive Contract v1"
status: ready
created: 2026-06-27
updated: 2026-06-27
tags:
  - data-contract
  - primitives
sensitivity: public
exportable_to:
  - public_template
---

# ReSearchOS Primitive Contract v1

## Agent Summary

There are two kinds of record. A **thing** will still be there tomorrow and may differ from today; a **step** happened on some day and is then settled. A **relation** is written inside a record and points to a particular version of another. The table lists the kinds this repository uses. The reasons are in the [research grammar](../../docs/research-grammar.en.md).

## Kinds of record

| Kind | Meaning |
| --- | --- |
| `source` | Thing. Original material or public/local source record. |
| `card` | Thing. Structured Markdown representation of a person, paper, talk, project, decision, or plan. |
| `relation` | Relation. Evidence-bounded link between cards. |
| `candidate` | Thing. Unconfirmed interpretation, action, relation, or writeback. |
| `confirmation` | Step. User decision: accept, revise, reject, defer, or needs evidence. |
| `action` | Thing; each time it is carried out, a step is recorded. Next step with owner, target, output, and validation. |
| `validation` | Step. Link check, data build, safe-export check, browser smoke, or human review. |
| `export` | Thing. Public-safe or external-agent package. |

## State Rules

- Generated projection is not authority.
- Candidate is not confirmed memory.
- Relation must carry evidence and boundary.
- Export requires public-safe status.
