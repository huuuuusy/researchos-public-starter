<p align="right">
  <strong>English</strong> | <a href="user-manual.zh.md">中文</a>
</p>

# ReSearchOS User Manual

This manual follows the order in which you get started, in five steps: see what this repository is, build your own vault, live through a first source change, let the vault grow, and then add your working style, maturity labels and the vault check. It works like a tutorial that walks you through once: each step says what you will use, what to do, what you should see and what you can do afterwards, and every command can be copied as a whole line. Section 6 collects the uses that sit outside this main line, including a browser-only setup, a judgment that rests on another and picking up after an interruption; the appendices are reference material. For the shortest route, follow the [first-run guide](../08_exports/public_starter/onboarding-step-by-step.md), which takes you from running the demo to seeing one source change in your own vault; this manual is the reference behind it. The [System Reference](system-reference.en.md) defines states, governance boundaries, architecture, code owners and directories. The [Governance and Extension Guide](governance-guide.en.md) covers publication, customization, task extensions, contribution and the license.

This is the first stage of ReSearchOS: one person, files on your own computer, decisions made at your own terminal. What the first stage includes and does not include is set out in one place in this manual, [Appendix D](#appendix-d-what-the-first-stage-covers), and again in the [README](../README.md#what-this-release-does-and-does-not-do), with the full list in Supplementary Note 6 of the technical report.

## 1. Step 1: What this repository is

ReSearchOS Public Starter is the public starter edition of ReSearchOS: a small, file-based tool for individual researchers. Your research is recorded in cards, and a card is an ordinary file on your computer; the examples that ship with it are all fictional. It does one thing: it keeps the judgments you have made usable after you change tools, change projects or come back weeks later. Day to day you use it inside an AI assistant such as Claude Code or Codex, or another command-line tool that can read and write local files; this is the primary execution route, and it is complete on its own: you state one goal, provide the minimum source, receive an answer or artifact, and any durable change waits for your approval and a check. The first loop needs no extension, model setting or knowledge of the whole repository.

The work is divided like this. You choose the question and judge what the evidence supports. Models and tools do parts of the work within a stated scope. ReSearchOS remembers which source each result came from, whether you accepted it, what is still undecided and what comes next; when a source changes, the judgments that depend on it come back for you to recheck. It is not a hosted service, it does not do research by itself, it is not a complete personal knowledge base or a question-answering tool that works without evidence, and it is not a product that covers everything; while the vault is empty, it will not understand a research domain for you. Literature search, running experiments and general agent runtimes belong to specialized tools; [Related Research Tools](reference/RELATED_RESEARCH_TOOLS.md) describes the adjacent tools and why ReSearchOS covers only this small part.

This step builds nothing. You watch one demo: within five minutes you see how a judgment comes back to the researcher after the source it rests on has changed.

### What you will use in this step

Besides Python 3.10 or newer, you install nothing else: no package, API key, database, Node.js, server or cloud account. Automated tests (CI) run on Python 3.10 and 3.13. Get the repository through Git, GitHub Desktop or GitHub's **Download ZIP**, open a terminal in the folder, and use `python3`. macOS and Linux are supported; on Windows, run it inside WSL (Windows Subsystem for Linux), because the file locks it relies on are not available in native Windows Python. Keep real, sensitive or unpublished material out of the tracked files; Step 2 explains where it goes.

### Do it

1. Check the Python version, which should be 3.10 or newer:

   ```bash
   python3 --version
   ```

2. Run the demo. It runs on a temporary copy of a fictional demo vault and changes no file in the repository you downloaded:

   ```bash
   python3 scripts/ros_demo.py
   ```

### What you should see

The output has six numbered steps, each starting with `━━`, and ends with a short "What next". In the first two steps the researcher confirms a judgment that the demo vault already holds. In step 3 the source card that this judgment rests on changes, and `today` flags the judgment for recheck with three options:

```text
━━ 3. A source changes (the benchmark protocol is revised); ros today flags the judgment that depends on it
…
    · [b5d4e33c7c] The basis of judgment "Compare A and B under occlusion first; do not enlarge the dataset yet." changed
        Basis changed: Example Occlusion Benchmark (fictional) (01_knowledge/papers/example-benchmark.md)
        A Still holds after re-checking: pin the new versions and reconfirm → ros admit --reconfirm j-occlusion-scope
        B Judgment needs revising: write a new judgment block → ros propose judgment --file <draft> --target <card or commitment:id>
        C Keep as is for now → ros decide b5d4e33c7c defer --until <date>
```

In step 5 the researcher asks to reconfirm, which this repository shows as a planned change without admitting it; at the close in step 6 the recheck is still listed as pending. You can stop this step once you can identify the source change, the candidate or plan, the open work and the next action. "No admission receipt yet", "not an admission" and "copy fallback" in the output are expected, not errors; the word list below says what they mean. The demo reconfirms the judgment unchanged; for narrowing one, see [Narrowing a judgment in the demo vault](#narrowing-a-judgment-in-the-demo-vault) in Step 3.

### If it looks different

- **`python3` is not found, or the script reports a syntax error.** Check that `python3 --version` is 3.10 or newer.
- **It does not run on Windows.** Run it inside WSL; "What you will use in this step" above gives the reason.
- **You want the output in Chinese.** Add `--lang zh-CN`; without it the output is in English.

### Words you will meet

The demo output and these guides use a few words in a narrow sense. For a first run, the line next to each word is all you need, and the output phrases listed here are normal, not errors. The main text of the [technical report](technical-report.en.md) uses plainer names for some of them, given in the second column; the precise definitions are in its Appendix A.1 and [Supplementary Note 5](technical-report-supplement.en.md).

| Word in the commands and guides | In the report | What it means here |
| --- | --- | --- |
| commitment | registered research | A project's one current next step or next judgment. It, not the whole project, is what `today` lists. |
| commitment list | — | The file `06_active_context/research-portfolio.md`: one block per project, holding its current commitment. |
| card | same | A Markdown file with frontmatter about one project, paper, person or other source. Commitments and judgments point to cards as their evidence. |
| research state | same | The question, the evidence, the accepted judgments with their scope, the open conditions and the next step. `ros state` prints them as Q, E, J, B and N. |
| candidate | proposal | A model's output or a draft that has not been accepted yet. |
| admission, admit | acceptance | The researcher accepting a candidate into research state. In your own vault `ros admit` then writes it into the file; in the demo vault it only shows the planned change. |
| judgment block | same | The `> [!judgment]` Markdown block that records one accepted judgment with its basis. |
| item | same | A registered piece of maintenance work, such as rechecking a judgment after its source changed. |
| waiting on your answer, deferred | same | Work waiting on your answer waits for the researcher's answer to one question. Deferred work waits for a trigger, such as a date. |
| receipt | same | The record of what was done and checked. |
| ledger | same | The records `ros` keeps in the vault's `06_active_context/work_state/`: candidates, confirmations, items and sessions. |
| complete, complete_with_held, human_stopped, budget_stopped | same | The four outcomes `close` reports, in this order: everything was dealt with; only things waiting on your answer or deferred are left; you ended the session with things still unfinished; the session's budget ran out. Ending with unfinished work is normal and is not an error. |
| decision boundary | state boundary | Each time you run a `ros` command, the system looks at what has changed since the previous command and decides what to bring to your attention; that moment is a decision boundary. The output calls it "the last ros command". |
| copy fallback, copy-only | only prints the change | How the demo vault works: `ros` prints the change it would make and leaves the file as it is. Your own vault writes what you accept. |
| "No admission receipt yet" | no record of acceptance | The judgment was typed straight into the file without going through an admission, so `today` asks you to confirm it. |
| "Confirmed … after the fact", "not an admission", "not admitted" | confirmed after the fact | The judgment was already in the file and you said yes to it afterwards: `today` stops asking you to confirm it, but this is not an admission and nothing was admitted. |
| `personal_vault/` | — | The git-ignored folder in your clone for your own material. |
| vault | — | The folder of cards and the commitment list that `--root` points to: `personal_vault/` is your own vault, and `examples/scheduler-demo/` is the fictional demo vault. Technical documents also call a vault a research graph, and the demo vault the fixture. |
| public, internal, sensitive, private | — | A card's `sensitivity` label, which decides whether `ros context` packs the card for the assistant: public and internal cards are packed; a sensitive card is packed only after you confirm in your own terminal, and not when the assistant runs the command for you; private and unlabeled cards are never packed. |

### What you can do now

You can say what ReSearchOS takes care of: when a source changes, the judgments that depend on it come back for you to decide. You also recognize the words in the output. In the next step you build your own vault and write your first commitment, your first paper card and your first judgment.

## 2. Step 2: Build your own vault

Step 1 showed a fictional example. This step replaces it with your own: one commitment, the cards it rests on, and one judgment that names its basis. It takes about half an hour to an hour.

Your own material lives in `personal_vault/`, a folder inside the repository you downloaded. Git ignores it, so nothing in it is committed, and both `ros` and the vault check read it. Because it is not in Git, you back it up yourself: a deleted judgment block or card cannot be restored from this repository. [Step 5](#5-step-5-working-style-maturity-and-the-vault-check) shows how. Still, never push a clone that contains real material to a public remote.

### What you will use in this step

- An assistant that can run commands on your computer, such as Claude Code or Codex, or your own terminal. Both routes produce the same vault.
- One project you are working on, and the one or two papers or other sources your view of it rests on.
- One line you do not cross: nothing on the "What to keep away from the assistant" list in [Appendix C](#what-to-keep-away-from-the-assistant) goes into this folder or to the assistant.

### Do it

**Route one: let an assistant lead.** This is the least effort. Send your assistant the one sentence from the README ("With your AI assistant", under "Get started"), and it leads you through the "First Run" section of [`AGENTS.md`](../AGENTS.md) one step at a time: it runs the demo from Step 1, asks for one project and the one or two sources your view of it rests on, and from these drafts one commitment with its project card, a card for each source, and one judgment. Your profile, more papers, collaborator cards, a research identity page and a direction summary come later, once that loop has worked and only if you want them. Before it writes anything it shows you a list of the cards it will create; it writes only after you agree, and only inside `personal_vault/`. A few steps need you to type a command in your own terminal; the assistant gives you the whole line and says why it has to be you.

If you have not decided which route to take, or do not use a terminal yet, let the assistant act as a guide first and copy only the command it gives:

```text
I do not know how to use ReSearchOS Public Starter yet. Act as my guide. Read AGENTS.md only; if the environment already loaded it, do not reread it or scan the repository. Then explain in plain language: 1. what this project is for; 2. which path I should take now; 3. the next file or command; 4. what I should not put into a public repository. Do not write files yet; ask me at most two questions if needed.
```

**Route two: do it yourself.** The six steps below do the same thing as the assistant, with only the minimum set of files.

1. Copy the demo vault:

   ```bash
   python3 scripts/ros_demo.py --init personal_vault
   ```

   It copies the demo vault's commitments, cards and `config/ros.json`, leaves out the records a walk-through from Step 3 left in the demo vault, its sample answer and its fictional judgment, and prints the next steps. It also works when `personal_vault/` already exists and keeps any file already there; it refuses when the folder already has a `06_active_context/research-portfolio.md`.

2. Write your first commitment. Open the commitment list, `personal_vault/06_active_context/research-portfolio.md`, keep the frontmatter and heading at the top, and replace the two fictional commitments with one of your own. A commitment needs a heading, an id, your responsibility and state, one question, one next step, the date you last checked it, and the card it rests on; who is accountable, your role and the project's phase are recorded for you and the assistant, and `ros` does not read them. This is the smallest complete form; change the values to your own and set `last_verified` to today:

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

   The ids and paths are yours to choose, and `source_path` is relative to `personal_vault/`. The values each field accepts are in [Appendix A](#commitment-fields-and-their-values).

3. Create the project card. Delete the two fictional cards under `personal_vault/01_knowledge/` (`projects/occlusion-tracking.md` and `papers/example-benchmark.md`), and start your own from a skeleton at the path that `source_path` names:

   ```bash
   cp 09_templates/basic/project.md personal_vault/01_knowledge/projects/thesis-ch2.md
   ```

   Fill in `title` and give the `# Project name` heading the same name: `ros` shows a card under its frontmatter `title`, or else under its first `#` heading. Each skeleton in `09_templates/basic/` carries the frontmatter, an Agent Summary, the fact and view sections and an evidence boundary, with a short note on where the file goes and what each value means. [examples/starter-cards/en/](../examples/starter-cards/en/README.md) shows every kind of card filled in.

4. Create one paper card. It is the basis of the judgment in the next step, and the card Step 3 works on:

   ```bash
   cp 09_templates/basic/paper.md personal_vault/01_knowledge/papers/split-benchmark.md
   ```

   Fill in the title, authors, venue, the version you read and the main claim, and write only what the source says. The same skeleton fits a questionnaire, an archive catalogue, a dataset's documentation or a protocol. Use `sensitivity: internal` for most cards and `sensitive` for people and for records of what others said; [Step 4](#4-step-4-let-the-vault-grow) explains what the label does.

5. Run the scheduler on your vault, which opens a session:

   ```bash
   python3 scripts/ros.py --root personal_vault today
   ```

   The first run on a new vault lists your commitment under "To decide" and asks you to confirm four fields: `state`, `priority`, `responsibility` and `question`. This is normal: these values are judgments, and they count only once you have confirmed them, whoever typed them into the file. `close` puts the four into one command of the form `ros decide <id> <id> <id> <id> confirm`; run it in your own terminal with `--root personal_vault` added, answer `y` once, and run `today` again.

   `--init` writes the output language given by `--lang` into the vault's `config/ros.json`, English by default; to switch for one command, add `--lang en` or `--lang zh-CN`.

6. Write your first judgment. Without a judgment, `today` has nothing to hand back to you when a source changes. Write your current view into a draft file outside the repository, for example `~/Desktop/judgment-draft.md`, and base it on the card it rests on:

   ```text
   > [!judgment] j-baseline-split
   > Conclusion: Rerun the baseline on the new split before deciding whether to change the method.
   > Basis: 01_knowledge/papers/split-benchmark.md
   ```

   Register the draft. It becomes a candidate, and the command prints the next one. `thesis-ch2` in the command is the commitment id from the example above; use your own:

   ```bash
   python3 scripts/ros.py --root personal_vault propose judgment --file ~/Desktop/judgment-draft.md --target commitment:thesis-ch2
   ```

   ```text
   Registered 1 candidate(s):
     ros admit c-6fc5597d
   ```

   Run the line it gives, with the candidate id your terminal printed:

   ```bash
   python3 scripts/ros.py --root personal_vault admit c-6fc5597d
   ```

   `admit` shows the judgment exactly as it will stand in `research-portfolio.md`, with the version of its basis filled in, and asks once. Answer `y` in your own terminal:

   ```text
   Admit j-baseline-split? [y/N] y
   Admitted j-baseline-split → 06_active_context/research-portfolio.md:26
     receipt canonical-…; undo with: ros admit --rollback canonical-…
   ```

   It writes the judgment block and the `judgments` line under your commitment, and prints the command that undoes the write. If you answer `n`, your refusal is recorded and the file stays as it was.

   Finally close the session:

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

You can leave these alone the first time; they are all still there once the first loop works: task extensions and installing them, system diagrams and the full architecture, maintenance commands and code, mapping every relationship at once, choosing a model or setting up a model service in advance, and importing every paper, project and person at once.

### What you should see

Once the four fields in item 5 are confirmed, `today` lists only your own commitment, under "Today":

```text
Today (from the research portfolio: lead items in mainline and items whose deadline has come, 1 commitment(s))
  ■ Thesis chapter 2
    (nothing to review) next step: Rerun the baseline on the new split
```

It is there because it is a lead commitment in `mainline`; Step 5 says how Today is decided. After you accept the judgment, `today` still says "nothing to review", and `close` lists the judgment as "admitted in this session" and reports `Outcome: done (complete); 0 to do and 0 waiting or deferred at close`.

If your assistant ran `admit` after you agreed in the chat, the judgment is written too, but the card says it was relayed and is waiting for you, and `today` keeps a line about it. Make it your own by running this in your terminal and answering `y`:

```bash
python3 scripts/ros.py --root personal_vault admit --confirm j-baseline-split
```

```text
Confirmed j-baseline-split (06_active_context/research-portfolio.md:26). An assistant had relayed it; the card now carries your own confirmation
```

### If it looks different

- **`--init` says the commitment list already exists** (`research-portfolio.md already exists; --init only starts a folder that has no commitment list yet`). You started a vault earlier: edit that one, or move it aside and start again.
- **`today` shows "Commitment list problems".** Each line names the field and the values it accepts, for example `state "active" is not a valid value (mainline, waiting, queued, conditional, closed, paused)`; when the card is not at the path you wrote, the line says `source_path … does not exist in this folder`. Fix the commitment list accordingly; the commitment does not silently drop out of the checks. `python3 scripts/ros.py --root personal_vault rules --check` reports the same problems, and `0 problems` when everything is in place.
- **The fictional commitments are still there.** If they still appear under "Today" or "To decide", their two blocks are still in the file. If they appear only under "Questions for you", with the note that the judgment an item was about is no longer there, you ran `today` before replacing them and these are records left by the fictional demo: delete `personal_vault/06_active_context/work_state/` and run `today` again. Do this only while you have not confirmed any judgment yet; later this folder also holds your confirmation records.
- **Several extra items say a judgment-class field "is not confirmed yet".** After `today` had read the commitment, you changed its `responsibility`, or the `state`, `priority` or `question` of one you lead, for example to fix a commitment list problem. All of them are confirmed after `close`, as described in [Appendix B](#after-changing-a-commitment-field-by-hand).
- **`admit` printed a change and wrote nothing.** This vault still only prints changes: it was made before V1.9, or copied by hand from the demo vault. Open its `config/ros.json`, change `runtime_scope` to `"personal_vault"`, and run the command again. Your cards and records stay as they are.
- **The assistant says it cannot confirm for you.** `admit --confirm`, `admit --reconfirm` and `decide … confirm` take effect only when you answer at your own terminal; relayed by an assistant, they are only recorded as asserted, and the item stays open.

The [first-run guide](../08_exports/public_starter/onboarding-step-by-step.md) walks through these steps again with the output you should see at each one; [Appendix A](#commitment-fields-and-their-values) of this manual stays the reference for the fields. You do not need to disable the demo data to use your own vault.

### What you can do now

You have your own vault: one commitment, its project card, one paper card, and one judgment that names its basis and that you have confirmed. You also know which things an assistant can do for you and which you do yourself at the terminal. In the next step that paper card changes once, and you see the judgment come back to you.

## 3. Step 3: The first source change

In Step 2 you created a paper card and wrote a judgment that rests on it. This step is about what ReSearchOS is mainly for: later the paper changes, for example the authors publish a correction, a benchmark revises its protocol or an archive corrects its catalogue, and the judgment that depends on it comes back to you, so that you decide whether it still holds.

ReSearchOS does not find out by itself that a paper was corrected. Once you know, you update the paper card, and it takes over from there: it finds every judgment that rests on that card and hands it to you.

### What you will use in this step

- The paper card from Step 2, and a judgment that rests on it.
- A few `ros` commands. `ros` is the session scheduler's command-line client. Every `ros …` that the output prints stands for `python3 scripts/ros.py --root <folder> …` at the terminal, and `--root` goes before the subcommand. Run it from the repository folder; for your own vault the full form is `python3 scripts/ros.py --root personal_vault <command>`. The main line of this step uses three commands, `today`, `admit` and `close`; working with an assistant adds `context`, `run` and `collect`.

The story below comes from the example: the Example Occlusion Benchmark publishes version 2 of its protocol, and the heavy-occlusion split has been relabelled. When you do this yourself, use your own paper and judgment instead.

### Do it

1. **Update the paper card.** Open the card under `personal_vault/01_knowledge/papers/`, change `version` in its frontmatter to the new version, and say what changed in the section "What the source says":

   ```text
   version: Protocol version 2
   …
   - Protocol version 2: the heavy-occlusion split was relabelled; the threshold moved from 60% to 70%.
   ```

   Also set `updated` in the frontmatter to today. This is a fact-class change: you or your assistant can make it, and it needs no confirmation. Any change to the card's content triggers the recheck, even a change to `updated` alone.

2. **Run `today`.**

   ```bash
   python3 scripts/ros.py --root personal_vault today
   ```

   Under "To decide" it lists the judgment that depends on this card, says which card changed and gives three options. In the example vault the output looks like this; your judgment id and item id will differ, so replace `j-occlusion-scope` and `b5d4e33c7c` in the commands below with the ones your `today` prints:

   ```text
   To decide (1 group(s): a lead item in mainline with no next step or an overdue verification, a judgment item waiting on you, or a written date that has come)
     ■ Occlusion Transfer Paper  [judgment waiting]
       · [b5d4e33c7c] The basis of judgment "Compare A and B under occlusion first; do not enlarge the dataset yet." changed
           Basis changed: Example Occlusion Benchmark (fictional) (01_knowledge/papers/example-benchmark.md)
           A Still holds after re-checking: pin the new versions and reconfirm → ros admit --reconfirm j-occlusion-scope
           B Judgment needs revising: write a new judgment block → ros propose judgment --file <draft> --target <card or commitment:id>
           C Keep as is for now → ros decide b5d4e33c7c defer --until <date>
   ```

3. **Choose one.** Read the change to the paper again, then the judgment. Whether it still holds is your call; the system cannot tell. If you are unsure, you can ask your assistant to read the paper card and the judgment together and say what it thinks, but the decision is yours.

   - **A, it still holds.** Before choosing it, say what changed and why that leaves this conclusion untouched; if you cannot, choose B. Reconfirming unchanged only refreshes the versions in the basis and the confirmation date, and the record will not show whether you thought it through again. Run the line it gives:

     ```bash
     python3 scripts/ros.py --root personal_vault admit --reconfirm j-occlusion-scope
     ```

     Answer `y` in your own terminal, and it pins the new versions in the basis and the date of your confirmation; the conclusion stays word for word. The reply carries a receipt and the command that undoes the write.

     This step is yours to do at the terminal. Whether the judgment holds is your decision; when an assistant runs the command for you, it is only recorded as asserted, nothing is written, and the recheck stays open.

   - **B, it must change.** For example, after the revision you think the comparison should start with moderate occlusion only. To practise first, see [Narrowing a judgment in the demo vault](#narrowing-a-judgment-in-the-demo-vault) below; in your own vault, follow the steps in [Appendix B, "Replacing a judgment"](#appendix-b-replacing-a-judgment-and-confirming-commitment-fields-you-changed): write a new judgment that says which one it changes, accept it, then keep the old one as history. You can write the new judgment yourself or ask an assistant to draft it, as described under "Asking an assistant to draft: context, run, collect" below.

   - **C, decide later.** For example, you want to wait until the protocol text is final:

     ```bash
     python3 scripts/ros.py --root personal_vault decide b5d4e33c7c defer --until 2027-06-30
     ```

     It asks one question, and you answer `y`; the recheck is then no longer listed under "To decide" (the closing line of `today` still counts it), and after that date it appears in `today` again. This step is also yours to do at the terminal: when an assistant runs it for you, it asks nothing, prints "Not in effect" and records the call only as asserted, `today` and `close` keep listing the recheck as work to do, and it gives the line for you to run in your own terminal.

4. **Run `close` to end the session.**

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

### What you should see

After choosing A, run `today` once more: under the commitment it says "nothing to review", followed by its next step. Under "Judgment-class changes in this session", `close` records one line: the judgment was modified, "admitted in this session".

If you type a judgment into the file yourself instead of using `admit`, `today` asks you to confirm it, and the record says "confirmed after the fact, not an admission". That is no error: it only says the text was in the file before you confirmed it.

If you chose C, `close` lists the recheck on its own line, marked "deferred until" that date; until then it no longer appears under the commitment in `today`, and a further change to the card it rests on does not bring it back early. If the judgment's own card goes missing for a while, for example during a sync, the date holds on return only if the vault can match the host card, judgment and evidence to the last recorded state. Missing identity information in older records triggers another review.

The first line of `close` is the outcome of the session. When something is still unfinished it says "ended by you with work still open (human_stopped)" and lists each item; ending with work open is normal, and the next `today` lists it again.

### If it looks different

- **The judgment did not come back.** Check whether the "Basis" line of the judgment block names the path of this paper card. If the basis names only the commitment, `commitment:<id>`, and not the card, the system cannot know that the judgment rests on it.
- **`admit` says the write was refused** (`write refused by the staging owner`). The file changed after `admit` showed you the text, for example in another window. Nothing was written; run the command again.
- **There is an extra "not verified for … days" or "changed after verification".** Both come from the date rather than from the card you edited. Once a commitment's `last_verified` is older than its `stale_after_days`, `today` flags it as not recently verified: check it and set `last_verified` to today, which is a fact-class change. On a fresh clone the first `today` may also report a source as "changed after verification", because the check compares the file's modification time, which the clone has just set, with the commitment's `last_verified` date. `ros_demo.py` pins its date, so the demo in Step 1 shows neither.
- **`today` lists nothing.** Check that `--root personal_vault` comes before the subcommand. Without `--root`, `ros` reads this repository itself as the vault, and it has no commitments.
- **`close` says no session is open today.** Once a session has closed, it does not close again: run `today` to open a new session, then `close`.
- **Some other message.** Run `python3 scripts/ros.py --root personal_vault rules --check`; it says for each problem which field it is in and which values the field accepts.

### How it knows

The "Basis" line of a judgment records a version after each card path, for example `example-benchmark.md@4088b7e7` (the full version is a 64-character hash; a card may hold all of it or its first 8 characters, and both work). The version is computed from the card's content, so it changes whenever the content changes. Each `today` compares the versions recorded in the basis with the cards' current versions and hands the judgment back to you when they differ. So keep the card accurate: write on the card whatever the paper changed. The clearer the card, the less work your recheck takes. When several judgments come back at once, `ros recheck` groups them by the card that changed and shows the lines that changed since the recorded version, when ReSearchOS kept that text or the vault's Git history has it.

For the same reason, base a judgment on the cards it rests on, not on its commitment: the commitment's version follows its question, state, priority, responsibility and the like, and leaves out its dates, current stage and next step. A judgment based on it would come back when you edit one of the former and stay silent when its evidence, or a date it depends on, changes. If it depends on a date or a next step, write that in a section of a card and base the judgment on the section. If a judgment rests on one section of a card that you keep editing, write the basis in the draft as `card.md#Heading`: `admit` fills in that section's version as it does for a whole card, and edits elsewhere in the card no longer bring the judgment back. For a judgment you already have, write the new block as in Appendix B.

### Asking an assistant to draft: context, run, collect

You run the three commands above yourself. When you want an assistant to read the material and draft a judgment, three more commands bring that into the same session, which makes six for one round from `today` to `close`: `today`, `context`, `run`, `collect`, `admit` and `close`. The demo vault ships with a sample answer, so you can walk through this round without an assistant. The commands below all run on the demo vault `examples/scheduler-demo/`; in your own vault, replace `--root` with `personal_vault`, and the commitment id and answer file with your own.

1. Open a session, then fetch the context of the commitment:

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo today
   python3 scripts/ros.py --root examples/scheduler-demo context commitment:occlusion-paper
   ```

   `today` opens a session and lists what needs a decision. `context` prints the commitment, the cards it rests on and its existing judgment, with `[delivered 4; excluded 0]` as its second-to-last line and the receipt of this delivery, `[context receipt ctx:…]`, as its last; an assistant working in the same folder as you fetches material with this command.

2. Write the drafting task as a task packet:

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo run judgment --target commitment:occlusion-paper --executor copy_packet
   ```

   `run` first asks whether internal material may go into the packet; answer `y`, or the packet carries none and an answer cannot be checked against it. It then writes the task packet under the vault's git-ignored `06_active_context/work_state/ros/packets/`, and prints a run id of the form `ros-run-…` with the `collect` command for it:

   ```text
   Task packet written to …/06_active_context/work_state/ros/packets/ros-run-b503d1e3ad91.md (run ros-run-b503d1e3ad91). Hand it to your AI assistant; when the answer comes back run ros collect ros-run-b503d1e3ad91 --file <answer file>
   ```

3. Bring the answer back. Normally you give the packet to your assistant and save its reply in a file; here you use the sample answer that ships with the demo vault. The id below is an example, so type the one your `run` printed in its place:

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo collect ros-run-b503d1e3ad91 --file examples/scheduler-demo/sample-answer.md
   ```

   ```text
   Run ros-run-b503d1e3ad91 returned 1 candidate(s), not yet admitted:
     ros admit c-ef5dd875
   ```

   `collect` reads the answer back as a candidate and prints its id, of the form `c-…`, with the `admit` command. A basis written without a version is checked against the version the packet carried: if the card has changed since, or was not in the packet, `collect` refuses the draft and the run stays open for another answer.

4. See what the candidate would change, then close. Again, use the candidate id your terminal printed:

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo admit c-ef5dd875
   python3 scripts/ros.py --root examples/scheduler-demo close
   ```

   `admit` prints the change it would make to `06_active_context/research-portfolio.md` and writes nothing. The demo vault keeps its files as they are, so you can stop here. `close` then ends the session and lists the candidate as still undecided:

   ```text
   Candidates returned or proposed since this session started that are neither admitted nor declined (nothing written):
     · candidate c-ef5dd875: commitment:occlusion-paper · j-occlusion-gap: The standard-split lead of A over B says nothing yet about heavy occlusion; measure that split before claiming robustnes…
   ```

   In your own vault `admit` asks you and writes the candidate, as in item 6 of Step 2; when it replaces an old judgment, keep the old one as history as described in Appendix B.

Run on today's date, `today` on the demo vault also lists the demo vault's existing judgment as lacking local confirmation and a few reminders that come from the date; "If it looks different" above gives the reason. The records a walk-through leaves are in the git-ignored `examples/scheduler-demo/06_active_context/work_state/` and do not affect tracked files.

### Narrowing a judgment in the demo vault

The demo in Step 1 reconfirms the judgment unchanged. After a correction, often only part of a conclusion still stands; then choose B and write a narrower judgment. This example runs on a copy of the demo vault and touches neither your vault nor the repository's files.

Copy the demo vault, let the copy write, record the correction in the paper card and run `today`. The second line changes the one setting that keeps the demo vault print-only:

```bash
cp -R examples/scheduler-demo ~/ros-narrow
perl -pi -e 's/public_starter/personal_vault/' ~/ros-narrow/config/ros.json
printf '\nVersion 2 of the protocol: the heavy-occlusion split was relabelled and its old labels are withdrawn; light and moderate are unchanged.\n' >> ~/ros-narrow/01_knowledge/papers/example-benchmark.md
python3 scripts/ros.py --root ~/ros-narrow today
```

"To decide" now holds this item; the other confirmation requests and date reminders listed with it have nothing to do with this example:

```text
    · [b5d4e33c7c] The basis of judgment "Compare A and B under occlusion first; do not enlarge the dataset yet." changed
        Basis changed: Example Occlusion Benchmark (fictional) (01_knowledge/papers/example-benchmark.md)
        A Still holds after re-checking: pin the new versions and reconfirm → ros admit --reconfirm j-occlusion-scope
        B Judgment needs revising: write a new judgment block → ros propose judgment --file <draft> --target <card or commitment:id>
        C Keep as is for now → ros decide b5d4e33c7c defer --until <date>
```

The change touches only heavy occlusion, so the conclusion narrows to light and moderate. Write the new judgment as a draft, say on a `Changes` line which judgment it replaces and why, and register it:

```bash
cat > ~/ros-narrow/draft.md <<'EOF'
> [!judgment] j-occlusion-scope-v2
> Conclusion: Compare A and B under light and moderate occlusion first; do not enlarge the dataset yet.
> Basis: 01_knowledge/projects/occlusion-tracking.md · 01_knowledge/papers/example-benchmark.md
> Conditions: No new external data this quarter; heavy occlusion waits until the new labels have been checked
> Changes: j-occlusion-scope · all · the heavy-occlusion split was relabelled, so it leaves the comparison for now
EOF
python3 scripts/ros.py --root ~/ros-narrow propose judgment --file ~/ros-narrow/draft.md --target commitment:occlusion-paper
```

```text
Registered 1 candidate(s):
  ros admit c-d43d1cc6
```

Run `python3 scripts/ros.py --root ~/ros-narrow admit <candidate id>` in your own terminal. It shows the new judgment as it will be written, with the conclusion it changes, "Compare A and B under occlusion first; do not enlarge the dataset yet.", below it, and writes it once you answer `y`. The next `today` says that the old one has been replaced:

```text
1 judgment(s) said to be replaced whole and still read as current (j-occlusion-scope, replaced by j-occlusion-scope-v2): to keep one only as history, run ros admit --history <earlier judgment id> in your own terminal, e.g. ros admit --history j-occlusion-scope
```

Run the `admit --history j-occlusion-scope` it names and answer `y`, and the old judgment stays on the card as history and is no longer rechecked. The two judgments then show what changed in the source and how far the conclusion was narrowed. Delete `~/ros-narrow` when you are done.

### What you can do now

When a paper, a protocol or other material changes, you update the card, see the judgments that depend on it come back, and choose to keep, change or defer each one; when you need to, you also have an assistant draft a judgment and then decide whether to keep it. This is what ReSearchOS does every day. In the next step you record more papers, people and meetings in the vault and write a summary for this direction, so that the assistant knows which cards to read for which task.

## 4. Step 4: Let the vault grow

After the first three steps the vault holds one project, one paper card and one judgment. Over the following week, record what you use day to day, a little at a time: more papers, your collaborators, the meetings you had and the decisions you made. With more cards, which ones the assistant reads each time becomes a question, so this step also adds two summary pages and two commands: `plan_context.py` lists the cards a task should read, and `ros context` hands cards to the assistant.

What a card holds is your or the assistant's reading of the material; writing it down does not make it confirmed long-term memory, and still less a fact that can be made public. Start with one source and one card that says what the source covers, what has been checked and which one fact is still missing, and add project history, talks, decision rationale and other sources only after reviewing that first result. You also do not need a stock of cards before you start: the source you supply becomes the first working card, and you look for more in the vault only when the evidence at hand is not enough.

### What you will use in this step

- The skeletons in `09_templates/basic/`. There is one for each kind of card, with a note at the top on where the file goes and what each value means.
- The filled-in cards in [examples/starter-cards/en/](../examples/starter-cards/en/README.md): one fictional story across a research identity page, a direction summary, project, paper, decision, heuristic, working-style, person and meeting cards, with an explanation of the three layers in a card, maturity and sensitivity.
- Two commands: `python3 scripts/plan_context.py <task> --vault personal_vault` and `python3 scripts/ros.py --root personal_vault context <card path>`.

### Do it

1. **Add cards, a few at a time.** Record what you use; there is no need to import everything at once:

   | Card | Skeleton | Where it goes | `sensitivity` |
   | --- | --- | --- | --- |
   | Paper or other source | `paper.md` | `personal_vault/01_knowledge/papers/` | `internal` |
   | Person | `person.md` | `personal_vault/04_people/collaborators/`; your own profile goes in `personal_vault/00_identity/profile.md` | `sensitive` |
   | Meeting | `meeting.md` | `personal_vault/06_active_context/meetings/`, with a file name that starts with the date | `sensitive` |
   | Decision | `decision.md` | `personal_vault/02_decisions/`, with a file name that starts with the date | `internal` |

   A vault made by `--init` has only `01_knowledge/` and `06_active_context/`; create any other folder first when it does not exist, for example `mkdir -p personal_vault/04_people/collaborators personal_vault/02_decisions`. To record a meeting:

   ```bash
   mkdir -p personal_vault/06_active_context/meetings
   cp 09_templates/basic/meeting.md personal_vault/06_active_context/meetings/2026-11-12-benchmark-sync.md
   ```

   Each card carries a sensitivity label of public, internal, sensitive or private. Use `internal` for most cards and `sensitive` for people and for records of what others said; `ros context` never packs a `private` card, so use that label only for cards you do not want handed to the assistant. Inside `personal_vault/`, a short current state goes in `06_active_context/`, source-grounded summaries in `01_knowledge/`, decisions and tradeoffs in `02_decisions/`, people context in `04_people/` and reusable methods in `05_workflows/`; [Where to Put New Materials](reference/WHERE_TO_PUT_NEW_MATERIALS.md) has the full placement table. Raw material stays where it is, outside the repository: a card records the path, which is often enough, and raw files should not be copied into the vault merely to have them there. Nothing from the vault becomes public without a separate review under the [Safe Export Policy](reference/SAFE_EXPORT_POLICY.md). The fuller templates in `09_templates/` (`project-template.md` and the others) add governance sections for later; you do not need them now.

2. **Write two summary pages.** The research identity page is the entry to the whole vault: your research themes, your current main line and your research habits. A direction summary is the entry to one direction: it lists the cards of that direction and has a table saying which card to read for which task:

   ```bash
   mkdir -p personal_vault/00_identity personal_vault/01_knowledge/capsules
   cp 09_templates/basic/research-identity.md personal_vault/00_identity/research-identity.md
   cp 09_templates/basic/capsule.md personal_vault/01_knowledge/capsules/thesis-ch2.md
   ```

   Both pages use `sensitivity: internal`. If an assistant led your first run, both already exist; add another direction summary the same way for each new direction, and when that direction has its own project, add one more commitment to the commitment list in the form shown in Step 2. An assistant reads those first: `plan_context.py` lists them ahead of the task files.

3. **See which cards a task should read.** Replace `<task>` with the task's name, for example `paper_writing`; `python3 scripts/plan_context.py --list` lists them all:

   ```bash
   python3 scripts/plan_context.py paper_writing --vault personal_vault --mode quick
   python3 scripts/plan_context.py paper_writing --vault personal_vault --mode standard
   ```

   It lists for each reading tier which of your own cards the assistant reads. It follows your vault's language, so no `--lang` is needed. What each of the three tiers reads is under "Keep the reading set small" below.

4. **Hand cards to the assistant.** The assistant does not open your card files directly; it runs a command like this one, with the path of your own card:

   ```bash
   python3 scripts/ros.py --root personal_vault context 01_knowledge/papers/split-benchmark.md
   ```

   `ros context` decides by the card's sensitivity label whether to include it: public and internal cards are packed; a sensitive card is packed only after you answer y in your own terminal, and not when the assistant runs the command for you; private and unlabelled cards are never packed.

5. **Do one real piece of work in the assistant.** Give it a goal and a source, as described under "One loop in your agent client" below.

### What you should see

Once the vault has a working-style card, a research identity page and a direction summary, the output of `plan_context.py paper_writing --mode standard` starts like this (example cards; paths inside the vault are printed in full and are shortened here to `personal_vault/…`):

```text
Task: Paper writing (paper_writing)
…
Read tier: standard / 5 files / 35000 tokens

Read now only:
- personal_vault/03_cognition/style/writing.md
- personal_vault/00_identity/research-identity.md
- personal_vault/01_knowledge/capsules/occlusion-tracking-capsule.md
- 05_workflows/research_work/paper-writing.md
- 09_templates/standard-agent-prompts.en.md

Cards the direction summary names (fetch the ones the task needs with ros context):
- personal_vault/01_knowledge/projects/occlusion-tracking.md
- personal_vault/01_knowledge/papers/example-benchmark.md
…
```

Cards you have not written yet are listed under "Not in your vault yet (skipped this time; start from the template when you want it)", each with the skeleton to start from; until a card exists, the assistant skips it.

When the assistant fetches a sensitive card with `ros context`, the output looks like this:

```text
[delivered 0; excluded 1]
  excluded 04_people/collaborators/lin-ke.md: a sensitive card is shown only in the researcher's own terminal. If the task needs it, run the same command in your own terminal and answer y when it asks to show the card there
[context receipt ctx:3395d94f…; egress to session_agent:claude_code]
```

### If it looks different

**When the assistant says a card was excluded.** The assistant fetches cards with `ros context`, whose output has, near its end, a line such as `[delivered 1; excluded 1]`, where "excluded" counts the cards it left out, with one line under it for each of those cards saying why and the context receipt as the last line. An excluded card is usually a sensitive one, such as a person or meeting card: it records other people, so it is not handed to the assistant, and the assistant should not open the file directly instead. If a task really needs it, run `python3 scripts/ros.py --root personal_vault context <card>` in your own terminal, answer `y`, and copy to the assistant only the part the task needs. The shipped commitment list is labeled internal, so a project's question and judgments are packed; a card or commitment list with no label is not packed. Keep in mind that the label decides only what `ros context` packs; it does not stop an assistant from opening a file itself.

### Keep the reading set small

Reading tiers limit both the number of files and the estimated tokens of the first pass:

| Tier | First-pass files | Estimated total tokens | Use when |
| --- | ---: | ---: | --- |
| `Quick` | 1 | about 10k | You have an exact source or a narrow question. |
| `Standard` | up to 5 | about 35k | The task needs one workflow guide and a little project context. |
| `Evidence` | up to 8 named files | about 60k | A formal claim or public output needs checking. |

Start in `Quick`; when you name a specific paper, draft or target path, Quick starts from that file. Standard may add one workflow guide, a project page and a few main cards. Evidence adds only check records, reading notes or originals that answer the checking question at hand. Go up a tier only when you can say which fact or judgment is missing, and when the file or token limit is about to be exceeded, read fewer files and work in batches. This saves tokens and leaves out unrelated content, while the vault itself keeps every card. The reading tier and how hard the assistant thinks are separate: raise the tier when material is missing, and turn up the assistant's thinking (some clients call it reasoning effort) when the reasoning is long or the judgment is hard. Which model to use and how hard it thinks are set in the assistant. Whether the result is an ordinary answer, a file or a candidate change to a card follows from the task, so you do not have to classify it in advance. Plain discussion, reasoning and drafting happen directly in the assistant under the repository instructions and need no handoff.

In your own vault, add `--vault personal_vault` to `python3 scripts/plan_context.py <route> --mode quick` (or `standard`, `evidence`), and it lists for each level which of your own cards the assistant reads. It follows your vault's language, so no `--lang` is needed.

- **Quick reads one card.** For an outward task (such as answering an outside request or checking before an export) the boundary card, otherwise the working-style card for the task, or your research identity page when neither exists.
- **Standard holds at most five files on the first pass.** The research identity page, the working-style card, the direction summary, the task's workflow and any card the route names (such as the boundary card before a proposal). The cards the direction summary names are listed separately; the assistant fetches the ones it needs one by one with `ros context`, and they do not count toward those five.
- **Evidence holds at most eight on the first pass.** On top of standard, paper writing and proposals add two index cards, the outputs index and author roles (listed only when you have them); originals are opened only when named in those cards' evidence boundaries, and only for a stated check.

Cards you have not written yet are named in the list with the skeleton to start from; the assistant skips them until they exist.

### One loop in your agent client

You can also work directly in the assistant without a vault and without the scheduler (the `ros` commands); once you have a vault, the same few steps still apply.

Open the folder in Claude Code, Codex, Gemini CLI or another file-aware assistant. A first run needs four things: a goal, meaning what should be answered, organized or produced now; a source, meaning one file you provide or one explicit public link; a result, which is an answer, an openable artifact or a reviewable diff; and a boundary with a next step, saying what is sourced, what remains a candidate and what happens next.

When there is a concrete task, hand over the source directly:

```text
I have a PDF: [link or local path]. It is [public / submitted / internal / boundary unclear].

Use ReSearchOS to help me understand it and relate it to [my task]. Read AGENTS.md first and only the smallest workflow or target files needed. Return the source boundary, a short reading note, candidate claims, proposed save target, and what needs my confirmation. Do not write durable memory until I approve the candidate and its evidence boundary.
```

The assistant should say what it read and what it intentionally left unread, which route fits, which privacy or export boundary applies, and whether its result is an answer, an artifact or a proposed durable change. A good reading note says what the source says, how you read it, one limitation, what is still missing and the next step, and it keeps what the source supports apart from what has not been tested.

If the ordinary answer is enough, stop there. In any case, once you can say what it rests on, what is still open and what to do next, you can stop. Keep something as a candidate only when it is worth keeping long term and you can name the card it belongs in; approving it and checking it afterwards are still two separate steps. To move on to your own material, follow Step 2, and tell the assistant not to write files until you confirm.

Every round has the same few steps:

```text
one goal + the least source material
  -> the assistant works within the agreed scope, or runs one command
  -> one of three results: an answer, a file it made, or a change waiting for your decision
  -> you check the source, what is still unknown, sensitivity and the actual effect
  -> only after you approve does lasting content change, with a check, a record and a way to undo it
```

Four rules keep the round honest. The assistant's output starts as a candidate. A finished task does not confirm the evidence. The data files programs generate only display things; the Markdown cards are what counts. Private material is not made public without a separate review. The System Reference's [state and authority model](system-reference.en.md#state-and-authority-model) describes the states behind these rules; a source path says where evidence comes from and is never where something is saved.

### What you can do now

Your vault has paper, person, meeting and decision cards, and two summary pages that tell the assistant what to read first. You can look up which cards a task should read, you know which cards are handed to the assistant and which are not, and you can go through one round in the assistant from a goal and a source. Stop after one successful loop: a larger vault helps only when you can say which layer each new file belongs to and where its evidence boundary is. What you record in the next step is no longer material but the way you work.

## 5. Step 5: Working style, maturity and the vault check

After about a month the vault holds enough material, and three things are worth adding. First, record as cards the points on which you keep correcting the assistant, so that next time it works your way. Second, label how far each card has grown. Third, check the vault itself from time to time: whether links are broken and labels are right, how many things you actually have in hand, whether there is a backup, and which commitments `today` puts first.

### What you will use in this step

- The skeletons `style.md`, `heuristic.md`, `boundaries.md` and the others in `09_templates/basic/`.
- Two commands: `python3 scripts/build_public_starter_data.py --personal-vault` (the vault check) and `python3 scripts/query_research_agenda.py` (the agenda query).

### Do it

1. **Write working-style cards.** When a kind of work recurs, add the card for it from `09_templates/basic/`. A working-style card, `personal_vault/03_cognition/style/<task>.md` from `style.md`, records how you do one kind of task, where `<task>` is `writing`, `review`, `proposal`, `figures-talks` or `mentoring`; the assistant reads the matching one first at the quick tier:

   ```bash
   mkdir -p personal_vault/03_cognition/style
   cp 09_templates/basic/style.md personal_vault/03_cognition/style/writing.md
   ```

   Each point gives the rule, why, how to apply it and its source. When you correct the assistant, it records the correction under "Corrections seen once"; when the same correction comes back, it moves it up as a point, each time only after you agree. Before handing over a draft, the assistant checks it against the points that apply ([example](../examples/starter-cards/en/03_cognition/style/writing.md)).

2. **Write heuristic cards.** A heuristic card records one of your research habits: the rule, when to use it and when not to. Start from `heuristic.md` and put it in `personal_vault/03_cognition/heuristics/` (when the folder does not exist, run `mkdir -p personal_vault/03_cognition/heuristics` first). Like a working-style card it describes how you work, so the assistant drafts it, shows it to you and writes it only after you agree.

3. **Add other cards when you need them.** A boundary card, `personal_vault/00_identity/boundaries.md` from `boundaries.md`, says in your words what material is never given to an assistant, what is not said outside, your institution's or journal's rules on AI tools and who approves before something goes out; outward tasks read it first. For papers and proposals the evidence tier also reads two indexes: outputs and use boundary (`outputs-index.md`, in `01_knowledge/papers/`) and author roles (`author-roles.md`, also in `01_knowledge/papers/`), to check that a claim may be made outside and that a stated contribution has a source. The same folder has skeletons for review comments, a grant, an academic message, feedback to a mentee and a mental model (`review.md`, `grant.md`, `message.md`, `feedback.md`, `mental-model.md`); each says in its note where it goes.

4. **Label maturity.** Each kind of card has one field that says how far it has grown: `analysis_state` for paper and talk cards (M1 to M3), `project_maturity` for project cards (I0 to I3), `relationship_maturity` for person cards (R0 to R3) and `group_level` for direction summaries (G0 to G2); heuristic cards use `confidence` and `status`, and working-style cards use `status` only. A card moves up only when it has more sources, links and confirmations, not when it has more words. These labels are optional, and you can leave the defaults from the skeleton: `ros` does not read them; they tell you and the assistant how far a card has grown. [Card Maturity and Enhancement](reference/CARD_MATURITY_AND_ENHANCEMENT.md) explains the M/I/R/G labels and how to turn a card gap into a bounded Work task, once you need it.

5. **Check the vault.** Run this whenever you have edited cards by hand. Before you edit cards to follow its findings, know one thing: when a card is cited by a judgment, even a changed link brings the judgments that depend on it back for a recheck; a deferred one still waits until its date:

   ```bash
   python3 scripts/build_public_starter_data.py --personal-vault
   ```

   It reads only and writes nothing. It checks the repository's `personal_vault/` and, under "Vault check", lists the problems hand-written vaults often have: links to files that do not exist, a wrong `sensitivity` label, an empty Agent Summary, a frontmatter line ending in a `#` comment (which is read as part of the value), a direction summary older than the cards it lists, and an original named in a card's `source` that is not on this computer (a reminder only). The commitment list itself is checked by `ros today` and `ros rules --check`.

6. **See how many things you have in hand.** To ask how many tasks you lead, run:

   ```bash
   python3 scripts/query_research_agenda.py --view lead-active
   ```

   You can also use `lead-all`, `support-active`, `support-all`, `waiting`, `queued`, `conditional`, `paused`, `review`, `unclassified` or `all` for an explicit slice. It reads your commitment list when `personal_vault/06_active_context/research-portfolio.md` exists, and the fictional demo agenda otherwise. A commitment with no `responsibility`, or with a value the query does not know, is put under `unclassified` and is never counted as one you lead. The counts are also not always complete: they are complete only while the list's coverage check is still current and no candidate is left unclassified; when the "Coverage" line of the output says "provisional", they describe registered items only. The output is grouped by time only to order the list; the grouping does not define what is in it.

7. **Back up.** Because `personal_vault/` is not in Git, back it up yourself (copy the folder, or keep it in your own private backup): a deleted judgment block or card cannot be restored from this repository. If you want version control for the vault, keep a private copy of the repository instead, with no public remote, and remove `personal_vault/` from that copy's `.gitignore`. The `personal_vault/` layout is the same either way.

   **Upgrades and recovery.** Stop writers and keep the entire vault, including `06_active_context/work_state/`, together with the matching software revision. Cards or a Git clone alone can omit confirmations, drafts and open items. On a separate copy, check confirmation sources, dependencies and open items with `ros state <commitment-id>` and `ros today`. If a local confirmation is missing, check the original vault before confirming anything again. On a mismatch, stop and restore one complete snapshot. The first checkpoint cannot detect pre-existing mismatches in a legacy ledger.

   Preserve any newer work separately before restoring the old program and its matching vault. Reverting to the v1.9.0 program alone can make a premise relayed by an agent appear settled. Recheck such dependencies manually after rollback.

8. **Decide what Today shows.** `today` derives Today from the commitment list alone: every `lead` commitment in `mainline`, plus any open commitment whose `deadline` (a `YYYY-MM-DD` date) is today or past, ordered by `priority`. `support` commitments in `mainline` fold into one line that `today --all` expands, and "To decide" collects lead commitments with no `next_step` or an overdue `last_verified`, judgments waiting on you, and cards or judgments whose written date has come. To change what shows up, edit `state`, `priority`, `next_step` or `deadline` in the commitment list; what gets done when is always your decision.

### What you should see

With nothing to fix, the vault check prints:

```text
Your vault: 3 card(s) read, 2 of them registered as assets.
Vault check: no problems found.
Nothing was written. Run this again with --write to create any missing vault folders.
```

The agenda query gives the counts first and then the items:

```text
Registered and verified lead active: 1 | Support active: 0 | Waiting: 0 | Queued: 0 | Paused: 0 | Needs review: 1
Coverage: provisional | Registered: 1 | Classified: 1 | Candidates: 0
- [P0] Thesis chapter 2 — Rerun the baseline on the new split
```

### If it looks different

- **The vault check lists problems.** Each one names the card and the place; fix them and run the check again until it says "no problems found". The one about an original that cannot be found is a reminder only.
- **The agenda query says "Coverage: provisional".** The counts then describe registered items only; see item 6 above.

### What you can do now

Besides material, your vault now holds the way you work: working-style and heuristic cards make the assistant follow your habits, and the boundary card keeps what must not leave from leaving. You can check the vault, count what you have in hand, back it up and decide what Today shows. That completes the five steps. Useful long-term memory still needs your own papers, notes, projects, talks, decisions or relationship context with traceable boundaries, added only when it improves the judgment at hand.

## 6. Other ways to use it

This section collects the uses outside the five-step main line. Its parts are independent of each other; read the one you need.

### Without a terminal: a browser chat

If you use ChatGPT or Claude in a browser and cannot run commands, `ros` does not run, so the loop that brings a judgment back when its source changes is not available to you. That is a limit of this first stage (see Appendix D). The three layers in a card still help. On the repository's GitHub page, <https://github.com/huuuuusy/researchos-public-starter>, choose **Code**, then **Download ZIP**, and unzip it. The skeletons are `09_templates/basic/research-identity.md` and `09_templates/basic/capsule.md`, and `examples/starter-cards/en/` shows both filled in. Paste a skeleton and your publication list into the chat and ask the AI to draft the page; in the direction summary's table of which card to read for which task, list the cards you will upload. Paste the two pages into the project instructions of your chat: that is layer 1. For a task, upload only the one or two cards it needs: layer 2. Originals such as PDFs, data and raw notes stay out of the chat by default: layer 3. Upload one only to check a specific number or quotation. What you paste or upload is sent to the provider, so never upload anything on the "What to keep away from the assistant" list in [Appendix C](#what-to-keep-away-from-the-assistant).

If you, or someone helping you, can run one command now and then, `python3 scripts/plan_context.py <route> --vault personal_vault --mode quick --pack <file>` writes a paste-ready pack of the cards that level reads, for example `~/Desktop/chat-pack.md`; use `standard` to add the cards your direction summary names. The pack opens with a short note to the chat (the cards are yours, paths in them are on your computer, ask you for anything else), and with `standard` it ends with the workflow for that task. Only public cards, and internal ones once you agree in your own terminal, go in; a card that names its recipients, and sensitive and private cards, stay out. In your own terminal the command prints where the ones it left out are; to an agent it only gives their number. It refuses to write inside this repository except under `personal_vault/`.

### Seeing the whole as a map

`today` tells you what to do now. `ros map` shows what your judgments rest on and how they came to be:

```bash
python3 scripts/ros.py --root personal_vault map
```

It draws one page from the records as they stand and opens it in your browser. Each layer is a stretch of time; the points on it are your judgments, commitments, cards and the sections they cite. When a basis changes, a line runs from it to every judgment that rests on it, and once you have reviewed them they go on to the next layer.

![The overview of the fictional study: on 14 September two sections of the benchmark change and four judgments have to be reviewed; four days later two of them are still waiting.](figures/readme/time-map-en.png)

- **From the whole to one thing.** Click a layer to open it. Click a point to enter its own network, with what it rests on at the left and what rests on it at the right. The column at the side lists the same relations and says what the thing is, why it looks the way it does, where that is recorded and who decided it. `Esc` goes back.
- **Straight to one thing.** Add a judgment id, a card's path or `commitment:<id>`: `ros map j-baseline-split`.
- **Where the time comes from.** Decisions come from the records `ros` keeps. Earlier versions of a card come from Git, and `personal_vault/` is not in Git unless you make it a repository of its own (`git init` inside it, then commit as you go). Without that, the map shows your decisions and the cards as they are now.
- **What it leaves out.** Cards labelled public or internal are drawn. Sensitive ones are drawn only after you answer `y` in your own terminal, and that page is deleted when you have finished with it; private ones are only counted. The page changes nothing and loads nothing from the web, but it holds your titles, so treat it like your cards.

To group the overview by topic, name the areas and their folders under `map_areas` in the vault's `config/ros.json`: `"map_areas": {"Tracking": ["01_knowledge/projects/tracking"], "Papers": ["01_knowledge/papers"]}`. You can also ask your assistant to open the map at something and explain it; [`skills/time-map`](../skills/time-map/SKILL.md) tells it how.

### A judgment that rests on another judgment

Sometimes a judgment holds only because an earlier one does: you chose the baseline because you had decided to compare moderate occlusion only. Name the earlier judgment in the basis, with the prefix `judgment:`:

```text
> [!judgment] j-baseline-choice
> Conclusion: Keep the tracker from the first round as the baseline for the moderate-occlusion comparison.
> Basis: judgment:j-occlusion-moderate · 01_knowledge/papers/example-benchmark.md
```

`admit` pins the earlier judgment to the version of its block, as it pins a card. The earlier judgment must have been accepted by the researcher and its own basis must still be current. An agent’s relay alone leaves dependent judgments unsettled, even through intermediate steps. It adds no separate prompt. After confirmation, check that the later judgment still cites the right version. When the earlier judgment is waiting for a recheck and nothing else in the later one's basis changed, `today` and `ros recheck` list the later one under that same item instead of as a second item; when the earlier one was never admitted, the later one is listed on its own. Each still needs its own reconfirmation: reconfirming the earlier judgment does not reconfirm the later one.

### Setting an option aside for later

When you set an option aside, you can say what would make it worth another look and where you keep track of that. Add a `Revisit` line to the judgment: the condition, then `·`, then the card section where you record it, here a `## Protocol` section you keep in the paper's card:

```text
> Rejected: heavy occlusion in this paper.
> Revisit: the final protocol includes heavy-occlusion sequences · 01_knowledge/papers/example-benchmark.md#Protocol
```

`admit` pins that section as it pins a basis. When the section changes, `today` lists one item saying the set-aside option may be worth another look. It only proposes: nothing resumes by itself. If you still want it set aside, run `ros admit --reconfirm <judgment id>` in your own terminal, which pins the section again; if you change your mind, replace the judgment as in Appendix B. Deleting the `Revisit` line while its item is open does not close the item quietly: `today` asks about it under "Questions for you", and you answer `cancel` with `ros answer <question id> cancel --reason "…"` once you no longer need it. If the pinned section can no longer be found, or its heading now appears more than once, `today` says the address is lost, which does not mean the content changed: point the `Revisit` line at where the section is now, keep the version after `@`, and confirm the edit when asked. If the section was renamed, its version differs too, so `today` proposes the revisit again: check the section, then run `ros admit --reconfirm <judgment id>`. A `Revisit` line that names no section and no date reminds you of nothing.

When you are waiting for a day rather than for a change, write the day instead of the section: `> Revisit: the data licence ends · 2027-03-01`. `today` lists the judgment under "To decide" from that day on. A card takes the same kind of reminder from `review_date: 2027-03-01` in its header. A card's item closes when you write a later date, or mark the card `completed` or archive it; a card marked `reference`, `closed`, `superseded`, `withdrawn` or `archived` does not remind either. For a judgment, `ros decide <id> defer --until <date>` in your own terminal puts it off; if you edit the date in the block instead, confirm the edit with `ros admit --confirm`. For both, `ros decide <id> cancel --reason "…"` drops that date. Only a date you wrote, as `YYYY-MM-DD`, reminds you. How long a card has gone without an edit does not.

### A judgment that changes an earlier one

When a new judgment changes one you already hold, say so on a `Changes` line: the earlier judgment's id, whether `all` or only `part` of it changed, and what changed and why. Separate several ids with commas.

```text
> [!judgment] j-occlusion-heavy-too
> Conclusion: Compare moderate and heavy occlusion.
> Basis: 01_knowledge/papers/example-benchmark.md
> Changes: j-occlusion-moderate · all · the final protocol includes heavy-occlusion sequences
```

`propose` refuses a line that names a judgment it cannot find or does not say how much changed. Before you confirm at your terminal, the earlier conclusion is shown next to the new judgment. After you confirm a judgment that replaces `all` of an earlier one, `today` lists the earlier one until you keep it only as history with `ros admit --history <earlier judgment id>`; nothing changes it for you. Keeping it as history does not confirm its text: one you had confirmed stays confirmed, one that was only relayed stays relayed. With `part`, the earlier judgment stays current. `ros context` and `ros state` name every later judgment that says it changed one, if the card it is in may be handed over, and do not choose between two that disagree.

### Picking up after an interruption

After an interruption, leave a short handoff in `personal_vault/`: the question, the sources and their versions, the last confirmed judgment (or "none"), the candidates not yet decided, and the next step. A handoff is only a note; it does not approve the candidates in it. When you come back, first check whether the sources changed, then carry on; what you already approved stays approved within its original scope, so nobody needs to ask again. The command that checks whether a handoff still matches its sources is in the System Reference, under [Resuming after an interruption and changes made outside ReSearchOS](system-reference.en.md#resuming-after-an-interruption-and-changes-made-outside-researchos).

### Handing work to someone else and getting it back

Which commands to use depends on whether the other side opens the same vault.

**The same vault.** Another assistant, or you on another day, works on the same `--root`. No packet is needed: read with `context`, register drafts with `propose`. The candidates wait in that vault, the `close` of that session lists them with their conclusions, and you decide with `admit`.

**Another vault, or no vault at all.** A colleague, or an assistant that cannot open your folder, gets a packet. Write it with `run` in your own vault; it asks before internal material goes in, a private card never does, and a sensitive one only after your own answer. You send the file yourself. The answer comes back to the same vault, because only the vault that wrote the packet knows what was sent:

```bash
python3 scripts/ros.py --root personal_vault today --for thesis-ch2
python3 scripts/ros.py --root personal_vault run judgment --target commitment:thesis-ch2 --executor copy_packet
```

Use your own commitment ID in place of `thesis-ch2`. Share only the authorized packet. Keep the run record in the original vault and ask for the full judgment block. Substitute the original run ID and the path to the reply below.

```bash
python3 scripts/ros.py --root personal_vault collect ros-run-b503d1e3ad91 --file ~/Desktop/answer.md
```

An objection is a new judgment block with its own basis; the `Changes` line names the judgment it disputes and who is disputing it:

```text
> [!judgment] j-baseline-split-wen
> Conclusion: The split effect is not established for the smaller benchmark.
> Basis: 01_knowledge/papers/split-benchmark.md
> Changes: j-baseline-split · part · Wen: the smaller benchmark has one seed
```

The name is what the answer says; `ros` does not verify it. Text outside the blocks, such as a covering note, is not kept. What returns is a candidate: your cards stay as they are, and `admit` shows the objection next to the conclusion it disputes. `collect` rejects an unversioned reference if its current version differs from the one sent or the packet did not include it; look at the new version and send a fresh packet. A run or candidate id means nothing in another vault, so an id that is "not found" usually means the wrong `--root`.

### Files changed outside ReSearchOS

If you or an assistant edit a card directly rather than through `ros`, `ros` never handled that change, so its records hold no approval for it. To keep evidence, save the change as a diff, the words in which you agreed, which files changed and the result of any check. The same System Reference section has the details.

### Judging whether it helped

Use it on a real task and come back to it at your normal pace, 24 to 72 hours later. The practice to compare against is the same model, the same material and the same time, plus a one-page handoff note you write yourself (the question, the sources and their versions, the judgments so far, the next step). Note what evidence was missed, how much effort it took to pick up again and to correct things, any serious errors, which judgments changed and how much upkeep it needed, and keep the comparisons that showed no benefit. A successful installation, a passing synthetic test or an engineering check does not mean a person has accepted it, nor that it has been shown to help research. The report explains this evidence boundary; its synthetic example only shows how to compare and is not evidence of measured productivity or researcher growth.

## Appendix A: Command and field reference

Every `ros …` that the CLI prints stands for `python3 scripts/ros.py --root <folder> …`, and `--root` goes before the subcommand. Without `--root`, `ros` reads this repository itself as the vault, and it has no commitments.

### What `ros` writes in this repository

One line in a vault's `config/ros.json`, `runtime_scope`, decides whether `ros` may write to that vault's files:

| `runtime_scope` | Where it is used | What `ros admit` does |
| --- | --- | --- |
| `personal_vault` | A vault made with `ros_demo.py --init`, from V1.9 on | Writes what you accept into the file |
| `public_starter` | This repository and its demo vaults | Prints the change and leaves the file as it is |

A missing key, a misspelling or any other value counts as `public_starter`. A vault made before V1.9, or copied by hand from the demo vault, therefore only prints until you change that line; nothing else in the vault needs to change. The third value in the code, `private`, belongs to the prototype in the technical report, which may also start models; it is not supported here.

In your own vault:

- **Accepting.** `admit <candidate>` shows the exact text and the file it goes into, asks once, writes on `y` and records a refusal on `n`. For a judgment on a commitment, it also adds the id to that commitment's `judgments:` line. For a judgment already in the file, `admit --reconfirm` and `admit --history` ask once by its id, without showing the text again; `n` writes nothing and leaves no record.
- **Undoing.** Each write prints a receipt and the line that undoes it, `ros admit --rollback <receipt>`. It refuses when the file has changed since; when a later write changed it, undo that one first.
- **Relayed by an assistant.** An `admit <candidate>` that an assistant runs after you agreed is written, and the card says it is waiting for your own confirmation until you run `admit --confirm <judgment id>` in your terminal. Reconfirming, confirming and keeping as history take effect only when you answer yourself.
- **Several at once.** When one source changes many judgments, `ros recheck --card` writes a card to tick and `ros admit --card <its path>` runs the ticked items after one answer; `admit --reconfirm-source <source>` goes through every judgment that rests on one source and asks about each.
- **Rules.** A vault without its own `config/extensions/rules/` uses the rules of this repository, and `admit` refuses a rule revision there: copy the whole folder into the vault first.

In the demo vault, `admit` prints the planned difference and the text to paste, `--confirm` only records your confirmation, and `--rollback`, `--card` and `--reconfirm-source` stop with a message.

In both, no command calls a model: `run` accepts only `--executor copy_packet`. `start_researchos.py --mode personal-vault` creates missing vault folders and runs the vault check, and with `--check` only reports whether a CLI is usable. Packets, candidates and session records go only into `06_active_context/work_state/` of the `--root`. This repository's `.gitignore` leaves that folder out of Git, and so does the one `--init` puts in a new vault; a vault made earlier that is its own Git repository needs that line added.

`ros` has 14 subcommands. Most first run one boundary, recorded in the same ledger; `receipt`, `propose rule`, `admit --rollback` and `collect --abandon` do not. Only `admit` writes to your cards, commitment list or rules:

| Command | What it does |
| --- | --- |
| `today` | Opens a session and lists changes and open requests. Today lists lead commitments in `mainline` and any whose `deadline` has come; support commitments fold into one line that `--all` expands. To decide lists lead commitments with no next step or an overdue verification those with a judgment waiting on you, and written dates that have come |
| `close` | Ends the session: what changed, what is still open, and the candidates accepted, declined or still undecided; the scope line is printed when something in it is not zero, or with `--all` |
| `propose judgment`, `episode-close`, `rule` | Registers a candidate |
| `admit` | Accepts, reconfirms, confirms, keeps as history or undoes, as described above; `--commit` also makes one small Git commit of the written file, when the vault is its own Git repository; the default `personal_vault/` inside this repository is ignored by Git, so there the file is written and `ros` says it was not committed |
| `decide` | Records the decision; `cancel` and `confirm` apply only when you answer at your own terminal, and `confirm` takes several ids and asks once; a `defer` relayed by an assistant is only recorded as asserted, the item stays listed, and the line for you to run in your own terminal is printed |
| `answer` | Records the answer; every option applies only when you answer at your own terminal; `satisfied` and `cancel` close the request; `satisfied` is offered only where a check's basis is the researcher's judgment, which none of the shipped rules declares |
| `state`, `context`, `rules`, `receipt` | Only read |
| `map` | Only reads your records; draws them as a page under `work_state/` and opens it ([what it shows](#seeing-the-whole-as-a-map)) |
| `recheck` | Lists the judgments whose basis changed, grouped by the source that changed, with the lines changed since the recorded version when the kept text or Git history has it; under each group, the judgment ids and the line that reconfirms those that still hold (`admit --reconfirm-source <source>` in your own vault, `admit --reconfirm <judgment id>` for each in the demo vault); `--card` writes a card to tick. Judgments of active research come first and the rest fold into one line that `--all` expands. `recheck <card>#<comparison sheet>` compares the settings the two sides ran with and lists every difference the sheet does not mention ([how to write the sheet](../05_workflows/research_management/ai-agent-collaboration-workflow.md#3-before-a-comparison-fill-in-a-comparison-sheet)) |
| `run` | Writes a task packet to copy; every provider is refused |
| `collect` | Reads the answer to a packet back as candidates |

### Commitment fields and their values

The commitment list records, within a declared scope, lead or support responsibility, commitment state, priority, freshness, owner and role, one next step and the authority source. A commitment is a project's one current next step or next judgment; it, not the whole project, is what `today` lists, and it keeps one bounded state and one next safe action whichever client is used to view or continue it. The smallest form of a commitment is in [Step 2](#2-step-2-build-your-own-vault); its fields accept these values:

| Field | Values |
| --- | --- |
| `id` | A short identifier of your own choosing. |
| `responsibility` | `lead` or `support`. |
| `state` | One of `mainline`, `queued`, `conditional`, `waiting`, `paused` or `closed`. |
| `last_verified` | A `YYYY-MM-DD` date. |
| `deadline` | Optional: a `YYYY-MM-DD` date of a real external event; from that day the commitment is in Today whatever its state. |
| `source_path` | The card the commitment rests on, as a path relative to `personal_vault/` that you choose. |
| `lifecycle_phase` | One of `scoping`, `planned`, `experiment_preparation`, `production`, `gated_operation`, `writing`, `release_preparation`, `submitted`, `under_review`, `rebuttal`, `decision`, `revision`, `accepted`, `published`, `paused`, `completed`. |
| `activation_trigger` | Also needed when `lifecycle_phase` is `submitted`, `under_review` or `decision`: the event that brings the item back. |

A value `ros` cannot use is listed under "Commitment list problems" in the `today` output and in `ros rules --check`, instead of the commitment silently dropping out of the checks. `ros` does not read `lifecycle_phase` or `activation_trigger`, so a phase outside this list or a missing trigger is not flagged. `question`, `judgments`, `responsibility`, `state` and `priority` are judgment-class fields: a change by hand is recorded, and some changes need your confirmation, as described in [Appendix B](#appendix-b-replacing-a-judgment-and-confirming-commitment-fields-you-changed); facts such as `last_verified`, `current_stage` or `next_step` need no confirmation.

### Entry commands

The CLI route prepares the same loop of goal, source, result and boundary without starting a server; the second command names the one file to read for a first run, the [first-run guide](../08_exports/public_starter/onboarding-step-by-step.md):

```bash
python3 scripts/start_researchos.py --mode cli
python3 scripts/plan_context.py first_run_onboarding --lang en
```

## Appendix B: Replacing a judgment, and confirming commitment fields you changed

Choosing B in Step 3 means replacing the old judgment with a new one. The story is again the one from the example: after the revision you think the comparison should start with moderate occlusion only. Replace the commitment id, the judgment ids and the item ids in the commands with the ones your own terminal prints.

1. **Draft the new judgment under a new id.** Write it into a draft file outside the repository, for example `~/Desktop/judgment-draft.md`:

   ```text
   > [!judgment] j-occlusion-moderate
   > Conclusion: After the revision, compare moderate occlusion only; heavy occlusion waits for the final protocol.
   > Basis: 01_knowledge/papers/example-benchmark.md
   > Changes: j-occlusion-scope · all · the heavy-occlusion split was relabelled
   ```

   The `Changes` line names the judgment it replaces and why.

2. **Register it and accept it.** In the second command, use the candidate id that the first one printed, and answer `y` in your own terminal:

   ```bash
   python3 scripts/ros.py --root personal_vault propose judgment --file ~/Desktop/judgment-draft.md --target commitment:occlusion-paper
   python3 scripts/ros.py --root personal_vault admit c-6f5f2bfc
   ```

   Before it asks, `admit` shows the new judgment as it will be written, and below it the conclusion it changes. On `y` it writes the new block and adds its id to the commitment's `judgments` line.

3. **Keep the old judgment as history.** The next `today` names the judgment that has been replaced and the command that retires it. Run it in your own terminal and answer `y`:

   ```bash
   python3 scripts/ros.py --root personal_vault today
   python3 scripts/ros.py --root personal_vault admit --history j-occlusion-scope
   ```

   The old block stays in the file, marked `Status: history`, and its basis is no longer rechecked, so its open recheck closes with it. You can always see what you held before and why it changed.

4. **Close.**

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

"Judgment-class changes in this session" now has two lines, the new judgment and the old one, both "admitted in this session", and `today` says "nothing to review" under the commitment.

### After changing a commitment field by hand

`close` lists every judgment-class field you changed by hand. Three kinds of change need your confirmation: the `responsibility` of any commitment; the `state` of a commitment you lead, including closing it; and the `question` or `priority` of a commitment you lead that is still active. Until you confirm them, every `today` lists them. Everything else is recorded without asking: a value written for the first time, the state and priority of a commitment you support, the question and priority of a paused or closed one, and the `judgments` line, whose judgments are each confirmed on their own. Recorded does not mean confirmed by you: `ros context` names the fields whose current value you have not confirmed, with their ids, and `ros decide <id> confirm` confirms one when you want to.

When something needs confirming, run `close` first, then run the line it printed in your own terminal and answer `y` (the id below is an example):

```bash
python3 scripts/ros.py --root personal_vault decide 1f43c540ed confirm
```

A call relayed by an assistant is only recorded as asserted, and the item keeps its state. Facts such as `last_verified`, `current_stage` or `next_step` need no confirmation.

## Appendix C: Safety and common mistakes

### Before you start: what you need

You do not need to code, but you need three things. The provider details below were checked in December 2026 and may have changed since.

1. An AI assistant that can run commands on your computer. If you have never used one, the easiest is the [Claude desktop app](https://claude.com/download): sign in and open its Code tab ([guide](https://code.claude.com/docs/en/desktop)). OpenAI's [Codex](https://openai.com/codex/) works too. Both need a paid plan, such as Claude Pro or ChatGPT Plus; see their sites for prices. Neither Claude nor ChatGPT is offered in mainland China, and signing up and paying must happen in a supported country or region, so check first if you are there.
2. Python 3.10 or newer. Type `python3 --version` in a terminal to check. On a Mac, the first `python3` may ask you to install the "command line developer tools", which usually brings only 3.9; if the version is too old, install it from [python.org](https://www.python.org/downloads/), or ask the assistant to walk you through it. Windows needs WSL first, which is harder; a Mac is the easier start.
3. A little patience with confirmation prompts. With default settings, each time the assistant wants to run a command or change a file, it asks first: read what it says it will do, then allow it. A few confirmations must be typed by you in a terminal, and the assistant gives you the command; the terminal is the Terminal app on a Mac, and the Claude desktop app's Code tab also has a terminal pane.

### Where your material goes

Cards are ordinary files on your computer, in `personal_vault/` inside the downloaded repository folder. Git ignores that folder, so a normal commit and push leave it out; that is not a security boundary. If the repository sits in a synced folder such as iCloud Desktop & Documents, OneDrive or Dropbox, the sync software uploads it anyway, and a clone that contains real material must never be pushed to a public remote. Nothing backs it up either: deleting the repository folder deletes it, so include it in your usual backups. ReSearchOS's command-line tools do not use the network, but the files your assistant reads and what you say in the conversation are sent to the assistant's provider (Anthropic or OpenAI) for processing. Labels such as `private` on a card decide only what `ros context` packs; they do not stop the assistant from opening a file.

### What to keep away from the assistant

Keep the following out of this folder and away from the assistant: raw participant or client data, case records that identify a person, interview recordings and transcripts, ethics applications and consent forms that contain personal information, manuscripts you are reviewing and others' unpublished manuscripts or data, and unpublished grant ideas you would not hand to the provider. When a card needs to mention such material, write only where it is and what it is (for example "ethics approval, on the university drive"), not its content. Where your institution or ethics board has rules on AI tools, those rules come first. The [peer-review workflow](../05_workflows/research_work/peer-review.md) follows the same rule: the assistant works from your own notes, not the manuscript.

### Repository safety and common mistakes

Do not commit API keys, tokens, `.env` files or local runtime configuration, and do not add real sensitive people, unpublished manuscripts, real relationship notes, raw corpus payloads or personal runtime logs to this repository. Before a release, `python3 scripts/validate_public_safety.py` checks for these.

The public demo is about 19 MB of tracked files, roughly 100 MB with Git history, and does not copy a private vault. ReSearchOS does not govern your disk space and never deletes your materials because of a space threshold. It bounds only the debris it generates, as listed in the [low-redundancy runtime contract](system-reference.en.md#low-redundancy-runtime-contract); low free space or substantial session copies produce a non-blocking advisory.

The usual mistakes are scanning the whole repository before the task is clear, treating an agent answer as confirmed memory, treating generated JSON data as the authoritative record, adding real material outside `personal_vault/` or pushing a clone that contains it to a public remote, writing secrets into Markdown or tracked configuration, deleting the fictional examples, and expecting an empty vault to understand a research domain. You are using the system correctly when the assistant names what it read and skipped, each source has a boundary, every interpretation begins as a candidate, and each durable change ends with either a validation result or a named missing-evidence item.

## Appendix D: What the first stage covers

This is the first stage of ReSearchOS: one person, files on your own computer, decisions made at your own terminal. This appendix says in one place what this repository does and does not do; the rest of the manual mentions it only where it is needed.

`ros` can read cards, run checks, prepare task packets for an assistant, and write into your own vault the changes you accept, each with a receipt that undoes it until the file changes again. The demo vault only prints the change it would make; the documentation calls this copy fallback, or copy-only. It shares its core code with the prototype in the technical report, and all the data it ships is fictional. Starting models, maintenance writes and recording that a step is done exist only in the prototype. The [technical report](technical-report.en.md) describes that prototype, which can do more than this repository; its claims are not a list of what this repository does. The same code can be used in three ways:

| | This repository (as shipped) | Your own material (Step 2) | The prototype in the report |
| --- | --- | --- | --- |
| What is in it | Fictional examples, safe to publish | Your own cards, in the git-ignored `personal_vault/` | Real local research material |
| `ros admit` | Prints the change | Writes what you accept into your files | The same |
| Calling a model | Never | Never | Through a command-line tool on the same computer |
| Links to other private systems | None | None | Only in the author's own setup |
| Publishing | The examples are safe to publish | Anything needs a separate review first (see the safe-export policy) | The same |

All three work with Claude Code, Codex or another assistant that can read and write files on your computer, and nothing requires you to install Codex. Engineering details such as execution settings and where each mode may write are in the System Reference, under [Three ways to run the code](system-reference.en.md#three-ways-to-run-the-code).

In the first stage `ros` runs at a terminal. In a browser-only chat it does not run, so the loop that brings a judgment back when its source changes is not available; what you can still do then is under [Without a terminal: a browser chat](#without-a-terminal-a-browser-chat) in Section 6.

### Example from the report: what survives a source correction

This fictional comparison reuses the [worked session in Section 4.1 of the report](technical-report.en.md) to show the state before and after a source correction. Which part is affected is pointed out by the candidate and decided by you; the system cannot work it out on its own.

| Stage | Source, judgment and open condition | What to check |
| --- | --- | --- |
| Before | Two benchmark sets support A over B while the target stays in view; re-appearance is untested and its experiment is planned | Keep the evidence, scope, unknown and next action together |
| Source correction | A's advantage disappears on the second set; the first set is unchanged | A source change triggers recheck, not a scientific verdict |
| Candidate | Retain the first-set claim with its evidence, withdraw the second-set claim, and leave the re-appearance experiment open | Review a candidate on the corrected source version |
| Decision boundary | In the report's session a change is admitted only after the researcher decides; in the demo vault `ros` shows the planned difference without admitting it | Separate a proposed change from accepted durable state |

![A build system rebuilds on its own; research state waits for the researcher's decision.](figures/architecture/researchos-r11-contrast-en.png)

*A build system rebuilds on its own; research state waits for the researcher. When the paper's second benchmark set (set 2) is corrected, the evidence the judgment J draws from set 1 is kept, the evidence from set 2 must be rechecked, the re-appearance condition stays open, and another session's proposal, which the paper does not support, is refused. Only the researcher's admission writes.*

The demo you can actually run in Steps 1 and 3 uses a different fictional demo vault; it does not perform the report's admission, and in the narrowing example of Step 3 it is you who write how far the judgment narrows, not the system. Neither example shows that ReSearchOS does better than writing a one-page handoff note by hand each time.

## Appendix E: For maintainers

You do not need this appendix for everyday use: it covers the engineering check, the public demo's projection and the configuration of local execution providers.

### The engineering check

For an engineering check, run `python3 scripts/validate_headless.py`. It verifies the complete no-dashboard profile: routing, receipts, runtime and provider boundaries, task extensions, public safety, links and focused zero-dashboard behavior, without weakening authority checks. It is not a prerequisite for reading a source in your agent client.

### Turning off the demo case

This step is optional and only changes the public demo projection. `python3 scripts/build_public_starter_data.py --disable-cases` previews the projection without the fictional case; adding `--write` rewrites the tracked files `08_exports/public_starter/generated-public-starter-data.json`, so do not commit the result unless you mean to ship the demo without its case. `python3 scripts/build_public_starter_data.py --write` restores them. Disabling deletes no files; the examples stay as references for fields and placement.

### Local execution providers

Besides the agent route, you can read the Markdown directly in an editor or on GitHub to understand the directories, cases and manuals. The Codex app suits AI-assisted reading and editing, and the Codex CLI executes small handoffs and records logs; ReSearchOS has no remote API provider. ReSearchOS does not include Codex, and this repository never starts it. To execute a copied packet in a separate private agent task, install OpenAI's Codex app or CLI following its current official instructions, and check it with `command -v codex` and `codex --version`. The macOS desktop app may bundle the CLI at `/Applications/Codex.app/Contents/Resources/codex`; if `codex --version` fails but that file exists, add it to `PATH` or set `alias codex="/Applications/Codex.app/Contents/Resources/codex"`. Never write login tokens, API keys or account details into the repository.

This repository registers two local providers, `codex` and `claude_code`, and both are `copy_only` here. `python3 scripts/runtime_profile_cli.py list --scope public_starter` shows the public copy-only profile and `show --profile codex --scope public_starter` shows how one reserved provider projects in this edition; neither needs credentials or network access. The public runtime defaults to:

```json
{
  "provider_mode": "copy_only",
  "allow_local_codex": false,
  "execution_scope": "none",
  "maintenance_scope": "registered_actions",
  "allow_real_api": false
}
```

In words: the local runner is disabled; registered maintenance actions only, such as rebuilding the demo data, can run, and no real API is called.

Do not turn the public starter into an execution host. This repository only checks the two local CLI providers and never starts them, in a personal vault too; dispatching work to them belongs to the prototype in the report. To have one do the work, paste the task packet into it or open the repository folder with it; the CLI keeps its own login outside the repository. The checks are `python3 scripts/validate_runtime_config.py` and `python3 scripts/start_researchos.py --mode personal-vault --check --provider codex`, which reports whether that CLI is installed.
