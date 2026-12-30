---
type: technical_report
title: "ReSearchOS: Maintaining the Continuity of Research Judgment"
author_email: "shiyu.hu@ntu.edu.sg"
author_affiliation: "School of Physical and Mathematical Sciences, Nanyang Technological University, Singapore"
updated: 2026-12-24
sensitivity: public
landscape_checked: 2026-12-24
---

[中文](technical-report.zh.md)

# ReSearchOS: Maintaining the Continuity of Research Judgment

Shiyu Hu[^author-note] · Technical report · 24 December 2026 (prototype code as of the same day; downloadable version v1.9.0, Appendix B.1) · Not peer reviewed

School of Physical and Mathematical Sciences, Nanyang Technological University, Singapore

[shiyu.hu@ntu.edu.sg](mailto:shiyu.hu@ntu.edu.sg)

## Abstract

An AI assistant lets a research conclusion be drawn, written down and built upon within a single conversation. The conclusion stays; its basis, the conditions under which it holds and who decided to accept it are often lost. This report introduces **judgment continuity**, the property that these remain distinct and traceable while sources, questions and tools change. It presents ReSearchOS, a system that keeps a judgment together with its conditions and the version of its basis, and hands it back to the researcher when the basis changes. The design follows from a proposition and a governing principle: take research apart until its essentials can be judged, then recompose them accurately into a resumable research state; and execution may be handed to AI, while only the researcher decides what becomes long-term state. Four questions run through the report. Has the basis of a judgment changed? Was it accepted, or only proposed? Do its conditions cover the present use? Once it has come back, was it judged again? The first three shaped the design. Once a correction is written into the notes, the next check finds the judgments that cite the old version; the records separate a proposal from its acceptance, and keep the conditions where the researcher can compare them with the present use. The fourth emerged when we examined the system on a running example, and the records cannot answer it: a review can close with the conclusion exactly as it was, whether or not anyone thought it through. Confirming is not judging again. A tool should therefore bring the researcher back to where judgment is needed, and should not record a confirmation as a fresh judgment. The same principles lead to a **research grammar**, which specifies how a researcher's sentence is taken apart, and to the skeleton of a skill, by which working methods accumulate and are revised.

**Keywords:** human–AI collaboration; research judgment; judgment continuity; source change; design principles.

## 1. Introduction

A researcher working with an AI assistant is choosing between two video tracking methods, $A$ and $B$. A paper has compared them on two groups of videos in which the target always stays in view, and $A$ is better on both. The assistant reads the paper and hands back this conclusion, and the researcher writes it in the notes. Weeks later the paper corrects the numbers for the second group, and $A$ no longer leads there. The researcher, meanwhile, is about to choose a method for another set of videos, in which the target leaves the view and comes back, a case the paper never tested. Not a word of the note has changed, yet half of it has lost its support, and it is about to be used where nothing was tested. (The example is fictional and runs through the whole report.)

The note preserved a conclusion. The ability to do research lies in knowing why a conclusion holds and where it stops holding. The two used to be hard to separate, because whoever wrote a conclusion down had usually read the material and weighed the choices. With an AI assistant, reading a paper, drawing a conclusion and building on it can all happen in one conversation. The conclusion goes into the notes, the reasons stay in the conversation, and the next session, or the next assistant, starts from that one sentence.

