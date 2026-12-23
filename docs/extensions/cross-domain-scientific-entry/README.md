---
title: Cross-domain Scientific Entry
sensitivity: public_safe
status: active
---

<p align="right"><strong>English</strong> | <a href="README.zh.md">中文</a></p>

# Cross-domain Scientific Entry

## Purpose

Two researchers from different disciplines take the same question, search separately, and compare only the differences. Each sees where their own question or judgment needs to change.

## Use and non-goals

Use it when the answer decides what you do next and someone from another discipline can spend the time. It is not a literature scan, does not replace a domain expert, and does not show that anyone learned a skill.

## Availability and parity

Optional scoped variants exist in the prototype in the technical report, this repository, and a personal vault. The workflow is shared; only optional private handoffs differ.

## Dependencies

Requires `researchos_core` and the workflow and one-page record. A second person is expected; working alone counts only as preparation.

## Lifecycle

Install with `python3 scripts/manage_extensions.py install cross_domain_scientific_entry`; use matching `disable`, `enable`, or `uninstall` actions.

## Data, permissions, and export

Installation copies a reviewed manifest locally and runs no remote code. Sources remain user-owned; outputs are candidates until Review and public claims need separate approval.

## Verification

Run `python3 scripts/validate_task_extensions.py` and the extension's own test.

## Failure recovery

If the first half page was not written, do not fill it in later; treat the round as exploratory. If the other person stops, keep only your own part.

## Value and alternatives

The benefit is seeing where a judgment has been taken past the cases it was tested on. An ordinary literature scan is simpler when you only want to learn about a field.

## Retirement

Retire if a trial on a new question changes neither person's question or conditions, or if the changes are no longer in use at the later look back.

## Procedure

1. Before starting, each person writes half a page: how they ask the question, what they expect, and what would change their mind.
2. Each searches separately. They then compare only the differences, in three classes: changed my question, limited my conclusion, still disagree.
3. Each confirms their own changes. After three to six weeks, both look at which changes are still in use.

The [workflow](../../../05_workflows/research_management/cross-domain-scientific-entry-workflow.md) has the full steps. No program runs them. Version 2.0.0 replaced an earlier single-researcher procedure and has not yet been tried on a new question.
