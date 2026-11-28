---
type: workflow
title: "Paper Writing"
route: paper_writing
status: active
sensitivity: public
updated: 2026-11-11
---

<p align="right">
  <strong>English</strong> | <a href="paper-writing.zh.md">中文</a>
</p>

# Paper Writing

## Agent Summary

Use this workflow when you are drafting or revising a section of your own paper and want the assistant to help shape the argument and the prose. It works from results your project cards already record. It does not produce findings, and it does not stand in for your co-authors' reading of the draft.

## What to read

At the quick level the assistant reads your writing style card, `personal_vault/03_cognition/style/writing.md`. If you have not written one yet, the assistant reads your research identity page, `personal_vault/00_identity/research-identity.md`, instead.

At the standard level it adds `personal_vault/00_identity/research-identity.md`, this workflow, the direction summary of the project (`personal_vault/01_knowledge/capsules/<project>.md`), and only the cards that summary's table names for writing, typically the project card and the paper cards the section cites.

At the evidence level no new cards are opened. The assistant goes to the originals those cards' "Evidence boundary" names, and only for a stated question, for example checking each number in the results section before submission. The originals it may open are your own papers and notes, published sources, and analysis outputs that contain no identifiable participants. Interview transcripts, raw data and anything else on the README's "What to keep away from the assistant" list stay with you; if a check needs them, you do it yourself.

Run `python3 scripts/plan_context.py paper_writing --vault personal_vault` to see which of your cards the assistant will read.

## Steps

1. Find the current draft and the paper's stage, written on the project card or in the commitment's `current_stage`, for example a fixed submission date or "no new questions". Work only on the latest version; when the stage allows only small changes, keep them small and say so. Before a substantial revision, freeze the current version as V1 and revise a copy, V2, so the two can be compared later.
2. Name the section and its job in one sentence: what the reader should believe after reading it.
3. Before any prose, write the main line in four plain sentences: why the problem matters now; what the usual approach (the usual method, or the usual way your field studies the question) gets wrong, with one real example; why your approach, that is, what it lets you do that the usual approach cannot, shown on the same example; and what follows. Each sentence should point to a result recorded on a card. If one of them cannot be written, the main line is not found yet: do not polish sentences, and do not switch to another framework.
4. For an abstract or an introduction, test the chain on a cold reader: a new session that has not seen your discussion (a new chat in your assistant) reads only that text and restates the four sentences. Where it cannot, or where one sentence does not follow from the one before, fix the chain before collecting comments on sentences. Then write a sample of the abstract and introduction, beside the old version if there is one, and agree on it before going through the other sections.
5. Check every number, quotation and citation against the card it comes from. Anything without a source is marked as a question, not filled in.
6. Draft in the voice your style card describes, and keep the terms the paper already uses rather than introducing new names for the same thing.
7. Keep the limits the earlier draft states. If a revision makes a claim broader than the evidence, flag it instead of letting it through.
8. Compare the new version with the previous one claim by claim, not only sentence by sentence, and list what changed. Before handing it over, check it against the points of your style card that apply, the corrections seen once included.

The rules below come from published advice, each with its source. Where your field or venue does it differently, follow your field and write the difference on your style card, which takes precedence over this workflow.

### Genres

| Text | What it must do |
| --- | --- |
| A section of a paper | Open with the context, give the content, close with the conclusion it leads to; each paragraph does the same, and a sentence puts what is known first and what is new last (Mensh and Kording 2017, rule 3; Gopen and Swan 1990). |
| A response to reviewers | Answer every point, each reply opening with a direct answer and quoting the change made in the manuscript (Noble 2017, rules 4, 5 and 7). |
| A cover letter | Tell the editor, in about a page, what the paper finds and why it suits this journal's readers, without repeating the abstract; the journal's guide for authors says what else it expects. |
| An abstract | Tell the whole story on its own: the gap, what was done, the main result and what follows (Mensh and Kording 2017, rule 5). |

### Before handing over

- Every claim is backed by the evidence the text gives, and none is broader than that evidence.
- Every number has been checked against the card it comes from.
- The terms are the ones the paper already uses.
- The limits the earlier version states are still there.
- The points of your style card that apply, the corrections seen once included, have each been checked.

## What you get

A revised section, or an outline of one, with a short note that lists which claims changed, which numbers were checked against which card, and which questions remain for you or your co-authors.

## What needs your confirmation

Facts about the manuscript, such as which version is current, the target submission date and the next step, go onto the project card directly. Whether a claim is strong enough to make, or how to position the paper against related work, is a judgment: the assistant drafts it and submits it with `python3 scripts/ros.py --root personal_vault propose judgment --file <draft> --target <card>`, and it lasts only after you confirm it in your own terminal. A correction of how you write goes to your style card as its skeleton describes: the assistant shows you the draft and adds it only after you agree.

## Sources

- Gopen, G. D., & Swan, J. A. (1990). The science of scientific writing. *American Scientist*, 78(6), 550–558. https://www.jstor.org/stable/29774235
- Mensh, B., & Kording, K. (2017). Ten simple rules for structuring papers. *PLOS Computational Biology*, 13(9), e1005619. https://doi.org/10.1371/journal.pcbi.1005619
- Noble, W. S. (2017). Ten simple rules for writing a response to reviewers. *PLOS Computational Biology*, 13(10), e1005730. https://doi.org/10.1371/journal.pcbi.1005730
