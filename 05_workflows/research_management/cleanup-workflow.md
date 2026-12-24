---
type: workflow
title: "Cleanup"
status: ready
created: 2026-11-28
updated: 2026-12-24
tags:
  - cleanup
  - maintenance
sensitivity: public
exportable_to:
  - public_template
---

<p align="right">
  <strong>English</strong> | <a href="cleanup-workflow.zh.md">中文</a>
</p>

# Cleanup

## Agent Summary

Use this workflow when your vault, project folders or draft folders collect leftovers: renders, compile output, duplicate copies, old drafts. The assistant lists candidates and checks each one; you decide. Nothing is deleted: files go to the Trash, and only you empty it.

## What to keep

A piece of work needs four kinds of file: the final versions, the sources that build them, any version that carries other people's comments, and raw data. Anything else that can be rebuilt from these (renders, compile leftovers, caches, exact copies, temporary folders) is a candidate. Tidying puts content in its right place; it does not cut length, and useful content is not removed for being long.

## How much to ask

1. **Local and rebuildable.** Ask once at the start of a round; after that the assistant does the whole level and lists what it moved.
2. **Tracked or shared.** A Git repository, an Overleaf project or a shared drive: ask for each one, before anything is pushed. In a collaborator's project, say that they will see the files disappear; their old versions in the cloud wait until after submission.
3. **Rules and cards.** A change to a working-style card, a workflow or your research identity page is shown as a diff and agreed point by point.

## Four checks before anything goes

If any check cannot be answered, the file stays.

1. **References.** Search the vault and the project's README for the file name.
2. **Recent activity.** Look at when the file and its folder last changed; in a Git repository or an Overleaf project, also look for uncommitted changes and for newer commits on the remote. Leave alone any file another session is writing.
3. **Exact copy.** Compare with `cmp` or `git diff --no-index`; "looks similar" is not a copy.
4. **Unique content.** Check whether anything in it exists nowhere else: a comment, a number, a figure. When the source has no version history, a Word file for example, an old render may be the only record of an earlier version, so it stays.

## Steps

1. List candidates with path, size, why each can go and which of the three levels it belongs to.
2. Run the four checks and drop anything that does not pass.
3. Show the list. For the first level, one agreement covers the round; for the second and third, confirm each item and try one to three before the rest.
4. Move files to the Trash (Finder, or your file manager's trash). The assistant never uses `rm` and never empties the Trash.
5. Add one line per round to `personal_vault/06_active_context/cleanup-log.md`: the date, what moved, from where, and the total size.

## Example (fictional)

In `~/Papers/occlusion-draft/`, `render-v1.pdf` to `render-v6.pdf` are rebuilt from the source: first level, to the Trash after one agreement. `figure2-old.png` is named by the direction summary, so the reference check keeps it. `~/Experiments/occlusion/run-0915/` is raw data and stays. The old protocol text on Lin Ke's shared drive is a collaborator's file: second level, left until after submission.

## What needs your confirmation

The first level once per round; the second and third item by item. Emptying the Trash is yours alone.
