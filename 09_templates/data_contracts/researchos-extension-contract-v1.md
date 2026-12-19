---
type: data_contract
title: "ReSearchOS Extension Contract v1"
status: ready
created: 2026-06-27
updated: 2026-08-06
tags:
  - data-contract
  - extension
  - asset-class
sensitivity: public
exportable_to:
  - public_template
---

<p align="right">
  <strong>English</strong> | <a href="researchos-extension-contract-v1.zh.md">中文</a>
</p>

# ReSearchOS Extension Contract v1

## Agent Summary

This contract defines the gate for adding a new ReSearchOS asset class, material type, resource object, workflow object, command, or export target. A new category must declare intent, source authority, lifecycle, relations, candidate flow, save target, validation, and public-safety boundary before it becomes first-class.

## Core Rule

Add a new category only when it changes how the researcher judges, acts, validates, or allocates resources. If it is only another input file, keep it under material intake. If it becomes a repeated operating object, promote it through the extension ladder below.

## Plugin Host (retired)

The `researchos-plugin-v1` host, its reviewed manifests under `config/plugins/`, the candidate-adapter and work-item ports, and the plugin validators retired with the plugin system in v1.7. Task extensions below keep their governance card ([Extension Governance v1](researchos-extension-governance-v1.schema.json); renamed from the plugin-era schema id in v1.8, READMEs under `docs/extensions/<extension>/`) and are installed with `python3 scripts/manage_extensions.py`. In this repository a Codex handoff produces a copy-ready handoff and never starts a local or remote executor.

## Executable Task Extension Port

When a repeated task can reuse the existing Work Session, result modes, Review, and storage boundaries, use `researchos-task-extension-v1` before adding code. The schema is [researchos-task-extension-v1.schema.json](researchos-task-extension-v1.schema.json); the disabled reference descriptor is `config/extensions/method-comparison.example.json`; validation is `python3 scripts/validate_task_extensions.py`.

`scripts/plan_context.py` consumes the descriptor. It may declare task copy, read tiers, result modes, workspace routing, sensitivity, and authority. It may not execute arbitrary code, create persistence, bypass Review, or add a new command. See [Kernel and extension architecture](../../docs/system-reference.en.md#kernel-and-extension-architecture) in the System Reference.

Core API v1 keeps `task.read` as the required backward-compatible fallback. A bilingual extension may additionally declare `task.read_locales.en` / `task.read_locales.zh-CN` and `authority.locales` so `active_language_only` selects source paths and authority copy from one language. Every read target used by a `public_starter` extension must be Markdown with an explicit `sensitivity: public` or `public_safe` frontmatter value; missing sensitivity fails closed.

## Extension Kinds

| Kind | Examples | Default treatment |
| --- | --- | --- |
| Material asset | paper, external paper, email export, review manuscript, meeting note | Start as M1 registration under material intake. |
| Research object | project, plan, decision, relation, person, collaborator candidate | Use a card template and confirmation flow. |
| Resource object | funding, compute, time, dataset access, equipment, service quota | Track allocation, constraints, owner, refresh date, and decision boundary. |
| Workflow object | peer-review assignment, grant cycle, experiment run, public release, inbox batch | Track stage, action, blocker, validation, and handoff. |
| Command or view | new `ros` view, new query script, new filter | Add only after a stable source and candidate contract exist. |
| Export target | public profile, context capsule, release package, teaching demo | Must pass safe-export policy and allowlist review. |

## Promotion Ladder

| Level | Name | Requirement | Example |
| --- | --- | --- | --- |
| C0 | Category idea | A repeated need is identified, but no template exists. | "I often need to track compute allocation." |
| C1 | Pilot records | 2-3 manually written cards show stable fields. | `compute-allocation-note.md`, `budget-allocation-note.md`. |
| C2 | Template and workflow | A template, lifecycle, and placement rule exist. | `resource-template.md` plus resource intake workflow. |
| C3 | Script projection | `ros context`, a task packet or a builder can read the category without inventing state. | Resource cards are packed by `ros context`. |
| C4 | First-class command | The category has enough volume and action value to deserve its own command or data owner. | Resources, Reviews, or Emails get a dedicated query command. |

## Required Fields

Every extension proposal must answer:

| Field | Meaning |
| --- | --- |
| `asset_class` | Stable category name, for example `email`, `review_item`, `external_paper`, `resource_budget`, `compute_resource`. |
| `intent` | What judgment or action does this category support? |
| `source_authority` | Where does the raw source live, and what can be trusted? |
| `sensitivity_default` | `public`, `internal`, `sensitive`, `local_only`, or `not_exportable`. |
| `lifecycle` | Which lifecycle applies: M1/M2/M3 material maturity, I0-I3 project incubation, R0-R3 relationship maturity, or a new ladder? Record P0-P3 separately as priority, never as maturity. |
| `canonical_location` | Where confirmed Markdown lives. |
| `candidate_location` | Where unconfirmed records wait. |
| `relations` | Which existing cards it can connect to. |
| `template` | Which template or field schema creates new cards. |
| `surface_behavior` | Read only through `ros context`, tracked as a commitment that `ros today` can list, or given its own command. |
| `validation` | Which command, checklist, or manual review catches drift. |
| `export_boundary` | Whether and how this category may appear in public output. |

## Routing Examples

| New class | Suggested location | Notes |
| --- | --- | --- |
| Email | `06_active_context/` for actions, `02_decisions/` for confirmed decisions, local private source for raw mail | Do not store raw inbox dumps in this repository. |
| External paper being surveyed | `01_knowledge/literature/` or a public-safe reading note | It is not an "own paper"; mark relation to active projects. |
| Paper under peer review | `05_workflows/review_writing/` for workflow, `06_active_context/` for active review state | Default `local_only` or `not_exportable`. |
| Budget or funding allocation | `02_decisions/` for allocation decisions, `06_active_context/` for current budget state | Keep amounts public-safe or use placeholders in this repository. |
| Compute allocation | `06_active_context/` for current quota, `02_decisions/` for tradeoffs, `05_workflows/` for scheduling workflow | Track refresh date, owner, limit, and risk. |

## Stop Rules

- Do not add a command before the category has a template and candidate flow.
- Do not create a new top-level directory for every new class.
- Do not let generated JSON become canonical memory.
- Do not mix raw private material with derived cards.
- Do not make sensitive classes public by adding them to demo data.
- Do not hand-code a task across catalog, prompt, and workspace files when the declarative port is sufficient.
