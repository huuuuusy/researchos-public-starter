<p align="right">
  <strong>English</strong> | <a href="README.zh.md">中文</a>
</p>

# Documentation

The documents are listed in the order a newcomer needs them. Read the one that answers your question rather than all of them.

## Start here

- [README](../README.md): what ReSearchOS is and how to start. Read it first.
- [First-run guide](../08_exports/public_starter/onboarding-step-by-step.md): the step-by-step path from the demo to your own vault, with what you should see at each step. Follow it the first time you run anything.

## Use it

- [User Manual](user-manual.en.md): read the section you need when the guide sends you there or you want more detail. It has five steps: Section 1 says what this repository is and explains the words used in the output, Section 2 builds your own vault, Section 3 covers the first source change and the commands of one full session, Section 4 lets the vault grow and includes one loop in your agent client, and Section 5 covers working style, maturity and the vault check. Section 6 holds other ways to use it, including a browser-only setup; the appendices hold the command and field reference, the safety rules and what the first stage covers.

## Skills and the research grammar

- [Skills](skills.en.md): what each of the sixteen skills covers and how they connect; four of them ship in [`skills/`](../skills/README.md) for an assistant to follow. Read it when you want to write down your own working methods.
- [A research grammar](research-grammar.en.md): takes a researcher's sentence apart into pieces that can be judged. It is only a design at present; no program implements it.

## Understand or change it

- [System Reference](system-reference.en.md): read it before you change the system. It defines states, governance boundaries, the kernel and extension architecture, the code map and the directories.
- [Controlled self-evolution control plane](self-evolution-control-plane.en.md): read it before you change maintenance. It says what the system may check and refresh on its own and which changes a person must decide.
- [AGENTS.md](../AGENTS.md): what a file-aware assistant reads first in this repository; read it to see what your assistant has been told.

## Publish, extend and contribute

- [Governance and Extension Guide](governance-guide.en.md): read it before you publish anything, customize or extend the system, install a task extension or contribute; it also covers the license.
- [`reference/`](reference/): policies the guides link to when you need them: the [Agent Protocol](reference/AGENT_PROTOCOL.md), the [Context Budget Protocol](reference/CONTEXT_BUDGET_PROTOCOL.md), [Where to Put New Materials](reference/WHERE_TO_PUT_NEW_MATERIALS.md), the [Safe Export Policy](reference/SAFE_EXPORT_POLICY.md), the [Public Release Checklist](reference/PUBLIC_RELEASE_CHECKLIST.md), [Card Maturity and Enhancement](reference/CARD_MATURITY_AND_ENHANCEMENT.md), [Related Research Tools](reference/RELATED_RESEARCH_TOOLS.md) and the [commercial-use terms](reference/COMMERCIAL_USE.md).
- Repository root: the [license](../LICENSE.md) and the [contributing](../CONTRIBUTING.md), [security](../SECURITY.md) and [support](../SUPPORT.md) policies, for when you want to reuse, contribute or report a problem.

## Background

- [Technical report V25](technical-report.en.md) ([English PDF](technical-report.en.pdf) · [Chinese PDF](technical-report.zh.pdf)): read it when you want to know why the architecture looks this way and what evidence supports it. It has Sections 1–8 and Appendices A–B, and [Supplementary Notes 1–7](technical-report-supplement.en.md) are kept outside the PDFs. The report describes the v1.9.0 software and the author's private prototype and has not been peer reviewed; current contracts, the guides and the release gates govern actual behavior.
- [v1.9.1 release notes and reproduction steps](releases/v1.9.1.md)
- [V1.9 release notes](releases/v1.9.0.md): judgments that can say which earlier one they change; fixes to what the ledger and `ros admit` record; the research grammar and four general skills; technical report V18.
- [V1.8 release notes](releases/v1.8.0.md): judgment-class fields need a confirmation record; plugin wording renamed to extensions; `ros_page.py` removed; new logo; technical report V17.
- [V1.0 release notes](releases/v1.0.0.md): what V1.0 includes and what remains limited.
- Every other release has its notes in [releases/](releases/) and a summary in the [changelog](../CHANGELOG.md).
