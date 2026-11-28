---
type: workflow
title: "Talks and Figures"
route: presentation
status: active
sensitivity: public
updated: 2026-11-11
---

<p align="right">
  <strong>English</strong> | <a href="talks-and-figures.zh.md">中文</a>
</p>

# Talks and Figures

## Agent Summary

Use this workflow when you prepare a talk, a slide deck, a poster or a figure for a paper, and want help deciding what each part should say and checking that it says it. The same workflow serves the `presentation` and `figure_design` routes. It does not invent data for a figure, and it does not replace looking at the rendered result yourself.

## What to read

At the quick level the assistant reads your figures and talks style card, `personal_vault/03_cognition/style/figures-talks.md`. If you have not written one yet, the assistant reads your research identity page, `personal_vault/00_identity/research-identity.md`, instead.

At the standard level it adds `personal_vault/00_identity/research-identity.md`, this workflow, the direction summary of the project the talk or figure presents (`personal_vault/01_knowledge/capsules/<project>.md`), and only the cards that summary's table names for talks or figures; for a talk it also adds your boundary card, `personal_vault/00_identity/boundaries.md`, when you have one.

At the evidence level no new cards are opened. The assistant goes to the originals those cards' "Evidence boundary" names, such as the data file behind a chart or the source of a photograph, and only for a stated question, for example whether the values on a bar chart match the published table.

Run `python3 scripts/plan_context.py presentation --vault personal_vault` (or `figure_design` for a single figure) to see which of your cards the assistant will read.

## Steps

Start by naming the audience and the one point they should leave with. A departmental seminar, a public lecture and a conference session usually need different points. The rules below are craft found in published advice, each with its source; they are a starting point, not a standard. Where your field or venue does it differently, follow your field and write the difference on your style card, which takes precedence over this workflow.

### Figures

1. Write the one sentence the figure says and the one comparison that carries it: A against B, before against after, one condition against its baseline. Put the two things being compared side by side, on a shared axis where possible. A figure that needs two sentences is two figures, or a figure and a table (Rougier et al. 2014, rules 2 and 4).
2. Choose the material by what the figure shows. Evidence, such as a result, an observation or a failure case, uses real material: actual frames, measurements, a site photograph, a scanned page, with its source in the caption. A mechanism, such as how a method or a process works, uses a schematic. Do not draw a sketch where the real thing exists, and do not make a schematic look like data (Rougier et al. 2014, rule 7).
3. When you reuse a published result figure, you may crop it, enlarge a part of it and annotate it; you do not change its values, axes, scales or the colours that encode data. Cite where it comes from and say what you cropped. If the point needs another axis or a new comparison, redraw it from the original numbers and say that you did (Rougier et al. 2014, rule 7).
4. Set the font size for the final print width. Decide how wide the figure will be on the page or slide (one column, two columns, full slide), make it at that width, and check the smallest text against the venue's minimum. Do not shrink a figure made at another size (Rougier et al. 2014, rules 3 and 5).
5. Check every number, label and credit against the cards and their sources.
6. Render the whole page or slide with the figure in place and look at it at real size first, then zoom in section by section: labels, legend, tick labels, overlaps, alignment. Check colour-blind safety with a simulator, and do not let a comparison rest on red against green alone; add shape, line style or a direct label (Wong 2011).

Before handing over a figure, check:

- The caption says what to look at and the conclusion.
- Every value matches its source; a reused figure is unchanged apart from cropping, enlarging and annotation.
- Real material carries its source in the caption.
- The smallest text is readable at the final print width.
- The colours pass a colour-blind check.
- The rendered page has been looked at; if it could not be viewed, the note says not checked.

### Talks and slides

1. Order the sections by the questions the audience would ask in turn, one section per question (Bourne 2007, rule 5).
2. Write a slide-by-slide table before making slides: the title of each slide as the claim it makes in one sentence, the main visual that supports it, and the source of that visual (a card, a figure file, a published paper). Anything that serves no claim is cut or moved to backup (Alley and Robertshaw 2004; Bourne 2007, rule 8).
3. Read only the titles, in order. If they do not tell the story on their own, fix the order or the claims before working on any slide.
4. Reuse an existing figure only when it supports the claim on that slide; otherwise follow the figure steps above.
5. Budget the script by the length of the talk. Your speaking rate is yours to measure and write on your style card; leave a margin for questions and for the slides that always run long, and cut content rather than speed up (Bourne 2007, rules 2 and 7).
6. After a rehearsal, list every place where you stumbled, ran over or lost the thread before changing anything; then fix the list in one pass. A recording of the rehearsal shows more than memory does (Bourne 2007, rules 7 and 9).
7. Check every number, label and credit against the cards, and render every changed slide at real size before calling it finished.

Before handing over a talk, check:

- The titles alone tell the story, and each title is a claim.
- Each slide has one main visual, with its source.
- The script fits the time with the margin left.
- The stumbles from the last rehearsal are fixed or knowingly kept.
- Every figure passed the figure checklist above.
- Every changed slide has been looked at rendered; if not, the note says not checked.

## What you get

For a figure: its one sentence and comparison, the draft figure and the figure checklist with each item marked. For a talk: the slide-by-slide table, the draft slides, the script budget and the talk checklist. Each comes with a short note of what was checked against which card and what still needs your eye.

## What needs your confirmation

The talk date, the audience, the length and where the files are stored are facts and go onto the project card directly. Your speaking rate and any rule of your own on figures or slides go to your style card, which the assistant changes only after you agree. The main message of a talk, how to present your work against others, and a lasting choice about your visual style are judgments: the assistant drafts them and submits them with `python3 scripts/ros.py --root personal_vault propose judgment --file <draft> --target <card>`, and they last only after you confirm them in your own terminal.

## Sources

- Rougier, N. P., Droettboom, M., & Bourne, P. E. (2014). Ten simple rules for better figures. *PLOS Computational Biology*, 10(9), e1003833. https://doi.org/10.1371/journal.pcbi.1003833
- Wong, B. (2011). Points of view: Color blindness. *Nature Methods*, 8, 441. https://doi.org/10.1038/nmeth.1618
- Bourne, P. E. (2007). Ten simple rules for making good oral presentations. *PLOS Computational Biology*, 3(4), e77. https://doi.org/10.1371/journal.pcbi.0030077
- Alley, M., & Robertshaw, H. (2004). Rethinking the design of presentation slides: The importance of writing sentence headlines. In *Innovations in Engineering Education: Mechanical Engineering Education, Mechanical Engineering/Mechanical Engineering Technology Department Heads* (ASME IMECE 2004), 439–444. https://doi.org/10.1115/IMECE2004-61827
