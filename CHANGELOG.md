# Changelog

All notable changes to ReSearchOS Public Starter are documented in this file.

The format follows the spirit of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The 1.x series is the first stage of ReSearchOS: one researcher, local files, decisions at the terminal. Versions 1.0.1 to 1.0.3 revised the technical report and the documentation; as their entries say, the software behaviour was unchanged.

## [Unreleased]

## [1.9.1] - 2026-12-30

### Technical report

- Add both editions of V25, the learning example and its restoration control. The [release notes](docs/releases/v1.9.1.md) distinguish the v1.9.0 evidence from changes in this release.
- Verify the report files and illustration checksums alongside the demo data.

### Reliability

- Guard interrupted writes and stale reviews. Keep deferred decisions and distinguish a reported premise from a verified one.
- Document recovery and the return of signed disagreements. See [upgrade instructions](docs/releases/v1.9.1.md).

### Added

- `ros state --cards paper|project|person|talk` lists the cards of one kind with the maturity level, importance and version each card states, and the next step of the commitment it belongs to. What a card does not state is shown as not written.
- A `Revisit` line can end with a date, and a card can carry `review_date`; `ros today` lists either under To decide from that day on, through one rule (`written_date`). How long a card has gone without an edit does not remind.
- `ros context <card>` names the commitments the card belongs to.
- `ros map` draws a layered time map from the records as they stand and opens it: judgments, commitments, cards and the sections they cite, their relations, and when each step was recorded. It changes nothing; sensitive cards are drawn only after the researcher answers in their own terminal, and private ones are only counted. `python3 scripts/ros_demo.py --map` draws one from four months of a fictional study, and `skills/time-map` tells an assistant how to open and explain it.
- `ros propose` says when a basis is a whole card with several sections, and lists the sections it could name instead.
- `ros propose` says when a card a draft rests on changed after the session opened and the draft does not name the version it was written from, so a draft agreed to before the change is not recorded as if it had been written after it. A draft that names an older version is still refused.
- The research grammar, the system reference and Section 5.2 of the technical report say what a relation is: one record pointing to a version of another, written in the record that makes it.

### Changed

- When a draft uses the id of an existing judgment, `ros` says how to change that judgment: a new id and a `Changes` line.
- Fewer commitment fields ask for a confirmation. `ros` asks when responsibility changes, when the state of a commitment you lead changes, and when the question or priority of an active one you lead changes. A first value and every other change are recorded, listed by `ros close`, and named by `ros context` as not confirmed by you. In an existing vault, open items for changes `ros` no longer asks about are set aside at the next `ros today`; a first value that was already waiting may stay open until you confirm or cancel it.
- `ros today` keeps every lead commitment in mainline under Today and says how many of its items wait on you; the items are listed once, under To decide.
- When three or more items shown by `ros today` are handled the same way, their options are written once at the end instead of under each item.
- The draft format `ros close` prints asks for the section a judgment rests on (`card#heading`), so edits elsewhere on the card do not reopen it.
- `ros` reads its ledger once per command, which makes `ros today` faster on a large vault.
- `ros recheck` finds the version a judgment rested on through a rename and any number of commits, lists the smallest change first, and says so when only spaces or uncounted fields differ.
- Switching a card from a recorded local-only or no-export label to a standard level now needs confirmation, even for `private` with selected fields. Tightening access takes effect immediately.
- `ros` stops when the history is shorter than the count saved in the ledger. Losses after that checkpoint may go undetected.
- In a personal vault, pipes and agents receive agenda counts only. Use `ros context` for individual fields. Historical map text respects the recipients of each revision. An exact copy of a previously recorded restricted body inherits its restrictions until confirmed. An older ledger without an access baseline cannot reconstruct permissions from before the upgrade. Review labels and `exportable_to` before first use.
- After an interrupted write, inspect the transaction ID in the local receipt and use `ros admit --rollback <transaction-id>` at the researcher's terminal. Recovery checks staged file identity. Earlier prepared receipts without this evidence require manual review. The copy-only starter cannot roll back writes.
- Retry an interrupted `ros admit --rollback` with the same transaction ID. A mismatched receipt or a later edit blocks recovery. Replacing a card preserves file permission bits, and rolling back respects any tighter permissions.
- `plan_context.py --pack` creates a new file with permissions no wider than `0600`. Existing files and links are refused.

