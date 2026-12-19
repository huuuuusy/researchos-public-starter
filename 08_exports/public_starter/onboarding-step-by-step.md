---
type: onboarding_guide
title: "First Run: From the Demo to Your Own Vault"
status: ready
created: 2026-06-26
updated: 2026-12-11
tags:
  - public-starter
  - onboarding
  - personal-vault
sensitivity: public
exportable_to:
  - public_template
---

# First Run: From the Demo to Your Own Vault

[English] | [Chinese](onboarding-step-by-step.zh.md)

## Agent Summary: What this guide does

This is the single first-run path. `python3 scripts/plan_context.py first_run_onboarding` points to it, and so do the README and the User Manual. It takes a new user from the fictional demo to a personal vault with one commitment, one card and one judgment, in five steps, two of them optional (an assistant following the "First Run" section of `AGENTS.md` covers the same ground in four): run the demo, optionally walk through one session on the demo fixture, start your own vault in the git-ignored `personal_vault/` and add a judgment, optionally look at it as a page, and check that the first run is done. Each step says what to do, what you should see and what to do if it looks different. The user can run every step in a terminal, or an assistant can propose each command and wait for confirmation. Real material goes only into `personal_vault/`, and nothing in this guide writes durable memory without the user's approval.

## Before you begin

By hand, you need only Python 3.10 or newer and a terminal in the repository folder, on macOS or Linux; on Windows, use WSL. Nothing else has to be installed. To be walked through it by an assistant, you also need one that can run commands on your computer: "Before you start: what you need" in the User Manual (`docs/user-manual.en.md`) says which and whether it costs money, and its "Where your material goes" and Appendix C say what must not be given to it. Everything shipped in this repository is fictional.

The output uses a few words in a narrow sense, such as commitment, candidate and admission. Section 1 of the User Manual (`docs/user-manual.en.md`, "Words you will meet") explains each in one line.

The easiest way through this guide is to let an assistant such as Claude Code or Codex do it with you: paste the one-sentence prompt from the README, and it downloads the repository, asks for one project and the one or two sources your view of it rests on, and builds your vault from them, following the "First Run" section of `AGENTS.md`. This guide is the reference for that walk-through and for doing it by hand. An assistant following it should name the step it is on, propose one command or edit at a time, and write no file until the user confirms.

## Step 1: Run the demo

```bash
python3 scripts/ros_demo.py
```

**What you should see.** Six numbered steps, each starting with `━━`, then a short "What next" list. The demo works on a temporary copy of a fictional research graph and changes nothing in your clone. In step 3 a source changes and `today` flags the judgment that depends on it:

```text
━━ 3. A source changes (the benchmark protocol is revised); ros today flags the judgment that depends on it
…
    · [b5d4e33c7c] The basis of judgment "Compare A and B under occlusion first; do not enlarge the dataset yet." changed
```

In step 5 the reconfirmation is printed as a diff and not written, and in step 6 the recheck is still pending at close. Phrases such as "no admission receipt yet", "not an admission" and "copy fallback" are not errors: they say that nothing was admitted, which is how this repository works.

**If it looks different.** If `python3` is not found or the script stops with a syntax error, check that `python3 --version` reports 3.10 or newer. On Windows outside WSL it cannot run, because the file locks it needs are missing. For Chinese output, add `--lang zh-CN`.

## Step 2 (optional): Walk through one session on the fixture

If the demo made sense, go straight to step 3. To see the same kind of session one command at a time, use the fixture in `examples/scheduler-demo/`. Section 3 of the User Manual, under "Asking an assistant to draft: context, run, collect", lists the commands in order and says what each does; the daily ones are `today`, `context`, `propose`, `admit` and `close`, and `run` and `collect` are only for handing a draft to another assistant, so you can skip them. The first is:

```bash
python3 scripts/ros.py --root examples/scheduler-demo today
```

