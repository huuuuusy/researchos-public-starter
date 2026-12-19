#!/usr/bin/env python3
"""One read-only page of where the research stands, for a researcher who would rather look than type.

    python3 scripts/ros_page.py [--root VAULT] [--out FILE] [--today YYYY-MM-DD] [--lang zh-CN|en]

It reads the cards, the requirement ledger and the attention schedule, and writes one self-contained
HTML file (no server, no network, no script). It runs no boundary and records nothing: the lists are
those `ros today` builds, from the states the ledger already holds, so the page names when the last
check ran. Nothing can be confirmed or scheduled on the page; each item shows the command to run, or
can be handed to the agent in conversation (the web view is for looking, never the main tool).
"""
from __future__ import annotations

import argparse
import html
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ros  # noqa: E402
from researchos_adapters.markdown_repo import build_snapshot  # noqa: E402
from researchos_kernel import rules as rule_table  # noqa: E402
from researchos_kernel.boundary import BoundaryResult  # noqa: E402
from researchos_kernel.messages import t  # noqa: E402
from researchos_kernel.triage import triage  # noqa: E402

STYLE = """
:root{--ink:#1d2733;--soft:#5b6878;--line:#dfe6ee;--blue:#2f6fae;--wash:#eef4fa;--warn:#9a5b13;--bg:#fbfcfd}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",Arial,sans-serif}
main{max-width:720px;margin:0 auto;padding:40px 20px 64px}
header{border-bottom:2px solid var(--blue);padding-bottom:14px;margin-bottom:28px}
h1{font-size:22px;margin:0 0 4px;font-weight:600}.meta{color:var(--soft);font-size:13px}
.counts{margin-top:10px;display:flex;gap:18px;font-size:14px}.counts b{color:var(--blue);font-size:18px;margin-right:4px}
.stale{margin-top:12px;padding:8px 12px;background:#fdf6ec;color:var(--warn);border-radius:6px;font-size:13px}
h2{font-size:16px;margin:32px 0 10px;color:var(--blue);font-weight:600}
.empty{color:var(--soft);font-size:14px}
.group{background:#fff;border:1px solid var(--line);border-radius:8px;padding:14px 16px;margin-bottom:10px}
.title{font-weight:600}.next{color:var(--soft);font-size:13px;margin-top:2px;
display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.note{font-size:13px;color:var(--warn);margin-top:6px}
details{margin-top:8px;border-top:1px solid var(--line);padding-top:8px}
summary{cursor:pointer;list-style:none;font-size:14px}summary::-webkit-details-marker{display:none}
summary .s{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tag{display:inline-block;font-size:12px;color:var(--blue);background:var(--wash);border-radius:4px;padding:0 6px;margin-right:6px}
.full{font-size:13px;color:var(--soft);margin:6px 0}.opt{font-size:13px;margin:4px 0}
code{font:12px/1.5 ui-monospace,Menlo,monospace;background:var(--wash);border-radius:4px;padding:2px 6px;
display:inline-block;margin-top:2px;word-break:break-all;user-select:all}
.row{font-size:14px;padding:6px 0;border-bottom:1px solid var(--line)}.row:last-child{border-bottom:0}
.when{color:var(--soft);font-size:12px;margin-right:8px}.relayed{color:var(--warn);font-size:12px;margin-left:6px}
footer{margin-top:40px;color:var(--soft);font-size:12px;border-top:1px solid var(--line);padding-top:12px}
"""


def e(value) -> str:
    return html.escape(str(value or ""), quote=True)


def view_of(root: Path, today: date, lang: str = "") -> tuple:
    """(triage view with the open questions, ledger states, trajectory, snapshot, language), writing nothing."""
    ctx = ros.Context(root, today, lang)
    snapshot = build_snapshot(root, ctx.config, None)[0]
    rows = ctx.ledger.trajectory()
    states = ctx.ledger.derive_states(rows)
    rules, _ = rule_table.load_rules(root, ctx.runtime_scope, ROOT)
    findings = rule_table.evaluate(snapshot, ctx.config, rules, states, today)
    result = BoundaryResult(snapshot=snapshot, findings=findings, states=states, requirements=ctx.ledger.requirements(rows))
    view = triage(result, ctx.config, today, attention=ros._attention(ctx, snapshot))
    view["questions"] = ros._open_questions(ctx, result)
    return view, states, rows, snapshot, ctx.lang


def recent_admissions(rows: list, states: dict, snapshot, today: date, days: int = 7) -> list:
    """(local time, judgment id, conclusion, label key) of each judgment admitted or confirmed after the fact
    in the last ``days``, newest first; the label marks a relayed admission or a confirmation after the fact."""
    since, found = today - timedelta(days=days), []
    relayed = states.get("relayed_judgments", {})
    for row in rows:
        if row.get("kind") != "effect" or not row.get("at"):
            continue
        at = datetime.fromisoformat(row["at"]).astimezone()
        for change in row.get("payload", {}).get("changes", []):
            kind = change.get("change")
            if kind in {"judgment_admitted", "direct_change_confirmed"} and at.date() > since:
                jid = change.get("object_id", "")
                judgment = snapshot.judgments.get(jid)
                label = "page.confirmed" if kind == "direct_change_confirmed" else \
                    "page.relayed" if change.get("content_id", "") in relayed.get(jid, set()) else ""
                found.append((at, jid, judgment.conclusion if judgment else "", label))
    return sorted(found, reverse=True)