- `ros context commitment:<id>` and task packets print a judgment once, inside its card and under the same status lines, instead of repeating the block after it. The judgment still counts as delivered, so an answer may rest on `judgment:<id>`.
- `ros close` shows the judgment id and conclusion of each undecided candidate. An assistant sees only the candidate id and target when the target or a basis is restricted.
- The task packet says how to disagree with a judgment and sign the objection. A candidate or run looked up in the wrong vault is refused with a pointer to the right one.

### Fixed

- A deferral survives a card that goes missing for a while. When the same judgment comes back on the same card, resting on the same version, it stays put off to its date. A changed judgment, basis or card, or a date that has passed, brings it back to you. The identity is kept in the ledger from this version on: if a card was already missing at the upgrade, its item is raised again rather than guessed at.
- The ledger now checks the saved prefix of its record stream before use. Restore both files together. A legacy ledger gains this check when its cursor is next saved. Missing local confirmation no longer labels a judgment as new.
- An agent’s relay alone no longer establishes a premise. Re-pinning preserves the original admission channel. `ros state` includes applicable conditions and masks restricted references. Whole cards can point to other accessible judgments without copying their contents.

- A judgment never leaves without its status. `ros context` on a whole card, the source cards it delivers with a commitment, and the paste-ready pack of `plan_context.py --pack` now put the status line of `ros context commitment:<id>` directly above each judgment block; the outline of a card that is too long lists the judgments that have one.
- `ros admit` checks the basis again after the answer. If a source, a cited section or the judgment itself changed while the question waited, it records and writes nothing, names what changed and asks for a fresh look. An edit elsewhere is kept, as before.
- A judgment without a basis can still be saved; `ros state` and `ros context` now mark it `[no basis registered]`.
- The manual and `AGENTS.md` said that a commitment's version includes its dates and next step; it leaves them out. The guides also no longer say that a complete comparison sheet shows a comparison to be fair, and Appendix B of the technical report says which outputs of `ros context` mark judgments in 1.9.0.

## [1.9.0] - 2026-12-24

Tagged `v1.9.0`. Your own vault writes the judgments you accept, judgments can say which earlier one they change, and what reaches the ledger or a card is checked more strictly. See the [V1.9 release notes](docs/releases/v1.9.0.md).

### Added

- `runtime_scope: "personal_vault"`: `ros admit` writes what you accept into your own vault, with a receipt that undoes it. New vaults made with `ros_demo.py --init` use it; the demo vaults still only print the change, and no supported setting calls a model.
- A `Changes` line on a judgment names the earlier judgment it changes, and whether in whole or in part.
- `ros propose`, `ros admit`, `ros state` and `ros context` say when a premise judgment is not established yet.
- The research grammar (a design, not implemented), an overview of the author's sixteen skills, and four general skills in `skills/`.

### Changed

- An answer typed in a terminal an agent opened no longer counts as the researcher's.
- A rule file edited, added or removed by hand leaves an item to confirm, and one that names a check its kind does not have is reported.
- `ros admit --reconfirm` and `--history` refuse a judgment block with a line they would drop.
- An admission relayed by an agent says so on the card and has its basis rechecked like any other.
- The README states the design philosophy; new logo; technical report V18 replaces V17.

### Fixed

- `ros close` lists a judgment-class field you have dealt with as settled; the line `ros answer` prints keeps your date, trigger or reason.
- Errors that could write, lose, close or date a judgment or an item wrongly; the release notes list them.

### Removed

- The mapping of plugin-era names in extension descriptors; a descriptor still using them is refused.
- 14 architecture figures that only technical report V17 used.

## [1.8.0] - 2026-12-20

Tagged `v1.8.0`. Judgment-class fields follow the same rule as judgment blocks. See the [V1.8 release notes](docs/releases/v1.8.0.md), which say what a V1.7 vault sees on its first `ros today`.

### Changed

- Every value of `state`, `priority`, `responsibility`, `question` and `judgments` needs a confirmation record; values without one are listed in `ros today` and `ros close`, merged per commitment, and field changes are tracked across sessions.
- Plugin wording is renamed to extension wording: `docs/plugins/` becomes `docs/extensions/` and the governance schema becomes `researchos-extension-governance-v1`; old descriptor strings are mapped on read until v1.9.
- `ros_demo --init` records the sample fields as set-up, so the first `ros today` matches v1.7.
- New logo, a one-stroke open circle.
- Technical report V17 replaces V16, with `docs/figures/capture_tracking.py`, the script that captures its Section 4 output.