**What you should see.** `today` opens a session and lists the fixture's commitment under "To decide". If you try `run` and `collect`, `run` writes a task packet and prints a run id, `collect` reads the sample answer back and prints a candidate id, and you type each id into the next command. `admit` prints a diff and says that nothing was written or admitted. `close` ends the session and lists the candidate as undecided:

```text
Candidates returned or proposed since this session started that are neither admitted nor declined (nothing written):
  · candidate c-2d0dd56c: commitment:occlusion-paper
```

**If it looks different.** Your ids differ from the manual's examples; use the ones your terminal printed. Run on today's date, `today` also says the commitments are "not verified for" some days, and on a fresh clone a source may read "changed after verification"; both come from the date, and Section 3 explains why. If `today` lists nothing, check that `--root examples/scheduler-demo` comes before the subcommand: without it, `ros` reads the repository's own graph, which has no commitments, and after the subcommand it is refused as an unrecognized argument. The records this walk-through leaves stay in the git-ignored `examples/scheduler-demo/06_active_context/work_state/`, and step 3 does not copy them.

## Step 3: Start your own vault

1. Copy the demo graph into the git-ignored vault folder:

   ```bash
   python3 scripts/ros_demo.py --init personal_vault
   ```

   You should see:

   ```text
   Started personal_vault/ from the fictional demo graph, without the demo's ros records, sample answer and judgment. Next:
   ```

   followed by the three next steps below. If it says `research-portfolio.md already exists; --init only starts a folder that has no commitment list yet`, you have started a vault before: edit that one, or move it aside to start again. It is fine if `personal_vault/` already exists without a commitment list.

2. Open `personal_vault/06_active_context/research-portfolio.md`. Keep the frontmatter and the headings at the top, and replace the two fictional commitments, `### Occlusion Transfer Paper` and `### Workshop Talk` with their field lists, by one of your own. This is the smallest complete commitment; change the values to yours, with today's date as `last_verified`:

   ```markdown
   ### Thesis chapter 2

   - id: thesis-ch2
   - responsibility: lead
   - accountable_owner: You
   - role_summary: Author of the chapter
   - lifecycle_phase: writing
   - state: mainline
   - priority: P0
   - question: Does the baseline still hold on the new split?
   - next_step: Rerun the baseline on the new split
   - last_verified: 2026-10-29
   - stale_after_days: 14
   - source_path: 01_knowledge/projects/thesis-ch2.md
   ```

   Appendix A of the User Manual lists the values each field accepts.

3. Delete the two fictional cards, `personal_vault/01_knowledge/projects/occlusion-tracking.md` and `personal_vault/01_knowledge/papers/example-benchmark.md`, and create your own card at the `source_path` you wrote, starting from a template:

   ```bash
   cp 09_templates/basic/project.md personal_vault/01_knowledge/projects/thesis-ch2.md
   ```

   Fill in `title` and replace the `# Project name` heading with the same name; `ros` shows the card under that title. Write the `Agent Summary` so it makes sense on its own, record the results with their sources, one thing still to verify, and where the originals are under "Evidence boundary"; then delete the "How to fill in" note. For a paper, start from `09_templates/basic/paper.md` instead. `examples/starter-cards/en/` shows every kind of card filled in. If you would rather start from a short profile, ask the assistant to draft an intake note like the [material-intake note example](onboarding-intake-note-example.md) first.

   Later, once one loop has worked, a few more cards give the vault your own context; none is needed for the first run: a profile card at `personal_vault/00_identity/profile.md` from `09_templates/basic/person.md` with `relationship_type: self` (name, affiliation, themes, representative works, taken from your homepage, Google Scholar, ORCID or DBLP page or the research part of your CV), three to five paper cards under `personal_vault/01_knowledge/papers/` from `09_templates/basic/paper.md`, and a card in the vault's people folder, under `collaborators/`, for each coauthor who appears on two or more of those papers, with `relationship_type: candidate` and only the papers you share. Point the project card's `related_papers` to the papers it builds on.

