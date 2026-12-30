"""The public scheduler demo runs end to end in a temporary copy and leaves tracked files untouched."""

from __future__ import annotations

import hashlib
import io
import json
from datetime import date
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ros_demo  # noqa: E402


def tree_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(p for p in path.rglob("*") if p.is_file() and "work_state" not in p.parts):
        digest.update(file.relative_to(path).as_posix().encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()


class RosDemoTest(unittest.TestCase):
    def test_demo_walks_the_loop_without_touching_tracked_files(self) -> None:
        before = tree_digest(ros_demo.DEMO)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(ros_demo.main([]), 0)
        output = buffer.getvalue()
        self.assertIn("No local confirmation on record for", output)
        first = output.split("━━ 1.")[1].split("━━ 2.")[0]
        self.assertIn("; 2 open.", first, "the judgment and the talk's missing question, as in the README animation")
        self.assertIn("To decide (1 group(s)", first)
        self.assertNotIn("judgment-class field", output, "the fixture's own field values are not the reader's to confirm")
        self.assertIn('The basis of judgment "Compare A and B under occlusion first', output)
        self.assertIn("recorded as a confirmation after the fact, not an admission", output)
        reconfirm = output.split("━━ 5.")[1].split("━━ 6.")[0]
        self.assertIn("Nothing was written or admitted", reconfirm, "公开 starter 只走复制回退")
        self.assertIn("+> Basis: 01_knowledge/projects/occlusion-tracking.md", reconfirm, "展示的是计划中的依据改动")
        self.assertIn("at the researcher's own terminal", output)
        self.assertNotIn("her terminal", output)
        self.assertIn("session 20260920T", output, "the session id carries the pinned demo day")
        self.assertNotIn("Not known yet (counted in open items)", output, "bookkeeping lines with nothing to report stay out of the default view")
        after = output.split("━━ What next")[1]
        self.assertIn("python3 scripts/ros_demo.py --init personal_vault", after)
        self.assertNotIn("cp -R", output)
        self.assertIn("python3 scripts/ros.py --root personal_vault today", after)
        self.assertEqual(before, tree_digest(ros_demo.DEMO))

    def test_the_map_demo_draws_the_same_study_in_both_languages(self) -> None:
        shapes = []
        for lang, premise in (("en", "Method A is the better choice"), ("zh-CN", "方法 A 在轻度遮挡时更合适")):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.assertEqual(ros_demo.main(["--map", "--no-open", "--lang", lang]), 0)
            said = buffer.getvalue()
            root = Path(re.search(r"--root (\S+ros-map-demo-\S+) map j-one-story", said)[1])
            self.addCleanup(shutil.rmtree, root)
            page = (root / "06_active_context/work_state/ros/map.html").read_text(encoding="utf-8")
            data = json.JSONDecoder().raw_decode(page[page.index("apart}=") + 7:])[0]
            days = [step["d"] for step in data["steps"]]
            self.assertEqual((min(days), max(days)), ("2026-06-02", "2026-09-18"), "each step carries its own day, not today's")
            waiting = {ref for ref, node in data["nodes"].items() if node.get("m")}
            self.assertEqual(waiting, {"judgment:j-a-light", "judgment:j-b-heavy"})
            self.assertTrue(data["nodes"]["judgment:j-a-light"]["s"].startswith(premise))
            self.assertEqual({step["who"] for step in data["steps"] if step["k"] == "decision"}, {"researcher_decision"})
            shapes.append((len(data["nodes"]), len(data["edges"]), len(data["steps"]), sorted(waiting)))
        self.assertEqual(*shapes)

    def test_chinese_demo_matches_the_chinese_readme(self) -> None:
        before = tree_digest(ros_demo.DEMO_ZH)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(ros_demo.main(["--lang", "zh-CN"]), 0)
        output = buffer.getvalue()
        self.assertEqual(before, tree_digest(ros_demo.DEMO_ZH))
        self.assertIn("ResearchOS · 2026-09-20 · 会话 20260920T", output)
        self.assertIn("研究者在自己的终端上事后确认", output)
        self.assertIn("━━ 接下来", output)
        self.assertNotIn("Today (from the attention schedule", output)
        # The Chinese demo reads the Chinese fixture: cards, commitments and the judgment are Chinese throughout.
        self.assertIn("本机未见「先在遮挡条件下比较 A 和 B，暂不扩大数据集。」的确认记录", output)
        self.assertIn("示例遮挡基准（虚构）", output)
        self.assertIn("■ 遮挡迁移论文", output)
        for english in ("Occlusion", "Compare A and B", "Version 1", "Workshop Talk", "fictional"):
            self.assertNotIn(english, output)
        first = output.split("━━ 1.")[1].split("━━ 2.")[0]
        self.assertNotIn("的依据变了", first, "the fixture's basis pins match its cards before the source changes")
        self.assertIn("依据已变化：示例遮挡基准（虚构）", output.split("━━ 3.")[1].split("━━ 4.")[0])
        # Step 5 re-pins the block's basis and keeps its labels: one changed line.
        reconfirm = output.split("━━ 5.")[1].split("━━ 6.")[0]
        changed = [line for line in reconfirm.splitlines() if line[:1] in ("+", "-") and line[:3] not in {"+++", "---"}]
        self.assertEqual([line[:6] for line in changed], ["-> 依据：", "+> 依据："], changed)
        self.assertIn("事后确认判断 j-occlusion-scope？ [y/N] y", output, "the terminal question is translated")

    def test_init_starts_a_vault_without_the_walkthrough_leftovers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # A walk-through on the fixture itself leaves its ledger beside the tracked files.
            fixture = Path(tmp) / "fixture"
            shutil.copytree(ros_demo.DEMO, fixture)
            ros_demo.run(fixture, "today")
            self.assertTrue((fixture / "06_active_context" / "work_state").is_dir())
            vault = Path(tmp) / "personal_vault"
            (vault / "06_active_context").mkdir(parents=True)  # as the personal-vault Dashboard leaves it
            (vault / "01_knowledge" / "projects").mkdir(parents=True)
            mine = vault / "01_knowledge" / "projects" / "occlusion-tracking.md"
            mine.write_text("---\ntitle: Mine\n---\n# Mine\n", encoding="utf-8")
            buffer = io.StringIO()
            saved = ros_demo.DEMO
            ros_demo.DEMO = fixture
            try:
                with redirect_stdout(buffer):
                    self.assertEqual(ros_demo.main(["--init", str(vault)]), 0)
            finally:
                ros_demo.DEMO = saved
            work_state = vault / "06_active_context" / "work_state"
            leftovers = [p.relative_to(work_state).as_posix() for p in work_state.rglob("*") if p.is_file()]
            self.assertEqual([p for p in leftovers if not p.startswith("evolution/")], [], "only the field ledger written at set-up")
            ledger = (work_state / "evolution" / "context-impact-review.coordination.jsonl").read_text(encoding="utf-8")
            self.assertNotIn("researcher_decision", ledger, "set-up records are not the researcher's confirmations")
            self.assertFalse((vault / "sample-answer.md").exists())
            self.assertEqual(mine.read_text(encoding="utf-8"), "---\ntitle: Mine\n---\n# Mine\n", "kept as it was")
            portfolio = (vault / "06_active_context" / "research-portfolio.md").read_text(encoding="utf-8")
            self.assertNotIn("[!judgment]", portfolio)
            self.assertNotIn("- judgments:", portfolio)
            self.assertNotIn("\n\n\n", portfolio)
            # The fictional commitments are dated around today, so a new vault opens with nothing overdue.
            due = [line.split(": ", 1)[1] for line in portfolio.splitlines() if line.startswith("- target_date: ")]
            self.assertEqual(len(due), 2)
            self.assertTrue(all(day > date.today().isoformat() for day in due), due)
            self.assertIn(f"python3 scripts/ros.py --root {vault.as_posix()} today", buffer.getvalue())
            self.assertIn("09_templates/", buffer.getvalue())
            set_up = Path(tmp) / "set-up-ledger"  # as --init left it, before any today
            shutil.copytree(work_state, set_up)
            today = ros_demo.run(vault, "today")
            self.assertIn("Questions for you (0;", today)
            self.assertNotIn("Commitment list problems", today)
            # Replaced by one of her own, the fictional commitments leave no question about something that is gone.
            path = vault / "06_active_context" / "research-portfolio.md"
            head = portfolio[:portfolio.index("### ")]
            mine_now = (f"### Chapter two\n\n- id: chapter-two\n- responsibility: lead\n- state: mainline\n- priority: P1\n- question: Does it hold?\n"
                        f"- next_step: Rerun\n- last_verified: {date.today().isoformat()}\n- source_path: 01_knowledge/projects/occlusion-tracking.md\n")
            path.write_text(head + mine_now, encoding="utf-8")
            with mock.patch.object(ros_demo, "TODAY", date.today().isoformat()):
                shutil.rmtree(vault / "06_active_context" / "work_state")
                shutil.copytree(set_up, vault / "06_active_context" / "work_state")
                replaced = ros_demo.run(vault, "today")
            self.assertIn("Chapter two", replaced)
            self.assertIn("Questions for you (0;", replaced)
            self.assertIn("My Research Commitments", portfolio)
            self.assertIn('"language": "en"', (vault / "config" / "ros.json").read_text(encoding="utf-8"))
            self.assertIn('"runtime_scope": "personal_vault"', (vault / "config" / "ros.json").read_text(encoding="utf-8"))
            zh_vault = Path(tmp) / "zh_vault"
            zh_buffer = io.StringIO()
            with redirect_stdout(zh_buffer):
                self.assertEqual(ros_demo.main(["--init", str(zh_vault), "--lang", "zh-CN"]), 0)
            self.assertIn("已从虚构演示库建好", zh_buffer.getvalue())
            self.assertIn('"language": "zh-CN"', (zh_vault / "config" / "ros.json").read_text(encoding="utf-8"))
            zh_portfolio = (zh_vault / "06_active_context" / "research-portfolio.md").read_text(encoding="utf-8")
            self.assertIn("我的研究承诺", zh_portfolio)
            self.assertNotIn("[!judgment]", zh_portfolio)
            self.assertNotIn("- judgments:", zh_portfolio)
            self.assertFalse((zh_vault / "sample-answer.md").exists())
            zh_today = ros_demo.run(zh_vault, "today", lang="zh-CN")
            for title in ("遮挡鲁棒跟踪（虚构）", "示例遮挡基准（虚构）", "遮挡迁移论文"):
                self.assertIn(title, zh_today)
            self.assertNotIn("Occlusion", zh_today)

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                self.assertEqual(ros_demo.main(["--init", str(vault)]), 2)
            self.assertEqual(len(stderr.getvalue().strip().splitlines()), 1)
            self.assertIn("already exists", stderr.getvalue())

    def test_chinese_fixture_has_the_english_fixtures_shape(self) -> None:
        def shape(path: Path) -> tuple:
            files = sorted(p.relative_to(path).as_posix() for p in path.rglob("*")
                           if p.is_file() and "work_state" not in p.parts)
            text = "\n".join((path / f).read_text(encoding="utf-8") for f in files if f.endswith(".md"))
            ids = re.findall(r"^- id: (\S+)$|^> \[!judgment\] (\S+)$|^id: (\S+)$", text, re.MULTILINE)
            return files, sorted(ids)
        self.assertEqual(shape(ros_demo.DEMO), shape(ros_demo.DEMO_ZH), "same files and ids, so the same commands work")

    def test_sample_answer_collects_into_one_candidate_without_changing_the_graph(self) -> None:
        sample = ros_demo.DEMO / "sample-answer.md"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            shutil.copytree(ros_demo.DEMO, root, ignore=shutil.ignore_patterns("work_state"))
            ros_demo.run(root, "today")
            packet = ros_demo.run(root, "run", "judgment", "--target", "commitment:occlusion-paper",
                                  "--executor", "copy_packet", answer="y")  # the material is internal: without her yes nothing is sent
            run_id = re.search(r"\(run (ros-run-[0-9a-f]+)\)", packet).group(1)
            collected = ros_demo.run(root, "collect", run_id, "--file", str(sample))
            self.assertIn("returned 1 candidate(s)", collected)
            self.assertIn("since the last ros command: 0 new, 0 changed",
                          ros_demo.run(root, "today").lower(), "the sample answer is outside graph_roots")


if __name__ == "__main__":
    unittest.main()