### Removed

- `scripts/ros_page.py`; the projection-envelope, action-feedback and client-shell contracts; 48 architecture figures from reports V11 to V16 that nothing references any more.

## [1.7.0] - 2026-12-19

Tagged `v1.7.0`. `ros` and an agent client are the only way in; `ros` here stays copy-only. See the [V1.7 release notes](docs/releases/v1.7.0.md), which say what to change in a V1.6 vault.

### Removed

- The web Dashboard, its local server and the JavaScript tests that covered it; `start_researchos.py` defaults to `cli` and loses `--mode dashboard` and `--port`.
- The attention schedule and `ros attend`; `ros` has 13 subcommands.
- The plugin system: `config/plugins/`, the plugin host, the plugin standard and their validators.

### Changed

- `ros today` derives Today from the research portfolio alone: lead commitments in mainline plus any open commitment whose `deadline` has come; support commitments fold into one line that `--all` expands. To decide holds lead commitments in mainline with no next step or an overdue verification, and any commitment with a judgment waiting on you.
- Task extensions under `config/extensions/` are the only extension port; `manage_plugins.py` becomes `manage_extensions.py`, and its `list` follows the language in `config/ros.json`.
- The onboarding documents, first-run guide and README session animations are rewritten for the command line; the first-judgment walkthrough now creates the paper card its basis names.
- The interaction-semantics contract names the product manifesto as owner of surface roles and client profiles.
- The README cites the concept DOI without a version number.

### Fixed

- A judgment whose basis no longer resolves, for example because its card was deleted, is named by `ros recheck`, `ros context` and `ros state`, which point to its question in `ros today`; `recheck` used to leave it out.
- A `last_verified` date after today no longer counts as a verification.
- In a private install, a judgment admitted only on an agent's relay is listed for your own confirmation, and its basis is rechecked only after you confirm it.

## [1.6.0] - 2026-12-19

Tagged `v1.6.0`. `ros` here stays copy-only, so the review-card fixes show only in a private install. See the [V1.6 release notes](docs/releases/v1.6.0.md).

### Added

- A basis line may name another judgment as its premise; the later judgment holds only while the premise was admitted or confirmed and its own basis is current, and `ros recheck` shows which judgments wait on it.
- An optional `Revisit` line on a judgment block raises one item when the card section it watches changes; it only proposes and never resumes the work.
- `scripts/ros_page.py` writes one self-contained HTML status file grouped as `ros today` groups it; it cannot confirm or schedule.

### Changed

- A commitment's pinned version no longer covers its fact fields, so routine status writeback does not unpin the judgments that cite it.
- A confirmed field value is not asked again; a recheck whose judgment is gone closes unless a live judgment shares the basis; deleting a `Revisit` line becomes a question.
- A relayed `ros decide` is recorded as relayed: a defer as a proposal not in effect, a cancel or confirm as not applied; in a private install, relayed admissions are labelled.
- `ros context` and `ros state` mark judgments awaiting recheck and those kept as history only.
- The first run helps a user with the task they bring before any setup; the web Dashboard is deprecated and will be removed in v1.7.

### Fixed

- Review cards carry each item's block and basis versions, recheck each item after the answer and before it runs, count a non-zero step as failed, and pre-tick only line-end whitespace or final blank-line differences.
- `ros decide … confirm` rereads the current value; a confirmed field edited between sessions is raised again.
- Unreadable basis fragments are reported and refused; a block ends at the next block header; a judgment id declared twice binds to neither block; three premise and revisit semantics from review.

## [1.5.0] - 2026-12-11

Tagged `v1.5.0`. Documentation, figures and first-run instructions only: `ros` and its outputs are unchanged, `ros` here stays copy-only, and the rules for judgments and admission are unchanged. See the [V1.5 release notes](docs/releases/v1.5.0.md).

### Changed

- The First Run in `AGENTS.md` and `docs/reference/AGENTS.zh.md` has four steps: one current project, its one or two sources and one judgment; profile, papers and collaborators come after the first loop works. The first-run guide marks the demo walkthrough optional and lists `today`, `context`, `propose`, `admit` and `close` as the daily commands.
- The README is recut around the problem, one getting-started path, how it works and one scope section, with a new opening line, the icon beside the title and the correct count of 14 subcommands.
- Setup, provider and privacy details move from the README to User Manual Appendix C; the README no longer says the personal vault is "never" committed.
- The lead animation opens on its finished frame and sits under the opening paragraph; the User Manual spells the name ReSearchOS.