def render_item(lang: str, item: dict) -> str:
    options = "".join(f'<div class="opt">{e(o.get("label"))}<br><code>{e(o.get("action"))}</code></div>'
                      for o in item.get("options", []))
    full = "".join(f'<div class="full">{e(d)}</div>' for d in item.get("details", []))
    due = f'<span class="tag">{e(t(lang, "page.due", date=item["due_date"]))}</span>' if item.get("due_date") else ""
    return (f'<details><summary>{due}<span class="s">{e(item.get("summary"))}</span></summary>'
            f'<div class="full">{e(item.get("summary"))}</div>{full}{options}</details>')


def render_group(lang: str, group: dict, notes: dict) -> str:
    next_step = f'<div class="next">{e(group.get("next_step"))}</div>' if group.get("next_step") else ""
    note = "".join(f'<div class="note">{e(n)}</div>' for n in notes.get(group.get("commitment_id", ""), []))
    return (f'<div class="group"><div class="title">{e(group.get("commitment_title") or group.get("commitment_id"))}</div>'
            f'{next_step}{note}{"".join(render_item(lang, i) for i in group.get("items", []))}</div>')


def render(view: dict, states: dict, rows: list, snapshot, lang: str, today: date) -> str:
    last = max((r.get("at", "") for r in rows), default="")
    last_at = datetime.fromisoformat(last).astimezone() if last else None
    notes: dict = {}
    for proposal in view.get("proposals", []):
        notes.setdefault(proposal.get("commitment_id", ""), []).append(proposal.get("reason", ""))
    # As `ros today` shows it: today and decision are listed; review items and the network are a count to open.
    pending = [g for g in view.get("decision", []) if g.get("items")]
    hidden = [g for g in view.get("needs_review", []) if g.get("items")]
    hidden += [{"commitment_title": t(lang, "page.network"), "items": view["network"]}] if view.get("network") else []
    questions = [{"summary": q.get("summary"), "details": [q.get("why", "")] if q.get("why") else [],
                  "options": [{"label": t(lang, "answer." + o), "action": f"ros answer {q['short_id']} {o}"} for o in q.get("options", [])]}
                 for q in view.get("questions", [])]
    n_pending = sum(len(g["items"]) for g in pending) + len(questions)
    today_html = "".join(render_group(lang, g, notes) for g in view.get("today", []))
    pending_html = "".join(render_group(lang, g, {}) for g in pending)
    pending_html += render_group(lang, {"commitment_title": t(lang, "page.questions"), "items": questions}, {}) if questions else ""
    n_hidden = sum(len(g["items"]) for g in hidden)
    if n_hidden:
        pending_html += (f'<details class="group"><summary>{e(t(lang, "page.hidden", n=n_hidden))}</summary>'
                         + "".join(render_group(lang, g, {}) for g in hidden) + "</details>")
    later_html = "".join(f'<div class="row">{e(g.get("commitment_title"))}<span class="when" style="margin-left:8px">'
                         f'{e(t(lang, "page.review", date=g["review_date"]) if g.get("review_date") else "")}</span></div>'
                         for g in view.get("later", []))
    admitted = recent_admissions(rows, states, snapshot, today)
    admitted_html = "".join(f'<div class="row"><span class="when">{at:%m-%d %H:%M}</span>{e(conclusion or jid)}'
                            + (f'<span class="relayed">{e(t(lang, label))}</span>' if label else "") + "</div>"
                            for at, jid, conclusion, label in admitted)
    stale = (not last_at) or (datetime.now().astimezone() - last_at > timedelta(hours=24))
    section = lambda key, body: f'<h2>{e(t(lang, key))}</h2>' + (body or f'<p class="empty">{e(t(lang, "page.none"))}</p>')
    return f"""<!DOCTYPE html>
<html lang="{'en' if lang == 'en' else 'zh-CN'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(t(lang, "page.title"))}</title><style>{STYLE}</style></head>
<body><main>
<header><h1>{e(t(lang, "page.title"))}</h1>
<div class="meta">{e(t(lang, "page.checked", at=f"{last_at:%Y-%m-%d %H:%M}" if last_at else "—"))}</div>
<div class="counts"><span><b>{len(view.get("today", []))}</b>{e(t(lang, "page.n_today"))}</span>
<span><b>{n_pending}</b>{e(t(lang, "page.n_pending"))}</span><span><b>{len(view.get("later", []))}</b>{e(t(lang, "page.n_later"))}</span></div>
{f'<div class="stale">{e(t(lang, "page.stale"))}</div>' if stale else ""}</header>
{section("page.today", today_html)}
{section("page.pending", pending_html)}
{section("page.later", later_html)}
{section("page.admitted", admitted_html)}
<footer>{e(t(lang, "page.footer", at=f"{datetime.now().astimezone():%Y-%m-%d %H:%M}"))}</footer>
</main></body></html>
"""


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--out", default="")
    parser.add_argument("--today", default="")
    parser.add_argument("--lang", default="")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    today = date.fromisoformat(args.today) if args.today else date.today()
    view, states, rows, snapshot, lang = view_of(root, today, args.lang)
    out = Path(args.out) if args.out else root / ros.Context(root, today, lang).config["runtime_dir"] / "page.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(view, states, rows, snapshot, lang, today), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
