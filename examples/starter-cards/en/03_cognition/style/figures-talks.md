---
type: style
title: How I make figures and talks (fictional)
task: figures-talks
status: provisional
related_examples:
  - 01_knowledge/projects/occlusion-tracking.md
  - 01_knowledge/papers/outputs-index.md
sensitivity: internal
updated: 2026-09-22
---

# How I make figures and talks (fictional)

## Agent Summary

How this researcher makes figures and slides, drawn from the workshop talk of 2026-06-12, Figure 2 of the occlusion tracking draft and their corrections of an assistant's drafts. The points that matter most: a result figure shows the real frames next to the curve, a figure is made at the width it will be printed, and two lines are never told apart by red and green alone. Read this card before drafting a figure, a slide outline or a talk for this project, and check the draft against the points that apply before handing it over; the assistant's additions below are not rules. The card is fictional and only shows how a working-style card for figures and talks is written.

## What I do (with source)

- A result figure puts a few real frames of the failure next to the curve, so the reader sees what the number measures.
  - Why: after the workshop talk the first question was what heavy occlusion actually looks like; the curve alone did not answer it.
  - How to apply: result and failure-case figures and slides. Not the overview of the method, which is a schematic.
  - Source: 2026-06-12, the question after my workshop talk (my notes on the talk); Figure 2 of the draft follows this since 2026-09-20.
- A figure is made at the width it will be printed, and its smallest text is no smaller than the caption.
  - Why: the first version of Figure 2 was made full-width and shrunk into one column, and the tick labels could not be read on the printout.
  - How to apply: every figure in the paper. A slide is made at slide size; a paper figure reused on a slide is enlarged or cropped, not rebuilt with other values.
  - Source: 2026-09-20, my printout of the draft with Figure 2 marked.

## What I cut or avoid (with source)

- Red against green as the only way to tell two lines apart.
  - Why: someone in the workshop audience said they could not tell the two trackers' curves apart on slide 4.
  - How to apply: every figure and slide. Keep the colours if you like, but add a line style or a direct label.
  - Source: 2026-06-12, a comment after my workshop talk (my notes on the talk).

## Corrections seen once (not yet a rule)

- A slide title states the slide's claim, not its topic.
  - Check: read only the titles in order; do they tell the story without the slides?
  - Seen: 2026-06-05, the assistant's outline for the workshop talk titled slides "Results" and "Failure cases"; I rewrote them as claims (my comment in the outline).

## When I say… (what I mean, what to change)

| What I said | The actual problem | How to change it | Source (date) |
| --- | --- | --- | --- |
| "This slide looks busy." | Two comparisons on one slide, and the legend far from the lines it names | Keep one comparison, label the lines directly, move the second comparison to a backup slide | 2026-06-08, rehearsal of the workshop talk (my notes) |

## Tried and rejected (do not offer again)

- A 3D surface of success rate against occlusion level and frame rate for Figure 2.
  - Why rejected: no value can be read off it, and the comparison the paper needs is a single slice of it.
  - Rejected: 2026-09-20, the assistant's first proposal for Figure 2 (my comment in the draft).

## Examples from my own text

- Where: workshop talk "Where trackers fail under occlusion", slide 5.
  - Status: published (slides posted after the talk).
  - What makes it good: the title is the claim, and three real frames sit beside the curve at the point where it drops.
  - Illustrates: the first point under "What I do".
  - First sentence: the slide title, "Most failures start in the frame where the target is half covered."

## Assistant's additions (not confirmed by me)

- The posted slides seem to carry one main visual each. Seen on every slide but the title slide; not yet confirmed as a habit.

## To verify

- Whether the posted slides are the final version without the cut slide comparing A and B; see the [outputs index](../../01_knowledge/papers/outputs-index.md).

## Evidence boundary

- This card is based on: the posted slides of the workshop talk and my notes on the talk and its rehearsal (`~/Talks/2026-06-workshop/`), my printout of the draft with Figure 2 marked (`~/Papers/occlusion-draft/`), and my comments on the assistant's outline and on its proposal for Figure 2. None of these are in the vault. The project is on the [project card](../../01_knowledge/projects/occlusion-tracking.md).
- Not checked: whether these points hold for posters or for talks to people outside the field. `status` stays provisional until I have gone through every point.