## [1.4.0] - 2026-12-05

Tagged `v1.4.0`. The rules for judgments and admission are unchanged, and `ros` here stays copy-only. See the [V1.4 release notes](docs/releases/v1.4.0.md).

### Added

- `ros recheck` lists the judgments whose basis changed, grouped by the source that changed, with the lines changed since the recorded version when ReSearchOS kept that text or the vault's Git history has it, and the judgment ids with the `ros admit --reconfirm <judgment id>` line to run for each that still holds. `today` points to it when a basis has changed.
- A basis can name one section of a card, as `card.md#Heading`; `admit` fills in that section's version, so edits elsewhere in the card no longer bring the judgment back.
- `ros admit --history <judgment>` shows the line that keeps a judgment only as history, after which its basis is no longer rechecked; like the other `admit` forms here, it prints the text to paste and writes nothing.
- `ros decide <id> <id> … confirm` confirms several items with one answer at your own terminal; when a session changed more than one judgment-class field, `close` prints that line with every id.
- `recheck --card`, `admit --card` and `admit --reconfirm-source`, which record several judgments with one answer in the prototype, ship with the code; here they stop with a message and name `ros admit --reconfirm <id>`.

### Changed

- The commitment list is read the same way everywhere: only blocks under `## Responsibility Items` count, a field's text is read whole, so `ICASSP 2027 #1234` keeps its `#1234`, and a block without an `id` is reported instead of being skipped silently.
- The User Manual (Appendix A and "How it knows") describes the new commands; Appendix A lists 14 subcommands.
- The name is spelled ReSearchOS in reader-facing text: documentation, templates, startup messages, part of the dashboard copy, the license title (terms unchanged), `CITATION.cff` and `.zenodo.json`. Code identifiers, file names, command names and the repository address keep `researchos`; release notes and changelog entries for v1.3.0 and earlier keep the spelling they were published with.

## [1.3.0] - 2026-11-28

Tagged `v1.3.0`. The rules for judgments and admission are unchanged. See the [V1.3 release notes](docs/releases/v1.3.0.md).

### Added

- Working-style cards grow from corrections: a correction is recorded under "Corrections seen once" and moves up as a rule with its source when it comes back; the skeleton also has "When I say…" (what a remark means and what to change), "Tried and rejected", and examples in a fixed format that move to `03_cognition/style/examples/<task>/` once there are many. Before handing over a draft the assistant checks it against the rules that apply. A second example card covers figures and talks.
- The figures-and-talks workflow is split into figures and talks, each with steps, a checklist and published sources; the paper-writing workflow starts from the main line in four sentences tested on a cold reader, freezes the current version before a substantial revision, and adds a genre table, a checklist and sources.
- Reading a paper starts with a three-line quick read and asks for the weakest point and for what you can transfer; the paper skeleton has optional sections for both.
- Material intake copies originals from temporary places into `personal_vault/corpus/` on first read and decides whether a new version is the same work; new-project intake has countable upgrade signals; the project skeleton has an optional versions section with a submission history; meeting follow-up writes actions back to the commitment's `next_step` and logs what was sent on the person card.
- One task, one card, one current state: the project skeleton and example card keep one current state and one history line per round; the guide to where materials go adds this rule and a section on project folders shared with others.
- Across projects: the retrospective asks what this round settled that another project can use; an optional weekly review card (skeleton and example) holds carry-overs with their boundaries and status. A cleanup workflow lists what to keep, how much to ask, four checks and Trash-only moves; the self-evolution workflow adds a monthly routine for your own vault.
- The vault check prints three read-only reminders: a correction seen twice, a card with more than one current state, and a carry-over still proposed or adopted two weeks after it was raised.

### Changed

- Technical report V13 (34 English and 28 Chinese PDF pages) is rewritten around one chain of argument, and its title now names the idea: *ReSearchOS: Handing Research Judgments Back When Their Sources Change*. A new passage in Section 2, "Beyond the session", shows the same principle in everyday practice: reading cards by level, practice that grows from corrections, carrying lessons across projects. The design, the definitions, the prototype's scope and the comparison with neighboring systems are unchanged. The citation title in `CITATION.cff`, the README and `.zenodo.json` follows it.
- `ros_demo.py --init` dates the fictional commitments around today, so a new vault does not open with overdue items; the manual's example dates move to 2027. The README's do-it-yourself steps say to replace the fictional commitments before the first `today`.
- The vault check reads percent-encoded links such as `with%20space/b.md`.
- The documentation index lists the V1.2 and V1.2.1 release notes.

