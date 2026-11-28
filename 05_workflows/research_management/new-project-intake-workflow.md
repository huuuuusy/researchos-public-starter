---
type: workflow
title: "New Project Intake Workflow"
status: ready
created: 2026-06-27
updated: 2026-06-27
tags:
  - new-project
  - project-intake
  - active-context
sensitivity: public
exportable_to:
  - public_template
---

# New Project Intake Workflow

## Agent Summary

This workflow handles early ideas before they become stable projects. A new idea, collaborator suggestion, external opportunity, or student-style project should first become a short intake card, not a confirmed project page. The `I` axis means incubation; `P0-P3` is reserved for portfolio priority. Legacy `P0_temp_analysis` values may be read as aliases, but new records use `I0-I3`.

## Status Flow

| Status | Meaning |
| --- | --- |
| I0_assessment | Temporary idea; not yet a project. |
| I1_sandbox | Worth a small sandbox or one-page framing. |
| I2_active_mount | Active enough to connect to current work. |
| I3_independent_project | Mature enough to become an independent project area. |
| I_hold | Keep but do not pursue now. |
| I_archive | Retired. |

An I0 idea does not get its own project card. It is one entry in `personal_vault/06_active_context/new-project-intake.md`, a single running page of ideas under assessment; an idea gets its own card under `personal_vault/01_knowledge/projects/` only when it reaches I2.

## Upgrade Signals

Count the signals instead of going by how exciting the idea feels. Each is something you can point to.

| Move | Upgrade when | Signals |
| --- | --- | --- |
| I0 -> I1 | any 2 of 4 | (a) you came back to the idea in a second, separate session or analysis; (b) someone is named as owner, you or another person; (c) at least one piece of material exists (a paper, a dataset, a note, an earlier result); (d) a tentative question can be written in one sentence. |
| I1 -> I2 | any 3 of 5 | (a) a one-page framing exists with question, approach and what would count as an answer; (b) a first small check has been run (a pilot, a quick analysis, a close read of the key source); (c) it links to at least one existing card (project, paper, person or decision); (d) the next step has a date; (e) the owner has agreed to spend time on it in the coming weeks. |
| I2 -> I3 | all of 3, plus 1 of 2 | Required: (a) a validation condition is written down (what result would show it works or fails); (b) there is a deliverable with a venue, deadline or audience; (c) it has its own material that no longer fits inside the parent project. Plus one of: (d) a second person is working on it; (e) it has run as I2 for at least one review cycle without being parked. |

Move down or to `I_hold` when the signals stop being true, for example the owner is gone or the next step has passed its date twice.

## A Short Example (fictional)

The example benchmark card notes that its scenes are mostly street views, so indoor results do not carry over. That sentence becomes one I0 entry, "occlusion in indoor scenes", with the benchmark card as its only material. It has signal (c); it reaches I1 once its owner writes the tentative question ("does method A's advantage hold indoors?") in a later session. It stays I1 until a small indoor check is run and linked to the occlusion tracking project card.

## Intake Card Fields

Use `09_templates/new-project-intake-card-template.md`.

Minimum fields:

- source type;
- owner;
- project sentence;
- current question;
- material paths;
- relation to existing cards;
- recommended location;
- next step;
- expected deliverable;
- review date;
- promotion signal;
- risk;
- sensitivity note.

## Decision Rule

Do not promote an idea to a stable project until it has a clear problem, source material, next action, and validation condition.
