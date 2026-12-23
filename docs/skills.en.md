---
title: "Skills: How Working Methods Divide the Work"
sensitivity: public
status: active
updated: 2026-12-23
---

<p align="right">
  <strong>English</strong> | <a href="skills.zh.md">中文</a>
</p>

# Skills: How Working Methods Divide the Work

## Agent Summary

Besides judgments, research has methods: when a figure is finished, or why an argument reads smoothly and still fails to persuade. The author of ReSearchOS has organized their own methods into sixteen skills. This page says what each is for, how they connect, and which parts a skill consists of. Four of them are general methods and [come with this repository in full](../skills/README.md). The other twelve reflect the author's personal standards, and their specific methods are not distributed. You can write your own on the same skeleton.

## The sixteen skills

**Settle the reasoning first.** What to ask, and why to ask it that way.

| Skill | What it is for |
| --- | --- |
| Research scan | How far others have taken the question, and what is missing |
| Writing logic | The main line of a paper and the order of its argument |
| Talk logic | How a talk keeps its listeners with it |
| [Cross-discipline collaboration](../skills/cross-discipline-collaboration/SKILL.md) | Two people from different disciplines take one question and see the limits of each other's judgments |

**Then make the work.** Give the argument a suitable form, or put an idea to the test.

| Skill | What it is for |
| --- | --- |
| Figures | What a figure does in the argument, and bringing it to publication quality |
| Slides | Turning a settled talk into pages |
| Experiments | Where experiments run, and keeping code, data and results together |
| Proposals | Presenting a research idea to those who decide on funding |
| Rebuttals | Finding what a reviewer is worried about and answering with evidence |
| Others' drafts | Improving someone else's draft while keeping the author's voice |

**Check and wrap up.**

| Skill | What it is for |
| --- | --- |
| [Blind review](../skills/blind-review/SKILL.md) | A reader who does not see the author's reasons judges only whether the work stands |
| Closing a task | What from this round is worth keeping, and where each part goes |

**Throughout.**

| Skill | What it is for |
| --- | --- |
| Dividing the work | Before the start: which parts can proceed independently, and how much judgment each needs |
| [Handoff between models](../skills/model-handoff/SKILL.md) | When another model takes a step: what goes with it, and how its answer is checked |

**Revising the methods themselves.**

| Skill | What it is for |
| --- | --- |
| [Skill retrospective](../skills/skill-retrospective/SKILL.md) | Why a written rule did not stop the same mistake |
| Health check | Whether rules conflict, and whether anything sits in the wrong place |

## How they connect

```mermaid
flowchart LR
  A["Dividing the work"] --> B["Reasoning"] --> C["Making"] --> D["Blind review"] --> E["Closing a task"]
  D -. "revise" .-> C
  D -. "revise" .-> B
  E -- "the same mistake again" --> F["Retrospective"] --> G["Health check"]
  G -. "revised methods, used at every later step" .-> A
```

A handoff between models can happen at any of these steps.

- **Reasoning comes before form.** When a finished piece is unclear, the cause is often one step back: return to the reasoning instead of patching the piece. Experiments test an idea and may overturn it, and their results go back a step too.
- **The one who makes the work is not its only checker.** What must be changed goes back for revision, and the work is wrapped up only after it passes.
- **Mistakes go back into the methods.** The revision reaches later work as well as the piece at hand.

Every skill leaves some decisions to the researcher, and the links between skills do not replace those decisions.

## What a skill consists of

The sixteen skills differ in content and share one skeleton:

| Part | What it contains | Why it is needed |
| --- | --- | --- |
| Entry | When it applies and when it does not; the few requirements that must be followed; where the canon is | An assistant reads it every time, so it has to be short |
| Canon | The method, the reasons, the standard for completion, past mistakes, and the decisions left to the researcher | The reasons show when not to follow it; where it and the entry disagree, the canon prevails |
| Corrections | Corrections that keep recurring, with the date and project of each recurrence | Separates an occasional slip from a defect in the rule itself |
| Retrospective | What triggers it, why the rule did not work, and the proposed change | More than stressing the same rule once again |

## Writing your own

There is no need to begin with sixteen. Pick one thing you do often and keep having to correct; one skill is enough.

- Look first at [the four that come with this repository](../skills/README.md), which show the skeleton filled in. Their corrections are kept on your own style cards and start empty.
- Another starting point is [everyday research work](../05_workflows/research_work/README.md), which has a general method each for writing a paper, reviewing, writing a proposal, and talks and figures.
- Your own standards go into the working-style card for that kind of task, `personal_vault/03_cognition/style/<task>.md`, which already has a "Corrections seen once" section.
- When the same correction comes up again, use the [skill retrospective](../skills/skill-retrospective/method.md) to find the cause: it was never written down, it was written but not followed, it was written wrongly, or it conflicts with another rule. Whether and how to change it is your decision.

Whether the skills improve the quality of research has not been tested.