## [1.2.1] - 2026-11-12

Tagged `v1.2.1`. The rules for judgments and admission are unchanged. See the [V1.2.1 release notes](docs/releases/v1.2.1.md).

### Changed

- When an assistant runs `ros decide <id> defer` without a terminal, `ros` now says the deferral is not in effect, that only the researcher's own confirmation at the terminal defers the item, and which line to run. The item stays listed in `today`, `today --all` and `close`. Before, the item was hidden from `today` while `close` still counted it, and the count line printed an empty commitment name. `--json` reports `in_effect: false`.
- After the diff, `ros admit` and `ros admit --reconfirm` print the text to paste and where it goes (which lines to replace or where to insert, bottom first so line numbers stay valid); the diff is kept for checking. `--json` carries it as `paste`. The prototype, which writes the change itself, is unchanged.
- The Dashboard's quick-route note in a task packet points to "One loop in your agent client" in Section 4 of the manual instead of Section 2 (an approved one-line change in frozen code).

- The User Manual is ordered by the reader's progress instead of by system part: five steps (what this repository is, build your own vault, the first source change, let the vault grow, working style with maturity and the vault check), a sixth section for other ways to use it, and five appendices (command and field reference, replacing a judgment, safety, what the first stage covers, maintainers). Each step says what you will use, what to do, what you should see and what you can do afterwards, with whole commands and output taken from v1.2.0. No statement was dropped; Section 3 still holds the session commands from `today` to `close`.
- Step 2 of the manual now includes writing and confirming a first judgment; the steps for replacing a judgment and for confirming a hand-changed commitment field are in Appendix B, and say to confirm a judgment-class field after `close`.
- The Chinese manual and first-run guide walk the session on the Chinese demo vault, `examples/scheduler-demo-zh/`.
- The basic card skeletons and the example-card README say that paths in `related_*` and `source_files` are counted from the root of the vault.
- Links and section numbers that point into the manual are updated in the README, `AGENTS.md`, the System Reference, the Governance and Extension Guide, the first-run guide and the other entry files; `ros_demo.py --init` now points to Appendix A for the commitment fields.

## [1.2.0] - 2026-11-12

Tagged `v1.2.0`. The rules for judgments and admission are unchanged; `ros` gains the attention schedule, and its output changes are listed below. See the [V1.2 release notes](docs/releases/v1.2.0.md).

### Added

- `plan_context.py <task> --vault personal_vault --mode quick|standard|evidence` reads the user's own cards level by level: the working-style card or research identity page at quick; the identity page, the task's workflow, the direction summary and its cards at standard; only originals named in evidence boundaries at evidence. Missing cards are named with their skeleton; each level says what is not read by default and when to go up.
- Twelve fictional example cards in `examples/starter-cards/en/` and `zh-CN/` telling one story, and blank skeletons in `09_templates/basic/` for them plus review comments, grant, academic message, mentee feedback and mental model.
- Working-style cards under `03_cognition/style/`, one per kind of task, whose points (rule, why, how to apply, source) grow from the user's corrections.
- A boundary card (`00_identity/boundaries.md`) read first by outward tasks, and two evidence-level indexes: outputs and use boundary, author roles.
- Nine research workflows in `05_workflows/research_work/`, including a retrospective, and three routes: `peer_review`, `meeting_follow_up`, `mentee_feedback`.
- A read-only vault check in the dry run of `build_public_starter_data.py --personal-vault`.
- `ros attend` prints the attention-schedule entry to paste, and `ros today` lists Today from `06_active_context/work_state/attention-schedule.md` when the vault has one; template in `09_templates/attention-schedule.md`.
- `plan_context.py --vault ... --pack <file>`: a paste-ready card pack for a browser chat, public and internal cards only.

### Changed

