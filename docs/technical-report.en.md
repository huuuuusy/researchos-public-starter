---
type: technical_report
title: "ReSearchOS: Forming, Reusing, and Revising Research Judgments in Long-Term Human–AI Collaboration"
author_email: "shiyu.hu@ntu.edu.sg"
author_affiliation: "School of Physical and Mathematical Sciences, Nanyang Technological University, Singapore"
updated: 2026-12-30
sensitivity: public
landscape_checked: 2026-12-24
---

[中文](technical-report.zh.md) · [English PDF](technical-report.en.pdf) · [V18 supplement](technical-report-supplement.en.md) · [Version differences and reproduction](releases/v1.9.1.md)

# ReSearchOS: Forming, Reusing, and Revising Research Judgments in Long-Term Human–AI Collaboration

Shiyu Hu[^author-note] · V25 Technical Report · 30 December 2026 (prototype as of 24 December 2026, public release v1.9.0, Appendix B.1) · Not peer reviewed

School of Physical and Mathematical Sciences, Nanyang Technological University, Singapore

[shiyu.hu@ntu.edu.sg](mailto:shiyu.hu@ntu.edu.sg)

## Abstract

When researchers revisit a decision months later, how can they tell which reasons for it still hold? I developed ReSearchOS to help individual researchers trace judgments across sessions with different AI assistants. The system links judgments to the versions of the local notes they cite. When a check detects a change in a cited note, the system flags the judgment for review. In a scripted demonstration using release v1.9.0, a correction to a fictional study reverses the ranking of two learning methods on one of two sets of materials. All three scripted responses close the review, yet only one preserves the valid comparison while withdrawing the unsupported one. Asking which method yields higher scores a week later exposes a different problem. Every version matches, but the study measured only immediate performance. To describe how researchers determine what evidence a new question requires, I propose a grammar of research. In a worked example, comparing the original roster with the list of learners whose scores could be paired across tests raises a further question. Can results for the five who returned guide a decision for all eight? Whether these records help researchers revise judgments more accurately than a single page of versioned notes remains to be tested.

**Keywords:** human–AI collaboration, research judgment, evidence provenance, grammar of research, scientific understanding

## 1. Introduction

“Try method $A$ first in the next experiment.” A researcher wrote this note several weeks ago. Today the paper that informed her choice carries a correction. An assistant taking over the project finds updated notes on the paper and sees that the review is marked closed. Should the experiment go ahead as planned?

Consider a fictional study reporting mean scores on an immediate test. On the first set of materials, learners scored 78 with $A$ and 72 with $B$. On the second, the means were 74 and 68. Both comparisons favored $A$ by six points. The correction affects only the second set, where the means are now 67 for $A$ and 69 for $B$. Throughout, I compare reported means without drawing inferences about population differences.

The claim that $A$ leads on both sets has lost its support. If the next experiment uses only the first set, the researcher still has reason to consider $A$. She might keep her plan after reconsidering the first comparison. She might also keep it because she missed the reversal on the second. Her choice alone cannot tell us which happened.

Now change a few words in the question. Does the case for trying $A$ first also support the claim that learners will do better with $A$ a week later? Both versions of the paper report only an immediate test. Checking every correction would still leave the question unanswered.

The correction changes the evidence available. The question about retention changes the evidence required. Months may pass before anyone returns to the project, perhaps a different assistant or the researcher herself (Figure 1). With time for one more check, should she investigate whether scoring explains the reversal or look for one-week test records from another study?

![**Research judgments over time.** Papers and observations support judgments whose earlier formulations remain traceable after revision. An AI assistant suggests that an observation from another line of work may share an explanation with the current finding (dashed gold line). The hypothesis awaits testing. The researcher decides which judgments to accept.](figures/architecture/v25-en-01.png)

