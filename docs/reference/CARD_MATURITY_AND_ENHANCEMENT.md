# Card Maturity And Enhancement

<p align="right">
  <strong>English</strong> | <a href="CARD_MATURITY_AND_ENHANCEMENT.zh.md">中文</a>
</p>

This reference explains how ReSearchOS records card maturity and turns a request to improve a card into a bounded task. It is not required reading for first use.

## One Level Does Not Fit Every Card

Each card may carry one primary maturity axis with a plain-language label, read from the frontmatter field its type uses:

| Card | Field | Axis | What it tracks |
| --- | --- | --- | --- |
| Paper, talk, source, or note | `analysis_state` | `M1–M3` | How deeply the material has been understood |
| Idea or project | `project_maturity` | `I0–I3` | How far it has moved from assessment to an independent project |
| Person or collaborator | `relationship_maturity` | `R0–R3` | How complete the sourced working-relationship context is |
| Card group or direction summary | `group_level` | `G0–G2 / Research mainline` | How far separate cards have become a reusable composition |

Heuristic and working-style cards carry no level: heuristics carry `confidence` and `status`, working-style cards only `status`. What levels 1, 2 and 3 mean, and which value each card type writes for them, is explained once, in the [Card Maturity Rubric](../../08_exports/public_starter/onboarding-card-maturity-rubric.md). `I0_assessment` and `R0` mark a card that still has to be checked, before level 1.

`P0–P3` is project priority, not maturity. Lifecycle, schedule, relation confidence, and context budget are separate. ReSearchOS never ranks a person's value: an R label describes the completeness of the relationship record only.

## Where Levels Appear

- The card's frontmatter is the only place a level is recorded; an agent reads it with the card, for example through `ros context`.
- `ros state --cards paper` (or `project`, `person`, `talk`) lists the cards of one kind together. Level, importance and version in hand appear as the card states them; what a card does not state is shown as not written, never guessed from its text. A card that belongs to a Commitment carries that Commitment's next step. Sensitive cards are listed only in your own terminal after you agree; private cards are only counted.
- Importance is your own view and is optional. To record it, write `importance` in the frontmatter in a notation of your own, such as `A0`, `A1`, `B`, `C`. A line of its own in the body, `- Importance: A1`, is read too; a sentence is not. The list sorts by it and never turns it into a score.
- The version in hand (`version` or `current_version`) is the draft you read or keep. It is not the publication status.
- `ros today` lists commitments from the research portfolio and does not repeat the maturity system.
- A returned result or candidate change goes through `ros propose` and Review, which controls any durable change. Review is not a notification inbox.

The result and candidate examples here describe part of Review. Its [full reception scope](../system-reference.en.md#shared-governance-boundaries) also includes bounded unknowns, break-glass confirmation, validation failures, rollback, and handoffs required before closure. The same reference distinguishes requirement waiting/defer from portfolio state and explains completion and context delivery. These definitions do not enable private writes in this repository.

## Enhance Card

Asking an agent to enhance a card does not change its level immediately. The agent first reports:

1. the current level and its source;
2. up to three gaps to the next level;
3. a bounded set of confirmed direct relations and explicitly marked candidates;
4. one task preview with read scope, output, save target, and confirmation requirement.

The task continues in the same session or goes to another assistant through `ros run`; a returned result or candidate change enters Review as a candidate. Completion produces an artifact and a proposed change. A level may change only after review, confirmation, writeback, and validation.

At the highest maturity, the action becomes `Reverify` when sources are stale or `Use in current task` when the card is current. If the level is heuristic or conflicting, the action is `Verify level`. If no traceable source exists, it is `Add source`.

## Bounded Context

By default, an enhancement task reads only the selected canonical card, up to five confirmed one-hop relations, up to three candidate relations required for the next-level decision, and the relevant maturity rule. It does not scan the full library or read private/sensitive material without an explicit need and user confirmation. Every result should report what was read, what was intentionally not read, remaining gaps, and whether a maturity change is recommended.

## Public And Personal Boundaries

| Capability | Public demo | Personal vault |
| --- | --- | --- |
| Cards and relations | Fictional only | User-controlled local material |
| Enhancement preview | Available | Available |
| Execution | Copyable task packet only; this repository only offers a copy fallback and admits nothing into the durable sources | Copyable task packet only; `ros admit` writes what you accept |
| Durable change | Disabled | Candidate first; user confirmation required |
| External download | Disabled | Only from a user-provided source and explicit confirmation |

The public demo never probes a private provider, reads a private repository, or writes canonical memory. The same commands and state contracts apply; only data and permissions differ.

## Compatibility

- Existing material `upgrade` candidates map to `card_enhancement` on the M axis.
- Existing `Person-M1–M3` view data maps compatibly to relationship context `R1–R3`; it does not become a value judgment about a person.
- Missing project I maturity is shown as `Needs verification`; it is never inferred from priority, active status, schedule, or file count.
- Enhancement reuses the existing CandidateEnvelope, Work, and Review flow. It does not create another inbox, command, or graph workspace.

## Acceptance

Levels are always written as text. An enhancement is not accepted if a user confuses maturity with priority, interprets a relationship label as human worth, or believes enhancement writes durable state immediately.
