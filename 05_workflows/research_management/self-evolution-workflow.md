---
type: workflow
title: "Self Evolution Workflow"
status: ready
created: 2026-06-27
updated: 2026-06-27
tags:
  - self-evolution
  - system-audit
  - maintenance
sensitivity: public
exportable_to:
  - public_template
---

<p align="right">
  <strong>English</strong> | <a href="self-evolution-workflow.zh.md">中文</a>
</p>

# Self Evolution Workflow

## Agent Summary

This workflow defines how ResearchOS audits and improves itself. Self-evolution is not automatic rewriting. It is a candidate diagnosis of gaps, stale material, confusing entrypoints, missing templates, weak workflows, and public-boundary risks.

## Diagnosis Axes

1. Material understanding.
2. Research judgment and project structure.
3. Relationship and people boundary.
4. External demand response.
5. Product and documentation clarity.
6. Safety/export boundary.

## Output Format

```text
Current version diagnosis:

Coverage gaps:

Opportunities:

Priority:
1. P0
2. P1
3. P2

Candidate changes:

Requires user confirmation:

Validation plan:
```

## Directly Allowed Low-Risk Changes

- improve docs;
- add templates;
- add workflow descriptions;
- clarify public-safe examples;
- add validators or smoke checklists.

## Must Ask First

- deleting or moving large material sets;
- changing identity or stable memory;
- exporting private/local-only content;
- writing public-facing claims from submitted/unpublished material.

## Your own vault, once a month

The diagnosis axes above, and the repository's maintenance steps run by `scripts/plan_evolution.py`, look after this repository's code and documents. Your own vault is kept in shape by a short monthly routine in which the assistant only proposes and you decide:

1. Run the vault check, `python3 scripts/build_public_starter_data.py --personal-vault`, and deal with what it lists, the reminders included.
2. For each card in `06_active_context/`, and each project card, whose state has moved, rewrite "Current state" and compress past rounds into one-line "History" entries (see "Updating an Ongoing Task" in `docs/reference/WHERE_TO_PUT_NEW_MATERIALS.md`).
3. Move superseded handoffs, plans and drafts to `personal_vault/07_archive/`, leaving one line that points to them. For a card that records a decision, note who still relies on it, when it will next be needed and when it can retire.
4. Go through "Corrections seen once" on each working-style card: move up what came back, and mark what no longer holds.
5. Clear leftovers with the [cleanup workflow](cleanup-workflow.md).
