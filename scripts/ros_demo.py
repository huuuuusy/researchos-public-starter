#!/usr/bin/env python3
"""Walk through one scheduler loop on the fictional demo graph, in a temporary copy.

    python3 scripts/ros_demo.py [--lang en|zh-CN]
    python3 scripts/ros_demo.py --init personal_vault   # start your own vault from the demo graph

With ``--lang zh-CN`` both read the Chinese fixture ``examples/scheduler-demo-zh/``: the same story, ids and
commands, written in Chinese.

Steps: session start -> a source card changes -> the judgment that depends on it is
flagged -> the researcher re-checks; the public starter shows the reconfirmation as a
planned change instead of writing it (the public starter only offers a copy fallback) -> session
close. The tracked demo files are never modified.

``--init <folder>`` copies the demo vault into a folder that has no commitment list yet, leaving out what a
walk-through on the fixture leaves behind (its ros records and the sample answer) and the fictional
judgment, and prints the next steps. In that folder ros writes a change once it is accepted.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ros  # noqa: E402
from researchos_adapters.context_pack import AGENT_MARKERS  # noqa: E402

DEMO = ROOT / "examples" / "scheduler-demo"
DEMO_ZH = ROOT / "examples" / "scheduler-demo-zh"
TODAY = "2026-09-20"


class Terminal(io.StringIO):
    """The researcher's terminal: ros asks its y/N question only there."""

    def isatty(self) -> bool:
        return True


# Narration in both languages; the ros output itself follows --lang.
NARRATION = {
    "en": {
        "1": "1. ros today — first session: the existing judgment has no admission receipt yet",
        "2": "2. ros admit --confirm — the researcher confirms it after the fact at the researcher's own terminal "
             "(the demo types y; it was written without prior authorization, so this is not an admission)",
        "3": "3. A source changes (the benchmark protocol is revised); ros today flags the judgment that depends on it",
        "4": "4. ros state — Q, E, J, B and N of the commitment",
        "5": "5. After re-checking, the researcher asks to reconfirm; the public starter shows the planned change "
             "and writes nothing (copy fallback)",
        "6": "6. ros close — the session ends with the re-check still listed as pending",
        "protocol": ("Version 1 of the protocol.",
                     "Version 2 of the protocol: the heavy-occlusion split was relabelled."),
        "next": "What next",
        "next.body": [
            "  · Walk through it yourself on the fixture: docs/user-manual.en.md §3.",
            "  · Start your own:",
            "      python3 scripts/ros_demo.py --init personal_vault",
            "    then edit personal_vault/06_active_context/research-portfolio.md and run",
            "      python3 scripts/ros.py --root personal_vault today",
            "  · `ros …` in the output above means `python3 scripts/ros.py --root <folder> …`.",
        ],
        "init.exists": "ros_demo: {portfolio} already exists; --init only starts a folder that has no commitment list yet",
        "demo.title": "Demo Commitments (fictional)",
        "init.title": "My Research Commitments",
        "init.question": "Which part of the comparison belongs in the talk?",
        "init.done": [
            "Started {folder}/ from the fictional demo graph, without the demo's ros records, sample answer "
            "and judgment. Next:",
            "  1. In {folder}/06_active_context/research-portfolio.md, replace the two fictional commitments "
            "with one of your own (fields: docs/user-manual.en.md, Appendix A).",
            "  2. Replace the two fictional cards under {folder}/01_knowledge/ with one card of your own at the "
            "path its source_path names, starting from 09_templates/basic/project.md; examples/starter-cards/en/ "
            "shows every kind of card filled in.",
            "  3. Run: python3 scripts/ros.py --root {folder} today",
            "In this folder `ros admit` writes what you accept into your own files, and a write can be undone until that file changes again; "
            "it never calls a model.",
        ],
    },
    "zh-CN": {
        "1": "1. ros today — 第一个会话：已有的判断还没有准入回执",
        "2": "2. ros admit --confirm — 研究者在自己的终端上事后确认（演示代为输入 y；它写入时没有事先授权，所以这不是准入）",
        "3": "3. 来源变化（基准协议改版）；ros today 标出依赖它的判断",
        "4": "4. ros state — 这项承诺的 Q、E、J、B、N",
        "5": "5. 复核后研究者要求重新确认；公开 starter 只展示计划中的改动，不写入（复制回退）",
        "6": "6. ros close — 会话结束，复核仍列为待处理",
        "protocol": ("协议第 1 版。", "协议第 2 版：重度遮挡子集重新标注了。"),
        "next": "接下来",
        "next.body": [
            "  · 在这个示例上自己走一遍：docs/user-manual.zh.md 第 3 节。",
            "  · 开始自己的：",
            "      python3 scripts/ros_demo.py --init personal_vault --lang zh-CN",
            "    然后编辑 personal_vault/06_active_context/research-portfolio.md，再运行",
            "      python3 scripts/ros.py --root personal_vault today",
            "  · 上面输出里的 `ros …` 指 `python3 scripts/ros.py --root <文件夹> …`。",
        ],
        "init.exists": "ros_demo：{portfolio} 已经存在；--init 只用于还没有承诺清单的文件夹",
        "demo.title": "演示承诺（虚构）",
        "init.title": "我的研究承诺",
        "init.question": "比较的哪一部分值得在报告里讲？",
        "init.done": [
            "已从虚构演示库建好 {folder}/，演示的 ros 记录、示例回答和判断没有带过来。接下来：",
            "  1. 在 {folder}/06_active_context/research-portfolio.md 里，把两项虚构承诺换成你自己的一项"
            "（字段见 docs/user-manual.zh.md 附录 A）。",
            "  2. 把 {folder}/01_knowledge/ 下的两张虚构卡片换成你自己的一张，放在 source_path 指向的位置，"
            "可以从 09_templates/basic/project.zh.md 开始；每类卡填好的样子见 examples/starter-cards/zh-CN/。",
            "  3. 运行：python3 scripts/ros.py --root {folder} today",
            "在这个文件夹里，`ros admit` 会把你接受的内容写进你自己的文件，写错了可以撤销（那个文件再被改动之前）；它从不调用模型。",
        ],
    },
}


