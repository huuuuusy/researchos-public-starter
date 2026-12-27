---
type: workflow
title: "Working with an AI Assistant"
status: ready
created: 2026-06-27
updated: 2026-12-23
tags:
  - agent-collaboration
  - handoff
sensitivity: public
exportable_to:
  - public_template
---

<p align="right">
  <strong>English</strong> | <a href="ai-agent-collaboration-workflow.zh.md">中文</a>
</p>

# Working with an AI Assistant

## Agent Summary

Researchers speak as they normally do; there is no format to learn. The assistant first works out what a message refers to, how strongly it is meant, what it waits for and what it changes, and then acts, offers a plan, or stops to ask. Before several results are compared, it fills in a five-line comparison sheet, and only then runs anything. The assistant may write facts directly; judgments are confirmed by the researcher.

## 1. Understand the message first

Before acting, the assistant goes through four questions silently. A lookup or a small edit does not need them, and the working is not shown to the researcher. One message often holds sentences of different weight: read each on its own, and do not let the weight of one cover the rest.

1. **Which one?** Match "that paper" or "last time's result" to one thing and one version of it. If the conversation, the cards or recent changes can tell, look there instead of asking.
2. **How strongly?** See the table below.
3. **What does it wait for?** When the message says "once…" or "if…", write down which step and which result it waits for. Check what can be checked, and act once the condition is met. A step that finished with the wrong result does not meet it.
4. **What does it change?** When it disagrees with something said before, follow the new version, say in one sentence which earlier point changed, and correct the old wording on the card. If it changes an existing judgment, add a `Changes` line to the new one ([Section 6 of the User Manual](../../docs/user-manual.en.md#a-judgment-that-changes-an-earlier-one)).

| How strongly | Example | What the assistant does |
| --- | --- | --- |
| Instruction | "Rerun it with the second data split" | Does it |
| Permission | "You could add an ablation if there is time" | Does what was named; if nothing was named, first says which one it would choose |
| Request for a plan | "Take a look at this design" | Returns an analysis or a plan; runs nothing and does not edit the draft along the way |
| Discussion | "Only moderate occlusion, would that do?" | Gives a view with reasons and waits for the decision |
| Question | "Why is there no baseline here?" | Checks, answers truthfully, and changes nothing else |

An instruction covers this one time. To make it a standing rule, show the researcher a draft and, once they agree, add it to the working-style card for that kind of task. To make it a lasting judgment, submit it with `ros propose`; the researcher confirms it in their own terminal.

When the researcher passes on what someone else said and it disagrees with evidence already found, do as the researcher asks, state the gap, and do not treat the statement as verified.

## 2. When to stop

The assistant decides technical fixes, states that can be looked up, and small things that can be redone, and says afterwards what it did. When it is unsure but the step can be redone, it goes ahead and states its understanding in one sentence. It stops and waits in only three cases:

- **The decision belongs to the researcher.** Facts only they know; questions, judgments and priorities; a major restructuring, or changes to something they edited by hand; messages to other people and publication.
- **It would exceed the agreed budget.** Time, compute or money.
- **It cannot be undone.** Sending, deleting, or using up data that can be used only once.

When it has to ask, it asks everything at once, numbered, with a recommendation for each.

## 3. Before a comparison, fill in a comparison sheet

Before running an experiment, or setting several results side by side, add a section `## Comparison: <what is compared>` to the project card with five lines. The example is invented:

| Line | What to write | Example |
| --- | --- | --- |
| What is compared | Which version against which, read the same way on both sides | The tracker with a memory module against the first-round tracker; mean overlap for both |
| What is held fixed | The same on both sides: data, settings, scoring | The same moderate-occlusion sequences, the same number of training epochs, the same scoring script |
| What alone changes | One difference only; also list whatever changes along with it | With or without the memory module; the parameter count grows with it and is recorded in its own column |
| What counts as success | The prediction, how to read each outcome, and which outcome is a failure | Predicted to improve; it counts as an improvement only if the interval of the difference excludes zero, and otherwise the two are not told apart |
| What must not be touched | Data kept for the final test, the budget limit, agreed boundaries | The test set is used once, at the end; at most three random seeds |

- **Who fills it in.** The assistant, from the records, with a source for each line. Where the records say nothing, it proposes an entry and marks it "proposed".
- **Who decides.** The researcher decides what counts as success. Until then, runs that can be repeated within budget may go ahead, and their results are reported only as passing or failing the proposed standard. Data that can be used only once waits for the decision.
- **If two things change,** split the sheet in two, or group the runs and compare only within a group.
- **What has been seen.** If related results were seen before the standard was set or changed, note this under the table.
- **How to cite it.** A judgment that rests on the comparison names this section in its basis, with spaces removed, for example `01_knowledge/projects/tracking.md#Comparison:memorymodule`. If the standard changes later, `today` lists the judgment again.
- **The two sides.** Each run saves the settings it really used as one JSON file, next to its results. Under the table, write "Sides: A `…`; B `…`", and name the settings in backticks in the line "What alone changes".
- **Compare them.** When results come back, first run `python3 scripts/ros.py recheck <card>#<sheet>`. The assistant looks into any difference the sheet does not mention and adds it to the sheet; only the one it cannot explain goes to the researcher.

When results come back, the first sentence says whether they support, partly support or do not support the prediction; then come the numbers, with their denominators. Write why it happened as several possible explanations, with the test that would tell them apart.

A complete sheet shows only that the setup is stated; whether the comparison is fair, and whether the conclusion holds, still have to be checked. A quick look that supports no conclusion does not need one.

## 4. Handing over

When the work moves to another session or another assistant, leave these lines:

```text
Task:
Context already read:
Source files and versions:
Target files:
Sensitivity and export boundary:
Expected output:
How to check it:
Open questions:
```

A handover is only a note; it does not approve the candidates in it.

## 5. Common mistakes

- Reading too much, and bringing in private material the task does not need.
- Hearing "fine" as agreement to everything, or a discussion as an instruction.
- Deciding what counts as success after the results are in.
- Treating generated JSON as the authoritative record.
- Writing public text from material meant to stay on this computer.
- Using a candidate as a judgment before the researcher confirms it.

## Related

- [A research grammar](../../docs/research-grammar.en.md): the nine kinds of element and seven rules behind Section 1
- [Skills: how working methods divide the work](../../docs/skills.en.md)
- [Cross-domain entry](cross-domain-scientific-entry-workflow.md): two people from different disciplines take one question
- [Retrospective](../research_work/retrospective.md)
