---
title: "A Research Grammar"
sensitivity: public
status: candidate
updated: 2026-12-23
---

<p align="right">
  <strong>English</strong> | <a href="research-grammar.zh.md">中文</a>
</p>

# A Research Grammar

## Agent Summary

Researchers speak as they normally do and need not learn the grammar. It is for the system: it takes a sentence apart into pieces that can be judged, connects them to existing records and, when needed, sets up a comparison that can be checked. It has two atoms, nine kinds of element and seven rules. The grammar is a design at present, and no program in this repository implements it. An assistant can follow this page to take a sentence apart, and what it produces is only a candidate.

## How a sentence becomes a comparison

The example is invented. After a paper corrects the numbers for its second group, the researcher says:

> Group two was corrected. Reuse the old result if you can. For videos where targets leave, compare A and B again.

```mermaid
flowchart LR
  S["What the researcher says"] --> P1["Make: group two was corrected"]
  S --> P2["Agreed: reuse the old result if you can"]
  S --> P3["Ask: compare A and B again"]
  P1 --> R["An existing judgment:<br/>never tested targets leaving the view"]
  P2 --> R
  R -- "the old result cannot answer this question" --> C["Comparison sheet"]
  P3 --> C
  C -- "one question: what counts as success?" --> D["The researcher sets the standard"]
  D --> E["The comparison runs; the result goes to the researcher"]
```

The sentence holds something that has happened, a request, and a condition attached to the request. Once they are connected to the records, the system knows that the old result cannot be reused. The words and the records fill in every line of the comparison sheet except what counts as success, so that is the only thing it asks.

## Two atoms

Taken apart as far as it goes, everything is one of two kinds, and one question identifies each.

| Atom | How to tell | Examples |
| --- | --- | --- |
| **Thing** | It will still be there tomorrow, and may differ from today | A manuscript, a batch of samples, a judgment, an agreement |
| **Step** | It happened on some day, and is then settled | Running an experiment, submitting a draft, setting a standard |

With things alone, the record says only "submitted", not which version or who decided. With steps alone, it is a running log that cannot say whether two edits were made to the same manuscript. The third version of a manuscript is what the manuscript was after a certain step. It no longer changes, so other records can point to it.

A **relation** is one record pointing to a particular version of another: a judgment points to the version of the paper it rests on, and the step of submitting points to the draft that was sent. A relation is written inside a record and travels with it. It is not a third atom.

## Nine kinds of element

One sentence may hold several of them, or only one.

Five describe a step that happened, and their record does not change afterwards. Four describe what can still change.

| Element | What it says | In different fields | Not the same as |
| --- | --- | --- | --- |
| **Ask** (Request) | Someone wants something done, or an answer | Inviting a review, sending a sample out for testing, asking about a source | The other side has agreed |
| **Decide** (Resolve) | The person entitled to decide chose one option | Setting inclusion criteria, changing the topic, stopping an arm | The chosen option is in fact better |
| **Make** (Realize) | There is something new, or a new version | Synthesizing, running a model, recording an interview, revising a proof | It was done correctly |
| **Check** (Review) | Something was looked at, measured or compared | Measuring purity, verifying a quotation, checking a step of a derivation | The explanation inferred from the result |
| **Send** (Release) | A thing or a result reached someone else | Submitting, sending samples, releasing data | They have read it or agree |
| **Wanted or asked** | A plan not yet carried out, a question not yet answered | "Does it still hold once targets leave?" | An instruction to start now |
| **Agreed** | Who agreed what with whom, and how far it reaches | Informed consent, authorship, "leave the test set until the end" | Evidence for a conclusion |
| **How things stand** | How something has been since a certain day | "The old videos no longer open" | Someone decided to stop using them |
| **Who holds what** | A guess, a view or a conclusion: whose it is, and what it rests on | "I still think A is better" | A decision, or a checked result |

The last column matters most. The nine are kept apart so that a view is not recorded as a decision, a question is not taken for an instruction, and silence is not taken for consent.

Besides what a sentence says, there is how strongly it is meant, what it waits for and what it changes. See Section 1 of [Working with an AI Assistant](../05_workflows/research_management/ai-agent-collaboration-workflow.md).

## Seven rules

1. **Keep the original words.** Mark everything filled in as filled in. A change of mind is a new sentence, and the old one stays. The one exception: when a participant or the person who spoke withdraws their own material, the original words go too, and only a record without the content remains.
2. **Say who decided.** Write "decided together" when it was, and "unknown" when it is unknown. Something that stopped without anyone deciding is "how things stand".
3. **No reply is not a yes.** Agreeing to do something is not having done it, and a check without a conclusion does not show that nothing is there.
4. **Every step points to a version.** A check made on the old version does not stand in for one on the new.
5. **Say what was changed after seeing the results.** If several things changed at once, mark that too: which of them made the difference can no longer be told.
6. **Before sending anything out, go back to what was agreed.** How far the consent reaches, how authorship was settled, who does not want something passed on.
7. **When something turns out wrong, look again at everything that rests on it.** What has already gone out comes first. A person looks; nothing is changed automatically.

ReSearchOS already does part of the seventh rule for judgments: when a card in the basis changes, `today` hands back the judgments that rest on it.

## Putting the pieces together

One round of work is usually ask, decide, make, check, send, and some of these may be absent. Rounds can follow one another, branch on a condition, run in parallel and meet again, or repeat until a condition is met.

When results are to be compared, what is put together is a **comparison sheet**: what is compared, what is held fixed, what alone changes, what counts as success, and what must not be touched. Section 3 of [Working with an AI Assistant](../05_workflows/research_management/ai-agent-collaboration-workflow.md) shows how to write one. Research that compares nothing, such as interpreting a historical source or writing a proof, does not need the sheet; the nine sentences and the seven rules still apply.

## Using it in different disciplines

The core stays the same, and each discipline adds its own words on top.

- **Add names.** A "version" goes by different names: a batch, a generation, a revision, an archive number with a page. Any name works if it leads someone else to the same thing.
- **Add subtypes.** What is particular to a field hangs under an existing kind: samples and archives are both material, and an ethics approval is something agreed.
- **Add rules.** A field's own standard is written as a judgment, set by the person entitled to decide, and checks point to it.

There is no need to assume that every study runs from hypothesis to experiment to paper.

## What it does not do

- **It does not decide for anyone.** What a researcher says can set an assistant to work, but does not thereby become a lasting judgment. That still goes through `ros propose`, and the researcher confirms it in their own terminal.
- **It does not guarantee a correct reading.** Taking a sentence apart relies on a model and can go wrong. The original words are always kept, unless the person withdraws them, and a wrong reading is corrected against them.
- **It does not judge what is true.** Well-separated sentences show only who said what and what it rests on, and a complete comparison sheet shows only that the setup is stated; whether the comparison is fair still has to be checked.

The grammar has been tried on only a small number of real instructions, with models doing both the taking apart and the assessment; no researcher has yet checked it independently. Whether it is more reliable than working without it remains to be tested. If working without it is just as reliable, this part of the design should go.