def run(root: Path, *argv: str, lang: str = "en", answer: str = "") -> str:
    """Run ros once. With ``answer``, the demo types that reply at the terminal prompt for the researcher, who is
    fictional here: the marker of an agent client that started the demo is set aside, or ros would call it the agent's."""
    buffer, prompt = io.StringIO(), Terminal()
    saved = sys.stdin, sys.stderr
    if answer:
        sys.stdin, sys.stderr = Terminal(answer + "\n"), prompt
    environment = {name: value for name, value in os.environ.items() if not answer or name not in AGENT_MARKERS}
    try:
        with redirect_stdout(buffer), patch.dict(os.environ, environment, clear=True):
            ros.main(["--root", str(root), "--today", TODAY, "--lang", lang, *argv])
    finally:
        sys.stdin, sys.stderr = saved
    return (prompt.getvalue() + answer + "\n" if answer else "") + buffer.getvalue()


def step(title: str, output: str) -> None:
    print(f"\n━━ {title}\n")
    print(output.rstrip())


def record_demo_fields(target: Path, today: date | None = None) -> None:
    """Record the fictional commitments' judgment-class field values as confirmed, so the first `today` of the demo
    or a new vault does not ask the researcher to confirm values she never wrote (since v1.8 every such value needs a
    record pinning it, HJ-12). The record says it came from this demo set-up, not from a researcher decision;
    a value she later changes is opened as usual."""
    from researchos_adapters.markdown_repo import parse_portfolio
    from researchos_kernel.ledger import requirement_binding
    ctx = ros.Context(target, today or date.today())
    ctx.boundary()  # freeze the first spec, so these records are not read as its unrecomputed work (D5)
    names = set(ctx.write_class()["commitment_fields"]) - {"judgments"}
    text = (target / ctx.config["portfolio"]).read_text(encoding="utf-8")
    rows = [{"commitment_id": cid, "field": key, "before": "", "after": value}
            for cid, c in parse_portfolio(text).items() for key, value in c.fields.items() if key in names and value]
    rule = {"rule_id": ros.FIELD_CONFIRMATION, "rule_version": ros.KERNEL_VERSION, "purpose_version": ros.PURPOSE_VERSION}
    ledger = ctx.ledger
    opened = ledger.open_field_confirmations(rows, ledger.derive_states()["issues"], ledger.requirements(), rule=rule,
                                             summary=lambda row: f"{row['commitment_id']} {row['field']} (demo set-up)")
    states, registry = ledger.derive_states()["issues"], ledger.requirements()
    for issue in opened:
        ledger.transition(requirement_binding(issue, states[issue], registry[issue]), "resolved", "demo_init:recorded")
    ledger.cache_path.unlink(missing_ok=True)  # rebuildable; dropped so the first today still lists every card as new


