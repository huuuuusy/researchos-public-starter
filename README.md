<p align="right">
  <strong>English</strong> | <a href="README.zh.md">中文</a>
</p>

# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/researchos-mark-dark.svg"><img src="docs/assets/brand/researchos-mark.svg" alt="" width="56" align="absmiddle"></picture> ReSearchOS

**Keep research judgments and their evidence across AI sessions, and revisit them when recorded sources change.**

ReSearchOS is a folder of plain Markdown files on your own computer, plus a few commands. As you work with AI assistants across many sessions, it keeps each research judgment you reach together with the sources it rests on and where it holds. When a recorded source has changed, the next command you run hands the judgments that depend on it back to you, and you decide whether to keep, narrow or leave them open. It is for individual researchers who carry judgments over months.

![A fictional example: a paper is corrected, the judgment that rests on it is handed back, and the researcher keeps one part, narrows another and leaves a question open.](docs/figures/readme/keep-update-hold-en.gif)

[Get started](#get-started) · [User Manual](docs/user-manual.en.md) · [Technical report](docs/technical-report.en.md)

## The problem

Three weeks ago you read a paper and concluded that method A beats method B. Which experiments that rests on, when it holds, what is still untested and what you planned next are scattered across chat histories. Then the paper is corrected, and you no longer remember which of your conclusions used it. Meanwhile an AI assistant may have written an unsupported claim straight into your notes.

What is missing is a record of why you believed each conclusion and when it needs another look. ReSearchOS keeps that record in files you own, so it does not depend on any one assistant or chat history.

AI can help you form, check and carry out judgments; only you decide which ones you will answer for. [Why it is designed this way](#why-it-is-designed-this-way) gives the principles behind that.

## Get started

You do not need to code. You need an AI assistant that can run commands on your computer, such as the Code tab of the Claude desktop app or OpenAI's Codex, and Python 3.10 or newer on macOS or Linux; nothing else needs installing. Windows needs WSL, which is harder, so a Mac is the easier start. [What you need](docs/user-manual.en.md#before-you-start-what-you-need) in the User Manual covers plans, regions and installing Python.

Before you add real material: the command-line tools work on local files and do not use the network, but your assistant sends what it reads to its provider. Keep confidential or restricted material, such as participant data, manuscripts you are reviewing and others' unpublished work, out of the folder and away from the assistant, and follow your institution's rules. Your cards go in `personal_vault/`, which Git ignores; that keeps them out of ordinary commits, but it is neither a security boundary nor a backup. See [Where your material goes](docs/user-manual.en.md#where-your-material-goes) and [What to keep away from the assistant](docs/user-manual.en.md#what-to-keep-away-from-the-assistant).

**With your AI assistant.** Open it and send one sentence:

```text
Set up ReSearchOS for me from https://github.com/huuuuusy/researchos-public-starter and walk me through the First Run section of its AGENTS.md, one step at a time. I do not code, so tell me in plain words what each step does.
```

The assistant downloads the repository and shows you on a fictional example what it does. Then it asks for one current project, the one or two sources your view of it rests on, and what you currently believe about it, and from these sets up your own vault, showing you the cards before it writes them into the Git-ignored folder. If git is not installed, it can download the ZIP from the same page instead. Your profile, more papers and your collaborators can come later, once that first loop has worked. If you have already downloaded the repository, open the folder in Codex or Claude Code and say: “Walk me through the First Run in AGENTS.md.” With only a browser chat and no terminal, [Without a terminal](docs/user-manual.en.md#without-a-terminal-a-browser-chat) says what still works.

You can also skip the setup and simply ask the assistant to help with a piece of research using your own materials; it writes no cards unless you agree.

**By yourself.** Run the demo on fictional data. It works on a temporary copy and changes nothing:

```bash
python3 scripts/ros_demo.py
```

**You already have a vault.** Continue in it; nothing needs setting up again, and initialization refuses to overwrite it. `--root` is the folder that holds `06_active_context/research-portfolio.md`, wherever it is on your computer. `today` says what waits for you, and `context` fetches one commitment by ID. Replace `thesis-ch2` with an ID from your portfolio.

```bash
python3 scripts/ros.py --root personal_vault today
```

```bash
python3 scripts/ros.py --root personal_vault context commitment:thesis-ch2
```

To pass work to someone else, see [Handing work to someone else and getting it back](docs/user-manual.en.md#handing-work-to-someone-else-and-getting-it-back).

**You are starting a new vault.** Run the command below, then replace the two fictional commitments in `personal_vault/06_active_context/research-portfolio.md` with one of your own before running `today`. Demo records and the fictional judgment are left out.

```bash
python3 scripts/ros_demo.py --init personal_vault
```

Optional demo (requires Git and keeps its temporary directory). To see where this leads, draw four months of a fictional study as a map you can click through ([what it shows](docs/user-manual.en.md#seeing-the-whole-as-a-map)):

```bash
python3 scripts/ros_demo.py --map
```

The [first-run guide](08_exports/public_starter/onboarding-step-by-step.md) says what you should see at each step. Walking through the demo session by hand, one command at a time ([User Manual, Section 3](docs/user-manual.en.md#3-step-3-the-first-source-change)), is optional. [Example cards](examples/starter-cards/en/README.md) show each kind of card filled in, and [`09_templates/basic/`](09_templates/basic/README.md) has the blank skeletons.

## How it works

1. **Your research lives in cards.** Paper, project and collaborator cards are ordinary Markdown files. Each judgment records what it rests on (which file, which version) and where it applies.
2. **`today` notices a changed source.** It lists what needs your decision. If a source card has changed, for example because you replaced a paper's card with one for its corrected version, it marks the judgments that depend on it for recheck. It reads the cards, not the PDFs: a changed PDF goes unnoticed until you update its card.
3. **The assistant's output starts as a candidate.** When the assistant works in this folder, it fetches just the cards the task needs with `context`, does the work, and registers what you want to keep as a judgment as a candidate with `propose`.
4. **You decide.** You keep or refuse each candidate. In your own vault `admit` shows the exact text, writes it once you say yes, and prints the line that undoes it; the demo only prints the change. `close` ends the session by listing what changed and what is still open.

![One scheduler session on the fictional demo, condensed from what python3 scripts/ros_demo.py prints.](docs/figures/readme/session-en.gif)

In this session a source card changes and the judgment that depends on it is flagged for recheck. The researcher reconfirms it, the output shows that as a planned change without admitting it, and at close the recheck is still pending. Where the output says `ros …`, it means `python3 scripts/ros.py --root <folder> …`, with the folder that holds the cards. A few words in the output have a narrow sense, such as candidate, admission and item; [Words you will meet](docs/user-manual.en.md#words-you-will-meet) explains each in one line.

To hand a task to another assistant, `run` writes a task packet you can paste there and `collect` brings its answer back, again as a candidate. `rules --check` checks the commitment list (`06_active_context/research-portfolio.md`), which holds each project's one current next step. `ros` has 14 subcommands in all; [Appendix A of the User Manual](docs/user-manual.en.md#what-ros-writes-in-this-repository) lists what each does. You can also skip `ros` and open the folder in a file-aware assistant with one goal and one source; [Section 4 of the User Manual](docs/user-manual.en.md#one-loop-in-your-agent-client) gives the prompt.

## Why it is designed this way

An assistant can write a conclusion in seconds, but it still takes someone who has read the source to know whether it holds. So research has to be broken into pieces small enough to judge, and each kept with its conditions, so that you can pick the work up again. ReSearchOS records what a conclusion rests on, whether it is still a proposal and whether you have accepted it. It cannot tell whether you thought it through; what it can do is bring the conclusion back to you when its source changes.

![The design philosophy of ReSearchOS: one judgment over a few weeks in a fictional example, and the loop, the four principles and the retirement rule that keep it going.](docs/figures/architecture/researchos-r18-philosophy-en.png)

One rule governs the rest: only you decide which judgments you will answer for over the long term. Four principles put it into practice:

- **Human judgment.** Whatever a machine produces is a candidate until you accept it.
- **Conditional composition.** A later step starts only when the actual result of the earlier one establishes its premise; not knowing does not count as yes.
- **Records across tools.** The records are local, readable files. Models and clients can be replaced, and the records do not go with them.
- **Correctable accumulation.** A correction narrows only what it affects, and history is kept.

The system is held to a rule of its own: where a simpler practice works as well, the part it replaces should retire.

This first stage meets the principles only in part. A changed source brings back the whole judgment, and you do the narrowing; a premise that is not established produces a note, not a stop; a judgment written straight into a card is listed for you to confirm, not blocked. [Section 2 of the technical report](docs/technical-report.en.md#2-design-philosophy) gives the reasoning, and [Appendix B.3](docs/technical-report.en.md#b3-what-the-first-stage-does-not-do) the full list of gaps.

## What this release does and does not do

ReSearchOS is a local-primary system for continuously maintaining research state. This first stage covers one researcher's own Markdown cards, with decisions made at your own terminal; the data that ships with it is fictional. In your own vault `ros` writes a judgment only after you accept it, and a write can be undone until that file changes again; the demo vault stays as it is and only shows the change, which the documentation calls copy fallback. `ros` never calls a model for you; starting one belongs to the prototype described in the [technical report](docs/technical-report.en.md) ([Supplementary Note 2](docs/technical-report-supplement.en.md#supplementary-note-2-session-operations-and-implementation-mappings)). [Appendix A](docs/user-manual.en.md#what-ros-writes-in-this-repository) lists what `ros` writes and where.

It is not a hosted service, it does not do research for you, and it is not a complete personal knowledge base. This stage does not include working in a team, dependencies as fine as a single argument, or noticing a change while no command is running. There is no web Dashboard or plugin system; `ros` and your assistant are the only way in, and task extensions under `config/extensions/` are the only extension point. So far only the author has used it over months, and whether it helps has not been compared with simpler practice. [Supplementary Note 6](docs/technical-report-supplement.en.md) has the full list.

## What is in the folder

- `scripts/`, `config/` and `evals/` are the command-line tools, runtime configuration and tests.
- `examples/scheduler-demo/` and `08_exports/public_starter/` hold the fictional demos and the first-run guide.
- `00_identity/` to `06_active_context/` are the layers of a vault (identity, knowledge, decisions, cognition, people, workflows, current state). Here they hold layer notes and method notes that are safe to publish; your own `personal_vault/` uses the same layout.
- `skills/` holds four general skills an assistant can follow: blind review, model handoff, skill retrospective and cross-discipline collaboration; [Skills](docs/skills.en.md) shows how they fit with the rest.
- `07_archive/` keeps history that is safe to publish, `09_templates/` the card templates and data formats, `corpus/` stays empty because raw material is never committed, and `distilled/` holds short method summaries.

## Where to read next

The [documentation index](docs/README.md) lists the guides in the order a newcomer needs them. [AGENTS.md](AGENTS.md) tells a file-aware assistant how to work here. The technical report ([English source](docs/technical-report.en.md) · [English PDF](docs/technical-report.en.pdf) · [Chinese PDF](docs/technical-report.zh.pdf)) describes the downloadable V1.9 and the author's private prototype, and says where the two differ. It has Sections 1–9 and Appendices A–B, with [Supplementary Notes 1–7](docs/technical-report-supplement.en.md) supplied separately; it has not been peer reviewed, and its claims are not a checklist of what this repository can do.

## Status

This checkout is [V1.9.1-rc.1](docs/releases/v1.9.1.md). The previous stable version was released as `v1.9.0` on 2026-12-24 (see the [V1.9 release notes](docs/releases/v1.9.0.md) and the [changelog](CHANGELOG.md)). The 1.x series is the first stage of ReSearchOS: one researcher, local files, decisions at the terminal.

## How to cite

The technical report and this repository are archived together on Zenodo, in one record that Zenodo lists as software under the title "ReSearchOS Public Starter". Please cite them with the DOI [10.5281/zenodo.23769799](https://doi.org/10.5281/zenodo.23769799), which always resolves to the latest archived version; the Zenodo record lists the DOI of each version.

> Hu, S. (2026). *ReSearchOS: Maintaining the Continuity of Research Judgment* (Technical report). Zenodo. https://doi.org/10.5281/zenodo.23769799

```bibtex
@misc{hu2026researchos,
  author       = {Hu, Shiyu},
  title        = {{ReSearchOS}: Maintaining the Continuity of Research Judgment},
  howpublished = {Technical report (not peer reviewed), Zenodo},
  year         = {2026},
  doi          = {10.5281/zenodo.23769799},
  url          = {https://github.com/huuuuusy/researchos-public-starter}
}
```

The "Cite this repository" button on the GitHub page gives this reference, in its own APA and BibTeX form, from [CITATION.cff](CITATION.cff).

## License

ReSearchOS Public Starter is source-available for personal learning, personal research, academic research, teaching, non-commercial evaluation, and non-commercial academic redistribution or derivative development. It is not released under an OSI-approved open-source license. Any use outside that scope, including commercial use of any kind, requires prior written permission; see [LICENSE.md](LICENSE.md) for the full terms and [COMMERCIAL_USE.md](docs/reference/COMMERCIAL_USE.md). Contribution, support and security routes are in [CONTRIBUTING.md](CONTRIBUTING.md), [SUPPORT.md](SUPPORT.md) and [SECURITY.md](SECURITY.md). The name refers only to this project, which is not affiliated with other projects, products or companies that use the same or a similar name.

Created and maintained by [Shiyu Hu](https://huuuuusy.github.io/).