The stakes of revisiting a result are particularly clear when a study is retracted. In a study of 3,902 meta-analyses that included retracted trials, removing those trials changed the direction of the pooled effect in 392 cases [VITALITY Study I](https://doi.org/10.1136/bmj-2024-082068). Knowing which sources have changed is only the first step in deciding which conclusions to revise.

When an AI assistant takes over part of an analysis, the researcher may inherit a recommendation without seeing which evidence the assistant reconsidered. A survey across 20 countries found that researchers used generative AI more often for writing than for data analysis or critical thinking [Mohammadi et al.](https://doi.org/10.1016/j.ipm.2025.104350). The International Committee of Medical Journal Editors holds human authors responsible for manuscript content produced with AI assistance [ICMJE](https://www.icmje.org/recommendations/browse/roles-and-responsibilities/defining-the-role-of-authors-and-contributors.html). In a separate survey of 319 knowledge workers, greater confidence in AI was associated with less self-reported critical thinking [Lee et al.](https://doi.org/10.1145/3706598.3713778).

I use **continuity of research judgment** to mean that someone returning to a judgment can recover why it was made, where it applies, and who accepted it. The decision may change. Even when the researcher chooses $A$ twice, it matters which results she relied on the second time.

Prior work traces dependencies to locate unsupported beliefs, connects claims to evidence, and asks users to explain their decisions [Truth maintenance system](https://doi.org/10.1016/0004-3702%2879%2990008-0) [ClaimLedger](https://github.com/dgedge/claimledger) [git-signoff](https://arxiv.org/abs/2612.13894) (Section 6). My concern is how these records work together across episodes of research. Can someone about to reuse a judgment identify the conditions under which it no longer holds?

I developed **ReSearchOS**[^name] as a local prototype for long-term research collaboration. Judgments reside in the researcher's own notes. Once a correction reaches a cited local note, the next version check opens a review that persists across sessions. The original judgment remains available while the researcher decides what to revise.

Four questions guide the analysis. Has the evidence changed? Has the researcher accepted the judgment? Does the judgment apply to the proposed use? Did the reviewer reconsider the claim? Sections 2 and 3 develop the distinctions needed to answer these questions. Section 4 shows why they matter. Two paths through the same scripted review leave byte-identical judgment cards. My own review ledger illustrates how much remains unknown even when the operations are counted.

Even a carefully revised judgment can be put to a use its evidence cannot support. Section 5 starts with a request for a delayed test and develops a grammar of research to show how an analysis can give rise to another question and what the researcher can carry forward.

Section 6 situates these operations in work on evidence and decision records. If a well-kept page of notes supports equally accurate decisions, is the additional upkeep worthwhile? Section 7 proposes a comparison.

## 2. From observations to judgments others can use

### 2.1 What decisions can a comparison support?

The first score sheet gives two numbers, 78 and 72. A common test and scoring scale allow the researcher to say that $A$ had a six-point advantage in mean immediate scores on this set. To choose $A$ for the next experiment, she also needs to know which materials it will use, which outcome matters, and how much extra time $A$ requires. The score sheet leaves these trade-offs open.

If she specified immediate performance in advance and later became interested in retention, the original comparison still stands on its original criterion. A new observation can motivate exploratory work without retrospectively changing the test of success.

Leaving these choices to the researcher follows a tradition of human–computer collaboration in which people and machines jointly formulate problems and make decisions [Man-Computer Symbiosis](https://doi.org/10.1109/THFE2.1960.4503259), and tools extend a person's capacity to work on complex problems [Augmenting Human Intellect](https://www.dougengelbart.org/content/view/138/). A familiar difficulty in automation is that assigning the easy parts to a machine can make the remaining human work harder [Ironies of Automation](https://doi.org/10.1016/0005-1098%2883%2990046-8). Research judgment may be vulnerable to the same effect.

In studying how pilots remember approach speeds, Hutchins took the crew, instruments, and operating arrangements together as the unit of analysis [Hutchins, E. How a Cockpit Remembers Its Speeds. Cognitive Science 19, 265–288, 1995](https://www.sciencedirect.com/science/article/pii/0364021395900209). Similarly, recovering a judgment after a change of assistants tells us what the user and the record can accomplish together. Whether the researcher can independently spot a failed premise in a new setting is a separate question.

### 2.2 What should survive between sessions?

A returning researcher may need one result for the first set or a fresh assessment of the entire plan. A useful record must allow both readings. The guiding principle is simple.

> Break the work down until each part can be judged on its merits. Reassemble the parts faithfully enough for research to resume.

With separate results for the two sets, the researcher can check each comparison independently. A note that says only “ahead on both” sends her back to the paper to find out which comparison changed. The right level of detail depends on which parts may later support separate decisions. The correction to the second set defeats the joint claim while leaving the first comparison available for use.

Working back from a single judgment to the project also requires a question, an account of what remains in doubt, and a way forward. I organize that information under five headings.

1. **Current question.** What is the project trying to answer?
2. **Supporting evidence.** Which sources, observations, and relationships bear on the answer?
3. **Confirmed judgments.** Which conclusions, choices, and commitments has the researcher personally accepted? Confirmation records acceptance without guaranteeing correctness.
4. **Unresolved issues and limits.** What remains unknown, disputed, out of date, or unsafe to generalize?
5. **Next safe action.** What can reasonably be done given the evidence and the authority to act?

Together these constitute a **resumable research state**. The question itself can change. A researcher who turns from choosing a method to explaining the difference between material sets needs to identify the observation that prompted the shift. The implementation can store questions and reasons. It has no dedicated mechanism for tracing how one result redirects an entire line of research.

### 2.3 What did the researcher authorize?

“Yes” can mean permission to investigate an explanation or agreement to postpone an experiment until conditions are clear. The proposal to which it refers determines what may follow.

> AI can help a researcher form, check, and act on judgments. The researcher alone decides what enters the lasting record for which she takes responsibility.

An assistant suggests that material difficulty explains the reversal. The researcher agrees to check difficulty and to try $A$ on the first set. A summary stating that she attributes the reversal to difficulty may lead the next assistant to stratify by difficulty, taking the proposed explanation for granted. Research on source monitoring examines how people identify the origins of remembered information [Johnson, M. K., Hashtroudi, S. and Lindsay, D. S. Source monitoring. Psychological Bulletin 114, 3–28, 1993](https://doi.org/10.1037/0033-2909.114.1.3). For a handoff, the record also needs to specify exactly what the researcher agreed to. Three distinctions help preserve that information.

**Evidence and judgment.** The same paper reports both results. A correction may affect just one. Each judgment needs a link to the material and version actually used.

**Proposal and commitment.** An assistant's conjecture may be worth investigating. Agreeing to spend time testing it and accepting it as a premise for future work call for separate records.

**Preservation and reuse.** Delaying the test by a week changes the conditions of the study. Even a well-supported conclusion needs to be checked against its intended use.

### 2.4 Four design principles

Table 1 summarizes four design choices that govern who can authorize future use of a judgment, when it can serve as a premise, how it survives a change of tools, and how a researcher can correct it.

<!-- table: Four design principles -->
| Principle | Requirement | Failure it guards against |
| --- | --- | --- |
| Human judgment | The researcher decides what endures. Machine output starts as a proposal. | A written suggestion passes for a decision nobody made. |
| Conditional composition | Proceed only when the actual outcome of the preceding step establishes the prerequisite. Unknowns remain open. | Work proceeds on an unverified premise. |
| Records across tools | Keep readable, versioned local sources authoritative. Models and clients can change. | Switching software loses the reasons for a judgment. |
| Revisable history | Narrow the affected claim and keep its history, including failures, unknowns, and unverified results. The sole exception is withdrawal by a participant or speaker of their own material. Remove the original and record the withdrawal. | A later reader cannot tell what changed or why. |

Each additional judgment may incur another review. For intermediate results that no decision cites independently, an accessible analysis record will often suffice.

### 2.5 What warrants continued maintenance?

Researchers **recover** the question from the record, **advance** the work in familiar tools, and **confirm** which changes should carry forward. Actions that are difficult to reverse, including external delivery, deletion, and use of single-use data, also await the researcher's decision.

Each record costs time to keep current. If one page with version history lets the next person resume just as accurately in less time, the record should be simpler.

## 3. Finding judgments that warrant another look

Returning after several weeks, a researcher can inspect open items with `ros today`, locate the original choice with `ros state`, read its conditions on the card, and run `ros recheck` to examine changes in its supporting material.

The effect of a command depends on where it runs. My personal prototype and the public release can both update a researcher's own notes, whereas the bundled demo prints proposed edits for inspection. The prototype can also invoke a model. Section 3.7 explains how the three settings differ in the way they record acceptance and write changes.

### 3.1 The minimum record for a judgment

The W3C PROV model describes entities, activities, and agents, making it possible to trace a result to the materials, operations, and people that produced it [Moreau, L. and Missier, P., eds. PROV-DM: The PROV Data Model. W3C Recommendation, 2013](https://www.w3.org/TR/prov-dm/). Such a trace can recover the old score sheet. Assessing the correction also requires the exact proposition the researcher accepted and the materials to which it applies.

“$A$ is better” omits precisely what a reviewer will need. Judgment $j$ below specifies the comparison, its scope, and the version cited. The block uses the English field names supported by v1.9.0.

```
> [!judgment] j-a-over-b
> Conclusion: A had a higher mean than B on both sets in the immediate test.
> Conditions: No claim about performance one week later.
> Basis: 01_knowledge/papers/paper.md@236c66d6
```

The basis points to the researcher's local notes on the paper. The checksum after `@` identifies the content used for comparison. A correction remains invisible until the local notes change. The block can also record the confirmation date and alternatives the researcher set aside.

For $j$, the four questions in Section 1 translate into four checks on what the record can establish. *(a)* Has the basis changed? *(b)* Has the researcher accepted the judgment? *(c)* Does the proposed use fall within its scope? *(d)* Did the reviewer reconsider the claim? Section 4 examines what the records can tell us about each.

### 3.2 Reconstructing research state and updating judgments

Figure 2 follows a judgment from one use to the next. Equations (1)–(3) describe how the researcher resumes work, obtains a proposal, and decides whether to accept it. Equation (4) traces accepted judgments back to their grounds. These equations specify the intended design. Sections 3.5 and 3.7 and Appendix B.3 identify departures in the implementation.

**Recovery.** A **card** holds judgments and references to their grounds. The system appends proposals, decisions, items, and receipts to a **ledger**. Checking a reference also requires access to its source. Let $H_t$ comprise the local information available at time $t$, including cards, ledgers, the current contents or unreadable status of cited sources, and the date used to calculate deadlines. For a task $q_t$ specified by the request, $D$ retrieves relevant records and $C$ assembles them into a research state.

<!-- equation: archstate -->

$$
\widehat R_t = C\bigl(D(H_t,q_t)\bigr) = (Q_t,E_t,J_t(q_t),B_t,N_t)
$$

$J_t$ contains all judgments the researcher has accepted to date. $J_t(q_t)$ selects those relevant to this task. The five components are the question, supporting evidence, confirmed judgments, unresolved issues and limits, and next safe action (Section 2.2). The hat indicates that the system reconstructs the state on demand without storing a separate copy. $D$ reads records rather than raw conversations, yielding $Z_t$ in Figure 2. Section 5 considers how the researcher's words determine $q_t$.

**Advancing the work.** An assistant using model $\theta$ produces an output given this state. Let $\Delta_t$ denote the part proposed for lasting use. Researchers can also propose judgments themselves.

<!-- equation: archproposal -->

$$
\Delta_t \sim F_\theta\bigl(\,\cdot \mid \widehat R_t\bigr)
$$

**Confirmation.** A proposal should enter the lasting record only if the researcher accepts it ($d_t=1$) and all its grounds are **current** ($\operatorname{cur}_t=1$). Otherwise the accepted judgments remain unchanged.

<!-- equation: archcommit -->

$$
J_{t+1}=\begin{cases}J_t\oplus\Delta_t, & d_t=1 \text{ and } \operatorname{cur}_t(\Delta_t)=1,\\ J_t, & \text{otherwise.}\end{cases}
$$

In Figure 2, $a_t=1$ means both conditions in Equation (3) hold. Retired judgments remain in $J_t$ as history. Text written to a card on an assistant's report of acceptance does not thereby enter $J_t$ while personal confirmation is pending (Section 3.7).

Whether the grounds for a judgment are current depends recursively on its premises. I assume a finite, acyclic dependency graph. For a source, the recorded version must match the current version. For a **premise** drawn from another judgment, the recorded version of that judgment must likewise match its current version. The judgment must be active, the researcher must have personally accepted it, and its own grounds must be current. A judgment with no stated basis fails the test $\operatorname{cur}_t=1$. Currency concerns versions and acceptance. A perfectly matching score sheet can still lack the one-week scores. Equation (3) leaves the adequacy of the evidence for the question to the researcher.

The operation $\oplus$ can add a judgment, refresh a cited version, or retire a judgment while preserving its accepted wording. Replacing a premise changes the dependency itself, unlike refreshing a reference to the same source. Section 4.2 does this by editing a card directly, outside the listed operations. Retirement introduces no new grounds. By convention $\operatorname{cur}_t=1$ for this operation, leaving only $d_t$ to check.

**Returning a judgment for review.** Sources continue to change after a write. Let $T_t$ collect active accepted judgments whose grounds are no longer current. Once the correction enters the notes, $j$ belongs to this set.

<!-- equation: archreturn -->

$$
T_t=\{\,j\in J_t : j\text{ is active and }\operatorname{cur}_t(j)\neq 1\,\}
$$

By design, an active accepted judgment returns to the researcher among the unresolved issues in $B_t$ if its basis is absent or a direct source has changed or disappeared. The same applies if a premise was never accepted, has been retired, or lacks grounds of its own. When a premise simply awaits review, dependent judgments appear under it first, without a separate request for action.

Two discrepancies matter. An accepted active judgment with no stated basis belongs to $T_t$, but the v1.9.0 rule skips empty references. Conversely, a change to a linked note may trigger review of a record still awaiting personal confirmation (Appendix B.3).

![**Revising a judgment after a change in evidence.** The researcher sets task $q_t$. **1. Recover.** $D$ retrieves $Z_t$ from local records $H_t$. $C$ assembles the five components of $\widehat R_t$ (Equation 1). A correction from $v_1$ to $v_2$ places a review of $j$ among the unresolved issues (labeled “Open limits”) without altering the claim (dark dashed line, Equation 4). **2. Advance.** After inspecting the state, the researcher or a replaceable assistant $F_\theta$ can propose $j'$, restricted to the first set (Equation 2). **3. Confirm.** The solid amber path writes $j'$ upon acceptance with current grounds and retains $j$ as history (Equation 3). Dotted paths show two exceptions. Relayed acceptance permits a write pending personal confirmation. Direct edits bypass Equation (3). Monospaced labels identify `ros` commands.](figures/architecture/v25-en-02.png)

Each principle in Section 2.4 now has a checkable implication, conditional on following the specified update path.

1. **Human judgment.** By Equation (3), $J_{t+1}\neq J_t$ implies $d_t=1$. Without acceptance, the set stays unchanged.
2. **Conditional composition.** Let $\operatorname{hold}(j)$ mean that $j$ is active, personally accepted, and current. By definition, the same must hold for each premise in $\operatorname{dep}(j)$ (Figure 2). An indeterminate check (Section 3.4) cannot establish currency.
3. **Records across tools.** Equation (1) contains no $\theta$. Neither $D$ nor $C$ calls a model. Material a model selects or extracts must first enter the records. Holding the read interface, program version, date, records, and task fixed, changing assistants leaves reconstruction unchanged. A different interpretation of the request can still change the task (Section 5).
4. **Revisable history.** Write $J_t\sqsubseteq J_{t+1}$ when earlier identifiers and claim texts remain recoverable after $\oplus$. Judgments may be retired and versions refreshed. Recovering earlier source content requires the corresponding source history. Direct edits fall outside this guarantee. Section 2.4 gives the withdrawal exception.

Two interpretive questions remain. Before retrieval, how does an assistant infer $q_t$ from “compare them again”? After acceptance, what would tell a later reader that the researcher reconsidered the evidence? Section 4 takes up the latter question using observable records. Section 5 returns to the former.

### 3.3 Reading records and writing decisions

In my prototype the correction follows two paths (Figure 3). On a read, an adapter takes snapshots of the cards. The kernel detects the version change in the note cited by $j$, registers a review, and assigns it a place in the queue. On a write, an assistant may propose restricting the claim to the first set. After acceptance, the writer checks the target card, saves the change, and issues a receipt. The next assistant can retrieve the narrower claim.

![**A read can initiate review. Changing a judgment requires a write.** Following the dark arrows, a read may register a review in the ledger while leaving the card intact. Amber arrows trace proposal, acceptance, and writeback. The ledger identifies the route of acceptance without authenticating the operator. Thin lines denote ledger access. Modification and verification records are omitted. The dotted path below shows direct editing.](figures/architecture/v25-en-03.png)

A review can remain open across sessions while the researcher investigates. The original judgment stays on the card. Section 4.2 examines direct edits.

### 3.4 Keeping track of a correction across sessions

A paper may undergo several corrections, and a researcher may reopen the same note repeatedly. Each pending matter is an **item** with a stable identifier. Successive changes give rise to different generations of that item.

**When to check.** Once the correction reaches the local notes, the next command that runs checks registers the item. I call this point a **state boundary** (Figure 4a).

![**One item across successive corrections.** **a**, A checking command performs seven steps under one lock, updating the progress cursor last. **b**, Three levels mark generations of the same identifier. Rechecking an unchanged version creates no extra item. Recurrence after closure of the second generation reopens the item in its third. **c**, Triage determines what appears under Today or Awaiting judgment and what stays collapsed.](figures/architecture/v25-en-04.png)

**Identity.** The rule, purpose, and object determine the identifier. Three corrections can produce three generations of one item. An answer to the first cannot close the third (Figure 4b).

**Priority.** Today lists due work and active work under the researcher's lead. Awaiting judgment lists decisions requiring attention (Figure 4c, Appendix A.1).

**Resolution.** An unreadable source establishes neither success nor failure. Let $K(i)$ be the nonempty set of checks declared for item $i$. Each check $\chi$ returns $s_\chi$, with values pass (1), fail (0), or indeterminate (?). Resolution requires every check to pass.

<!-- equation: archresolved -->

$$
\operatorname{resolved}(i)\iff \forall \chi\in K(i):\ s_\chi=1
$$

**Closure and resolution.** A researcher can also close an item by cancelling it with a reason. Cancellation does not satisfy Equation (5). An unreadable source leaves the item pending. If only the researcher can tell whether a judgment was deleted or renamed, the system marks the item **awaiting an answer**.

**Propagation.** Suppose “try $A$ first” depends on “$A$ has a higher mean on both sets.” The scores need checking first. While their interpretation remains unsettled, the system lists the choice under its premise. Reconfirming or revising the premise brings the dependent judgment back for review. Even if the premise retains its wording, the downstream reference still cites the earlier version and needs reconfirmation. In Figure 5, $g$ and $k$ return only in session four and are reconfirmed unchanged in session five. Four unrelated judgments never enter review.

![**A correction propagates through successive dependencies.** Each plane shows the end of one session. Vertical lines connect the same judgment across sessions. Circles denote judgments and documents denote sources. Arrows point from grounds to dependent judgments. The corrected paper (amber) brings its direct dependents $a$ (the judgment $j$) and $b$ back first. Five others await their premises. The script directly edits the claims and premises of $e$ and $h$ and reconfirms $g$ and $k$ unchanged. Each plane shows the review scope reported for this fictional case.](figures/architecture/v25-en-05.png)

### 3.5 From acceptance to a successful write

A file write can fail even after the researcher agrees to narrow the claim. Five records distinguish what was proposed, decided, modified, verified, and acknowledged by receipt (Figure 6). They allow a reader to distinguish approval from execution, but the reader may still have to look elsewhere for the researcher's reasons.

![**The card can remain unchanged after approval.** Five records track proposal, decision, modification, verification, and receipt. A direct source already changed at startup requires a new proposal (1). A target card changed before writing blocks the write and preserves the other edit (2). A receipt permits restoration only while the file remains unchanged after the write. Undo issues its own receipt (3).](figures/architecture/v25-en-06.png)

**Two checks protect different objects.** If a directly cited note has changed when `ros admit` starts, the proposal is rejected. A change while the command awaits an answer still permits a write in v1.9.0, followed by a review. A separate check protects the card about to be written. A concurrent edit to that card blocks overwriting (Appendix B.3). Protecting concurrent work and keeping evidence current at decision time thus require different safeguards.

### 3.6 The scope of a session

A **bounded goal** is a task with a scope and completion criterion agreed in advance. Checking the immediate scores on both sets is one example. A later request for a one-week test can be scheduled separately, leaving the original criterion intact. Version 1.9.0 approximates a bounded goal with a session (Appendix B.3).

### 3.7 Personal prototype, public release, and demo

My prototype can call a model directly. The downloadable version does not. In a researcher's own collection, both can write a card after acceptance and produce all five records. Section 4 uses the bundled demo, where the program prints proposed changes and a script simulates pasting and terminal replies. A further route, **relayed acceptance**, lets an assistant run the command after the researcher agrees in conversation. The record must distinguish this route from personal confirmation at the terminal.

Equation (1) describes the state needed to resume work. In v1.9.0, `ros state` omits scope conditions, items awaiting answers, and deferrals not yet due. Researchers must consult cards and item lists as well. Reading a whole card with `ros context` also leaves changes in the basis unmarked (Appendix B.3).

Two major exceptions qualify Equation (3). Direct card edits bypass it (Section 4.2). In collections where `ros` writes cards, relayed acceptance can also authorize a write. This does not count as $d_t=1$, and `ros today` lists it as unconfirmed. Appendix B.3 maps the remaining qualifications to principles, design choices, equations, and features. Supplementary Notes 5 and 7 give formal definitions.

The distinction matters downstream. The premise check counts versions admitted through relay. If other conditions hold, an unconfirmed record can therefore serve as a premise.

## 4. What survives a change in evidence?

After correction, the immediate mean differences ($A$ minus $B$) are $+6$ and $-2$. These figures give a criterion independent of the software. Retaining a lead for $A$ on both sets gets the second comparison wrong. Withdrawing both loses the valid first comparison. An accurate revision preserves the first advantage and withdraws the old ranking on the second.

Starting from the same correction in three copies of the v1.9.0 demo, I scripted immediate reconfirmation, reconfirmation after displaying differences, and revision of scope. All three reviews closed. The first two retained the obsolete ranking. I use the four questions in Figure 7 to trace the discrepancy, then ask whether my personal ledger can identify similar cases. A fourth path keeps both the note and the recorded project question fixed while testing what happens when the same note is cited in support of a new claim about retention. Terminal responses were scripted. Elapsed time between sessions and changes of assistant belong to the scenario.

![**What can a record establish?** The central line marks the limit of inference from the records on the left. The questions on the right require further evidence. Rows correspond to changes in the basis, acceptance, scope, and the conduct of review (Section 3.1). Row *(d)* highlights the gap between a recorded confirmation and evidence that someone weighed the results again.](figures/architecture/v25-en-07.png)

### 4.1 Which judgment comes back for review?

After the note is corrected, $j$ still says $A$ leads on both sets. The next `ros` command that runs checks detects the changed checksum and registers a review of $j$ (Figure 8). The open item now leads back to the judgment even if nobody reopens the conversation.

![**Tracing a judgment across sessions.** The researcher accepts $j$ on the basis of version 1. Updating the note leaves $j$ intact. The next version check flags it for review (dashed amber line). After comparing scores, the researcher restricts the claim to the first set in $j'$ and retains $j$ as history.](figures/architecture/v25-en-08.png)

A typo can change a checksum too. Only a comparison of the scores reveals what to withdraw. The researcher can retire $j$ and record $j'$ as follows. “On the immediate test for the first set of materials, the mean for $A$ exceeded that for $B$.” What happens to the choice of experiment that cited $j$?

### 4.2 The same decision can rest on different grounds

In Figure 9 the decision to try $A$ first ($e$) rests on two premises. Judgment $a$ records an advantage on both sets and $c$ says that $A$ takes no extra time. By the end of session two, $a$ has been retired and $a'$ covers only the first set. The unchanged time requirement in $c$ cannot establish a score advantage.

In session three the script directly replaces $a$ with $a'$ in the grounds for $e$, keeps $c$ and the wording of the choice, and simulates subsequent terminal confirmation. The program no longer reports a change in the basis of $e$. A reader can see the narrower support but still needs to know which materials the next experiment will use. For the second set alone, the new premise supplies no score evidence for the choice. If the reported immediate mean on that set is decisive, $B$ leads by two points. Choosing $A$ would require another reason.

![**The choice survives a change of premise from $a$ to $a'$.** Four check marks indicate proposals accepted in the scenario. The demo records confirmation after pasting. The script edits the references in $e$ directly without running `--reconfirm` on $e$. The change of assistant, rejection of $x$, and deferral of $n$ are scenario details. Neither proposal enters the card. Here $a$ and $a'$ correspond to $j$ and $j'$. Figures 5 and 9 show separate fictional demonstrations.](figures/architecture/v25-en-09.png)

Confirmation in Figure 9 follows the paste. Section 3.7 distinguishes this from relay in collections that support direct program writes.

Editing a version identifier by hand registers an unattributed change awaiting confirmation at the next check. If versions now match, the original review may close at the same time (Figure A2). Even using the prescribed commands throughout can leave an incorrect claim in place.

### 4.3 Three closed reviews, one accurate revision

Return to the moment when $j$ first comes up for review. I compared the records left by three predetermined responses to the same correction and initial judgment. Two copies ran `ros admit --reconfirm`. Only one displayed the differences with `ros recheck` beforehand. The third added $j'$ for the first set and then retired $j$. The script pasted the blocks printed by the demo, ran checks, and confirmed the changes after pasting (Figure 10).

![**All three reviews closed. Only one corrected the claim.** **a**, Translated excerpts from the v1.9.0 demo show reconfirmation updating the cited version while retaining the wording. Amber text provides commentary. **b**, Corrected immediate mean differences ($A$ minus $B$) are $+6$ and $-2$. Reconfirmation with and without the display produced byte-identical cards claiming two leads for $A$. The third path kept only the first comparison active.](figures/architecture/v25-en-10.png)

**Identical cards, different histories.** Both reconfirmations changed `236c66d6` to `d49f8ce9`. Both cards still claimed that $A$ led on both sets while pointing to the very note that gave $B$ a two-point lead on the second set. Inspecting the ledgers revealed one extra check timestamp in the run that displayed the differences. It did not name the command. The cards cannot distinguish the paths, and the timestamp cannot reconstruct the display.

**Closure alone cannot rank the revisions.** On the third path the original review closed only after retirement of $j$. The card retains both $j$ and $j'$, so a reader can verify which part survived. Only this path got the scope right for the corrected scores. A purely typographical correction might instead warrant reconfirmation. Since the script prescribed each response, the comparison tells us nothing about how a researcher would respond to seeing the differences.

**Where did the reversal go?** The scope field on the third card says that $B$ was slightly higher on the second set after correction. This explains why only the first comparison survived. A study focused on the second set would still need the score sheet to verify the two-point gap. The reversal has no judgment identifier of its own. A reader cannot cite that line alone and have the program track future corrections to it separately.

### 4.4 Can a personal ledger tell us how often review was sound?

I used the personal prototype from 17 September to 20 December 2026. To ask how many reconfirmations were justified, one must first distinguish events over that interval from judgments present on a given day.

**185 closure events.** Of these, 53 concerned judgments awaiting personal confirmation. The rule then in force treated those checks as passed without comparing versions. Of the remaining 132 events, 123 reconfirmed the wording (123/132, approximately 93.2%), three revised it, and six deleted or retired a judgment. Assistants relayed most reconfirmations. Such operations initially took effect directly. From 18 December onward the system recorded them only as proposals, so the counts span two policies.

**146 judgments.** On 20 December the prototype read 146 judgments from cards. Of these, 58 (39.7%) had been written via relay and still awaited personal confirmation, placing them outside $J_t$ as defined in Section 3.2. One judgment can undergo several reviews. The 58 records therefore cannot be matched one for one to the 53 closure events.

Identifying which of the 123 reconfirmations should have narrowed a claim would require the judgment at the time and the materials before and after each change. The totals give no separate denominators for the two policies. They also cannot distinguish an assistant acting on instructions after the researcher read the source from an assistant carrying a judgment forward on its own. The 93.2% describes the mix of operations. Review quality remains unknown.

### 4.5 What should the next study inherit from a correction?

“The correction affected only the second set” explains why the first result survived. It cannot justify retaining both. A specific reason allows the next reader to check whether it covers the full claim.

If the next experiment uses only the first set, recording that its scores were unaffected explains why the immediate means still favor $A$. If the reversal on the second set will shape the design, its scores, conditions, and source merit a separate entry. Why did the two sets yield different rankings? Material difficulty, group composition, and scoring procedures are possible explanations. The four means alone support none of them.

I suggest recording what changed, what survived, and why, side by side. Version 1.9.0 leaves this optional. A separate judgment earns its upkeep when later work may cite or revise it independently.

Even a change that disappears can warrant investigation. After version two triggered a pending item, I restored version one byte for byte. Running `ros recheck` resolved the item without reconfirmation and without changing a byte of the judgment card. Explaining the intervening scores would require the intermediate version and the reason for the edit. Restoring a file says nothing about whether the authors withdrew their correction.

### 4.6 A new use for an unchanged source

In the first three paths, the note changed. The fourth path retained the original note, judgment, and project question. The script proposed and confirmed an additional claim that $A$ also had the higher mean a week later. The cited note opened with “Tested immediately after learning. No test one week later.” The original judgment explicitly excluded a one-week test.

Both claims remained on the card. `ros recheck` reported no change in the basis, and the session ended as complete. The rankings could coincide at both time points, so the claims are logically compatible. Yet the first sentence of the note reveals the missing evidence. A version check cannot establish fitness for a new use.

Explaining the reversal and determining the one-week ranking call for different evidence. Consider the reversal first. Multiplying both scores on the second set by the same positive factor would preserve their order, so rescaling alone cannot explain the reversal. Suspecting different scoring rules for the two methods would warrant examining the original responses and scoring records. Even then, the ranking after one week could stay the same, disappear in a tie, or reverse.

The choice posed in the introduction now has a conditional answer. For the first set alone, with the immediate mean as the sole criterion, neither check changes the decision. If disputed scoring determines the choice on the second set, an audit of the scoring records could matter. For retention, verifying immediate scores cannot supply a missing observation. The researcher could look for comparable one-week responses in her other studies. Without suitable records, she will need another measurement.

While waiting for responses, she can record the decision to defer comparison and the reason as a judgment. In v1.9.0 its revisit field can point to a section tracking receipt of test records. A change there prompts the researcher to take another look. Even a typo can trigger the prompt, while responses that arrive without an entry in the log may go unnoticed. The researcher must still judge whether the responses suffice for the comparison. This illustrates an available feature outside the scripted comparison.

## 5. How an existing judgment gives rise to a new question

### 5.1 What changes when a researcher says “compare them again”?

A researcher can decide to examine performance after a week without having decided how to measure retention. She leaves the assistant a brief request.

“The numbers changed for the second set. Reuse what you can from last time. Compare $A$ and $B$ again, this time on a test one week later.”

One assistant corrects the second set, recomputes both differences, and reports $+6$ and $-2$. Every number is right. The answer belongs to the previous question. Another assistant notices “one week later” and proposes recruiting new learners before checking whether the researcher already has delayed responses.

The first assistant missed the delay, the second the preference for reuse. Even an assistant that notices both still faces a choice of outcome. Section 3 took the task $q_t$ as given. Here I ask how a researcher and an assistant arrive at that specification in the first place. I propose a **grammar of research** that distinguishes what the researcher has asked for, what she has authorized, and what evidence the task requires. The interpretation depends in part on which proposal her words answer. The examples below illustrate the design. Version 1.9.0 does not perform this interpretation automatically.

Two traditions inform this proposal. The language/action approach to collaborative systems treats utterances as actions [Language/action perspective](https://doi.org/10.1207/s15327051hci0301_2). It helps explain why a brief reply can authorize a search in one exchange and the release of results in another. Preregistration asks researchers to specify questions and analyses before seeing the results [Preregistration](https://doi.org/10.1073/pnas.1708274114). I draw on this second idea when translating an exchange into a plan for comparison.

### 5.2 What did the researcher say, and what did the assistant supply?

“The numbers changed” reports a correction the researcher may not yet have verified. “Reuse what you can” expresses a conditional preference. Missing one-week scores give the assistant no authority to substitute immediate scores. “Compare them again” requests an action while leaving the metric open. Table 2 distinguishes five moves from four kinds of state that can persist after the exchange. The short verbs name the moves in the examples below. Their formal names appear in parentheses.

<!-- table: Five moves and four kinds of state in the grammar of research -->
| Element | Fictional example | What does not follow |
| --- | --- | --- |
| **Ask** (Request) | “Compare $A$ and $B$ again.” | The other party agreed. |
| **Decide** (Resolve) | “Use $A$ for this lesson.” | $A$ is superior. |
| **Make** (Realize) | The authors corrected the second set. | The correction is sound. |
| **Check** (Review) | Checking $j$ against the correction defeats the second comparison. | All of $j$ must go. |
| **Send** (Release) | Send the comparison to a colleague. | The colleague read or endorsed it. |
| **Intent or question** | “Does it hold after a week?” | Start work immediately. |
| **Agreement** | “Keep the answers hidden until the end.” | This supports a conclusion. |
| **Current situation** | “The old score sheet will not open.” | Someone decided to retire it. |
| **Attributed belief** | “I still think $A$ is better.” | A decision or check took place. |

The scope of “yes” depends on whether it answers “Shall I look for the responses?” or “Shall I send these results to our colleague?” If both proposals are on the table and the referent is unclear, the assistant can organize material already cleared for inspection and hold off on sending.

The distinction also matters when interpreting a record after the fact. To classify a confirmation in Figure 10 as a **Check**, a reader would need to know what difference the reviewer examined and which possibility she ruled out.

### 5.3 Two comparisons from one request

In Figure 11a the assistant retains the material list and group assignments, checks immediate scores against the correction, and searches authorized records for one-week responses. Without them, the assistant can only propose a plan.

![**Which records remain useful when the question changes?** **a**, Both paper versions report immediate scores only. The request specifies a delay but leaves the comparison criterion for discussion. **b**, Suppose a delayed test is subsequently conducted. Only five returnees provide paired scores. Identifying absences requires the original roster of eight. Learners 1–4 used $A$ and 5–8 used $B$. Identifiers, assignments, and attendance are fictional.](figures/architecture/v25-en-11.png)

Once the assistant has distinguished a request from a decision, the remaining choices become easier to see. A **comparison sheet** specifies what to compare, what to hold fixed, what alone may vary, what counts as success, and what is off limits. For each condition already specified, the assistant cites the request or the earlier record that supplies it. The remaining conditions are proposals for the researcher to consider. Two such proposals would answer different versions of the question about retention.

**Who scores higher after a week?** The assistant could propose comparing the two methods within each set of materials, using the same test questions, delay, and scoring rules. A tie would favor neither method. If the methods trade places across sets, the report would give a separate result for each. When some learners are absent, the means describe only those present and should appear alongside the numbers expected and tested. The researcher has yet to approve these rules or authorize recruitment.

**Which group loses fewer points on average?** This comparison also requires a starting score for each learner and a common scale across tests. Suppose that in a separate study, the learners tested twice had the same immediate group means as those reported for the first material set. On that set, the mean for $A$ falls from 78 to 70 and the mean for $B$ from 72 to 68. Group $A$ finishes higher, but group $B$ loses fewer points on average, four compared with eight. The choice of outcome changes which method appears to have the advantage, even with the same learners and the same follow-up date.

An explanation for the difference would require more information. In the experiments of Roediger and Karpicke, repeated study led to greater recall at five minutes, whereas practice testing led to greater recall at two days or one week [Roediger, H. L. and Karpicke, J. D. Test-enhanced learning: taking memory tests improves long-term retention. Psychological Science 17, 249–255, 2006](https://doi.org/10.1111/j.1467-9280.2006.01693.x). Before attributing the extra four points lost by group $A$ to faster forgetting, the researcher would therefore need to examine the two groups' testing histories.

If the data can be reused and the budget permits, the assistant may run a trial calculation under a provisional criterion, limiting the conclusion to that criterion. Accepting its result as a premise for later work requires a separate decision (Equation 3). For data that can be used only once, the criterion must be agreed in advance. The proposed design would fix the comparison sheet alongside the bounded goal. The session checks in Section 3.6 do not yet enforce this requirement.

Both tasks $q_t$ address the same project question $Q_t$, yet they draw on different records. To compare delayed means among attendees, the assistant needs each learner's method, materials, and delayed score. To calculate change, the assistant must also find the immediate score for that same learner. The act of pairing scores determines whose results enter the comparison.

### 5.4 Can results for five guide a decision for eight?

Suppose the paired scores in Section 5.3 came from five of the eight learners in the fictional study shown in Figure 11b. All eight studied the same materials and took the immediate test. Learners 1–4 used $A$ and learners 5–8 used $B$. A week later, only learners 1, 2, 4, 5, and 7 returned to the test site. Matching records from the two sessions leaves three pairs of scores for $A$ and two for $B$.

**What the paired scores establish.** After checking the assistant's calculation, the researcher can accept a claim with a precise scope. “Among the five learners present at both tests, the two who used $B$ lost four fewer points on average than the three who used $A$.” She links this judgment to the paired scores and the original roster, recording the test times, scoring rules, and inclusion criteria. The new study leaves $j'$, the judgment about immediate scores in the original paper, intact.

**A change of purpose.** Weeks later, the researcher asks a different assistant to recommend a method for all eight learners in the next phase. From the five paired rows alone, the assistant can reproduce the four-point difference but cannot identify the missing learners. That information is available either from the original roster read alongside the paired table (Figure 11b) or from an earlier record of the absences. Once the assistant has identified learners 3, 6, and 8, a more consequential question arises. Could their missing scores reverse the ranking?

The three returnees in $A$ lost 24 points in total and the two in $B$ lost eight. Suppose none of the three absent learners lost any points. Across the original groups of four, the mean losses would be six for $A$ and two for $B$. Now suppose learner 3 again lost nothing but learners 6 and 8 each lost ten points. The mean loss for $A$ would still be six, but that for $B$ would rise to seven. Every observed score stays the same, yet the ranking reverses. I assume the score ranges permit these changes. Neither calculation estimates a missing score.

Restricting analysis to complete cases can introduce bias, depending on why observations are missing [Sterne, J. A. C. et al. Multiple imputation for missing data in epidemiological and clinical research: potential and pitfalls. BMJ 338, b2393, 2009](https://doi.org/10.1136/bmj.b2393). Immediate scores can reveal whether absences cluster among learners with lower starting scores. Even identical starting means for returnees and absentees would leave the latter's one-week scores unknown.

**What the next study inherits.** The researcher can keep the result for five and record a second judgment. “The scores available so far do not establish which original group of four lost fewer points on average.” Both judgments cite the paired table and the roster. The second also retains the two calculations. She can defer the choice for all eight, recording that decision and its rationale as a separate judgment. Why three learners missed the session remains open.

If three response sheets arrive in a separate location, neither the roster nor the paired table changes. The basis check will miss the arrival. The researcher can anticipate this by pointing the deferred decision's revisit field to a section that logs incoming responses. An update there prompts her to check whose responses they are, when they were completed, and whether scoring is comparable.

Suppose the three learners later supply comparable responses completed off site at the agreed time. Verification shows no loss for learner 3 and a ten-point loss each for learners 6 and 8. The second calculation now has observational support. The researcher can retire the earlier judgment that the ranking could not be determined, along with the decision to defer. The history preserves the reason for both entries. She then records a new judgment for all eight. Across the original groups, the mean loss is six points in $A$ and seven in $B$. A decision rule based solely on mean loss would select $A$ for the next phase. Among the five who returned, $B$ still has the smaller mean loss.

### 5.5 When the analysis itself becomes a research question

The comparison began with changes in individual scores. Asking whether absences were concentrated in one group shifts attention to attendance rates and changes what the researcher must hold fixed. Each denominator must come from the original roster. Calculating attendance from the paired table would give both groups perfect attendance by construction.

**From one check to a new question.** An analysis can itself become an object of inquiry. The first **Check** takes the paired table as given and verifies the changes in score. The next examines the operation that produced the table (**Make**). By comparing its input and output, the researcher can ask who was excluded. For feedback to the five learners, verifying their individual scores may suffice. For a decision about all eight, the two possible rankings show why the exclusions matter.

The grammar describes how one move can give rise to another. It confers no new authority. The researcher may ask the assistant to look for the missing responses (**Ask**). If she authorizes only a search of existing records (**Decide**), the assistant has no mandate to recruit learners or collect new measurements.

The attendance figures also suggest a way to pursue the original question about retention. Three of four learners returned in $A$ and two of four in $B$. The difference in mean loss among returnees may partly reflect who returned, although these counts alone cannot establish that the method affected attendance. If no comparable responses can be recovered, a future study could offer learners unable to return another way to take the test at the same delay. Once the researcher has established that scores from the two arrangements are comparable, she can ask whether the ranking among returnees persists with broader coverage.

Kirsh and Maglio observed players rotating game pieces to see whether they would fit a gap [Kirsh, D. and Maglio, P. On Distinguishing Epistemic from Pragmatic Action. Cognitive Science 18, 513–549, 1994](https://www.sciencedirect.com/science/article/pii/0364021394900078). Placing the roster beside the paired table serves a similar purpose. It makes an exclusion visible using information already at hand. Learning how the absent learners performed requires evidence beyond those two records.

**How a practice evolves.** A researcher who repeatedly examines the effect of a selection rule might give that procedure a local name, such as “review the filter.” She records the question that prompted it, the two inputs it requires, and the finding that would change her interpretation. The next time she asks an assistant to “review the filter here too,” the assistant can recover both the procedure and the assumptions worth checking.

Now consider another study in which eight rows represent five people and three duplicate submissions. Reducing the table to five rows retains every participant. An assistant applying the earlier explanation would invent three absences. The counterexample suggests a revision to the procedure. First establish what each row represents. Only then ask which observations, if any, the selection rule excluded. The name can stay while the practice changes. Keeping both examples explains why the additional step matters.

This is one way a research vocabulary can grow while its basic grammar remains stable. A researcher can rename, divide, or discard a local practice. I would extend the basic grammar only if its existing moves repeatedly failed to express a distinction that changed what evidence to seek or who could act.

I supplied the questions in this example and used the grammar to trace them back to the earlier analysis. A researcher familiar with missing data might have asked them unaided. Whether the same record helps a newcomer recognize such a distinction without prompting is an empirical question (Section 7.2).

## 6. Related work on evidence, revision, and accountability

### 6.1 How questions emerge from existing work

In their study of nine experienced industrial designers, Dorst and Cross documented how designers redefined the problem as they explored possible solutions [Dorst, Kees; Cross, Nigel. Creativity in the design process: co-evolution of problem–solution. Design Studies 22(5), 425–437, 2001](https://www.sciencedirect.com/science/article/abs/pii/S0142694X01000096). A similar shift occurs in the example above. An attempt to compare retention turns into an investigation of who entered the comparison. Once work passes to another assistant, the question is whether that assistant can recover the observation that prompted the shift.

A record might preserve both questions yet omit the step that reduced eight learners to five. To compare approaches to this problem, I follow a judgment from its initial acceptance to its next use. Doing so separates three concerns often encountered together in practice. How does a change come to light, who decides what it invalidates, and what reasons remain available to the next reader? The comparison covers publicly described mechanisms through 24 December 2026 (V18 Supplementary Note 4).

### 6.2 Which claims need review when their grounds change?

**The reach of a correction.** Later citations do not always acknowledge that a paper has been retracted. Of 13,252 biomedical citation contexts published after the year of a cited paper's retraction, only 5.4% mentioned the retraction [Hsiao and Schneider](https://doi.org/10.1162/qss_a_00155). Even an explicit notice does not guarantee that a recommendation will carry a warning. In an evaluation of open-weight models asked to recommend citations, 10.2% of responses recommended a retracted paper without qualification despite a retraction notice in the results and instructions to flag it [Ha et al.](https://aclanthology.org/2026.findings-emnlp.2070/).

Recognizing the change leaves its consequences to be determined. In the meta-analyses discussed in Section 1, excluding retracted trials changed statistical significance in 692 cases. After adjustment for clustering, the estimated proportions with a change in effect direction and statistical significance were 8.4% and 16.0%, respectively [VITALITY Study I](https://doi.org/10.1136/bmj-2024-082068). A useful review must therefore reach beyond the source to the particular inference that relied on it.

**Tracing dependencies.** Truth maintenance systems retract beliefs when their recorded justifications no longer hold [Truth maintenance system](https://doi.org/10.1016/0004-3702%2879%2990008-0). Build systems determine which artifacts to rebuild from changes to their inputs and dependencies [Build systems à la carte](https://doi.org/10.1145/3236774). In both settings, recording the dependency in advance makes it possible to locate the consequences of a change.

The same idea appears in systems for agent memory and research, with different choices about where automation should stop. Graphiti can record when new information invalidates an earlier relation [Zep](https://arxiv.org/abs/2501.13956). PACMI uses the type of dependency to decide which downstream memories require verification and which should be retained only as history [PACMI](https://arxiv.org/abs/2610.05732). StateGraph invalidates a dependent state when a strict dependency fails and no independent support remains. It marks weakly dependent states as uncertain [StateGraph](https://arxiv.org/abs/2611.02912). EviGraph goes on to regenerate downstream work from the first faulty link in an evidence chain [EviGraph](https://arxiv.org/abs/2608.04738). In software development, Assay marks an assistant's claim as stale when the code it concerns or a dependency changes [Assay](https://arxiv.org/abs/2609.36170).

Recomputing an artifact is feasible when its inputs and production rule are known. A judgment expressed in prose may depend on an interpretation that the record only partly captures. In ReSearchOS, a model has no standing authority to rewrite an accepted conclusion. Even when an agent obtains the relevant evidence, its response remains an empirical question. In an evaluation involving over 25,000 research agent runs, the authors separately examined reasoning traces. They found evidence acquired but left unused in 68% of the traces and revision in response to counterevidence in 26% [Ríos-García et al.](https://arxiv.org/abs/2604.18805).

### 6.3 Who decides whether a judgment still holds?

Several fields distinguish identifying a dependency from deciding whether it still warrants reliance. In assurance cases, version checks can direct developers to potentially outdated evidence for a claim [Jaradat et al.](https://arxiv.org/abs/1404.6846). In an automotive software case, the structure of the argument improved the precision of impact assessment [Kokaly et al.](https://doi.org/10.1007/978-3-319-66266-4_5). Requirements management tools can ask team members to reassess a link after a designated attribute changes [Link validity](https://www.ibm.com/docs/en/engineering-lifecycle-management-suite/lifecycle-management/7.0.3?topic=management-link-validity). At a stricter boundary, branch protection rules can dismiss an approval when a new commit alters the proposed diff [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Living systematic reviews make the distinction explicit over time. Periodic searches identify new studies, and authors and editors assess whether the conclusions need revision [Cochrane living systematic reviews](https://resources.cochrane.org/sites/resources.cochrane.org/files/uploads/inline-files/Transform/201912_LSR_Revised_Guidance.pdf).

**What does the record identify?** Links from claims to passages can reveal which claims a retraction affects [Provenance-native wiki](https://doi.org/10.53941/aiet.2026.100010). A fingerprint of query results can similarly flag a quantitative claim for review [Provable discourse](https://arxiv.org/abs/2603.10450) (Section 5.9 of that work). Discourse graphs allow researchers to maintain and share relationships among questions, claims, evidence, and sources in their notes [Discourse graphs](https://arxiv.org/abs/2407.20666).

Two particularly close comparisons concern who controls a claim and how its scope can change. ClaimLedger reads Markdown notes, assigns stable identities to claims, and tracks their evidence and lifecycle. A generator proposes changes, a validator checks compliance, and a human-controlled commit authorizes them [ClaimLedger](https://github.com/dgedge/claimledger). ResearchLoop records the scope of a claim and can accept a narrower formulation [ResearchLoop](https://arxiv.org/abs/2605.28282).

Consider what a reader needs after a second correction. A claim identifier locates the statement, and a source version identifies the material that changed. To interpret an earlier response, the reader also needs to know which correction it addressed. ReSearchOS preserves the identity of the review item and distinguishes successive changes by generation (Section 3.4). As the identical cards in Section 4.3 illustrate, even a response tied to the right version can leave the reason for retaining a judgment obscure.

### 6.4 Does taking part in review improve judgment?

**Interpreting approval.** Even experts can rely too heavily on automation, and training alone cannot guarantee protection against automation bias [Parasuraman and Manzey](https://doi.org/10.1177/0018720810376055). In a study of 400 reviewers of AI-written code, approval rates rose from 30.1% early in each reviewer's observation period to 36.8% later. The authors interpreted the rise in approvals together with a decline in inline comments as most consistent with habituation. They also acknowledged that they lacked a direct measure of code quality, leaving open the possibility that the code itself improved [Habituation at the Gate](https://arxiv.org/abs/2606.22721).

One way to make an approval more informative is to ask reviewers to explain it. Before a merge, git-signoff uses an assistant to interview the reviewer about the changes, their rationale, and the risks accepted. Passing the interview produces a sign-off. Reviewers may also skip the interview, in which case the system records that choice [git-signoff](https://arxiv.org/abs/2612.13894).

**What did the check rule out?** Code review usually precedes a merge, whereas the reviews studied here revisit an accepted judgment. In either case, a successful check is informative only about the errors it can detect. Bhatti and Nahane tested how agents adapted to changes in planning rules. A check on unit conversion prompted code corrections in both runs. The same check did not test a separate rule exempting previously released configurations from a mass threshold. In one run the agent recognized that its checker mishandled the exemption and planned around the defect. The unit check passed, yet the plan lost points. The loss did not recur in the second run [Certified Wrong](https://arxiv.org/abs/2612.23811). For the same reason, I assess the scope of a revised judgment against the evidence independently of whether the software closes the review.

The quality of the joint result also tells us little about what the researcher learned. In a meta-analysis, human–AI combinations performed worse on average than the stronger partner alone [Human–AI combinations](https://doi.org/10.1038/s41562-024-02024-1). In separate experiments, participants underestimated how much AI had influenced their judgments [Human–AI feedback loops](https://doi.org/10.1038/s41562-024-02077-2). These findings motivate a further test. After the assistant is removed, can the researcher explain why a judgment was accepted and where it applies?

### 6.5 From detecting a change to preserving a reason

For a reader revisiting an unchanged claim, three questions matter. Did the source change? Who confirmed the new version? Why did that person think it still supported the claim? Figure 12 compares the records available to answer these questions. A pre-merge explanation and a defense of an earlier judgment after a correction occur at different stages, but both can leave a rationale that another reader can examine.

![**What survives an operation?** The horizontal axis distinguishes decision makers and the vertical axis the evidence left by each path. The git-signoff case assumes a passed interview. A skip records only the skip. The ReSearchOS case shows reconfirmation without a change in wording. Its record cannot authenticate the operator. The dashed line points to the design proposed in Section 4.5.](figures/architecture/v25-en-12.png)

Version 1.9.0 detects changes in local notes at the next check and brings affected judgments back for confirmation. It cannot authenticate the person confirming them (Appendix B.2). Section 4.5 proposes recording the reasons for that confirmation.

Would requiring more active consideration improve the decision? In one experiment, several interventions designed to elicit active thought reduced overreliance on incorrect advice when evaluated together [To Trust or to Think](https://doi.org/10.1145/3449287). The pooled comparison cannot isolate the benefit of answering independently before seeing advice. The setting here also differs in a consequential way. The researcher has already accepted the judgment now under review. Among the works examined, I found no experiment directly testing whether showing changes in the evidence before reconfirmation improves the accuracy of that review.

The record itself can tell us whether a reason is available for inspection. To learn whether that reason improves a subsequent decision, I propose examining how another reader uses it when the evidence changes.

## 7. How much does the record help the next researcher?

I propose two evaluations. The first asks whether any improvement in research decisions justifies the cost of maintaining the record. The second examines how such an improvement might arise. In both designs, the original materials and the task at hand provide the standard for judging each answer.

### 7.1 A comparison with one page of research notes

A fair baseline is a carefully maintained page with version history. It would cover the question, judgments, limits of applicability, evidence locations, next step, and conditions for changing course. It could include failed attempts and ways to check earlier work.

The proposed comparison draws on two kinds of naturally occurring events: resumption after an interruption and review prompted by new evidence. Two assistants using the same model work independently from records fixed before each event. One receives the page, the other the ReSearchOS records available at the time. Both have the same budget, authorized originals, version histories, and analysis scripts. Any new evidence reaches them simultaneously.

Each assistant specifies what to retain or revise, cites the relevant passages, and identifies open questions and next steps. In Figure 9, for instance, a useful answer must go beyond reproducing the ranking to explain why the choice depends on the materials planned for the next experiment.

Independent readers blind to assignment check each answer against the originals. I would standardize the format and remove tool names and commands while retaining evidence locations, reporting any remaining clues to assignment.

The comparison distinguishes erroneous retention from excessive withdrawal and accounts for the time spent preparing, maintaining, checking, correcting, and reconfirming records. At equal accuracy, the less costly approach is preferable. Assessing rework actually avoided requires observing what happens after the recommendation.

### 7.2 Once a judgment is found, is it revised correctly?

If both assistants find the judgment and retain the wrong ranking, better retrieval alone will not help. Figure 13 separates retrieval, revision, and interpretation of a new request.

**Locating affected judgments.** A third condition would give the same model structured judgment blocks and leave version comparison to the model (Figure 13a). Comparing this intermediate condition with ReSearchOS under equal budgets would test whether automated checks and persistent items reduce omissions. Evaluators would identify affected judgments in advance and distinguish missed reviews from undetected uses beyond scope.

![**Three components of the proposed evaluation.** **a**, Compare a handoff page, judgment blocks, and ReSearchOS with the same model, sources, and effort. Each of three independent scenarios changes a direct source at a different time. In condition III, items retain their identity across sessions and close by check or decision. Amber rows show known behavior. Open marker 3 denotes a v1.9.0 limitation. A source change while awaiting a reply still permits a write followed by review (Appendix B.3). **b**, The priority test crosses three kinds of change with three closure conditions. **c**, Researchers independently annotate authorized actions and required evidence for the same instructions. Compare direct execution with execution after grammatical analysis using the same model.](figures/architecture/v25-en-13.png)

**Assessing the revision.** In the proposed experiment, I would cross three kinds of change with three review procedures (Figure 13b). Evidence may overturn a claim, narrow its scope, or leave it intact. The opening example calls for narrowing. Retaining both comparisons preserves an error, while withdrawing both discards a valid result.

Under all three procedures, researchers can retain, narrow, or withdraw the claim. Random assignment determines what they see and what closure requires. The first group can confirm immediately. The second sees the differences first. The third sees the same differences but can close the review only by giving a reason or rewriting the judgment.

Independent readers establish the defensible scope from the originals. The comparison tracks erroneous retention, excessive withdrawal, errors introduced into previously correct judgments, and time spent. Comparing the first two groups isolates the effect of displaying differences, all else equal. The third procedure allows a rewrite in lieu of an explanation, so comparing it with the second cannot isolate the effect of writing a reason.

To test the proposal in Section 4.5 directly, two groups would see identical differences and options. Only one would record a reason after deciding. Both groups give retrospective accounts only after all reviews have ended. Blinded readers reconstruct the evidence examined, decision, and rationale solely from the review records. Comparing these reconstructions with logs and retrospective accounts tests what the records convey. Even a close match cannot establish how reviewers reached their decisions.

**Recognizing when to investigate.** To separate responding to an alert from noticing a problem unaided, I would include an unprompted set with cases that triggered no alert and cases requiring no revision. Within a common time limit, reviewers would choose what to inspect and identify which observation could change the decision for any new question they raised. Independent checks against the originals would distinguish omissions, mistaken revisions, and unnecessary work.

**Interpreting the request.** In a simulation, “yes” could answer proposals to inspect data or send a specified version to a colleague. Other requests would change only the measurement time. Researchers would independently annotate authorized actions and required evidence in advance, preserving disagreements. With the model fixed, I would compare direct execution with execution after analysis using the grammar, counting unauthorized actions, misuses, omissions, and unnecessary clarifications separately (Figure 13c).

**Transferring a revised practice.** Newcomers would receive the earlier conclusion, the original procedure, or the revised procedure with its counterexample (Section 5). Given identical originals and reading time, they would encounter absences, duplicate removal, and cases requiring no filtering, without hints about what to inspect. Do readers identify what each row represents and adjust their evidence search? How often do they mistake deduplication for absence? More questions alone would offer little evidence of discovery without new, testable distinctions.

### 7.3 Which benefits extend beyond the original collaboration?

An external record can reduce cognitive demands through cognitive offloading [Risko, E. F. and Gilbert, S. J. Cognitive Offloading. Trends in Cognitive Sciences 20, 676–688, 2016](https://doi.org/10.1016/j.tics.2016.07.002). To distinguish what users have learned from what the record makes possible, I would ask the original users to apply the checking procedure without reminders and give newcomers the records to see whether they could resume the work. If only the original researcher and assistant improved together, their collaboration might depend on tacit understandings absent from the record.

To test whether the system works independently of its developer, another researcher could start with their own materials, change assistants after several weeks, revise the parts affected by a correction, and hand off unresolved questions. The same project should remain usable after an upgrade.

Did collaboration expand the range of research within reach? A delayed test may simply have become cheaper to run. The stronger claim requires knowing why it was deferred, which new conditions the researcher actually used, and what ordinary tools could have achieved on the same budget.

## 8. Conclusion

“Try $A$ first next time” could once draw on immediate scores from both sets. After correction only the first comparison supports that rationale. A researcher planning to use only the second set needs a new reason for that choice. A researcher interested in performance one week later needs different evidence.

ReSearchOS links judgments to versions of the notes they cite. In the demonstration the program identified judgments whose grounds had changed, yet three paths to the same closed status left claims of different scope. Conversely, an unsupported claim about delayed scores entered the card and received confirmation without a single change to the source. **Continuity of research judgment** has a concrete meaning here. The next reader should be able to use the result that survived the correction and recover the difference that remained unexplained.

The five paired records suffice to compare mean losses among those five. For all eight, the same records admit opposite rankings. Comparable responses obtained later can establish the ranking for the original groups of four while preserving the result for the five. I use the proposed grammar to trace both questions back to the same act of pairing scores. Whether records of this kind help new readers independently notice differences worth investigating and revise judgments more accurately than they could with a well-kept page of notes remains to be tested in research practice.

**Availability and ethics.** The software and V18 supplement are available at `github.com/huuuuusy/researchos-public-starter` under tag v1.9.0. That tag excludes the learning example's capture script and outputs (Appendix B.1). The demonstrations use public literature and fictional cases. All learner scores are invented. I computed the aggregates in Section 4.4 locally from my own ledger. The report discloses no individual judgments from that ledger, source contents, personal or project identifiers, original private documents, unpublished technical details, or private records. The noncommercial source-available license is outside the set of OSI-approved open source licenses.

**Disclosure.** AI assisted with source discovery, drafting, translation, figures, and typesetting. I take responsibility for the scientific claims and the full text. The supplement draws on methods from collaborative studies in which I participated. I do not use their results to validate ReSearchOS.

## Appendix A. Objects, states, and routes into the record

### A.1 Objects and states

**Terminology.** Command output calls recording a basis and its version *pinning*. A *recheck* is a review item. A proposal is a *candidate* and acceptance is *admission*. Terminal confirmation after a judgment enters a card is *post hoc confirmation*, the only form of confirmation in the demo. Table A1 lists objects, states, and who can change them. See Supplementary Notes 7 and 5 for full conditions and definitions, respectively.

<!-- table: Objects, states, and authority to change them -->
| Object | State | Who changes it |
| --- | --- | --- |
| Source version | Current or superseded. Restoring the content restores that version. | System at the next checking command |
| Candidate | Pending, admitted, or rejected. Stale grounds require a fresh proposal. | Researcher. An agent can relay acceptance and cause a write without a personal decision on record. |
| Judgment | Current grounds or due for review | System flags it. Researcher retains, narrows, or retires it. |
| Item | Open (pending, awaiting an answer, or deferred), resolved, or cancelled | System registers and resolves by check. Researcher answers, defers, or cancels. |
| Check | Pass, fail, or indeterminate. Unevaluated checks have no result. | System |
| Question | Asked, answered, or withdrawn | System asks or withdraws. Researcher answers. |
| Session | Active, then `complete`, `complete_with_held`, `budget_stopped`, or `human_stopped` | Researcher chooses when to close. System determines the outcome. |

**Items and sessions.** At session close, the report lists outstanding questions and deferrals not yet due (Figure A1). Further source changes during a deferral leave its deadline intact. At the deadline the item reappears with updated content and retains deferred status. A more consequential correction may therefore go unseen until the original deadline. Rule-generated items close when all checks pass or the researcher cancels with a reason. Personal confirmation can also close items arising from direct field edits. Table A2 follows $j$ through these outcomes.

<!-- table: How review of the example judgment can end -->
| The researcher | Command | Outcome |
| --- | --- | --- |
| Admit a new block only | `ros admit <candidate>` | Still open. $j$ remains pinned to $v_1$. |
| Retain $j$ under $v_2$ | `ros admit --reconfirm <j>` | Repin to $v_2$. The check passes and review closes. The demo prints a block and closure awaits pasting. |
| Edit $j$ manually | `ros admit --confirm <j>` then `--reconfirm` | Confirm at the terminal first, then proceed as above. |
| Retire $j$ | `ros admit --history <j>` | Text and grounds remain. Review ends and checks stop. The same demo restriction applies. |
| Delete $j$ when no other active judgment cites the source | None | A passing check closes review. |
| Rename $j$ without changing the source | `ros decide <item> cancel --reason R` | Rename and deletion look alike. Await an answer, then cancel at the terminal. The new name opens confirmation and review. |

Table A3 lists the six bundled rules. Other items arise outside these rules, including direct edits to status or priority settled by personal confirmation (Supplementary Note 7).

<!-- table: Six bundled rules and their closure conditions -->
| Rule | Trigger | Closure | Origin |
| --- | --- | --- | --- |
| **Basis review** | A cited source or premise changes version. | Versions match again, the judgment retires, or deletion meets Table A2. | Source |
| **Revisit** | A watched record changes. | The record matches the saved version. | Source |
| **Confirm edit** | A card contains a judgment without acceptance on record. | The wording is confirmed. | Direct edit |
| **Missing question** | A project under the researcher's lead lacks a question. | The question is supplied. | Omission |
| **Overdue verification** | Last verification falls outside the project's interval. | Verification is renewed. | Time |
| **Deadline** | Due within seven days or overdue. | Date leaves the window or work becomes inactive. | Time |

![**Closing and reopening review.** A change from $v_1$ to $v_2$ registers at the next check. Gray states remain open. An item requiring a decision awaits an answer. Establishing that the condition fails returns it to pending. Researchers can use `ros decide ... defer` or defer or narrow in an answer. Relisting at the deadline leaves status unchanged. After the agreed event, `reopen` restores pending status. Passing all checks resolves the item. A researcher can cancel at the terminal with a reason. Relayed cancellations, deferrals, and answers only propose changes. Resolved items reopen on recurrence, cancelled items on a change in the content read. Amber denotes researcher decisions and thin lines system operations. Numbers below refer to $j$ (Table A2).](figures/architecture/v25-en-A1.png)

### A.2 Three routes for writing a card

An agent here means an assistant such as Claude Code or Codex that reads and writes files and runs commands. Figure A2 distinguishes three routes. The route cannot authenticate the person at the keyboard. `ros` recognizes terminals opened by Claude Code, Codex, and Gemini CLI. Other clients may be mistaken for the researcher.

**Admission and reconfirmation.** Where `ros` can write cards, relayed admission writes the judgment and leaves a personal confirmation pending. Giving immediate effect to relayed reconfirmation would remove a judgment from review. Relayed reconfirmations, cancellations, deferrals, and answers therefore remain proposals until the researcher repeats the command at the terminal. Direct editing, the third route, changes the card immediately. A subsequent check may register the edit. Supplementary Note 7 details exceptions.

![**Identical wording can leave different decision records.** 1. Terminal confirmation counts as the researcher's decision. 2. Relayed admission records the route and awaits personal confirmation. Relayed cancellation, deferral, or reply leaves item status intact. 3. After a direct edit to a version identifier, the next check registers an unattributed change awaiting confirmation. A match can close the original review. A mismatch leaves it open. Before writing, `ros` rechecks the target card to protect intervening edits.](figures/architecture/v25-en-A2.png)

## Appendix B. Implementation and limitations

Sections 3 and 4 draw on regression tests of software behavior, scripted records under specified conditions, and a personal ledger describing my use of the prototype. Supplementary Note 7 links commands to tests and describes how sessions approximate bounded goals. Supplementary Note 6 lists all 37 scope qualifications for the first stage.

### B.1 Code and tests

**Software and regression tests.** Tag v1.9.0 points to `3f802cc2e937`. Its scripts match tested commit `7c12bc199fb3`. The personal prototype corresponds to `835d88be3566` on 24 December 2026. Public CI run 51573867065 covered CPython 3.10 and 3.13, with two skips and no failures among 661 Python regression tests. Prototype run 51574640688 used CPython 3.11, with 31 skips and no failures among 989 default tests. The default suite excludes discontinued components. These checks concern software behavior at the specified commits.

**Reproducing the example.** On 29 December 2026 I exported independent copies of v1.9.0. Separate scripts check the review and waiting sets across five sessions (Figure 5) and before and after a premise change (Figure 9). Figure 10a translates excerpts of demo output. The learning example script fixes the demo date and simulates terminal replies for the four paths in Section 4. Reconfirmation with and without displaying the correction produced byte-identical cards. Narrowing produced a different card. With the source unchanged, an unsupported extension coexisted with the original claim. The program records neither the particular assistant proposing a change nor rejection in this demo. Figure 9 assumes a change of assistants and nonacceptance of $x$. The Figure 9 script verifies that neither $x$ nor $n$ was written. Confirmation after pasting counts as post hoc confirmation, outside prior admission.

I checked the ledger difference in Section 4.3 separately in the working copies. The capture script asserts equality only for card content in that comparison. Section 4.4 uses a separate personal ledger through 20 December 2026. An additional control restored version one after version two triggered a pending item, ran `ros recheck`, and verified that a review of the same type changed from pending to resolved with the card byte-identical. The script supplied with V25, `capture_learning.py`, takes a v1.9.0 checkout and an output directory as arguments.

**Version correspondence.** The tag excludes that script and includes the V18 report and supplement. The supplement retains V18 numbering and examples. Usage statistics correspond to Section 4.4 here and in the supplement. References to related work and evaluation (formerly Sections 7 and 8) correspond to Sections 6 and 7 here. The symbol $j$ denotes different judgments under the same review rule. Figure 11 in V18 corresponds to Figure 10 here.

### B.2 Personal prototype and downloadable release

Both implementations share core code and commands. Section 4 uses the public release for the scripted comparisons. Section 4.4 reports counts from the undistributed prototype running on my records (Table B1).

In the release, `runtime_scope` governs writes by `ros admit`. New personal collections use `personal_vault`. Acceptance writes the change and yields a receipt permitting undo if the file remains unchanged. The repository and demo use `public_starter` and print changes only. Missing or misspelled settings default to demo behavior. All these public configurations reject dispatch to model providers.

<!-- table: Practices in the two implementations -->
| Practice | Personal prototype | Downloadable release |
| --- | --- | --- |
| Record scope and grounds | A judgment block cites a file or card section by content version. Scope is uninterpreted text. | Same |
| Locate judgments citing changed sources | At the next checking command, follow direct links from readable judgments in registered, parseable Markdown notes within configured directories. Exclude closed episode cards and retired judgments (Supplementary Note 7). | Same |
| Researcher decides what stands | Terminal decisions count as personal. Relayed changes to open items through cancellation, deferral, reconfirmation, or answers remain proposals, with `ros decide ... reopen` an exception. Editing a version directly leaves an unattributed change at the next check and can close review on a match (Figure A2). | Same in personal collections. Demo reconfirmation prints a block. Closure requires a match after pasting, whoever pasted it. |
| Researcher accepts proposals | Terminal admission writes a card and receipt. Admission outside the terminal also writes. Direct edits await post hoc confirmation. | Same in personal collections. Demo admission prints changes only and leaves rejection unrecorded. |
| Return only affected parts | The whole judgment returns. The researcher identifies the affected part. | Same |
| Check scope and planned experiments | Scope goes unchecked and plans are unregistered. A revisit field may name a section tracking a shelved option. `ros today` registers a change there without evaluating the condition. | Same |

### B.3 Gaps between design and v1.9.0

Table B2 groups implementation limits. Regression tests check prescribed operations. Appropriate narrowing and independent transfer to a new task call for the evaluations in Sections 7.2 and 7.3, respectively.

<!-- table: Scope of the first stage by topic -->
| Theme | IDs in Supplementary Note 6 | Implications |
| --- | --- | --- |
| Admission and writes | 1, 2, 9 | Agent admissions and direct judgment edits are recorded without blocking. Relayed reconfirmation, episode closure, and answers remain proposals. Built-in checks cover bundled write paths without verifying every required invariant after writing. |
| Sessions and completion | 15, 17, 18 | Initial scope and rule freezing are partial. External dependencies generate no deferrals. If only unanswered items or future deferrals remain, close lists them and reports `complete_with_held` even with no resolution. The distinct outcome specified for this case is absent (Supplementary Note 7). |
| Dependencies and maintenance | 3, 10, 11, 12, 34 | Admission still runs in `ros.py`. A single stable kernel remains a goal. General checks between steps beyond judgment dependencies, protection of independently supported parts, registration of stated conditions and planned experiments, file watching, and multihop propagation outside judgment chains remain design goals. |
| Acceptance and benefit | 13, 14 | User acceptance of the interface, isolation with real models, long-term recovery, and research benefits remain unverified. |

**Four principles in practice.** For human judgment, `ros propose` registers proposals. Direct edits await confirmation and relayed admissions appear as unconfirmed. Conditional composition covers only judgments based on other judgments. Plain text and versioned references support reuse across tools. For a revisable history, researchers can narrow or retire judgments and identify the predecessor of a revision. Direct overwrites preserve no separate copy of the old text. The whole judgment returns for human assessment. Material withdrawal has no dedicated command.

**Six design choices.** Table B3 relates the intended behavior in Section 3.2 to the costs of simpler alternatives.

<!-- table: Six design choices and what simpler alternatives lose -->
| Design choice | Loss under a simpler approach | ReSearchOS design |
| --- | --- | --- |
| **Judgment as an object** | An isolated claim loses scope and grounds. | Keep claim, conditions, and versions together. Log the admission route. |
| **Separate five operations** | “Confirmed” obscures who decided, what changed, and what was checked. | Keep distinct records for each operation. |
| **Unknown as an outcome** | Inconclusive checks pass or fail by default. | Use three outcomes. Ask when only the researcher can tell. |
| **Trace dependencies** | Checking everything costs too much. Skipping checks misses changes. | Return direct dependents and list indirect ones. |
| **Enumerate outstanding items** | A finished progress bar hides pending work. | Fix scope at entry and list outstanding items at close. |
| **Keep the model outside the record** | Changing assistants loses agreements and authority. | Keep records, rules, and decision authority outside the model. |

Judgment blocks and admission routes are implemented. Five distinct records exist wherever `ros` writes cards, excluding the demo. An unresolvable source or premise awaiting review yields an indeterminate basis check. Direct dependents return for review. `ros today` lists indirect dependents under the premise item without registering them separately. Other propagation remains a design. Outstanding questions are listed, with sessions approximating bounded goals. Records and rules reside outside the model. Direct edits and relayed admission leave gaps in decision authority (Section 3.7).

**Functional limits.** `ros context` requires terminal confirmation for sensitive cards and withholds private cards. It cannot stop assistants opening other files independently. `ros recheck` reads notes, monitors no external corrections or retractions, and compares only direct references. Differences require earlier text retained locally or in Git. Extension checks validate descriptor format without testing for bypass of acceptance. The proposed grammar remains unimplemented. The Send move and agreements lack dedicated records, as do planned experiments.

**Acceptance of premises.** Section 3.2 requires personal acceptance. The v1.9.0 ledger also counts relayed admissions. Premise checks use the union of admitted and confirmed versions. A premise admitted only by relay can pass if active, version-matched, and supported by current grounds. A judgment awaiting personal confirmation cannot on that evidence be attributed to the researcher as a commitment.

**Multiple premises.** Section 3.2 requires currency across all premises. When direct versions match, v1.9.0 returns the first unmet premise in check order. If the first awaits review and the second was never accepted, the dependent judgment may appear only under the first. The waiting list cannot enumerate every reason for failure. A migration of version markers with unchanged content can also carry forward an earlier block's admission or confirmation. This supplies no acceptance of new content.

**State and review.** `ros state` and `ros context` support reconstruction under Equation (1). The former and commitment-level context flag changed grounds or unsettled premises. Full-card context lacks the flag. The state view omits scope conditions, unanswered items, and deferrals not yet due. For open reviews, `ros recheck` shows judgments with changed direct grounds, available differences, and immediate dependents. Cancellation removes the corresponding display. `ros today` lists more distant dependents under premise items along the judgment chain.

**Proposal, write, and resolution.** `ros propose` registers proposals under Equation (2). `ros admit` corresponds to Equation (3). For evidence checks, rejection requires a missing or changed direct basis or watched record. The demo prints proposed writes only. Equation (5) requires all checks to pass. Each current rule runs one check. Rules declaring additional checks fail to load.

**Further exceptions to Equation (3).** Four cases supplement Section 3.7. First, for a judgment used as a premise, `ros admit` checks acceptance, stated grounds, and currency, but violations produce warnings only. This also applies to reconfirmation and post hoc confirmation. Second, proposals without grounds can be written and subsequently escape review and listing by the basis rule. Third, `ros admit --confirm` skips basis version checks. Fourth, a source change after startup but before the reply permits a write against the earlier version followed by review.

**Closure without reconsideration.** Beyond reconfirmation in Section 4.3, retirement closes review even with a version mismatch. Deletion permits closure on a passing check when the original basis set was nonempty and no other active judgment still cites that entire set. Editing a version identifier directly can also satisfy the check. Finally, restoring the cited source version can resolve review (Section 4.5). None of these closure records alone establishes that someone examined the correction. Section 7.2 should distinguish all four.

### B.4 Trying a temporary copy

The release requires Python 3.10 or later on macOS or Linux, with WSL on Windows. In a temporary copy, run the bundled demo, edit a source note, and inspect the judgments flagged for review. The demo prints proposed changes only. For personal use, follow the release instructions to create a collection and try resuming work with one real judgment and one or two sources.

[^name]: **ReSearchOS** takes its name from Re Search, returning to material with a new question and retaining what changed in the process. It is independent of similarly named projects including `github.com/CognitiveAISystems/ResearcherOS` and `github.com/JRH89/researchos`.
[^author-note]: I designed and implemented ReSearchOS independently as a personal project. The current software implements part of the design.
