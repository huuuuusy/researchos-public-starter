---
name: time-map
description: Open the time map of a ReSearchOS vault at what the researcher asks about, and explain it in two or three sentences. Use when they want to see their research as a whole, how a judgment, card, person or commitment came to be, what it rests on, or what a change would reach (时空图、看看整体、它靠什么、这条判断为什么要重看、改了会影响什么). Read-only.
---

# Time map

What the map shows is in the user manual: [English](../../docs/user-manual.en.md#seeing-the-whole-as-a-map) or [中文](../../docs/user-manual.zh.md#把整体看成一张图). Work in the ReSearchOS folder and answer in the researcher's language. The commands below use `personal_vault`; use the researcher's own vault folder if it is another one.

## Steps

1. **Draw the overview.** `python3 scripts/ros.py --root personal_vault map --no-open`. Draw it again each time; an earlier page may be out of date.
2. **Find what they named.** `ros map` takes a judgment id, a card's file name or path, or `commitment:<id>`, not a title, so look the words up in the page just drawn with the script below.
   - For a project, a paper, a person or a commitment, take the card or commitment. Take a judgment only when they ask about a judgment.
   - Nothing found: try one or two other words for it, in the other language too. A card that only mentions the word is not a match; say so.
   - Still unclear: offer at most three, by title.
   - Then run `python3 scripts/ros.py --root personal_vault map <id or path> --no-open`.
3. **Open it.** Show `personal_vault/06_active_context/work_state/ros/map.html` in your built-in browser, or run the command again without `--no-open`.
4. **Say two or three sentences,** from what the page says: how it stands now, what changed last and why, what is waiting for review. End with where to click next. If you cannot read the page, say only what you opened.

```bash
python3 - personal_vault "words to find" <<'PY'
import json, sys
page = open(sys.argv[1] + "/06_active_context/work_state/ros/map.html", encoding="utf-8").read()
nodes = json.JSONDecoder().raw_decode(page[page.index("apart}=") + 7:])[0]["nodes"]
words = sys.argv[2].lower().split()
hits = [(n["k"] == "judgment", ref, n) for ref, n in nodes.items() if all(w in f"{ref} {n['s']} {n['f']}".lower() for w in words)]
for _, ref, n in sorted(hits, key=lambda hit: hit[:2]):
    print(ref, "|", n["s"][:60], "| written in", n["f"])
PY
```

## Keep to

- Answer the question they asked first. Do not read out counts or the list.
- Look only. If looking leads to a new judgment, register it with `ros propose`; the researcher decides.
- Never answer the question about sensitive cards for them. If something is not found, say that it is not among what is shown by default, without guessing whether it is sensitive or absent. They can run `ros map` in their own terminal.
- The page holds the titles of real cards. Keep it on their computer: no screenshots sent out, none in a paper or a public repository.
- Where the map and a card disagree, the card is right. Say where they differ.