def init(folder: str, say: dict, lang: str = "en") -> int:
    """Copy the demo graph into ``folder`` the way the demo's temporary copy is made, minus the sample answer
    and the fictional judgment; files already in the folder are kept."""
    target = Path(folder)
    portfolio = target / "06_active_context" / "research-portfolio.md"
    if portfolio.exists():
        print(say["init.exists"].format(portfolio=portfolio.as_posix()), file=sys.stderr)
        return 2

    def copy_new(source: str, destination: str) -> None:
        if not Path(destination).exists():
            shutil.copy2(source, destination)
    shutil.copytree(DEMO if lang == "en" else DEMO_ZH, target, ignore=shutil.ignore_patterns("work_state", "sample-answer.md"),
                    copy_function=copy_new, dirs_exist_ok=True)
    text = portfolio.read_text(encoding="utf-8")
    text = re.sub(r"^- judgments:.*\n", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n> \[!judgment\][^\n]*\n(?:>[^\n]*\n)*", "", text)
    text = text.replace(say["demo.title"], say["init.title"])
    # The demo leaves one commitment without a question to show how ros asks for it. In a new vault that item would
    # outlive the commitment the researcher is about to replace, and come back as a question about nothing.
    text = re.sub(r"^(- priority: .*\n)(?=- next_step: )", rf"\g<1>- question: {say['init.question']}\n", text, flags=re.MULTILINE)
    # The fictional dates are set around the demo's day; move them by the same distance to today, so that a new
    # vault does not open with overdue commitments.
    shift = date.today() - date.fromisoformat(TODAY)
    text = re.sub(r"^(- (?:last_verified|target_date): )(\d{4}-\d{2}-\d{2})$",
                  lambda m: m.group(1) + (date.fromisoformat(m.group(2)) + shift).isoformat(), text, flags=re.MULTILINE)
    config = target / "config" / "ros.json"
    settings = json.loads(config.read_text(encoding="utf-8"))
    settings["language"] = lang
    settings["runtime_scope"] = "personal_vault"  # ros writes what is accepted here; the demo itself stays copy-only
    # The first run adds profile, collaborator, decision and heuristic cards, outside the demo's two roots.
    settings["graph_roots"] = ["00_identity", "01_knowledge", "02_decisions", "03_cognition", "04_people",
                               "06_active_context"]
    config.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    portfolio.write_text(text, encoding="utf-8")
    if not (target / ".gitignore").exists():  # for a vault that becomes its own Git repository
        (target / ".gitignore").write_text("06_active_context/work_state/\n", encoding="utf-8")
    record_demo_fields(target)
    shown = target.as_posix().rstrip("/")
    print("\n".join(say["init.done"]).format(folder=shown))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lang", choices=["en", "zh-CN"], default="en")
    parser.add_argument("--init", metavar="FOLDER", help="start your own vault in FOLDER from the demo graph")
    args = parser.parse_args(argv)
    lang = args.lang
    say = NARRATION[lang]
    if args.init:
        return init(args.init, say, lang)
    with tempfile.TemporaryDirectory(prefix="ros-demo-") as tmp:
        root = Path(tmp) / "scheduler-demo"
        shutil.copytree(DEMO if lang == "en" else DEMO_ZH, root, ignore=shutil.ignore_patterns("work_state"))
        record_demo_fields(root, date.fromisoformat(TODAY))
        step(say["1"], run(root, "today", lang=lang))
        step(say["2"], run(root, "admit", "--confirm", "j-occlusion-scope", lang=lang, answer="y"))
        benchmark = root / "01_knowledge" / "papers" / "example-benchmark.md"
        benchmark.write_text(benchmark.read_text(encoding="utf-8").replace(*say["protocol"]), encoding="utf-8")
        # The same intent on the same day continues session 1; `today --for` would open a second session.
        step(say["3"], run(root, "today", lang=lang))
        step(say["4"], run(root, "state", "occlusion-paper", lang=lang))
        step(say["5"], run(root, "admit", "--reconfirm", "j-occlusion-scope", lang=lang))
        step(say["6"], run(root, "close", lang=lang))
    step(say["next"], "\n".join(say["next.body"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