4. Optional, also for later: add the two entry pages an assistant reads first in every later session: `personal_vault/00_identity/research-identity.md` from `09_templates/basic/research-identity.md`, and a direction summary under `personal_vault/01_knowledge/capsules/` from `09_templates/basic/capsule.md` that says which card to read for which task. An assistant adds these, with the profile and collaborators, only after the first loop, as the end of the "First Run" section of `AGENTS.md` says. Set `sensitivity` to `internal` on the paper, project and summary cards and to `sensitive` on the profile and collaborator cards: `ros context` hands internal cards to the assistant, leaves a sensitive one out unless you run it in your own terminal and confirm (it then prints there, for you to copy what the task needs), and never packs a private one.

5. Check the vault:

   ```bash
   python3 scripts/ros.py --root personal_vault today
   ```

   You should see your commitment, and only yours, under "Today":

   ```text
   Today (from the research portfolio: lead items in mainline and items whose deadline has come, 1 commitment(s))
     ■ Thesis chapter 2
       (nothing to review) next step: Rerun the baseline on the new split
   ```

   Today is worked out from the commitment list alone: `lead` commitments in `mainline`, plus any whose `deadline` (a `YYYY-MM-DD` field) has come (`target_date` only orders the list and never brings an item into Today); a lead commitment with something waiting on you, such as a judgment to confirm, a missing next step or an overdue `last_verified`, moves from Today to "To decide"; `support` commitments fold into one line that `today --all` expands. To change what shows up, edit `state`, `priority`, `next_step` or `deadline`. End the session with `python3 scripts/ros.py --root personal_vault close`; for a fresh vault it reports `Outcome: done (complete); 0 to do and 0 waiting or deferred at close, …`. If you changed `state`, `priority`, `question` or `responsibility` after `today` had already read them, for example to fix a commitment list problem, the session's next `today` and its `close` list that write as a judgment-class field to confirm, and so does every `today` after it; confirm it in your own terminal with `python3 scripts/ros.py --root personal_vault decide <id> confirm` and answer `y` (a call relayed by an assistant is only recorded as asserted).

   If `today` shows a "Commitment list problems" block, each line names the field and the values it accepts, for example `state "active" is not a valid value (mainline, waiting, queued, conditional, closed, paused)`; fix it in the commitment list. If the fictional commitments still appear under "Today", their blocks are still in the file. If they appear only under "Questions for you", marked `subject_absent`, you ran `today` before replacing them: these are records of the fictional run, so delete `personal_vault/06_active_context/work_state/` once and run `today` again. A card that is not at the path you wrote shows there as `source_path … does not exist in this folder`; `python3 scripts/ros.py --root personal_vault rules --check` reports the same problems and says `0 problems` when everything is in place.

### Add one judgment and see what a source change does

With no judgment in the vault, `today` has nothing to flag when a source changes. Here is a fictional psychology example. Suppose your project rests on a meta-analysis, and your current view is that reappraisal training moderately reduces anxiety symptoms. A judgment rests on cards, so first give the meta-analysis a card:

```bash
cp 09_templates/basic/paper.md personal_vault/01_knowledge/papers/reappraisal-meta.md
```

Fill in its title and what it found, as for the project card. Then write the view to a draft file outside the repository, for example in the system's temporary folder:

```text
> [!judgment] j-reappraisal-effect
> Conclusion: Reappraisal training moderately reduces anxiety symptoms.
> Basis: 01_knowledge/papers/reappraisal-meta.md
```

Register it with `python3 scripts/ros.py --root personal_vault propose judgment --file <draft> --target commitment:<your id>`, then run the `ros admit <candidate id>` line it prints; its note that no session is open today is expected here. In this repository `admit` writes nothing: it prints the change it would make to `research-portfolio.md`, with the basis versions filled in (each a 64-character hash; the User Manual shortens them). Apply that change as printed (or ask the assistant to), and the next `today` lists your commitment under "To decide" with the judgment new and not yet confirmed. Because you ended the earlier session with `close`, that `today` starts a new session and takes the new `judgments:` line as its starting point; had you pasted in a session where `today` had already read the commitment, it would also list that line as a judgment-class field to confirm, and `close` would print a `ros decide <id> confirm` line for it, as Step 2 of the User Manual shows. Then confirm the judgment in your own terminal with `python3 scripts/ros.py --root personal_vault admit --confirm j-reappraisal-effect` and answer `y`. The reply says the judgment was written into the file directly and is recorded as a confirmation after the fact, not an admission: this repository records every change pasted in by hand that way, and it does not mean you did anything wrong. Base a judgment on cards, as here, not on its commitment: the commitment changes whenever you update its dates or next step, and the judgment would come back each time.