- The First Run writes paper, project and summary cards as `internal` and profile and collaborator cards as `sensitive`; it used to write every card as `private`, which `ros context` never packs.
- The First Run adds a step for the research identity page and one direction summary; `AGENTS.md` has a section for every session after the First Run.
- `ros_demo.py --init` adds `02_decisions` and `03_cognition` to the vault's `graph_roots`; a Chinese vault's fictional commitments are in Chinese.
- `query_research_agenda.py` reads `personal_vault/` by default when it exists and prints Chinese for a Chinese vault.
- The full card templates are the basic skeletons with later sections; card maturity is explained once, in the rubric, and the level examples use the cards' own fields.
- The manual says which cards the Dashboard shows in personal-vault mode and adds a section for browser-only readers.
- `ros context` asks in the vault's language before handing over a sensitive card and says why each excluded card was left out; the hint after a judgment block is removed points to your own backup, not Git; the counts in `today` and `close` are in plain words; after a judgment is replaced, `close` explains the remaining field confirmation and prints `ros decide <id> confirm` with the real id, and no longer lists a confirmed candidate as undecided; the recheck option formerly labelled "narrow" reads "keep this item open until the next version (deferred)".
- Dashboard: in personal-vault mode the fictional demo's card-creation panel is not drawn; the material pipeline plugin's default card sensitivity matches the First Run.
- The README gives about thirty minutes to an hour for the First Run.
- A judgment block written during a session counts in that session's scope, so `close` cannot report complete while it is unconfirmed; `close` shows its outcome in plain words with the outcome name in brackets; a public install switched to `runtime_scope: private` gets a clear message from `ros attend` instead of an import error; the attention hints print the template's full path.
- README and manual: section 2 in plain words (technical detail moved to the system reference), daily commands described as used, what writes cards stated precisely, limits in one paragraph, "vault"/"demo vault" in reader-facing text; README session GIFs regenerated from current output.
- `today` keeps a parked, later or waiting commitment under "To decide" when its basis changes; `today` and `close` list the same pending confirmations; a second `close` explains how to open a new session; `close` shows short ids, prints the scope line only when it matters or with the new `close --all`, and its header count matches the listed lines; old recheck options reworded and reordered; the sensitive-card prompt asks to show the card here; `research-portfolio.md` is the "commitment list" throughout.
- Chinese demo vault `examples/scheduler-demo-zh/`; plan_context output fully localized; the card pack includes the matching commitments and judgments and drops command-line steps; vault check output in the vault's language; manual plain-language pass; README animations regenerated.

## [1.1.0] - 2026-11-11

Tagged `v1.1.0`. This release adds no features. See the [V1.1 release notes](docs/releases/v1.1.0.md).

### What the first stage includes

- The six session commands `ros today`, `context`, `run`, `collect`, `admit` and `close`, with the two ways of running them: this repository shows the planned change for you to paste in and confirm at your terminal, and the prototype described in the report writes it after the researcher confirms at the terminal.
- Technical report V12, which describes this first stage.

### What the first stage does not include

- Supplementary Note 6 of the technical report lists the boundary item by item; the author is the only user so far, and no comparison with simpler practice or study of use has been run.

### Fixed

- `ros propose judgment --target` accepts only cards in the scanned graph; `candidates.jsonl` no longer loses the candidate written after a torn last line.
- Terminal-only answers and decisions print the `--reason` they need; an uploaded `*.tmp` file is no longer deleted at startup; damaged run-log lines no longer stop the server; the public Dashboard no longer lists `/data/`.
- A personal-vault note that is not UTF-8 is named instead of ending the build in a traceback; `start_researchos.py --mode personal-vault --check` reports a missing CLI.
- The first-run guide and `AGENTS.md` say when a hand-changed judgment-class field is listed for confirmation.
- First-run and daily-use friction: `--lang` works after the command; the first-run judgment template bases a judgment on cards only; deadline options no longer print a refused deferral; `today` shows what needs a decision first and hides bookkeeping lines with nothing to report (`--all` and `--json` keep everything); `admit` and `close` say what to do next; output terms follow the report (item, open, waiting on your answer, deferred); the manual gains "When a source changes".
- `ros context` no longer delivers a source without a sensitivity label as internal; a question asked on an obsolete basis no longer holds work once the question budget is spent; an ownership move inside an unchanged scope is attributed to the scope.

## [1.0.4] - 2026-11-07

Tagged `v1.0.4`. See the [V1.0.4 release notes](docs/releases/v1.0.4.md).

### Changed

- First run rewritten after a retest with a fictional psychology researcher new to terminals and AI assistants: the README says what is needed first and where the user's material goes, the First Run adds one judgment so that a source change brings it back, and the first-run guide adds a worked example in which a study in a meta-analysis is retracted.
- `ros_demo.py --init` adds `00_identity` and `04_people` to the vault's graph roots; `ros rules --check` drops the trailing colon when there are no problems.