Researchers already use generative AI widely; a survey across 20 countries found that they use it mainly for writing [Mohammadi et al.](https://doi.org/10.1016/j.ipm.2025.104350), while the common guidelines of medical journals hold humans responsible for any submitted material that involved it [ICMJE](https://www.icmje.org/recommendations/browse/roles-and-responsibilities/defining-the-role-of-authors-and-contributors.html). Responsibility stays with the person, but the person may think less: in a survey of 319 knowledge workers, those with more confidence in AI reported less critical thinking [Lee et al.](https://doi.org/10.1145/3706598.3713778).

Keeping a conclusion, knowing what supports it and judging whether it still holds are related but distinct. Notes can do the first, and version records can help with the second. The third takes a person who reads the change and thinks again. In the example, neither better storage nor a more accurate model would have been enough: the sentence that went wrong was kept intact, and it was faithful to the paper as it then stood.

What needs maintaining is the relation between a conclusion and three things: its basis, the person who decided on it, and its conditions. Over months in which the material, the questions and the tools all change, these must remain distinct and traceable. We call this property **judgment continuity**. It gives three questions to ask of an earlier judgment, and a fourth once the judgment has come back:

- *(a)* **Basis.** Has the source it rests on changed since it was written?
- *(b)* **Decision.** Was it accepted, or only proposed?
- *(c)* **Scope.** Do its conditions cover the use now being made of it?
- *(d)* **Judging again.** Once it has come back for review, has someone thought it through again?

The first three questions shaped the design of **ReSearchOS**.[^name] When a judgment is written down, its conditions and the version of its basis are kept with it; when the basis changes, the judgment is handed back to the researcher. In the example, once the correction is written into the notes, the next check finds the judgment that cites the old version *(a)*. Proposal and acceptance are recorded separately, and the record notes whether an acceptance was given at the terminal or relayed by an assistant, though not who answered *(b)*. The condition “not the case where the target leaves the view and returns” stands beside the conclusion, for the researcher to compare with the new videos *(c)*.

The fourth question emerged only when we examined the system, and the records cannot answer it. After the correction, the researcher may choose “still holds” without looking closely. A sentence that has lost half its support then carries the version number of the corrected paper and a new date of confirmation, and looks more reliable than before. Confirming is not judging again. This is the main finding of the report.

This report makes three contributions.

**A design philosophy.** Section 2 derives from judgment continuity what the system maintains, who holds the right to decide, the three distinctions behind the first three questions, four design principles, and when the system should shrink.

**A downloadable implementation.** Section 3 starts from the record of a single judgment, writes the philosophy as four equations, and realizes them with local records and command-line tools.

**An examination of the system itself.** Section 4 takes the four questions in turn and shows how far a program can go on each, and which step only the researcher can take.

Two further designs follow from the same principles. The research grammar of Section 5 specifies how a researcher's sentence is taken apart, so that today's use, and what was compared in a review, can be written down as clearly as the judgment itself. Section 6 applies the principles to working methods, which also go out of date and need revising.

Recording versions, finding outdated evidence and separating proposal from acceptance have each been studied in other fields (Section 7). This report brings them together under judgment continuity, and asks what happens after a judgment has been handed back to the researcher.

## 2. Design philosophy

What must a system maintain, and who must decide, if the questions of Section 1 are to stay answerable? The design follows from this one problem (Figure 1).

![**A judgment continues because the researcher returns to it.** **a**, One judgment over a few weeks, following the example of the introduction. An assistant proposes a conclusion, and the researcher adds the conditions and the basis before recording it; weeks later the paper is corrected, the record returns to the researcher, and the researcher judges again. **b**, How the judgment is kept going: a loop of three phases, resume, advance and confirm, with four principles constraining every step; where a simpler practice works as well, the corresponding part of the system should retire. Research is read here as Re Search, to search again.](figures/architecture/researchos-r18-philosophy-en.png)

### 2.1 The problem: judgment continuity

AI assistants have lowered the cost of producing text without lowering the cost of judgment to match. Judgment requires that someone has read the original, knows where the conclusion could go wrong, and takes responsibility for correcting it when it does. Once written down, a conclusion that was thought through and one that was merely let past look the same. Over months of work between people and AI, what has evidence, under what conditions it holds, what is only proposed and what a person has already decided therefore gradually blur together. To maintain judgment continuity is to keep them distinct and traceable.

This position continues a tradition of using computers to augment people: humans and machines take part together in forming problems and making decisions [Man-Computer Symbiosis](https://doi.org/10.1109/THFE2.1960.4503259), and tools serve to increase people's ability to deal with complex problems [Augmenting Human Intellect](https://www.dougengelbart.org/content/view/138/). Research on automation also pointed out long ago that handing the easy parts to a machine can make the hard parts left to people harder still [Ironies of Automation](https://doi.org/10.1016/0005-1098%2883%2990046-8). In research, judgment is such a part.

### 2.2 Proposition and object: take apart, then recompose

The blurring happens when a conclusion, its basis, its conditions and the decision behind it are compressed into one sentence. Recording them separately is taking apart; retrieving them together, when the basis changes or the judgment is needed again, is recomposing. Extended from one judgment to a whole piece of research, this gives the core proposition of ReSearchOS:

> Take research apart until its essentials can be judged, then recompose them accurately into a resumable research state.

**Taking apart** separates what is mixed together in papers, conversations and drafts into parts that can be examined on their own: the conclusion, the evidence, the conditions, and the person who decided. It goes only as far as judgment needs, and stops when a finer split would no longer affect the judgment. **Recomposing** puts the relevant parts back together when work has to continue, without losing sources, scope or counterevidence. Taking apart without recomposing leaves fragments; recomposing inaccurately lets an inference pass for a fact.

Beyond single judgments, continuing a piece of research requires knowing what it is asking, what remains open and what can be done next. Brought together, these form the **resumable research state**, the only object the system has to maintain. It has five components:

1. **Current question**: what actually needs solving now;
2. **Key evidence**: which sources, evidence and relations are in use;
3. **Confirmed judgments**: which conclusions, choices or commitments the researcher answers for. “Confirmed” means only that the researcher accepted them;
4. **Open limits**: what is still unknown, in conflict, out of date or not to be extrapolated;
5. **Next safe action**: how best to continue, given the present evidence and responsibilities.

Papers, projects, tasks and history all serve to restore or change these five. The measure of the system is whether the research can continue, however many or few files it holds.

### 2.3 The governing principle: who has the right to decide

A model may not fill in any of the five components out of nothing; where a reliable source is missing, the entry should say unknown. Confirmed judgments require more than a source: someone must take responsibility for correcting them, and here that person is the researcher. This gives the governing principle:

> AI may help the researcher form, examine and carry out judgments; only the researcher can decide what becomes research state that the researcher answers for in the long term.

To uphold it, a conclusion must be kept apart from its evidence, from a person's decision, and from the situations in which it applies. These three distinctions lie behind the first three questions.

**Evidence and judgment**, for question *(a)*. Evidence can change while the conclusion stays as written, so the two are recorded separately and the version of the evidence is noted. A summary written by an assistant can help in reading the evidence; it is not itself evidence.

**Generation and commitment**, for question *(b)*. An assistant can write a conclusion; answering for it takes a person. Who proposed, who decided and what was changed are therefore to be recorded separately.

**Storage and inheritance**, for question *(c)*. A record can keep any sentence, but only a judgment that the researcher has accepted, and whose evidence and conditions still apply, can serve as a premise for the next step.

Question *(d)* has no counterpart here. The design handed the last step to the researcher without singling out what happens there, and the examination in Section 4 brought it to light.

### 2.4 Four design principles

Two of the four design principles come directly from what precedes. The governing principle, put into practice, becomes **human judgment**. What has been recomposed serves as the premise of the next step, so “recompose accurately” becomes **conditional composition**: a step starts only when its premise has been established. The other two concern time. Tools are replaced, so there must be **records across tools**; sources are corrected, so there must be **correctable accumulation**. Table 1 states the four principles and the error each guards against.

<!-- table: The four design principles -->
| Principle | What it says | Error it guards against |
| --- | --- | --- |
| Human judgment | Only the researcher decides what becomes long-term state; whatever a machine produces is a candidate first | A conclusion nobody decided on is taken as decided because it is written there |
| Conditional composition | A later step starts only when the actual result of the earlier one establishes its premise; unknown does not count as met | Work goes ahead on a premise not yet established |
| Records across tools | Local, readable, versionable sources are authoritative; models and clients can be replaced, and the records do not go with the tool | After a change of model or software, the reasons for a judgment cannot be found |
| Correctable accumulation | A correction narrows only the affected part and does not erase history; failures, unknowns and unverified states are kept as they are. The only exception is when participants or speakers withdraw their own material: the original is deleted and a record of the withdrawal is kept | Those who come later cannot see that a conclusion was changed, or why |

Accumulation is selective. Every additional judgment is one more place to review later, and a person's attention does not grow with the notes. Only conclusions that later work will rely on are worth writing as judgments.

### 2.5 The loop: resume, advance, confirm

To the researcher, these principles appear as a simple loop. **Resume**: at the start of work, retrieve only what the task at hand needs. **Advance**: do the research in the usual tools and in conversation with assistants; the system does not prescribe how. **Confirm**: at the end, ask one question only: what has really changed this time that later work should inherit? If nothing has, write nothing. By design, the loop must stop for the researcher at two points: before something that cannot be taken back, such as sending content outside, deleting, or using data that can be used only once; and before a long-term judgment changes.

Each turn of the loop ends somewhere new: sources are corrected, questions change, assistants are replaced. Conclusions may change with them. Continuity requires that every change have a reason, and that the person who made the decision can be found.

### 2.6 A constraint on itself: the system should be able to shrink

A tool for maintaining judgments must itself be maintained, so it also has to constrain itself. Before any structure is added, someone must be able to say which of the five components of research state it improves; if no one can, by default it stays out. Version 1.7, for example, removed the web interface and the plugin system. The first had become a second to-do list beside the command line, and there was no evidence that the second was actually used. If a strong model with one page of handoff notes under version control can restore the five components just as accurately and with less burden, ReSearchOS should shrink to a smaller form. The evaluation in Section 8 takes its control from this constraint.

## 3. The system, built from one judgment

Of the five components of research state, confirmed judgments ask the most, so the system is built up here from the record of a single judgment. There are two implementations, the **prototype** the author uses and the downloadable version v1.9.0; the command-line tool is called `ros` in both. This section describes the design, and Section 3.8 says how the two differ.

### 3.1 The minimal record of a judgment

To judge a conclusion again weeks later, one needs at least three things: what was said, under what conditions, and on which version of which source. With its conditions and the version of its basis added, the conclusion of the introduction is written into the notes as a small block like this one, called $j$ from here on:

```
> [!judgment] j-a-over-b
> Conclusion: While the target stays in view, A beats B on both groups.
> Conditions: Not the case where the target leaves the view and returns.
> Basis: 01_knowledge/papers/paper.md@6317de02
```

“Basis” points to the researcher's note on the paper. What follows the `@` is a digest, a short code computed from the content of the note that differs as soon as one character changes; it identifies the version at the time. A block may also record the options set aside and the date of confirmation.

The version shows whether the judgment still cites the material read then or a file that now says something else. The conditions show whether a use restates the result or extends it. Only with all three is it possible to judge again.

### 3.2 Architecture: four equations

With records of this kind, the philosophy of Section 2 can be written as four equations, and these fix the skeleton of the system (Figure 2). The first three correspond to the phases of the loop, resume, advance and confirm; the fourth says when a judgment already written should come back.

**Resume.** The proposition first takes research apart and then recomposes it. The taking apart is done when a judgment is written down or a sentence is analyzed. Resuming retrieves the parts so written and recomposes them. The records are local and of two kinds. A **card** is one of the researcher's note files, and judgment blocks like the one above are written in it. The **ledger** is append-only and records proposals, decisions, items to be dealt with and receipts. Let $H_t$ be the local records at time $t$ and $q_t$ the current task. $D$ retrieves from the records the parts relevant to $q_t$, and $C$ recomposes them:

<!-- equation: archstate -->

$$
\widehat R_t = C\bigl(D(H_t,q_t)\bigr) = (Q_t,E_t,J_t,B_t,N_t)
$$

The five terms are the five components of Section 2.2: current question, key evidence, confirmed judgments, open limits and next safe action. The hat means that the state is rebuilt from the records each time and not stored separately. $D$ reads only the records, not raw conversation; Figure 2 calls what it retrieves $Z_t$. Section 5 describes how $q_t$ is obtained from what the researcher says.

**Advance.** An assistant with model $\theta$ produces output from this state. The part of the output meant to be kept as a long-term judgment is a proposal, written $\Delta_t$; what the researcher puts forward is treated as a proposal too:

<!-- equation: archproposal -->

$$
\Delta_t \sim F_\theta\bigl(\,\cdot \mid \widehat R_t\bigr)
$$

**Confirm.** A proposal should be written only if the researcher accepts it and its basis is not out of date; if either is missing, long-term judgments stay as they are. Let $d_t=1$ mean that the researcher accepts, and $\operatorname{cur}_t=1$ that every basis of a judgment is **current**:

<!-- equation: archcommit -->

$$
J_{t+1}=\begin{cases}J_t\oplus\Delta_t, & d_t=1 \text{ and } \operatorname{cur}_t(\Delta_t)=1,\\ J_t, & \text{otherwise.}\end{cases}
$$

In Equations 3 and 4, $J_t$ stands for all accepted judgments in the records; the term in Equation 1 is the part of it relevant to the current task.

When the basis is a source, current means that the recorded version matches the source's present version. When the basis is another judgment, that judgment is called a **premise**; besides matching in version, it must still be in use, have been accepted, and have a current basis of its own. For a judgment with no stated basis, $\operatorname{cur}_t$ is not 1. “Current” speaks only of versions and of the record of acceptance; it does not say that the basis is enough to support the conclusion.

$\oplus$ may add a judgment, update the version of a basis or mark a judgment as history, but it does not rewrite a conclusion already accepted. Marking as history brings no new basis, so by convention $\operatorname{cur}_t=1$ and only $d_t$ counts.

**Hand back.** Sources go on changing after a judgment has been written. Among the judgments still in use, those whose basis is no longer current form the set $T_t$, a list of what should be looked at again. Once the correction to the paper is written into the notes, $j$ is on it:

<!-- equation: archreturn -->

$$
T_t=\{\,j\in J_t : j\text{ still in use and }\operatorname{cur}_t(j)\neq 1\,\}
$$

A judgment is handed back to the researcher if its direct basis has changed or cannot be found, or if a premise cannot serve as a basis because it was never accepted, has been marked as history or states no basis of its own. Its review is then listed among the open limits $B_t$ until dealt with. A judgment that is only waiting for a premise to be settled again is listed for now, without being handed back separately. Judgments marked as history are no longer compared.

![**Four equations carry a judgment from the records to the researcher and back.** From left to right are the local records, the research state, the assistant and the researcher; the last row gives the principle kept at that place, and the text says which equation secures each. 1, Resume: $D$ takes the conclusion, basis, conditions and decider out of the local records, and $C$ recomposes them into the five components of research state. 2, Advance: the assistant $F_\theta$ makes a proposal from the state; the dashed frame means that the assistant can be replaced. 3, Confirm: the researcher's decision $d_t$ lets the proposal be written back to the records, and $H_t$ becomes $H_{t+1}$. The amber dashed line corresponds to Equation 4: after a source is corrected from $v_1$ to $v_2$, the judgments citing it are handed back. $Z_t$ is what has been taken out; $a_t$ is 1 when the proposal is accepted and its basis is current, and 0 otherwise, as in Equation 3. The Form row writes Equation 1 in two steps, and Equation 4 appears only as the dashed line. Monospaced text gives the corresponding `ros` command. The dotted box marks the two main ways in which the implementation also writes a judgment without $d_t=1$: an acceptance relayed by an assistant is written and listed as not yet confirmed, and a direct edit of the card file does not pass through Equation 3 (Section 3.8).](figures/architecture/researchos-r18-architecture-en.png)

At the level of judgments, all four design principles can be read off these four equations; their forms stand in the last row of Figure 2:

1. **Human judgment**: by Equation 3, $J_{t+1}\neq J_t$ implies $d_t=1$. Without the researcher's decision, long-term judgments do not change.
2. **Conditional composition**: let $\operatorname{hold}(j)$ mean that $j$ has been accepted and its basis is current. By the definition of current, the same must be true of every judgment $j$ rests on ($\operatorname{dep}(j)$ in Figure 2); what cannot be decided (Section 3.4) does not count as current.
3. **Records across tools**: Equation 1 contains no $\theta$. Neither $D$ nor $C$ calls a model, and whatever a model takes apart or selects has to be written into the records before it is read. After a change of model, the same records and task still give the same research state (compared on the same day, since deadlines and deferrals depend on the date).
4. **Correctable accumulation**: $\oplus$ does not rewrite accepted conclusions, so after every correction written through it the earlier judgments can still be found, written $J_t\sqsubseteq J_{t+1}$. Old text that is edited away directly, bypassing it, is not covered; material withdrawn by the person it came from is the exception stated in Section 2.4.

Read against the four questions, the equations answer two. Whether the basis has changed *(a)* is $\operatorname{cur}_t$, and whether the judgment was accepted *(b)* is $d_t$. The conditions of a judgment *(c)* are kept in the record but do not enter the equations: whether they still hold, and how far to narrow the conclusion, is for the researcher to judge. Whether the researcher thought again before accepting *(d)* leaves no trace at all. As long as $d_t$ is the same, what gets written is the same.

### 3.3 Two paths: reading and writing

The first two questions are served by two paths, reading for *(a)* and writing for *(b)*, which meet at the ledger (Figure 3, which shows the prototype). Take the correction to the paper. On the reading path, an **adapter** reads the cards into a snapshot of one moment. The **kernel**, the code that evaluates the checking rules, finds that the note on the paper is no longer at the version $j$ recorded, and a review is registered in the ledger. **Triage** orders it among the other matters still open and brings it to the researcher. On the writing path, a proposal records the version of its basis, waits for a decision, and only then is staged, compared with the original text and written into the card. The next reading sees the changed card, and so the writing path leads back to the reading path.

![**Reading changes no card, and writing waits for a decision.** The relations are drawn from the code. Dark arrows are reading and amber arrows writing; thin lines are records written to or read from the ledger. The frame shows where the code sits: solid with a tinted ground for the kernel, dashed for adapters, solid on white for command entries; the ledger and the cards are data, not code. The records of the edit and the verification that follow an attempt are not drawn separately. The dotted line at the bottom is a direct edit that bypasses this path.](figures/architecture/researchos-r18-relations-en.png)

On this path, the arrangement keeps a machine's output a candidate until a decision is recorded; a direct edit still bypasses it (Section 4.2). An instruction to leave the cards alone would be gone with the next assistant; the relation between the parts stays, and it can be checked in the code. The kernel computes only on snapshots and never opens a card. Adapters read and write but do not judge. Triage only orders; it has no means of writing to a card. Nor does the kernel's code refer to the adapters, so the way cards are stored can be replaced without touching the rules.

### 3.4 Basis: how a judgment comes back

A judgment whose basis has changed must be able to come back, and yet the returns must not pile up as a string of reminders. Checks are carried out by **rules**. Each rule says when an **item** is registered and what settles it; the review of a judgment is one kind of item. Three arrangements keep the returns few and in order.

First, checks happen only when someone is working. The system has no timer and no program running in the background; when the researcher or an assistant next runs a command that checks, it goes through a fixed sequence of steps, and one such pass is called a **state boundary** (Figure 4a). On days without work, no reminders pile up. The rules are evaluated on one snapshot before any item is registered, and the **cursor**, which marks how far the last comparison went, moves last, so if a run stops midway, the next one compares from the old position.

![**Checks happen when someone is working, and one matter stays one item.** **a**, One command goes through seven fixed steps. **b**, The same matter stays one item: when the basis changes again its generation goes up by one, a rerun with no change adds no item, and an item that returns after closing is reopened. **c**, Open items enter triage together with the registered research and are sorted into “Today”, “To decide” and one folded line; triage only decides what to look at first.](figures/architecture/researchos-r18-schedule-en.png)

Second, one matter stays one item (Figure 4b). The identity of an item is computed from the rule, the purpose and the object, and has nothing to do with wording. Each time the basis changes, its generation goes up by one. If the paper is corrected three times, the researcher still faces the same review of $j$, now in its third generation; an answer given to the first generation cannot close the third.

Third, items are put in order of urgency (Figure 4c). Triage sets open items against the **registered research**, the pieces of research the researcher has put on record and is responsible for. “Today” holds what is already due, together with all research the researcher leads that is moving. “To decide” holds what has a changed basis, together with research the researcher leads that has long gone unverified or lacks a next step. Work the researcher only supports is folded into one line. The rules run as scripts and call no model; Appendix A.1 gives the six that ship with the system.

Whether an item counts as resolved depends on its checks, and a check can come back unknown. If a check could only pass or fail, a source that cannot be read would have to be let through or reported as an error, and either way “not known” would be recorded as something else. ReSearchOS gives a check a third result. For an item $i$ registered by a rule, let $K(i)$ be the non-empty set of checks declared for it, and let the result $s_\chi$ of each check $\chi$ be pass (1), fail (0) or cannot be decided (?). It counts as resolved in only one way:

<!-- equation: archresolved -->

$$
\operatorname{resolved}(i)\iff \forall \chi\in K(i):\ s_\chi=1
$$

An item does not close merely because the circumstance that raised it has gone: one registered by a rule closes only when a check records a pass or the researcher cancels it with a reason. The causes of an unknown are told apart (Figure S7a in Supplementary Note 7): if a rule has not run or a source cannot be read, the item stays open as work to do. Only what the researcher alone can say is put as a question, and the item is then **waiting**, for instance when a judgment due for review has disappeared and a deletion cannot be told from a rename. While a question waits it is not repeated, and only after it has been withdrawn can it be asked again. An item may also be deferred to a date, and is listed again when the date comes (Appendix A.1 and Supplementary Note 7).

Unknown also decides how a correction travels (Figure 5). When a premise is due for review, whether the judgment resting on it still has a current basis cannot be decided. That judgment can no longer be treated as supported, and it is not yet time to look at it again, so it is listed under its premise and gets no item of its own. Its turn comes once the researcher has kept or rewritten the premise. A correction therefore moves outward along the bases one layer at a time, and judgments that rest neither on this source nor on an affected judgment are never touched. Even when a premise is kept as it was, the judgments after it need one more confirmation, because what they recorded is the premise's previous version.

![**A correction travels one layer at a time, and stops in front of the researcher at each layer.** The five planes show the same network of judgments at the close of five sessions. Circles are judgments, files are sources, and arrows run from a basis to the judgment that rests on it; vertical lines join the same judgment across sessions. $a$ is the $j$ of Section 3.1. After the paper is corrected, $a$ and $b$, which rest on it directly, go back to the researcher first, and five others are listed under their premises; each layer is handed back only when its premises are settled. The example is fictional; the states in each plane match a run of the program.](figures/architecture/researchos-r18-network-en.png)

### 3.5 Decision: how a judgment is written

What the researcher decides has to reach the card without being blurred on the way. If only “confirmed” is recorded, those who come later cannot tell who decided, whether the file was changed, or whether the change was verified. Writing is therefore split into five acts, proposal, decision, edit, verification and receipt (Figure 6), and each keeps its own record, because each shows something different. The record of a decision, for example, shows the entry point through which it was accepted or refused, and nothing about how it was reached.

![**Five acts leave five records, and two gates ensure that what is written is what was decided.** The top row shows the five acts, and the diamonds are the two gates. The middle row shows the five records they leave, each with what it does not show. The bottom row shows three ways back: a stale basis means proposing again, a card changed by someone else means no write, and a write can still be undone afterwards.](figures/architecture/researchos-r18-protocol-en.png)

Two gates ensure that what is finally written is what the researcher decided on. Before the decision, if the basis is no longer at the version it had when proposed, the proposal lapses and has to be made again. Before the edit, if another session or a manual edit has changed the card in the meantime, the changed text is kept and this write does not happen.

### 3.6 Bounded goals: what counts as done

Saying that a round of work is done is harder than closing one item, because the scope can shrink along the way and what is still waiting can go unmentioned. The system first freezes the question, then runs, and finally announces the result against the scope as frozen (Figure 7). A round of work run in this way is a **bounded goal**. What is frozen is the question, the purpose, the scope, the rule version, what must be kept, the authorization, the budget (a limit on checks, questions and reopenings) and the source versions. By design, the standard for “complete” therefore cannot change along the way, and content outside the scope can be read only through an interface declared in advance.

![**“Complete” is measured against the scope frozen at the start.** **a**, The eight things frozen at the start. **b**, Completion looks only inside the scope; content outside it does not count, except through a declared interface. **c**, The run goes to its first stop. What is waiting or deferred stays to the end, and an edit awaiting confirmation counts as unfinished even when deferred. **d**, Four endings. Only the first two count as complete, and the second lists what is still waiting item by item.](figures/architecture/researchos-r18-goal-en.png)

There are four endings. With nothing left open, the goal is complete. With only waiting items and deferrals not yet due, it is also complete, but they must be listed one by one. An edit awaiting confirmation still blocks completion, even if deferred. Running out of budget, or the researcher stopping midway, does not count as completion. v1.9.0 approximates such a goal with a session, in which `ros today` freezes the scope and sets the budget and `ros close` reads off the result; Supplementary Note 7 compares the two.

### 3.7 Functions and task extensions

Together, these parts give the researcher the functions in Table 2. Every row says what is left to the researcher; a **vault** is the folder of notes the system works on. Status refers to the downloadable version v1.9.0; Appendix B.3 gives the qualifications, and collects the six design choices behind the parts with what the more direct way would lose.

<!-- table: The functions of ReSearchOS, by the three phases of the loop -->
| Task | What the system does | Left to the researcher | Status |
| --- | --- | --- | --- |
| **Resume** | | | |
| Continue after a break | `today` lists what is waiting to be decided; `state` gives the question, evidence, judgments, items to do and next step of one piece of research | Which to deal with first | Implemented |
| Bring in an assistant | `context` selects the relevant cards and records what was provided | What may be provided | Implemented |
| Review after a source is corrected | `recheck` lists the judgments citing the old version and what changed | How the judgment should now be stated | Implemented; the correction must first be written into the notes |
| **Advance** | | | |
| Turn a sentence into a comparison | Takes the sentence apart, connects it to records and fills in the comparison sheet (Section 5) | Whether to start; what counts as passing | Design only |
| Use a conclusion in a new situation | Stores the conditions of the judgment | Whether the conditions are still met | Partial: no automatic reminder |
| Handle a recurring task | A task extension declares the materials, outputs and confirmation points | Which extensions to enable | Implemented: three examples, off by default |
| **Confirm** | | | |
| Keep a conclusion | `propose` registers a proposal; `admit` checks whether its direct basis is out of date | Whether to accept | Implemented: writes only in the user's own vault |
| End a session | `close` lists the changes of this session and the items still open | Accept, defer or cancel | Implemented |
| Revise a checking rule | `rules` lists the rules, and `propose rule` registers a revision | Whether to revise | Implemented: writes only where the vault keeps its own rules |

Tasks in research recur, and the system should be able to take on a new kind without changing who accepts judgments. Such a task can be written as a **task extension**, a declaration file that states the materials a task needs, the result it delivers and the steps a person must confirm; it can be installed, disabled and uninstalled. The downloadable version comes with three examples: method comparison, entry into another field and session handoff. When the material is insufficient or the methods are not comparable, for instance, the method-comparison extension returns the differences still unresolved and does not force a ranking. By design, each step of an extension must be expressible in the steps the core already has (Supplementary Note 3).

### 3.8 The two implementations

The two implementations treat an acceptance alike. In the user's own vault, the downloadable version edits the card once the researcher has accepted and leaves all five records, as the prototype does. The demonstration vault that comes with it, on which the example of Section 4 runs, only prints the change, to be pasted in by hand and confirmed afterwards at the terminal, so only the proposal and that later confirmation are recorded. What the prototype adds is a route by which it can start a model itself; the downloadable version never does. When the researcher says yes in conversation and an assistant runs the command, this report calls it a **relay**; it does not count as a decision made by the researcher at the terminal.

In the implementation, Equation 3 has two main exceptions. A direct edit to a card file does not pass through it (Section 4.2). Where `ros` writes the card, it also writes an acceptance that an assistant carries out on the researcher's behalf; such an acceptance does not count as $d_t=1$, and `ros today` lists it as not yet confirmed. Appendix B.3 gives the remaining exceptions and the status of each principle, design choice, equation and function; Supplementary Notes 5 and 7 give the exact definitions.

## 4. Maintaining judgments: putting the four questions to the system

This section takes the four questions in turn, using the example of the introduction. The first three test the distinctions drawn in Section 2.3; the fourth asks what happens once a judgment is back. Figure 8 shows, for each, how far the program can go and what is left to the researcher.

![**On each question, the program's part ends where the researcher's begins.** On the left is what the program can show, on the right what only the researcher can do; in each row, neither can stand in for the other. The rows follow questions *(a)* to *(d)*; the first three were derived from the design philosophy, and the last was found by the examination.](figures/architecture/researchos-r18-distinctions-en.png)

### 4.1 Has the basis changed? A program can find out

In the example the basis has changed, and the program finds it. Once the researcher has written the paper's correction into the notes, the next `ros` command that checks recomputes the digest, finds that it no longer matches the version $j$ recorded, and lists $j$ as due for review (Figure 9). This step does not depend on anyone remembering that $j$ was written weeks ago, and a change of model does not affect it. If nobody deals with the item, it stays open through later sessions.

![**The assistant changes, but the judgment stays in the same record; when its source changes, it returns to the researcher.** The numbers correspond to the four steps of Figure 1a. An assistant proposes $j$ and the researcher accepts it, on the basis of version 1 of the paper. Once the paper has been corrected to version 2 and the correction written into the notes, the basis of $j$ has changed (amber dashed line), and not a word of its text has. The next check compares versions and hands $j$ back to the researcher. The researcher in the figure narrows it to $j'$, and the original $j$ is kept as history.](figures/architecture/researchos-r18-core-en.png)

What to do about the change is left to the researcher. A software build system can regenerate its products when an input changes; a research judgment has no such recomputation. The program compares two digests, so a corrected typo and an overturned result raise the same reminder, and the researcher judges which matters. In this example the right change is to narrow $j$ to $j'$: “While the target stays in view, $A$ beats $B$ on the first group”. The correction did not touch the first group, so that part of the evidence still stands. The original $j$ is marked as history and stands beside $j'$. This is correctable accumulation at work: a correction changes how far a conclusion holds and keeps where it came from.

### 4.2 Was it accepted? Proposal and acceptance are recorded separately

The record tells a proposal from an acceptance, and says through which entry point the acceptance came: the terminal, or an assistant's relay. A judgment written by an assistant should first be registered as a proposal, and the researcher decides whether to accept it. Where `ros` writes the card, an acceptance relayed by an assistant is marked as such, in the ledger and on the card, as awaiting the researcher's own confirmation.

The record does not reach the person behind the entry point: the program does not identify who answered at the terminal. A direct edit to a card bypasses `ros` altogether. Changing the version number by hand closes the review and opens a separate item awaiting confirmation, and the edit is attributed to no one.

Over a longer stretch, the exchange of proposal and acceptance is what moves a piece of research forward (Figure 10). Over three sessions the assistants propose six judgments; the researcher settles four, declines one, and leaves one open. Only the settled ones enter the record. After the paper is corrected the direction reverses: $a$, which is the $j$ above, and then $e$, which has $a$ as its premise, return from the record to the researcher. The assistant changes in the second session, but the record is unbroken, and the new one can propose from where $a$ was left.

![**Research moves forward as proposals are settled, and turns back when a source is corrected.** From top to bottom are the assistant, the researcher, the record and the sources; from left to right, three sessions. Dark arrows run down: a proposal is settled by the researcher and written into the record. Amber arrows run up: after a source is corrected, a judgment is handed back to the researcher. $a$ is the $j$ of the text, and $a'$ the narrowed $j'$. The example is fictional and is a different run from that of Figure 5; the order of proposals, decisions and returns matches a run of the program.](figures/architecture/researchos-r18-interaction-en.png)

### 4.3 Do its conditions cover the present use? For now, only a person can compare

The conditions are there to be read, and the comparison is left to the researcher. Suppose the paper had never been corrected, and the researcher, choosing a method for videos in which the target leaves the view, simply used $j$. The basis is at its current version, and the program has nothing to report. What can stop this misuse is the line “Not the case where the target leaves the view and returns”, once someone reads it.

The program is equally silent when the misuse is written up as a new judgment. The author ran a separate test with the source unchanged and registered “When the target leaves the view and returns, $A$ also beats $B$” as an assistant's proposal, with the same note as its basis. The proposal did cite the current version, so it was not refused. After it was confirmed, one judgment that excludes this case and another that draws a conclusion about it stood side by side, and the program pointed out no conflict.

Whether a given condition matters depends on what the conclusion is to be used for today, and that is not in the notes. A language model can point out that two judgments may conflict, but that is one more proposal for the researcher to decide on. For conditions to be compared automatically, today's use would have to be written down just as clearly; this is the half that the design in Section 5 addresses.

### 4.4 Was it judged again? Confirming is not judging again

This is the question the records cannot answer. Go back to the point after the correction and before $j$ is narrowed: $j$ has been handed back and the change listed. Suppose the researcher does not look closely and chooses “still holds, reconfirm”. Under the settings of the demonstration vault, the program prints a new judgment block, with the basis moved to the corrected version and the conclusion as it was. Once the block is in the card, the next check closes the review; confirmed once more at the terminal, it lets the session end as complete (Figure 11a). The notes now say that $A$ beats $B$ on both groups, on the basis of the corrected paper. What the corrected paper says is that $B$ is slightly ahead on the second group.

![**In this example, the reconfirmed card is the same whether or not the change was read.** **a**, What the downloadable version v1.9.0 prints under the settings of its demonstration vault; the amber text on the right is commentary. Reconfirming replaced only the version of the basis, and the conclusion still says “both groups”; pasted in as it is and confirmed, it lets the session end as complete. **b**, Three ways of handling the same correction, each set against what version 2 of the paper says. The two reconfirmations leave the same card, which still claims group 2; narrowing leaves a different one. In all three the review is closed.](figures/architecture/researchos-r18-closure-en.png)

Every step follows the design. A review closes when the version the judgment records is the current version of its source, and reconfirming is exactly what makes the two match. (Deletion, marking as history and a few similar cases are treated separately.) The trouble lies in what this match means. At least three different things surround a review: **the judgment cites the current version of its source; someone has confirmed the judgment; someone has gone through the change and thought again about whether it holds.** The records can show the first. For the second, they show the entry point through which the confirmation came, but not who answered. For the third, they show nothing: not whether the change was displayed, nor whether anyone read it. Running `ros recheck` to see the change before confirming leaves the same card as confirming directly; the ledger gains only one line for the run, which does not say which command it was.

The danger is that once the first two are recorded, the third looks as if it had happened too. Before the review, the system at least reported that the basis of $j$ had changed. After such a review, the notice is gone, and the conclusion that has lost its support carries the latest version number and a date of confirmation. For a later reader it may be harder to notice than a judgment that was never reviewed.

In the author's own records of use, too, most reviews ended with the judgment reconfirmed as it stood. Between 17 September and 20 December 2026, reviews of a changed basis closed 185 times. In 53 of these, the researcher had not yet confirmed the judgment in person, and under the prototype's rules at the time the check was recorded as passed without comparing versions. Of the remaining 132, 123 reconfirmed the judgment as it stood, 3 rewrote it, and 6 deleted it or marked it as history. Most of the reconfirmations were relayed by an assistant; such relays took effect directly at the time, and since 18 December have been registered only as proposals. It may be that most changes never affected the conclusion, that confirming had become a habit, or that the assistant confirmed on the researcher's behalf and the researcher took no part. The existing records cannot tell these apart. **The system kept the judgments, but it cannot answer whether they were thought through again.**

### 4.5 What this asks of the design

More confirmations will not solve this problem. The more there is to confirm, the more likely the researcher is to skip a close look or let the confirmations pile up. Of the 146 judgments the prototype read as of 20 December, 58 had been accepted through an assistant's relay and were still waiting for the researcher to confirm in person.

A better improvement is for the records to stop treating a confirmation and a fresh judgment as one act. The change should be shown before the confirmation; a confirmation made after seeing it should be recorded separately from a direct one; and a conclusion kept as it stood should carry the reason the change does not affect it. In v1.9.0, `ros recheck` lists the change, but does not require looking at it first and does not record whether it was looked at; the other two remain to be implemented. Records of this kind ensure that a confirmation is not presented as a fresh judgment. Whether the researcher really judged again, and how much a written reason helps, is the question of the second evaluation in Section 8.2.

The fourth question also adds to the governing principle of Section 2. Leaving the right to decide with the researcher is necessary but not enough: the right can be exercised through a confirmation, and a confirmation cannot stand in for a judgment.

## 5. A research grammar: taking a sentence apart until it can be judged

### 5.1 Starting from two gaps

The last two questions of Section 4 stop at the same place: something that was said or done was never written down. For *(c)*, the conditions stand beside the judgment, but what is being asked today is not written anywhere, so the two cannot be compared. For *(d)*, a review leaves the decision “still holds”, but not who compared the judgment with which version of the source, by what standard and with what result. The judgment has been taken apart until it can be checked; what is said around it has not yet been taken apart.

The **research grammar** specifies how a sentence the researcher says is taken apart and how its parts connect to existing records. Researchers speak as they always do and need not learn it; the system does the taking apart. It is the proposition of Section 2 applied to a sentence, and of the five components of research state it is meant to improve the current question and the next safe action. This section gives its design, which v1.9.0 does not yet include.

Two of its ideas have precedents. The language/action perspective treats speaking as acting and designs systems for cooperative work on that basis [Language/action perspective](https://doi.org/10.1207/s15327051hci0301_2). Preregistration asks for research questions and the analysis plan to be fixed before the results are seen [Preregistration](https://doi.org/10.1073/pnas.1708274114). The grammar applies the first to what a researcher says to an assistant, and the second to the comparison sheet.

### 5.2 What a sentence holds

After the paper is corrected, the researcher of the example says to the assistant: “Group two was corrected. Reuse the old result if you can. For videos where targets leave, compare $A$ and $B$ again.” The sentence holds something that has happened (group two was corrected), a request (compare $A$ and $B$ again), and something agreed that goes with the request (reuse the old result if you can). “Videos where targets leave” is not an element of its own; it says what is being compared.

The grammar sorts such elements into two groups (Table 3). The first holds actions that have happened or are taken on the spot, and whose record does not change afterwards. There are five: ask, decide, make, check and send. The other group changes as the research goes on, and has four: what someone wants to do or is asking, what has been agreed, how things stand, and who holds which view. A link to a record is not a further group: it is written in the record that makes it and names the version it points to, as $j$ points to $v_1$ of the paper. In the sentence above, the correction is something made, the new comparison is an ask, and the reuse of the old result is something agreed. Keeping them apart prevents a view from being recorded as a decision, or a question from being taken for an instruction. The review of Section 4.4 can be read the same way: whether or not anyone read the change, its record holds a decision with no matching check. If a check is recorded only when it was made, and its absence is left visible, the two are no longer recorded as one.

<!-- table: Nine kinds of element in a sentence -->
| Element | Example (fictional) | Not the same as |
| --- | --- | --- |
| **Ask** (Request) | “Compare $A$ and $B$ again” | The other side has agreed |
| **Decide** (Resolve) | “Use $A$ for these videos” | $A$ is in fact better |
| **Make** (Realize) | The authors corrected the numbers for group two | The correction is right |
| **Check** (Review) | Read against the corrected paper, $j$ fails on group two | All of $j$ is wrong |
| **Send** (Release) | The result of the comparison goes to a collaborator | The collaborator has read it or agrees |
| **Wanted or asked** | “Does it still hold once targets leave?” | An instruction to start now |
| **Agreed** | “Leave the test videos until the end” | Evidence for a conclusion |
| **How things stand** | “The old videos no longer open” | Someone decided to stop using them |
| **Who holds what** | “I still think $A$ is better” | A decision, or a checked result |

What the assistant should do also depends on how much weight a request carries. “Compare again” is to be carried out, and work can start. “You could compare again” gives permission: what it names may be done, and where it leaves a choice open the assistant first says which it would take. “Should we compare again?” asks for advice, and an opinion comes first.

### 5.3 From a sentence to a comparison

Once taken apart, the parts have to be connected to the records. Whether the old result can be reused depends on which records the sentence touches. The correction changes the basis of an existing judgment $j$, and $j$ states that it does not cover targets leaving the view, so the old result cannot answer the present question and a new comparison is needed (Figure 12).

![**The researcher is asked only for what the sentence and the records leave open (a design).** The researcher speaks in the ordinary way; the system takes the sentence apart and connects each part to one version in the records. The source has gone from v1 to v2 and judgment $j$ never tested such videos; these two only show that the old result cannot be reused, and they do not enter the comparison. The sentence and the records fill in the rest of the comparison sheet except what counts as passing, so only that is asked, and the researcher answers “fewer losses”. The two arms differ in one slot, the method. The result goes to the researcher first; only after it is accepted or narrowed is a new judgment added on the judgment line, and the earlier one stays as it was.](figures/architecture/researchos-r18-grammar-en.png)

When a sentence asks for a comparison, the system also fills in a **comparison sheet**: what is compared, what is held fixed, the one thing that varies, what counts as passing, and what must not be touched. Whatever the records can supply is filled in first; the rest is marked as proposed, for the researcher to settle. A comparison that can be repeated and is within budget may run first, and its result then says only whether the proposed standard was met; when the data can be used only once, the standard has to be settled before the run. In a bounded goal (Section 3.6), the sheet is frozen together with the scope. The request, the records it connects to and the completed sheet together form the current task $q_t$ of Equation 1. The task $q_t$ is what is to be done this time; $Q_t$ is the question the research has to answer.

Taking a sentence apart relies on a model and can go wrong. The original words are therefore always kept, unless the person withdraws them; the parts, like any proposal in Equation 2, are only candidates, and everything filled in is marked. A wrong reading can be corrected against the original words. A decision in what the researcher says can set an assistant to work, but it is not $d_t=1$; to become a long-term judgment it still has to be registered as a proposal (Equation 2) and accepted (Equation 3). A different model may take the sentence apart differently and so change $q_t$; the statement in Section 3.2 that the same records and task give the same research state assumes that $q_t$ is already fixed.

Table 3 sorts what is said, while the five acts of Section 3.5 divide one act of writing, and the two do not correspond one to one. The capitalized names are used only in this section and are unrelated to the $\operatorname{resolved}$, checks and reviews of Section 3.

## 6. Skills: accumulating and revising working methods

### 6.1 Methods face the same problems as judgments

Judgments are not the only thing a researcher carries from one piece of work to the next. There are also ways of working, and these are often hard to write as a conclusion: what standard a figure must reach before it is finished, or why an argument reads smoothly and still fails to persuade. Collaborators can pass such experience on over years of working together. An AI assistant, in each new conversation, has only what has been written down.

Once written down, methods run into the same problems as judgments. A rule goes out of date and gets applied where it does not fit, and a rule written wrongly is carried out faithfully by every assistant. The principles of Section 2 therefore apply to working methods too: the researcher decides what becomes a long-term rule, a rule carries its reasons and its scope, and a correction keeps the history. Following this idea, the author has organized sixteen **skills** in the version used for the author's own work; each is a written account, addressed to an assistant, of how one kind of task is done. A task extension (Section 3.7) declares what a task needs and delivers; a skill explains how to do it well. Of the five components of research state, skills serve the last, the next safe action.

### 6.2 How the sixteen skills connect

The relations among the sixteen skills are easiest to see in a piece of work that has been revised several times and is still not right (Figure 13).

![**Reasoning is settled before the work is made, and a recurring mistake sends the method back for revision.** **a**, The order of a piece of work: settle the reasoning, make the work, check, wrap up; if the check does not pass, the work goes back for revision. **b**, Two skills run throughout: dividing the work comes before anything begins, and a handoff between models can happen at any step. **c**, When the same mistake appears again, the retrospective and the health check, which includes restructuring, deal with it, and the revised methods are used at every later step.](figures/architecture/researchos-r18-skills-en.png)

When a finished piece is unclear, the cause is often one step back: what to ask, and why to ask it that way, was never settled. Reasoning therefore comes before form. The research scan, the logic of a paper or a talk and collaboration across disciplines come first; figures, slides, proposals, rebuttals and work on others' drafts then give the argument a suitable form, while experiments test the idea and may overturn it.

Once the work is made, its maker cannot be its only checker. A blind reviewer, who does not see the author's reasons, judges only whether the work holds up, and the work is wrapped up only after it passes. If the same mistake appears again next time, more than the piece at hand has to change: the retrospective finds out what is wrong with the rule, and the health check deals with rules that conflict or sit in the wrong place.

Two more skills run throughout. Dividing the work distinguishes which parts can proceed independently and how much judgment each needs; handoff between models lets any step be done with a different model. At every step there are decisions that stay with the researcher, among them what to keep from a finished round.

### 6.3 The skeleton of a skill

The sixteen skills differ in content and share one structure of two layers (Figure 14). The skeleton says which parts a skill consists of and how it is revised, and other researchers can adopt it; Table 4 gives the reason for each part. The contents are each researcher's own tasks, standards and preferences, and stay in that researcher's records.

![**The skeleton of a skill can be shared; what fills it is each researcher's own.** **a**, The four parts and the way they are revised can be shared; what the retrospective finds goes back to the canon, and the researcher decides whether and how to revise. **b**, Another researcher is imagined adopting the same skeleton and filling in different contents.](figures/architecture/researchos-r18-skeleton-en.png)

<!-- table: Why a skill needs each of its four parts -->
| Part | Why it is needed |
| --- | --- |
| Entry | An assistant reads it every time, so it has to be short; when the model or tool changes, only this part needs rewriting |
| Canon | Holds the method, the reasons and the standard for done. A rule made only of steps fits only the cases already seen, and the reasons show when not to follow it; where it and the entry disagree, the canon prevails |
| Corrections | Separates an occasional slip from a defect in the rule itself |
| Retrospective | Prevents the same rule from merely being stressed once more |

Four of the sixteen, blind review, handoff between models, the skill retrospective and cross-discipline collaboration, are general methods and come in full with the downloadable version v1.9.0. The other twelve reflect the author's personal standards; their division of work, relations and skeleton are described here, and their specific methods are not distributed with the system.

### 6.4 How skills are revised

A retrospective is triggered by the records, not by impressions, though someone has to run the check against them. The researcher sets the condition, for example that the same correction recurs in several projects within a period of time.

The question for a retrospective is why the rule did not work: it was never written down, it was written but not followed, it was written wrongly, or it conflicts with another rule. The four causes call for different changes. A rule written wrongly is the hardest to find, because the assistant followed it every time. The researcher decides on the change, and the count starts again. This is correctable accumulation applied to working methods: a changed source sends a judgment back to the researcher, and a repeated mistake sends back a method.

## 7. State of research and positioning

What to do with a conclusion after its evidence changes has been studied in many fields. This section follows a correction from the changed source to the second judgment: whether it reaches the conclusion, whether a system can find what is affected, to whom the result is handed, and whether that person judges again (Figure 15). What follows compares the mechanisms each work reports, with the literature checked up to 24 December 2026; Supplementary Note 4 gives a more detailed comparison.

**Corrections often fail to reach the conclusion.** A retraction is the most visible change a source can undergo, yet its effect often stops there. Retracted biomedical papers continue to be cited: of 13,252 citation contexts written after a retraction, only 5.4% mentioned it [Hsiao and Schneider](https://doi.org/10.1162/qss_a_00155). Another study removed retracted trials from 3,902 meta-analyses; the pooled effect changed direction in 8.4% of them and changed statistical significance in 16.0% [VITALITY Study I](https://doi.org/10.1136/bmj-2024-082068). Language models given search results miss such changes too. When the results stated the retraction and the prompt asked for a warning, 10.2% of answers still recommended retracted papers without one [Ha et al.](https://aclanthology.org/2026.findings-emnlp.2070/).

**Systems can find the affected conclusions, and mostly deal with them on their own.** A truth maintenance system follows justifications recorded beforehand and automatically withdraws beliefs that have lost their support [Truth maintenance system](https://doi.org/10.1016/0004-3702%2879%2990008-0), and a build system rebuilds the products whose inputs changed [Build systems à la carte](https://doi.org/10.1145/3236774). Memory systems for agents are taking the same path: Graphiti invalidates facts that have been contradicted [Zep](https://arxiv.org/abs/2501.13956), and PACMI and StateGraph go on to find what has lost its support along the dependencies [PACMI](https://arxiv.org/abs/2610.05732) [StateGraph](https://arxiv.org/abs/2611.02912). EviGraph, an autonomous research system, inspects its chains of evidence and regenerates everything downstream of the earliest weak node [EviGraph](https://arxiv.org/abs/2608.04738). Assay binds an assistant's claims to the code they cover and its dependencies; any change makes them stale until they are attested again, and only the riskiest changes and escalated disputes require a person's approval [Assay](https://arxiv.org/abs/2609.36170). This works when the conclusion can be recomputed from its evidence, or when the system is allowed to rewrite conclusions. Neither applies to a judgment that a researcher writes in natural language. Nor is there yet good reason to let a model judge in the researcher's place: in an evaluation with more than 25,000 runs of research agents, 68% of the sampled reasoning traces ignored evidence at some point, and only 26% showed a belief revised after refutation [Ríos-García et al.](https://arxiv.org/abs/2604.18805).

**Handing changes back to a person is well established in engineering.** In safety-case maintenance, early work proposed marking evidence with versions and finding what is out of date automatically, leaving developers to analyze whether it still supports the claim [Jaradat et al.](https://arxiv.org/abs/1404.6846). Later work uses the structure of the argument to reduce false flags, and separates “needs revising” from “needs rechecking” [Kokaly et al.](https://doi.org/10.1007/978-3-319-66266-4_5). Requirements tools ask the team to mark whether a link is still valid after one end of it changes [Link validity](https://www.ibm.com/docs/en/engineering-lifecycle-management-suite/lifecycle-management/7.0.3?topic=management-link-validity). A code host can be set to dismiss an approval when the code changes after it was given, so that the work must be approved again [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Living systematic reviews search regularly for new studies and leave it to the authors to judge whether the conclusions need changing [Cochrane living systematic reviews](https://resources.cochrane.org/sites/resources.cochrane.org/files/uploads/inline-files/Transform/201912_LSR_Revised_Guidance.pdf).

**Claim ledgers bring this practice into research, and are the closest to ReSearchOS.** One system, built for regulated domains, binds claims to passages of evidence and, when a source is retracted, follows the links to the claims affected [Provenance-native wiki](https://doi.org/10.53941/aiet.2026.100010). One paper keeps a ledger of its own quantitative claims and flags a claim as stale when the fingerprint of its data changes [Provable discourse](https://arxiv.org/abs/2603.10450) (Section 5.9 of that paper). ClaimLedger can read claims from the author's own Markdown notes and gives them stable identities, evidence bindings and a lifecycle; a generator can only propose, and a verifier checks admissibility, and only a commit controlled by a human can authorize [ClaimLedger](https://github.com/dgedge/claimledger). ResearchLoop records the scope of a claim and can admit it at a narrowed scope [ResearchLoop](https://arxiv.org/abs/2605.28282). Discourse graphs record questions, claims and evidence in the researcher's own notes [Discourse graphs](https://arxiv.org/abs/2407.20666). ReSearchOS differs mainly in what follows a change of source: instead of only marking a judgment as stale, it opens a review that stays one item across sessions until the researcher deals with it. The judgment itself remains natural language in the researcher's notes, and a narrowed judgment stands beside the original. None of these five systems reports all three.

**Whether the person then judges again has the least evidence.** Research on automation has long shown that people rely too heavily on what a machine suggests; experts do so too, and training and instructions do not prevent it [Parasuraman and Manzey](https://doi.org/10.1177/0018720810376055). One study followed 400 reviewers of code written by AI: as they gained experience, their approval rate rose from 30.1% in the early period to 36.8% in the late one, and their inline comments fell by about a fifth. The authors find this most consistent with habituation, though they cannot rule out that the code itself improved [Habituation at the Gate](https://arxiv.org/abs/2606.22721). The answer of git-signoff is to have an assistant ask questions before a merge; the reviewer explains what changed, why, and which risks are accepted, and only then is a sign-off recorded; the interview can be skipped, but the skip is recorded [git-signoff](https://arxiv.org/abs/2612.13894). It guards the moment code is merged, whereas this report is concerned with the moment the basis of a judgment made long before changes. Asking for a reason can also become a formality. In a small pilot, a check stopped passing once the format or rules of its source changed, and AI agents had to repair their checker or sign again with a written justification; when a unit of measurement changed, they signed again without fixing the error [Certified Wrong](https://arxiv.org/abs/2612.23811).

![**ReSearchOS aims at the corner where the researcher decides and the record says why.** Across, who decides once the basis has changed; upward, how much is shown by the record each mechanism requires, leaving optional comments aside. Placement follows the mechanism each work reports and does not compare performance. ReSearchOS v1.9.0 records confirmation of the new version; the dashed arrow points to the design of Section 4.5, in which a judgment kept as it stood carries the reason why the change does not affect it.](figures/architecture/researchos-r18-landscape-en.png)

Existing work has done each step in part: finding the change, handing it back to a person, asking for a reason. ReSearchOS aims to join the three on a single judgment (Figure 15, top right). Version v1.9.0 finds the change, hands it back and waits for confirmation, but cannot yet guarantee that the confirmation is the researcher's own (Appendix B.2); recording a reason is the design proposed in Section 4.5. Making people think before they accept AI advice reduces overreliance [To Trust or to Think](https://doi.org/10.1145/3449287), but what was tested there was new advice. For an old judgment whose basis has changed, whether seeing the change before confirming really leads a person to judge again has not been tested directly in the literature we found, and it is the question of the second evaluation in Section 8.2.

## 8. Discussion

### 8.1 Scope

ReSearchOS is meant for research that runs for weeks to months, in which later work builds on earlier judgments, sources may be corrected, and assistants or collaborators also put forward conclusions. Its role is concentrated at the points where a source changes or someone proposes a conclusion. For a short project whose sources will not change and whose conclusions all come from one person, one clear page of handoff notes is enough.

### 8.2 Evaluation design

The evaluation puts to the system what the examples of this report cannot settle. The first study bears on questions *(a)* and *(c)*, the second on *(d)*, and the third on the grammar.

**Do judgments return to the researcher more reliably?** By the constraint of Section 2.6, the control should be the strongest simple practice. Figure 16a compares three arrangements: a strong model with one page of handoff notes under version control; the same model with judgment blocks that record source versions, left to compare them itself; and ReSearchOS. The second matters most: it tests whether the rest of the system adds anything beyond the judgment blocks themselves. The tasks must include source changes that fall between two sessions, and between a proposal and its acceptance. Two outcomes should be measured: judgments that should have been looked at again and were not, and judgments used beyond their conditions without anyone noticing.

![**Three studies, each with its own comparison and its own measures.** This is a plan; no study has been run. **a**, I is a strong model with one page of handoff notes under version control; II is the same model with judgment blocks that record source versions, comparing the versions itself; III is ReSearchOS, in which an item keeps its identity across sessions and is closed by a check or a decision. The three cases are separate, and in each the version of a directly cited source changes. In case 1, III hands the judgment back at the next check; in case 2, `ros admit` refuses the proposal. The open number marks a limit of v1.9.0: in case 3 the judgment is still written, and a review is registered at once (Appendix B.3). **b**, Three kinds of change are planted in the sources and crossed with three ways of closing a review. **c**, Researchers and the model take the same instructions apart, and the same model also works without the grammar.](figures/architecture/researchos-r18-evaluation-en.png)

**Once back, are they judged again?** The number of closed reviews cannot answer this question. The test can plant three kinds of change in the sources, those that overturn a conclusion, those that only narrow where it holds and those that do not matter, and compare three ways to close a review (Figure 16b): confirming directly; confirming after the change has been shown; and closing only after writing a reason or rewriting. The correction in this report's example is of the second kind: part of the conclusion still holds, so confirming it as it stands does not look wrong. What to measure is how many judgments still disagree with the source after closing, how much more time the researcher spent, and whether another reader can tell from the records which judgments were really made again.

**Is a sentence taken apart correctly?** Several researchers can each mark the requests, decisions and views in a set of instructions, and the model's version can be compared with theirs (Figure 16c). In another condition the same model works without the grammar. What to measure is how often a question is taken for an instruction or a view recorded as a decision, how often work has to be redone because the researcher and the assistant understood the setup differently, and how often the researcher is interrupted.

Beyond these three questions, researchers' own understanding should be measured separately: whether, without the assistant, they can state the basis and scope of a judgment. A meta-analysis found that combinations of humans and AI do worse on average than the better of the two alone [Human–AI combinations](https://doi.org/10.1038/s41562-024-02024-1), and other experiments found that AI changes human judgment, often without people noticing [Human–AI feedback loops](https://doi.org/10.1038/s41562-024-02077-2). The quality of output is therefore no substitute for measuring understanding.

### 8.3 Limitations

This report presents a design, its implementation and an examination on one example. The evaluation of Section 8.2 has not been carried out: whether judgments return more reliably, whether the research grammar takes sentences apart accurately and whether the skills improve the quality of research remain to be tested. The records cannot tell confirming from judging again; how much this costs in practice requires more data. The records of use come from the author alone, who is also the developer of the system. The example runs on the downloadable version under its demonstration settings, while the counts come from the author's use of the prototype; the two should be read separately. The research grammar has been tried on a small number of real instructions, with models doing both the taking apart and the assessment, and no researcher has yet assessed the results independently. The system currently serves a single researcher and does not support work by several people together. Appendix B and Supplementary Note 6 list the limits of the program itself.

## 9. Conclusion

As execution becomes easier to hand over, what researchers need to hold on to is judgment: what is worth pursuing, what is sufficient as evidence, and what later work may inherit. This report has called the property to be maintained judgment continuity, built ReSearchOS to maintain it, and asked four questions of it. Once a correction is in the notes, a program can find that the basis of a judgment has changed. Whether it was accepted, the records can show, up to the entry point. Whether its conditions cover the present use, the records keep the conditions, and the comparison is the researcher's. Whether it was judged again, they cannot say.

The division of labor between tools and people follows from these answers. A tool should bring the researcher back to where judgment is needed, and should not take a confirmation for a fresh judgment. Whether the judgment still holds is for someone to think through again.

The Re Search in the name refers to this process. Research returns to its earlier material, and with each return the question should be clearer than the last time.

**Availability and ethics.** The software and the Supplementary Notes are at `github.com/huuuuusy/researchos-public-starter`, tag v1.9.0. The accompanying material uses only public literature and fictional examples; a capture script reruns the example of Section 4. The aggregate counts of Sections 4.4 and 4.5 were computed locally from the author's own ledger and contain no content of any judgment, source or person. Identifiers of people and projects, private documents and records, and unpublished technical details are not distributed. The software licence is non-commercial and source-available, not an OSI-approved open-source licence.

**Declaration.** AI assistance was used for source discovery, drafting, translation, figures and typesetting; the author is responsible for the scientific claims and the content of the report. The supplementary notes cite the author's collaborative research as a source of method, not as validation of ReSearchOS.

## Appendix A. Objects, states and entry points

### A.1 Objects and states

The main text uses plain words; the commands and output of `ros` use shorter names. A source recorded at a version is a basis *pinned* to that version; a review request is a *recheck*, one kind of *item*; a proposed judgment is a *candidate*; acceptance is *admission*. A judgment already written into a card and then confirmed by the researcher at the terminal is accepted too, recorded as *confirmed after the fact*; in the demonstration vault this is the only kind. Table A1 lists each kind of object, the states it can be in and who changes them. Supplementary Note 7 gives the full conditions of each state, and Supplementary Note 5 the precise definitions.

<!-- table: Objects, states and who changes them -->
| Object | States | Who changes it |
| --- | --- | --- |
| Version of a source | Current, or superseded; content restored to what it was counts as the earlier version again | The system, at the next command that runs a check |
| Candidate | Undecided, admitted or rejected; it must be proposed again once its basis is out of date | The researcher. An acceptance relayed by an Agent (an assistant that can read and write files and run commands by itself) is written too, but not recorded as the researcher's decision |
| Judgment | Basis current, or due for recheck | The system marks it due; the researcher keeps, narrows or withdraws it (marks it as history) |
| Item | Open (plain open, waiting on the researcher, or deferred), resolved or cancelled | The system registers it and resolves it when its checks pass; the researcher answers, defers or cancels |
| Check | Pass, fail, or cannot be decided; a check never evaluated has no result | The system |
| Question | Asked, answered or withdrawn | The system asks or withdraws it; the researcher answers |
| Session | Running; closes as `complete`, `complete_with_held`, `budget_stopped` or `human_stopped` | The system determines the outcome; the researcher decides when to close |

It is the item that carries the maintenance work. An item closes only when all its checks pass, when a field edit is confirmed, or when a decision with a reason cancels it; until then, waiting and deferral keep it in view (Figure A1). A session can therefore end with items waiting or deferred, but it has to list them one by one. A further change to the source during a deferral does not end the deferral; once due, the item is listed again on the new content. Table A2 gives the ways the recheck of $j$ can end.

<!-- table: How the review of the example judgment ends -->
| The researcher | Command | What follows |
| --- | --- | --- |
| Admits the new block only | `ros admit <candidate>` | Stays open: $j$ is still pinned at $v_1$ |
| Finds that $j$ still holds at $v_2$ | `ros admit --reconfirm <j>` | Basis re-pinned at $v_2$; the check passes, and the item closes; the demonstration vault prints the new block, and the item closes only after it is pasted in |
| Edits $j$ by hand | First `ros admit --confirm <j>`, then `--reconfirm` | Confirmed at the terminal, then as above |
| Keeps $j$ only as history | `ros admit --history <j>` | Text and basis stay on the card, the basis is no longer rechecked, and the item closes; the demonstration vault as above |
| Deletes $j$ | No command | Nothing is left to recheck; the item closes on a recorded check |
| Renames $j$, same sources | `ros decide <item> cancel --reason R` | A rename cannot be told from a removal: the item waits on the researcher, then is cancelled at the terminal; under the new name, a confirmation and a recheck are opened separately |

Six rules ship with the system (Table A3). A few kinds of item do not come from a rule; when a field such as state or priority has been edited directly, for example, the researcher's confirmation settles it (Supplementary Note 7).

<!-- table: The six shipped rules: when an item is registered and how it can close -->
| Rule | When it registers an item | How the item can close | Triggered by |
| --- | --- | --- | --- |
| **Basis review** | A source or judgment that the judgment rests on has a new version | The basis versions match again, or the judgment has been deleted or marked as history | Source change |
| **Revisit after setting aside** | The record the judgment is watching has changed | The record matches the version noted | Source change |
| **Confirm an edit** | A card contains a judgment with no record of acceptance | That text is confirmed | Direct edit |
| **Missing question** | Research the researcher leads does not state its current question | The question is stated | Incomplete record |
| **Long unverified** | The last verification is older than the interval this research set for itself | It is verified again | Time |
| **Deadline** | Due within seven days, or already past | The date moves out of the window, or the research is no longer active | Time |

![**One review item, from registration to closing.** After a source changes from $v_1$ to $v_2$, the next check registers the item. The grey region holds the three open states: plain open; waiting, when a check cannot be decided and a question is asked, with the item returning to plain open if the researcher answers that satisfaction is not established; and deferred, through `ros decide … defer` or an answer of defer or narrow, with the item counting as unfinished again when the date comes, or returning to plain open on `reopen` after the event. The item is resolved when every check passes, and cancelled by a decision with a reason, accepted only at the terminal. A cancellation, deferral or answer relayed by an Agent is recorded only as a proposal, and the item does not move. A resolved item reopens when its condition recurs, a cancelled one when what it read changes. Amber is the researcher's decision; thin lines are the system's own steps. The numbers below follow the recheck of $j$; Table A2 in the appendix lists the other ways it can end.](figures/architecture/researchos-r18-lifecycle-en.png)

### A.2 Three entry points

The same card can be written from three places (Figure A2): by the researcher at the terminal, by an Agent running the same commands, and by editing the file directly. An Agent here is an assistant that can read and write files and run commands by itself, such as Claude Code or Codex. Only a confirmation at the terminal is recorded as the researcher's decision, and even that record shows only the entry, not that a person answered. `ros` recognizes terminals opened by Claude Code, Codex and Gemini CLI and does not count an answer there as the researcher's; a client it does not recognize can still be recorded wrongly. Where `ros` writes the card, an acceptance relayed by an Agent is written all the same, with its entry recorded; a cancellation, deferral, reconfirmation or answer it relays is recorded only as a proposal and takes effect only when the researcher reruns the same command at the terminal. The two differ in what follows: after a relayed acceptance is written, an item still waits for the researcher to confirm it, whereas a relayed reconfirmation, if it took effect, would close a review outright. Direct edits to a card bypass `ros` and are at most registered afterwards. Supplementary Note 7 gives the exceptions for each entry.

![**Three paths can write to a card; only a confirmation at the terminal is recorded as the researcher's decision.** 1, the researcher confirms at the terminal, recorded as the researcher's decision. 2, an Agent runs the same commands: where `ros` writes the card, an acceptance is written all the same, with the entry it came through recorded; a relayed cancellation, deferral or answer is recorded only as a proposal, and the item stays as it was. 3, editing the card directly bypasses `ros` and is at most registered afterwards; rewriting a version number closes the review and opens a separate item awaiting confirmation, attributed to no one. The record shows which path a write took, not that a person answered; just before a write the file is checked again, and an edit someone made in the meantime stays.](figures/architecture/researchos-r18-entries-en.png)

## Appendix B. Implementation and limits

This appendix says which code Sections 3 and 4 rest on, how the two versions differ, what each of the six design choices guards against, what is not done, and how to try the system. The mapping from definitions to commands and tests, the way a session approximates a bounded goal and the remaining engineering details are in Supplementary Note 7; all 37 entries on the scope of the first stage are in Supplementary Note 6.

### B.1 Code and tests

Sections 3 and 4 and the appendices describe the code in release v1.9.0 of the downloadable version, at commit `7c12bc199fb3`, and the author's private prototype at commit `835d88be3566` of 24 December 2026; later commits are not covered. The self-use counts of Sections 4.4 and 4.5 run to 20 December 2026. In CI, the downloadable version's 661 Python regression tests ran without failures, 2 of them skipped (run 51573867065, CPython 3.10 and 3.13); the 989 tests of the prototype's default regression set ran without failures, 31 of them skipped (run 51574640688, CPython 3.11). Tests of components not under development are outside the default sets. These are software checks of the stated commits and establish neither human acceptance nor scientific validity.

The output of Figure 11a was captured with v1.8.0 and rerun on 24 December 2026 at the commit of this release; it matches the figure apart from the ids, which are random on each run. The states in Figure 5 were checked on the same day by a run at the same commit; the steps of Figure 10 were checked in the same way, and neither script ships with the downloadable version yet. The capture script for Figure 11a, `docs/figures/capture_tracking.py`, ships with the downloadable version; it simulates the answers at the terminal, so the record shows the terminal entry, not a person. The supplementary notes are released with this report under the same tag, v1.9.0.

### B.2 The author's prototype and the downloadable version

The observations of Section 4 come from the downloadable version, and the self-use counts of Sections 4.4 and 4.5 from the author's prototype, which runs on the author's own records and is not distributed. Both run the same commands from the same core code. In the downloadable version one line of a vault's configuration, `runtime_scope`, decides whether `ros admit` writes: `personal_vault`, set in every vault newly created for a user, writes what is accepted and keeps a receipt that undoes it until the file changes again; `public_starter`, set in the repository and its demonstration vaults, prints the change and leaves the file as it is. A missing or misspelt value counts as the latter. Under every setting offered to its users, the downloadable version refuses to dispatch tasks to any AI model provider. Table B1 sets the two side by side.

<!-- table: The practice, the author's prototype and the downloadable version -->
| Practice | Author's prototype | Downloadable version |
| --- | --- | --- |
| A judgment is written down with its scope and source | A judgment block; the source is a file or one section of a card, with a version computed from its content; the scope is text that is kept but not interpreted | Same |
| When a source changes, the judgments that cite it are found | Compared at the next `ros` command that checks. One step along recorded sources, and only for registered judgments that can be parsed, in Markdown notes in the configured folders that can be read when the check runs; judgments on closed episode cards (session records) and those kept as history are skipped (Supplementary Note 7) | Same |
| The researcher decides what the judgment should now say | Decisions typed at the terminal are recorded as the researcher's. A cancellation, deferral, reconfirmation or answer that an Agent relays, and that would close or change an open request, is recorded only as a proposal; the one exception is a relayed `ros decide … reopen` (Supplementary Note 7). An Agent that rewrites the version directly does close it, unattributed, and leaves an item asking for confirmation | Same in the user's own vault. In the demonstration vault `ros admit --reconfirm` only prints the block to paste; the request closes once the pasted version matches, whoever pasted it |
| A proposed judgment is accepted by the researcher | Written into the card with a receipt after confirmation at the terminal; an acceptance run without a terminal is written too (Supplementary Note 7); a judgment written straight into a card is registered for confirmation after the fact | Same in the user's own vault. In the demonstration vault acceptance prints the change and a refusal is not recorded |
| Only the affected part is handed back | Not implemented: the whole judgment comes back, and which part is affected is for the researcher to judge | Same |
| Conditions and planned experiments are tracked | Not implemented: the Conditions line is never checked; planned experiments are not registered. A judgment that sets an option aside may name, in a Revisit field, the card section where the condition for looking again is recorded; when that section changes, `ros today` raises an item to look again, without checking the condition itself | Same |

### B.3 What the first stage does not do

Table B2 groups by theme what the first stage does not do. The automated tests cover execution; whether the narrowed judgment is right and whether the researcher understood more is for the evaluation of Section 8.2.

<!-- table: The scope of the first stage, by theme -->
| Theme | Entries (numbers in Supplementary Note 6) | What it means for a user |
| --- | --- | --- |
| Admission and writeback | 1, 2, 9 | Agent-executed admissions of new judgments and direct edits of judgment-class fields are recorded but not blocked, whereas an Agent-relayed reconfirmation, episode closure or answer is recorded only as a proposal; the built-in checks protect only the shipped write paths and do not verify, rule by rule, what a rule requires to stay unchanged. |
| Sessions and completion | 15, 17, 18 | The scope and rules fixed when a session starts are incomplete, and an out-of-scope dependency produces no deferral; even when no item was resolved, a session whose remaining items are all waiting on the researcher or deferrals not yet due still closes as `complete_with_held`, with those items listed, because the separate outcome the specification gives this case is not implemented (Supplementary Note 7). |
| Dependencies and maintenance | 3, 10, 11, 12, 34 | The single stable kernel remains a target because `ros.py` still carries out admission. The following remain specified only: general checks across successive steps (at present only the case of one judgment resting on another is covered), protection of independently supported parts during a correction, registration of stated conditions and planned experiments, file watching, and propagation across several hops beyond a chain of judgments. |
| Acceptance and benefit | 13, 14 | Human acceptance of the interface, isolation of real models, long-run recovery and research benefit are unverified. |

**How far the four principles are implemented.** Human judgment: an assistant registers proposals with `ros propose`; a judgment written straight into a card is listed for confirmation, and one accepted by an assistant on the researcher's behalf is listed as not yet confirmed. Conditional composition: only where one judgment rests on another; a general check is not implemented. Records across tools: judgments are kept in ordinary text files, with the version of each basis marked. Correctable accumulation: a judgment can be narrowed or marked as history, and a new one can state which earlier one it changes, though old text that is edited away directly is not saved elsewhere; the whole judgment is handed back, and the researcher decides which part is affected; there is no dedicated command yet for withdrawing material.

**The six design choices and how far they are implemented.** The equations of Section 3.2 say only what the system should satisfy. Building it meant making six choices, and in each the more direct way loses something (Table B3).

<!-- table: Six design choices: what the direct way loses -->
| Design choice | What the direct way loses | What ReSearchOS does |
| --- | --- | --- |
| **A judgment is an object** | If only the sentence is stored, its conditions and basis are separated from it | Conclusion, conditions and basis version are written in one judgment block, and the entry point through which it was accepted is recorded in the ledger |
| **Five acts kept apart** | A single “confirmed” cannot say who decided, what was changed or whether it was verified | Each of the five acts leaves its own record, and none can stand in for another |
| **Unknown is a result** | What cannot be determined is treated either as a pass or as an error | A check has three results; what only the researcher can settle becomes a question |
| **Change follows dependence** | Rechecking everything costs too much, and rechecking nothing misses things | Only the judgments that rest directly on the source are handed back; indirect ones are listed |
| **What is unanswered is listed** | Once the progress bar is full, what is still waiting can no longer be seen | The scope is frozen at the start, and what is still waiting is listed item by item at the end |
| **The model stays outside the records** | With a new assistant, conventions and authority have to be explained from the beginning | Records, rules and the right to decide are all kept out of the model |

Judgment blocks and the record of the entry point are implemented. Separate records for each of the five acts are kept wherever `ros` writes the card, that is, everywhere except the demonstration vault. The three results of a check are implemented, though the shipped rules rarely reach “cannot be decided”. Handing back along direct bases is implemented; judgments affected indirectly along a chain are listed by `ros today` under the premise's item and get no item of their own; propagation along other relations is design only. Listing what is unanswered is implemented, with one session approximating a bounded goal. Records and rules are kept outside the model; the right to decide still has two gaps, direct edits and acceptances carried out by an assistant (Section 3.8).

**Qualifications of the functions.** `ros context` delivers sensitive cards only after confirmation at the terminal and does not deliver private cards, but it cannot stop an assistant from opening other files itself. `ros recheck` reads only the notes, does not monitor papers for corrections or retractions, and compares only direct citations; the old text comes from a local copy or Git history, and with neither the change cannot be shown. For a task extension, only the format of the declaration file is checked, not whether the extension bypasses acceptance; the example skill that comes with the method-comparison extension does not yet use the skeleton of Section 6.3. The research grammar is not implemented: Send and Agreed have no record of their own, and planned experiments are not registered.

**Which commands implement each equation.** `ros state` and `ros context` rebuild the state of Equation 1. `state`, and `context` for a commitment, mark judgments whose basis has changed or whose premise is not settled; judgments in a whole card from `context` carry no such mark. `state` leaves out conditions, waiting items and deferrals not yet due (Table 2). `ros recheck` lists the judgments in $T_t$ whose direct basis has changed, what changed, and beneath them the judgments that rest on them, though not those a further step away; once a review is cancelled, neither its judgment nor those listed beneath it appear any more; `ros today` lists the judgments further along the chain under the premise's item. `ros propose` registers the proposal of Equation 2. `ros admit` carries out Equation 3 but, as regards the basis, refuses only when a direct basis, or the record named under Revisit, is at another version or cannot be found; in the demonstration vault it only prints what would be written. Equation 5 asks that every declared check be met; each rule at present runs one, and a rule that declares any other is not loaded.

**The remaining exceptions to Equation 3.** Beyond the two named in Section 3.8 there are four. When the basis is another judgment, `ros admit` checks whether that judgment has been accepted, whether it states a basis and whether that basis is out of date, but it only says what it finds and does not refuse, and the same holds for a reconfirmation or a confirmation after the fact. A proposal with no stated basis is also written, and is afterwards neither registered for review nor listed. Confirmation after the fact (`ros admit --confirm`) does not check the version of the basis. If a source changes again after `ros admit` starts and before the researcher answers, the judgment is still written at the old version, and a recheck is registered at once.

**An item can close without another look.** Besides the unread reconfirmation of Section 4.4, three cases close a review request without the versions being matched against a reading of the correction, and the first evaluation of Section 8.2 should not count them as gains: a judgment kept as history closes its request without a version match; a judgment deleted with nothing else resting on its sources closes it on a recorded check; and a pin edited by hand makes the versions match without anyone having read the correction.

### B.4 Trying it yourself

The downloadable version needs Python 3.10 or newer on macOS or Linux (Windows needs WSL first). The easiest route is to let an Agent set it up: it downloads the repository, runs a fictional example, asks the user for one current project and the one or two sources the user's view of it rests on, and shows the cards before writing them. Without an Agent, the user first runs the fictional example on a temporary copy, sees how it hands a judgment back once a source note has changed, then creates their own vault with one command.

[^name]: The name **ReSearchOS** comes from Re Search: returning to material with a new question and retaining what that examination changes. Other public projects use the same or a similar name, including `github.com/CognitiveAISystems/ResearcherOS` and `github.com/JRH89/researchos`; ReSearchOS is not related to them.

[^author-note]: This report describes ReSearchOS, a personal project that the author designed and built independently; the software so far implements only part of the design.