Now suppose one study included in the meta-analysis is retracted. Note it on the paper card, for example under a `## Correction` heading, and run `today` again:

```text
    · [d2db02806a] The basis of judgment "Reappraisal training moderately reduces anxiety symptoms." changed
        Basis changed: … (01_knowledge/papers/reappraisal-meta.md)
        A Still holds after re-checking: pin the new versions and reconfirm → ros admit --reconfirm j-reappraisal-effect
        B Judgment needs revising: write a new judgment block → ros propose judgment --file <draft> --target <card or commitment:id>
        C Keep as is for now → ros decide d2db02806a defer --until <date>
```

Whether the effect survives without that study is not something the system can tell; you choose among the three. For A, this repository prints the change that pins the new versions; apply it as printed and confirm it in your terminal. For B, draft the replacement with a new id and follow "Replacing a judgment" in [Appendix B of the User Manual](../../docs/user-manual.en.md#appendix-b-replacing-a-judgment-and-confirming-commitment-fields-you-changed), which lists the confirmations it leads to. When your ids differ from these, use the ones your terminal prints. An ethics amendment, an updated preregistration or replaced data works the same way: update the card, and `today` brings back the judgments that rest on it.

## Step 4: Look at the vault as a page (optional)

```bash
python3 scripts/ros_page.py --root personal_vault
```

**What you should see.** It prints the path of one HTML file, by default `page.html` in the vault's runtime folder. Open it in a browser: it groups your commitments as `today` does and lists the judgments settled in the last seven days. It has no script, uses no network and starts no server; opening it starts no session and confirms nothing.

**If it looks different.** The page is written once from the cards as they are; run the command again after you change a card. `--out <file>` writes it somewhere else.

## Step 5: Check that the first run is done

The first run is done when:

- `python3 scripts/ros.py --root personal_vault today` lists one commitment of your own and none of the fictional ones;
- its card exists at `source_path` with a source boundary, and `ros rules --check` reports `0 problems`;
- the commitment list holds one judgment of yours, confirmed in your own terminal; without one, a source change brings nothing back;
- `git status` shows no change caused by your material. `personal_vault/` is git-ignored, so it does not appear there at all.

### What stays out of a public clone

- Real material goes only into `personal_vault/`. Never push a clone that contains it to a public remote.
- Read only the files and public links the user supplied; do not bypass login, paywalls, robots restrictions or other access controls.
- Keep private, submitted, unpublished or unknown-boundary material `local_only`.
- Keep phone numbers, home addresses, identifiers, signatures and unrelated CV details out of cards.
- Treat coauthorship as a coauthor candidate only, not as supervision, friendship or future collaboration.
- Keep every generated interpretation a candidate until the user confirms it.
- Keep the first run to one project, one or two sources and one judgment; leave the profile, more papers, coauthors, bulk imports, task extensions and deeper reading until one loop has worked.

## Only after the first run

Use these as optional references:

- [Card maturity rubric](onboarding-card-maturity-rubric.md);
- [Person card levels](onboarding-person-card-levels.md);
- [Paper card levels](onboarding-paper-card-levels.md);
- [Collaborator candidate example](onboarding-collaborator-card-levels.md);
- [Talk card example](onboarding-talk-card-levels.md);
- [Plan card example](onboarding-plan-card-levels.md);
- installing an example task extension (`python3 scripts/manage_extensions.py list`, then `install <id>`) and system maintenance.

These are advanced references, not onboarding prerequisites.