## [1.0.3] - 2026-10-30

Documentation release, tagged `v1.0.3`; the software behaviour of `v1.0.2` is unchanged. See the [V1.0.3 release notes](docs/releases/v1.0.3.md).

### Changed

- Technical report V11 corrected after three independent checks: a full run of the worked session against the report, a paragraph-level comparison of the English and Chinese texts, and a check of the citations against their sources. Corrections include the statement on AI-scientist systems in Section 6, Table 4 and Figures 9 and 10.

## [1.0.2] - 2026-10-30

Documentation release, tagged `v1.0.2`; the software behaviour of `v1.0.1` is unchanged. See the [V1.0.2 release notes](docs/releases/v1.0.2.md).

### Changed

- Technical report V11: the claim is narrowed to what the prototype supports (when a source changes, the system follows the recorded dependency and hands the judgment back to the researcher). The report now has eight sections; bounded goals, composition, the two propositions and the four historical requests moved to the supplementary notes; terms changed to item, evidence, waiting on the researcher and deferred. Figures were rebuilt as `researchos-r11-*`.
- The report and the documentation now call the two versions the prototype and the downloadable version, or this repository.

## [1.0.1] - 2026-10-30

Documentation release, tagged `v1.0.1`; the software behaviour of `v1.0.0` is unchanged. See the [V1.0.1 release notes](docs/releases/v1.0.1.md).

### Changed

- README opens with what the project is, why it exists and how it works in four steps, and gives a one-sentence prompt for an agent; a how-to-cite section and a citation in `CITATION.cff` carry the Zenodo DOI.
- First-run fixes from a fresh-clone walk-through, in the onboarding guide, the user manual, `AGENTS.md` and the person template.
- Technical report restructured for readability, with no change to its claims. It now opens with the research scenario, the pain and why the design follows. The worked session moved to Section 2, followed by principles (3), definitions (4), architecture and gaps (5), and comparison and counter-case (6); Figures 2-9 and Tables 2-3 were renumbered. "Model" now means only an AI model, and the report's formal part is called the definitions. Captions were shortened, and literature and implementation detail moved to Supplementary Notes 1 and 2.
- Section 6.1 and Table 5 add a provenance system for LLM-maintained wikis as the nearest mechanism for carrying a retraction to dependent claims.

## [1.0.0] - 2026-10-29

First stable release, tagged `v1.0.0`; citation metadata carries version `1.0.0` and release date 2026-10-29.

### Included and Changed

- The copy-only edition of the reference implementation, with fictional data, the shared kernel, scripts, contracts and synthetic tests. Provider mode remains `copy_only`, and the shipped `config/ros.json` sets `runtime_scope: public_starter`, so `ros admit` only shows the planned difference through copy fallback and writes no source; the admission and dispatch code stays off unless `runtime_scope` is explicitly `"private"` (see [User Manual Appendix A](docs/user-manual.en.md#what-ros-writes-in-this-repository)). Attention scheduling, admission writeback, maintenance writes, completion records and the live diagnostic chain remain private-prototype capabilities.
- Agent/CLI entry and one Unified Desk with Now and Library semantic areas support reading public-safe sources, inspecting fictional projections, previewing attention dates and copying task packets. Public mode is credential-free and copy-only: it never starts local Codex or a remote provider. The separately configured personal-vault mode can start a locally installed Codex CLI; `ros` itself does not change with that mode. Copying does not accept a durable change.
- The repository includes the Claude Code CLI reference adapter and its `claude_code` provider registration for reading and tests only; `ros` in the public edition dispatches to no local CLI.
- Shared kernel behavior for completion, deferral, rule validation, maintenance-failure handling and dependency blocking is available for code inspection and temporary synthetic tests; it does not enable private write workflows publicly.
- A bilingual technical report, not peer reviewed, describes the private prototype around keeping, updating and holding research state. Sections 1–5 and Appendices A–B occupy 39 English PDF pages and 33 Chinese pages; Supplementary Notes 1–6, supplied outside the PDFs, hold the principle sources and examples, the session operations and implementation mappings, the process and component contracts, the research foundations in detail, the formal specification and the full list of implementation gaps.
- Existing plugin examples and lifecycle contracts can be inspected and used locally. The plugin system is frozen and not under feature development.
- Bilingual routing and governance documentation, source-available/non-commercial licensing boundaries, and privacy and release checks remain part of the package.
- Fixes from the pre-release review of the Dashboard: the server refuses an unknown or missing `--data-file` instead of switching to personal-vault mode; Open never hands a script to its default app (Reveal still works); stopping the server with a plain `kill` removes its temporary read copy; the Dashboard keeps working when the browser blocks site data; focus rings meet 3:1 contrast and focus stays on the date field after a preview; an empty calendar period says where the items are; Markdown preview shows presentational HTML as text; the handoff summary lists the session sources; and the read-only lifecycle shows no Save control. The user manual now lists every local endpoint and the two files the public demo may write.
- Fixes from the pre-release code review: `ros admit --confirm` relayed by an agent is recorded as asserted and leaves the confirmation request open, as `ros decide … confirm` already did; reads that start local work (model catalog, evolution plan, provider and runner status, source tree, source info) refuse requests that the browser marks as coming from another site; the public demo accepts writes only on a named list of routes, and uploads of up to 1 GiB per file; `ros attend` shows a copy fallback in the public starter and stops with a clear message in a private installation that does not ship the attention schedule owner; native Windows is documented as unsupported (run it inside WSL).
- Pre-release cleanup: the frozen remote API provider placeholders (OpenAI-compatible, Anthropic and DeepSeek adapters, the egress policy and its schemas) and the unused Codex entry-queue and legacy upload code are removed, so the two registered providers are the local `codex` and `claude_code`; file writes go through one atomic-write helper and HTML escaping through one function, with no unescaped fallback; redirect-only documents and the separate system overview are folded into the User Manual and System Reference, and the contribution, support and security policies live once at the repository root with their Chinese versions in `docs/reference/`.

### Validation Evidence

Public CI run `40890605519` at commit `f541cb6d161af29c8fe172ab264e214bd492ae45`, ubuntu-24.04 with CPython 3.10.22 and 3.13.17: `Ran 661 tests` / `OK (skipped=4)` on each, with all 39 JavaScript contract suites passing. Private-repository CI (repository not public), run `40883029378` at commit `4a9f696a6ebc0b042be0136a7c4e943991330519`, ubuntu-24.04 and CPython 3.11.17: the 107-file default Python regression set reported `Ran 1006 tests` / `OK (skipped=30)`, the 19-file JavaScript default set passed, and all 17 CI checks passed. Both runs are dated 29 October 2026. See the [V1.0 release notes](docs/releases/v1.0.0.md) for commands, inventory counts and artifact hashes. These receipts cover only their specified commits.

### Known Limitations

- Software checks do not establish scientific validity, human acceptance or public availability.
- This is a local reference implementation, not a hosted service or production multi-user system. Windows and Linux bridges lack the same native visual acceptance evidence as macOS. Native Windows Python is not supported; see the README for the WSL route.

## [0.1.1] - 2026-07-01

### Added

- Added GitHub-recognized community and project metadata: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SUPPORT.md`, `CITATION.cff`, issue templates, and a pull request template.
- Added this changelog to make release changes easier to review without reading raw git history.
- Added public-safe issue forms for bug reports, documentation feedback, and research-use feedback.

### Changed

- Updated README links so GitHub-facing project health files are easy to find from the repository root.

## [0.1.0] - 2026-07-01

### Added

- First fixed public-starter baseline for ResearchOS Public Starter.
- Bilingual README and reference entry points, with English as the default documentation language and Chinese through paired `.zh.md` files.
- Local dashboard workflow with demo data, asset overview, Today page, inbox, and handoff surfaces. This route is retained as the `0.1.0` historical baseline and is superseded by the Unified Desk in `1.0.0`.
- LLM-friendly first-run prompts for Codex, Claude Code, Gemini CLI, and similar local assistants.
- Bilingual handoff generation for English and Chinese UI users.
- Public/private boundary documentation for keeping private memory, unpublished work, raw corpus files, relationship notes, secrets, and local runtime state out of public release material.
- Source-available research license with explicit academic, personal, non-commercial, and commercial-use boundaries.

### Removed

- Removed in-repository user-study questionnaire files in favor of future external survey or feedback entry points.

### Known Limitations

- This is an independent V0 starter baseline, not a production system.
- The public starter uses fictional demo data and demo-only provider behavior by default.
- The public starter does not include private ResearchOS memory, unpublished manuscripts, raw local corpora, provider keys, personal runtime logs, or personal machine paths.
- A fuller technical report is planned for a later update.
