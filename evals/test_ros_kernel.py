"""Contract tests for the plan v4 scheduling kernel and the ros command.

Each test builds a small throwaway repository, so the kernel is exercised end to
end: Markdown sources -> boundary -> requirement ledger -> triage -> admission.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ros  # noqa: E402
from researchos_adapters import context_pack  # noqa: E402
from researchos_adapters import dispatch  # noqa: E402
from researchos_adapters.dispatch import RUN_LOG  # noqa: E402
from researchos_adapters.markdown_repo import build_snapshot  # noqa: E402
from researchos_kernel.boundary import run_boundary  # noqa: E402
from researchos_kernel.judgments import parse_judgments, strip_judgments  # noqa: E402
from researchos_kernel.ledger import CURSOR_KEY, Ledger, digest  # noqa: E402
from researchos_kernel.context_receipt import normalize_context_receipt  # noqa: E402

TODAY = date(2026, 9, 20)


def dispatchable(ctx, provider_id: str):
    """The adapter `ros run` would dispatch ``provider:<id>`` to under ``ctx``, or None."""
    return dispatch.provider_for(ctx.config, ctx.runtime_scope, provider_id)

PORTFOLIO = """---
title: Portfolio
---

## Responsibility Items

### Alpha Paper

- id: alpha
- responsibility: lead
- state: mainline
- priority: P0
- question: Does method A transfer under occlusion?
- next_step: Run the occlusion comparison
- last_verified: 2026-09-18
- stale_after_days: 7
- target_date: 2026-09-22
- deadline: 2026-09-22
- source_path: 01_knowledge/projects/alpha.md

### Beta Survey

- id: beta
- responsibility: lead
- state: waiting
- priority: P1
- next_step: Wait for reviews
- last_verified: 2026-08-01
- stale_after_days: 14
- target_date: continuous
- source_path: 01_knowledge/projects/beta.md

### Gamma Closed

- id: gamma
- responsibility: support
- state: closed
- last_verified: 2026-01-01
- stale_after_days: 7
"""


class Terminal(io.StringIO):
    """This machine's terminal: ros asks the researcher here, and only an answer here is theirs."""

    def isatty(self) -> bool:
        return True


class RosKernelTest(unittest.TestCase):
    # fixtures shared by several sections
    OPTIONS = ["unsatisfied", "narrow", "cancel", "defer"]
    EPISODE = "01_knowledge/projects/rounds/round-1.md"
    EPISODE_TEXT = "---\ntitle: Round 1\nepisode_state: open\n---\n# Round 1\nWhat this round found.\n"
    RUN_DRAFT = ("> [!judgment] j-{id}\n> 结论：Occlusion results do not transfer yet\n"
             "> 依据：01_knowledge/projects/alpha.md@{pin}\n")
    DRAFT = ("> [!judgment] j-beta-next\n> 结论：Survey the reviewers first\n"
             "> 依据：01_knowledge/projects/beta.md\n> 放弃的选项：Wait silently\n")
    CARD = "01_knowledge/projects/beta.md"

    def setUp(self) -> None:
        from unittest import mock
        # The suite may itself be run by an agent, whose terminal is not the researcher's: ``answer`` stands for hers.
        environ = mock.patch.dict(os.environ)
        environ.start()
        self.addCleanup(environ.stop)
        for marker in context_pack.AGENT_MARKERS:
            os.environ.pop(marker, None)
        self.tmp = Path(tempfile.mkdtemp(prefix="ros-kernel-"))
        for relative in ("config/extensions/rules", "09_templates/data_contracts"):
            shutil.copytree(ROOT / relative, self.tmp / relative)
        config = json.loads((ROOT / "config" / "ros.json").read_text(encoding="utf-8"))
        config.update({"graph_roots": ["01_knowledge", "06_active_context"], "runtime_scope": "private",
                       "portfolio": "06_active_context/research-portfolio.md"})
        self.write("config/ros.json", json.dumps(config))
        self.write("06_active_context/research-portfolio.md", PORTFOLIO)
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v1\n")
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\n")
        self.write("01_knowledge/papers/secret.md", "---\ntitle: Secret\nsensitivity: private\n---\n# Secret\n")
        self.seeded = False

    def confirm_fields(self, today: date = TODAY) -> None:
        """The portfolio's judgment-class field values as the first `ros` call finds them were confirmed before
        it: a value no record pins is recorded, not confirmed, at the next today or close (HJ-12), and the tests that
        do not call this directly are about other things. It runs the boundary that call would have run first,
        so the confirmations are not mistaken for work of an unfrozen earlier spec (D5)."""
        from researchos_kernel.ledger import requirement_binding
        self.seeded = True
        ledger, names = self.ledger(), set(ros.Context(self.tmp, TODAY, "").write_class()["commitment_fields"]) - {"judgments"}
        rows = [{"commitment_id": cid, "field": key, "before": "", "after": value}
                for cid, commitment in self.boundary(today).snapshot.commitments.items()
                for key, value in commitment.fields.items() if key in names and value]
        rule = {"rule_id": ros.FIELD_CONFIRMATION, "rule_version": ros.KERNEL_VERSION, "purpose_version": ros.PURPOSE_VERSION}
        opened = ledger.open_field_confirmations(rows, ledger.derive_states()["issues"], ledger.requirements(), rule=rule,
                                                 summary=lambda row: f"{row['commitment_id']} {row['field']}")
        states, registry = ledger.derive_states()["issues"], ledger.requirements()
        for issue in opened:
            ledger.transition(requirement_binding(issue, states[issue], registry[issue]), "resolved", "researcher_decision:confirm")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    # helpers -----------------------------------------------------------------------------
    labelled = True  # a card written here without a label is internal; a test about unlabelled cards turns this off

    def write(self, relative: str, text: str) -> None:
        path = self.tmp / relative
        if self.labelled and relative.endswith(".md") and text.startswith("---\n") and "sensitivity:" not in text:
            text = text.replace("---\n", "---\nsensitivity: internal\n", 1)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        stamp = time.time_ns() + 1_000_000
        os.utime(path, ns=(stamp, stamp))  # ensure the stat cache sees the change

    def run_ros(self, *argv: str, today: date = TODAY, json_out: bool = True, lang: str = "", expect=0,
                answer: str | None = None) -> tuple:
        """Run ros once: (exit code, stdout, stderr). ``expect`` is the exit code it must return, or
        SystemExit when it must refuse (the first item is then the refusal message). ``answer`` is the
        reply typed at this machine's terminal; without it, nothing is a terminal and ros shows what an agent or a pipe may read."""
        stdout, stderr = (Terminal(), Terminal()) if answer is not None else (io.StringIO(), io.StringIO())
        argv = ["--root", str(self.tmp), "--today", today.isoformat(), *(["--json"] if json_out else []),
                *(["--lang", lang] if lang else []), *argv]
        if not self.seeded and (self.tmp / "config/ros.json").exists():
            self.confirm_fields(today)
        saved = sys.stdin
        if answer is not None:
            sys.stdin = Terminal(answer + "\n")
        try:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                if expect is SystemExit:
                    with self.assertRaises(SystemExit) as caught:
                        ros.main(argv)
                    code = str(caught.exception)
                else:
                    code = ros.main(argv)
        finally:
            sys.stdin = saved
        if expect is not SystemExit:
            self.assertEqual(code, expect, stdout.getvalue())
        return code, stdout.getvalue(), stderr.getvalue()

    def ros(self, *argv: str, today: date = TODAY, answer: str | None = None) -> dict:
        return json.loads(self.run_ros(*argv, today=today, answer=answer)[1])

    def refusal(self, *argv: str, answer: str | None = None, lang: str = "") -> str:
        return self.run_ros(*argv, expect=SystemExit, answer=answer, lang=lang)[0]

    def relabel(self, relative: str, label: str) -> None:
        """Write another sensitivity label (and what follows it) into a card."""
        text = (self.tmp / relative).read_text(encoding="utf-8")
        head, body = text.split("\n---\n", 1)
        kept = [line for line in head.splitlines() if not line.startswith(("sensitivity:", "context_fields:", "exportable_to:"))]
        self.write(relative, "\n".join([*kept, f"sensitivity: {label}"]) + "\n---\n" + body)

    def confirm_access(self, name: str) -> None:
        """The researcher accepts, in her own terminal, that access to ``name`` was widened."""
        found = [i for i, r in self.ledger().requirements(self.boundary() and None).items() if r["binding"] == f"access:{name}"]
        opened = [i for i in found if self.ledger().derive_states()["issues"][i]["status"] in ("open", "waiting")]
        self.assertEqual(len(opened), 1, name)
        self.ros("decide", opened[0][:10], "confirm", answer="y")

    def config(self) -> dict:
        return json.loads((self.tmp / "config" / "ros.json").read_text(encoding="utf-8"))

    def edit_config(self, **changes) -> None:
        self.write("config/ros.json", json.dumps(dict(self.config(), **changes)))

    def ledger(self) -> Ledger:
        return Ledger(self.tmp / self.config()["requirement_ledger"])

    def boundary(self, today: date = TODAY):
        return run_boundary(self.tmp, self.config(), snapshot_builder=build_snapshot, today=today, ask_room=None)

    def open_rules(self, result) -> dict:
        out = {}
        for issue_id, state in result.states["issues"].items():
            if state["status"] in {"open", "deferred"}:
                rule = result.requirements[issue_id]["rule_id"]
                out.setdefault(rule, []).append(issue_id)
        return out

    def add_alpha_judgment(self) -> str:
        pinned = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n\n"
                   f"> [!judgment] j-alpha-scope\n> 结论：Do not extend the benchmark\n"
                   f"> 依据：01_knowledge/projects/alpha.md@{pinned}\n> 承诺：alpha\n> 确认：2026-09-19\n")
        return pinned

    def causes(self, rule_id: str = "") -> list:
        """(rule, reason, cause, miss_status) of every transition that created work, in order."""
        registry = self.ledger().requirements()
        rows = []
        for row in self.ledger().trajectory():
            payload = row["payload"]
            if row.get("kind") != "issue_transition" or payload.get("to") != "open" or not payload.get("cause"):
                continue
            rule = registry.get(payload["issue_id"], {}).get("rule_id", "")
            if not rule_id or rule == rule_id:
                rows.append((rule, payload["reason"], payload["cause"], payload["miss_status"]))
        return rows

    def drop_spec(self) -> None:
        ledger = self.ledger()
        cache = json.loads(ledger.cache_path.read_text(encoding="utf-8"))
        cache.pop("spec", None)
        ledger.cache_path.write_text(json.dumps(cache), encoding="utf-8")

    def undecidable(self, renamed: bool = True) -> str:
        """A basis_recheck requirement whose judgment then left under its id. Renamed (another judgment rests on
        the same basis), evidence cannot tell a rename from a removal; removed outright, nothing is left to check."""
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n" + renamed * (
            f"\n> [!judgment] j-alpha-scope-renamed\n> 结论：Do not extend the benchmark\n"
            f"> 依据：01_knowledge/projects/alpha.md@{pin}\n> 承诺：alpha\n"))
        return issue

    def asks_for(self, issue: str) -> list:
        return [row["payload"] for row in self.ledger().trajectory()
                if row["kind"] == "ask" and issue in row["payload"]["issue_ids"]]

    def question_of(self, issue: str) -> dict:
        return next(q for q in self.ros("today")["questions"] if q["issue_id"] == issue)

    def status_of(self, rule: str, commitment: str) -> tuple:
        result = self.boundary()
        for issue_id, state in result.states["issues"].items():
            registration = result.requirements.get(issue_id, {})
            if registration.get("rule_id") == rule and registration.get("binding") == f"commitment:{commitment}":
                return issue_id, state["status"]
        return "", ""

    def live(self) -> set:
        """cl(n) at the root as the boundary freezes it: the consumer path, not a helper."""
        return set(self.boundary().scope.members)

    def revision_file(self, descriptor: dict, session: str, **changes) -> str:
        revision = {"scope": {"task_types": ["maintenance"]}, "source_episodes": [session],
                    "counterevidence": {"status": "searched_none_found", "refs": [],
                                        "assessment": "no commitment in the last month contradicts it"},
                    "review_date": "2026-12-01T00:00:00+00:00",
                    "retire_trigger": "retire if it opens more than five cancelled requirements in a month"}
        revision.update(changes)
        path = self.tmp / "revision.json"
        path.write_text(json.dumps({"descriptor": descriptor, "revision": revision}), encoding="utf-8")
        return str(path)

    def status_descriptor(self) -> dict:
        return json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))

    def orphaned_judgments(self, *names: str) -> None:
        """Judgments then replaced by one renamed judgment on the same basis: evidence cannot tell that from a
        removal, so each wants a question."""
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        blocks = "".join(f"> [!judgment] j-{name}\n> 结论：{name}\n> 依据：01_knowledge/projects/alpha.md@{pin}\n"
                         f"> 承诺：alpha\n\n" for name in names)
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n\n" + blocks)
        for name in names:
            self.ros("admit", "--confirm", f"j-{name}", answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.boundary()
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n\n> [!judgment] j-renamed\n> 结论：x\n"
                   f"> 依据：01_knowledge/projects/alpha.md@{pin}\n> 承诺：alpha\n")

    def asked(self) -> list:
        return [row for row in self.ledger().trajectory() if row.get("kind") == "ask" and row["payload"]["state"] == "asked"]

    def binding(self, issue_id: str) -> str:
        return str(ros.Context(self.tmp, TODAY, "").boundary().requirements.get(issue_id, {}).get("binding", ""))

    def admit_alpha_candidate(self, judgment_id: str) -> dict:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id=judgment_id, pin=pin))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "commitment:alpha")["candidates"][0]
        return self.ros("admit", candidate)

    def fake_provider(self, output: str = "", ok: bool = True):
        from unittest import mock
        from researchos_adapters.provider_adapter import ProviderExecution
        seen = []

        class Fake:
            def execute(self, request):
                seen.append(request)
                return ProviderExecution("fake", ok, 0 if ok else 1, 0.1, output, "" if ok else "fake_failed")
        return mock.patch.object(dispatch, "provider_for", lambda config, runtime_scope, provider_id: Fake()), seen

    def repository_files(self) -> dict:
        runtime = ("06_active_context/work_state/", ".researchos/", "draft.md", "answer.md")
        return {str(p.relative_to(self.tmp)): p.read_bytes() for p in self.tmp.rglob("*.md")
                if p.is_file() and not str(p.relative_to(self.tmp)).startswith(runtime)}

    def local_codex(self, output: str = "", ok: bool = True):
        """Stand in for the CLI binary and capture how it would have been launched."""
        from unittest import mock
        seen = {}

        def run(self, args, timeout=90, input_text=None, env=None):
            seen.update({"args": list(args), "env": dict(env or {}), "prompt": input_text or "", "cwd": str(self.root)})
            return {"ok": ok, "returncode": 0 if ok else 1, "seconds": 0.1, "stdout": output}
        return mock.patch.multiple(
            "researchos_adapters.provider_adapter",
            resolve_codex_executable=lambda *a, **k: Path("/nonexistent/codex")), mock.patch(
            "researchos_adapters.command_runner.CommandRunner.run", run), seen

    def propose_beta(self) -> str:
        draft = self.tmp / "draft.md"
        draft.write_text(self.DRAFT, encoding="utf-8")
        return self.ros("propose", "judgment", "--file", str(draft), "--target", self.CARD)["candidates"][0]

    def test_propose_target_must_be_a_card_in_the_scanned_graph(self) -> None:
        draft = self.tmp / "draft.md"
        draft.write_text(self.DRAFT, encoding="utf-8")
        self.write("notes.md", "# Outside the graph roots\n")
        (self.tmp.parent / f"{self.tmp.name}-outside.md").write_text("# Outside the vault\n", encoding="utf-8")
        self.addCleanup((self.tmp.parent / f"{self.tmp.name}-outside.md").unlink)
        for target in ("notes.md", f"../{self.tmp.name}-outside.md", str(self.tmp / self.CARD)):
            self.assertIn("not found in the scanned graph",
                          self.refusal("propose", "judgment", "--file", str(draft), "--target", target))
        self.assertEqual(self.ledger().candidates(), {})

    def test_torn_candidate_line_does_not_swallow_the_next_candidate(self) -> None:
        path = self.ledger().candidates_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"candidate_id": "c-torn", "envel', encoding="utf-8")  # an interrupted append
        candidate = self.propose_beta()
        self.assertEqual(list(self.ledger().candidates()), [candidate])
        with path.open("a", encoding="utf-8") as handle:
            handle.write("not json\n{}\n")  # damage before the last line is not an interrupted append
        with self.assertRaisesRegex(ValueError, "corrupt record"):
            self.ledger().candidates()

    def admit_decisions(self) -> list:
        return [row for row in self.ledger().trajectory()
                if row["kind"] == "decision" and row["payload"]["operation"] in {"admit", "rollback", "retain_if_consistent"}]

    def cancel_unfinished(self, view: dict, keep=()) -> None:
        for row in view["completion"]["unfinished"]:
            if row["issue_id"] not in keep:
                self.ros("decide", row["short_id"], "cancel", "--reason", "not this session", answer="y")

    def capture_ros(self, *argv: str) -> tuple:
        """Capture the JSON and human projections of the SAME boundary (no second observation)."""
        from unittest.mock import patch
        with patch.object(ros, "emit", return_value=0) as output:
            self.run_ros(*argv, json_out=False)
        return output.call_args.args[1:]

    def bindings(self, rows: list) -> list:
        """The subject each listed requirement is about (its registered binding)."""
        registry = self.ledger().requirements()
        return [registry[row["issue_id"]]["binding"] for row in rows]

    def today_ids(self, view: dict) -> dict:
        return {g["commitment_id"]: g["state"] for g in view["today"]}

    def decision_ids(self, view: dict) -> dict:
        return {g["commitment_id"]: g["state"] for g in view["decision"]}

    def add_commitment(self, block: str) -> None:
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md", text + "\n" + block)

    def label_internal(self, *refs: str) -> None:
        """Soul §4: only a labeled source is delivered. The shared fixtures carry the label; a card a test writes over
        them without one gets it here."""
        for ref in refs or ("01_knowledge/projects/alpha.md",):
            text = (self.tmp / ref).read_text(encoding="utf-8")
            if "\nsensitivity:" not in text:
                self.write(ref, text.replace("---\n", "---\nsensitivity: internal\n", 1))

    def context_fixture(self) -> None:
        self.label_internal("01_knowledge/projects/alpha.md", "06_active_context/research-portfolio.md")
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\nsensitivity: internal\n---\n> [!judgment] j-s\n> 结论：x\n"
                   "> 依据：01_knowledge/papers/secret.md · alpha-project · 01_knowledge/papers/touchy.md\n> 承诺：alpha\n")
        self.write("01_knowledge/papers/touchy.md", "---\ntitle: Touchy\nsensitivity: sensitive\n---\n# Touchy\nbody\n")

    def receipt_of(self, receipt_id: str) -> dict:
        rows = [r["payload"]["detail"] for r in self.ledger().trajectory()
                if r["payload"].get("detail", {}).get("context_receipt_id") == receipt_id]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def axes(self, receipt: dict, ref: str) -> dict:
        digest_of = hashlib.sha256(ref.encode("utf-8")).hexdigest()
        source = next(row for row in receipt["sources"] if row["ref_digest"] == digest_of)
        return {axis: source[axis]["state"] for axis in ("authorization", "delivery", "exclusion", "egress",
                                                         "observation", "citation")}

    def context(self, *argv: str, env: dict | None = None) -> dict:
        saved = {key: os.environ.pop(key, None) for key in ("CLAUDECODE", "RESEARCHOS_SESSION_SERVICE")}
        os.environ.update(env or {})
        try:
            return self.ros("context", *argv)
        finally:
            for key in ("CLAUDECODE", "RESEARCHOS_SESSION_SERVICE"):
                os.environ.pop(key, None)
                if saved[key] is not None:
                    os.environ[key] = saved[key]

    # judgment blocks ---------------------------------------------------------------------------
    def test_judgment_parser_ignores_fenced_examples_and_reads_english_keys(self) -> None:
        text = "```\n> [!judgment] j-example\n> 结论：x\n```\n> [!judgment] j-real\n> Conclusion: y\n> Basis: a.md@abcdef12, b\n"
        found, problems = parse_judgments(text, "x.md")
        self.assertEqual([j.id for j in found], ["j-real"])
        self.assertEqual([(b.ref, b.version) for b in found[0].basis], [("a.md", "abcdef12"), ("b", "")])
        self.assertEqual(problems, ())
        self.assertNotIn("j-real", strip_judgments(text))

    # boundary -----------------------------------------------------------------------------------
    def test_the_kernel_ledger_takes_the_store_lock_and_fails_closed(self) -> None:
        from unittest import mock
        from researchos_kernel import atomic_files
        ledger = self.ledger()
        self.assertEqual(ledger.lock_path, ledger.path.with_name(f".{ledger.path.name}.lock"), "与服务层同一个兄弟锁文件")
        self.assertEqual(ledger.lock_path, atomic_files.lock_path_for(ledger.path))
        with mock.patch.object(atomic_files, "fcntl", None), self.assertRaises(RuntimeError):
            with ledger.lock():
                pass  # no cross-process lock: refuse instead of writing unguarded
        ledger.path.parent.mkdir(parents=True, exist_ok=True)
        ledger.lock_path.unlink(missing_ok=True)
        ledger.lock_path.symlink_to(self.tmp / "elsewhere.lock")
        with self.assertRaises(OSError):
            with ledger.lock():
                pass  # a lock path that is a symlink is not followed
        self.assertFalse((self.tmp / "elsewhere.lock").exists())

    def test_boundary_is_idempotent_and_rules_fire_on_real_conditions(self) -> None:
        first = self.boundary()
        rules = self.open_rules(first)
        self.assertIn("deadline_warning", rules)          # alpha due in 2 days
        self.assertIn("status_verify", rules)             # beta verified 50 days ago
        self.assertIn("missing_question", rules)          # beta has no question
        self.assertNotIn("gamma", json.dumps([f.commitment_id for f in first.findings.values()]))  # closed ignored
        before = self.ledger().trajectory()
        second = self.boundary()
        after = self.ledger().trajectory()
        self.assertEqual(len(before), len(after), "a boundary over unchanged sources appends nothing")
        self.assertEqual(second.transitions, [])

    # Every finding and check the five script rules produce over a fixture that reaches each branch.
    # issue_id and read_set are persisted (a change re-opens every requirement as a new generation),
    # and summaries, details, options and check reasons are shown or recorded; this pins them all.
    # 2026-11-10: re-pinned after the v1.1 wording pass (item terms, field and deadline options, no "on track" once due); ids and read sets unchanged.
    RULE_OUTPUT_DIGEST = "5d2eb14beff4b4782e09072d342f4ed4df093fe0a43b934676c066b4e923f376"

    def test_rule_findings_and_checks_stay_byte_for_byte_the_same(self) -> None:
        from researchos_kernel import rules as rule_table
        self.labelled = False  # the recorded digests were taken from cards without a label
        for path in self.tmp.rglob("*.md"):
            self.write(path.relative_to(self.tmp).as_posix(), path.read_text(encoding="utf-8").replace("sensitivity: internal\n", ""))
        fixed = datetime(2026, 9, 1, 12, tzinfo=timezone.utc).timestamp()
        portfolio = PORTFOLIO + ("\n### Delta Overdue\n\n- id: delta\n- responsibility: lead\n- state: mainline\n"
                                 "- question: Is it late?\n- last_verified: 2026-09-15\n- stale_after_days: x\n"
                                 "- deadline: 2026-09-10\n- source_path: 01_knowledge/projects/delta\n")
        self.write("06_active_context/research-portfolio.md", portfolio)
        self.write("01_knowledge/projects/delta/notes.md", "---\ntitle: Delta notes\n---\n# Delta\n")
        self.add_alpha_judgment()
        self.write("01_knowledge/papers/more.md", "---\ntitle: More\n---\n# More\n\n"
                   "> [!judgment] j-unpinned\n> 结论：Unpinned basis\n> 依据：01_knowledge/projects/beta.md\n> 承诺：beta\n\n"
                   "> [!judgment] j-gone\n> 结论：Basis gone\n> 依据：01_knowledge/projects/nowhere.md@abcdef12\n\n"
                   "> [!judgment] j-none\n> 结论：No basis at all\n")
        self.write("01_knowledge/papers/edge.md", "---\ntitle: Edge source\nrelations:\n  - type: supports\n"
                   "    target: 01_knowledge/projects/alpha.md\n    status: confirmed\n    confirmed_versions:\n"
                   "      source: deadbeef\n      target: cafebabe\n  - type: cites\n"
                   "    target: 01_knowledge/projects/beta.md\n    status: confirmed\n---\n# Edge\n")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        for path in [*(self.tmp / "01_knowledge").rglob("*"), self.tmp / "01_knowledge"]:
            os.utime(path, (fixed, fixed))  # source_changed is read off mtimes: pin them
        config = self.config()
        snapshot = build_snapshot(self.tmp, config)[0]
        rules, _ = rule_table.load_rules(self.tmp, "private", ROOT)
        rows = []
        for today in (TODAY, date(2026, 10, 30)):
            for lang in ("zh-CN", "en"):
                state = {"admitted_judgments": {"j-unpinned": {"old"}}, "confirmed_judgments": {}}
                findings = rule_table.evaluate(snapshot, dict(config, language=lang), rules, state, today)
                for issue_id, f in sorted(findings.items()):
                    rows.append([today.isoformat(), lang, issue_id, f.rule_id, f.rule_version, f.binding_key,
                                 f.read_set, f.read_digest, f.summary, f.details, f.options, f.commitment_id,
                                 f.consequence, f.only_you, f.due_days, f.judgment_id])
            subjects = sorted({f.binding_key for f in findings.values()} | {"commitment:gamma", "commitment:nobody",
                              "judgment:nobody", "edge:01_knowledge/papers/edge.md|cites|01_knowledge/projects/beta.md"})
            for rule_id in sorted(set(rules) - {"revisit_when", "written_date"}):  # added 12-13 and 12-24, pinned by their own tests
                for subject in subjects:
                    result, why, code = rule_table.check(snapshot, config, rules[rule_id], subject, state, today)
                    rows.append([today.isoformat(), rule_id, subject, result, why])
                    self.assertEqual(bool(code), result == "unknown", "只有未知结果带原因代码")
        self.assertGreater(len({row[3] for row in rows if len(row) > 5}), 4, "五条规则都要有发现")
        self.assertEqual(digest(rows), self.RULE_OUTPUT_DIGEST)

    # attribution and replay (D5 / CR-6 / CR-16) ------------------------------------------------
    def test_cr6_every_new_requirement_carries_exactly_one_cause(self) -> None:
        self.boundary(today=date(2026, 9, 10))
        opened = [row for row in self.ledger().trajectory() if row.get("kind") == "issue_transition"
                  and row["payload"].get("reason") in {"opened", "reopened", "refreshed"}]
        self.assertTrue(opened)
        self.assertEqual({(r["payload"]["cause"], r["payload"]["miss_status"]) for r in opened},
                         {("initial", "not_applicable")}, "冷启动首次编译：initial，miss 不适用")
        # time: only the calendar moved and the rule declares a day-based trigger.
        self.boundary(today=date(2026, 9, 20))
        self.assertIn(("deadline_warning", "opened", "time", "checked"), self.causes("deadline_warning"))
        # src: a declared input changed.
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.boundary()
        self.assertEqual(self.causes("basis_recheck")[-1][2], "src")
        # ver: a rule newly declared, never evaluated before.
        descriptor = json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))
        descriptor.update(id="future_rule", trigger={"when": "future_condition"})  # no evaluator in this kernel
        self.write("config/extensions/rules/future-rule.json", json.dumps(descriptor))
        self.boundary()
        self.assertEqual(self.causes("future_rule")[-1][2], "ver")
        from researchos_kernel.ledger import CAUSES
        contract = ROOT / "09_templates/data_contracts/researchos-canon-obligations-v1.json"
        if contract.is_file():  # the public edition ships no obligations contract
            self.assertEqual(CAUSES, tuple(json.loads(contract.read_text(encoding="utf-8"))["causes"]),
                             "与义务合同共用同一枚举，顺序一致")

    def test_cr6_miss_is_judged_before_any_other_cause(self) -> None:
        from unittest import mock
        from researchos_kernel import rules as rule_table
        kind = "active_lead_commitment_without_question"  # missing_question's trigger
        silent = (lambda *args: [], *rule_table.EVALUATORS[kind][1:])
        with mock.patch.dict(rule_table.EVALUATORS, {kind: silent}):
            self.boundary()  # the previous boundary evaluated the rule and registered nothing
        self.boundary()
        self.assertEqual(self.causes("missing_question"), [("missing_question", "opened", "miss", "checked")],
                         "前次冻结的规格就能导出却未登记：miss，不被其他来由吸收")

    def test_cr6_scope_growth_is_not_absorbed_by_source_change(self) -> None:
        card = ("---\ntitle: Old study\nepisode_state: {state}\nepisode_closure_receipt: r-old\n---\n# Old\n\n"
                "> [!judgment] j-old\n> 结论：Keep the old split\n> 依据：01_knowledge/projects/beta.md\n")
        self.write("01_knowledge/papers/old.md", card.format(state="closed"))
        self.boundary()
        self.assertEqual(self.causes("confirm_judgment_change"), [], "已关闭情节的键不导出要求")
        # Reopening the episode rewrites its file, so its source version moves too: scope must win.
        self.write("01_knowledge/papers/old.md", card.format(state="open"))
        self.boundary()
        self.assertEqual([row[2] for row in self.causes("confirm_judgment_change")], ["scope"],
                         "情节重开使键回到闭包：归因 scope，不被同时发生的来源变化吸收")

    def test_cr6_unrecomputable_previous_spec_makes_miss_unknown_and_blocks_done(self) -> None:
        self.add_alpha_judgment()  # runs a boundary before writing the new judgment
        ledger = self.ledger()
        cache = json.loads(ledger.cache_path.read_text(encoding="utf-8"))
        cache.pop("spec")  # a boundary written before specs were frozen
        ledger.cache_path.write_text(json.dumps(cache), encoding="utf-8")
        result = self.boundary()
        self.assertIn(("confirm_judgment_change", "opened", "initial", "unknown"), self.causes("confirm_judgment_change"))
        flagged = [i for i, r in result.requirements.items() if r.get("binding") == "spec:previous-unrecomputable"]
        self.assertEqual(len(flagged), 1, "另登记一项「前次规格不可重算」")
        self.assertEqual(result.states["issues"][flagged[0]]["status"], "open")
        self.boundary()
        self.assertEqual(len([r for r in self.ledger().requirements().values()
                              if r.get("binding") == "spec:previous-unrecomputable"]), 1, "只登记一次")

    def test_cr6_registered_work_is_never_labelled_miss_or_initial(self) -> None:
        self.boundary()
        # A new generation whose read set moved through a value outside the source versions (a file time).
        path = self.tmp / "01_knowledge/projects/beta.md"
        later = time.time_ns() + 86_400 * 10**9 * 3
        os.utime(path, ns=(later, later))
        self.boundary()
        refreshed = [row for row in self.causes("status_verify") if row[1] == "refreshed"]
        self.assertTrue(all(row[2] != "miss" and row[3] == "not_applicable" for row in refreshed), refreshed)
        # A coverage requirement whose uncovered set shrinks was registered before: not a miss.
        descriptor = json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))
        self.write("config/extensions/rules/future-rule.json",
                   json.dumps(dict(descriptor, id="future_rule", trigger={"when": "future_condition"})))
        self.boundary()
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.split("### Beta Survey")[0])
        self.boundary()
        self.assertEqual([row[1:] for row in self.causes("future_rule")],
                         [("opened", "ver", "checked"), ("refreshed", "src", "not_applicable")])
        # After losing the spec, a new generation is still judged on its own read set, not called initial.
        self.drop_spec()
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\nmoved\n")
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("2026-08-01", "2026-08-02"))
        self.boundary()
        self.assertEqual(self.causes("status_verify")[-1][1:], ("refreshed", "src", "not_applicable"))

    def test_cr6_unattributed_finding_is_dropped_once_and_never_becomes_a_miss(self) -> None:
        path = self.tmp / "config/extensions/rules/deadline-warning.json"
        descriptor = json.loads(path.read_text(encoding="utf-8"))
        self.write("config/extensions/rules/deadline-warning.json", json.dumps(dict(descriptor, family="system")))
        self.boundary(today=date(2026, 9, 10))
        result = self.boundary(today=date(2026, 9, 20))  # only the date moved, and no time trigger is declared
        self.assertEqual(self.causes("deadline_warning"), [], "七者皆否：不登记")
        self.assertTrue(any("no cause holds" in problem for problem in result.problems), "如实报告")
        before = len(self.ledger().trajectory())
        self.boundary(today=date(2026, 9, 20))
        self.assertEqual(self.causes("deadline_warning"), [], "下一次不把它当作漏检")
        self.assertEqual(len(self.ledger().trajectory()), before, "精确重放仍不追加")

    def test_cr6_one_unrecomputable_requirement_that_reopens_after_it_closes(self) -> None:
        self.add_alpha_judgment()  # runs a boundary first, then writes new work
        self.drop_spec()
        from researchos_kernel.boundary import UNRECOMPUTABLE_ID
        view = self.ros("today")
        self.assertIn(UNRECOMPUTABLE_ID, [row["issue_id"] for row in view["network"]], "在今日里可见")
        self.assertFalse(view["completion"]["done"])
        self.drop_spec()
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n\n> [!judgment] j-k\n> 结论：x\n")
        self.boundary()
        rows = [r for r in self.ledger().requirements().values() if r.get("binding") == "spec:previous-unrecomputable"]
        self.assertEqual(len(rows), 1, "仍开着时再次丢失不另登记")
        self.ros("decide", UNRECOMPUTABLE_ID[:10], "cancel", "--reason", "first compile after spec freezing", answer="y")
        self.drop_spec()
        self.write("01_knowledge/papers/m.md", "---\ntitle: M\n---\n# M\n\n> [!judgment] j-m\n> 结论：y\n")
        state = self.boundary().states["issues"][UNRECOMPUTABLE_ID]
        self.assertEqual((state["status"], state["generation"]), ("open", 2), "关闭后再丢失：同一身份重开")

    def test_cr16_exact_replay_adds_no_observation_work_or_question(self) -> None:
        self.undecidable()
        self.ros("today")
        before = self.ledger().trajectory()
        asks = self.ledger().asks()
        self.boundary()
        self.ros("today")
        self.assertEqual(len(self.ledger().trajectory()), len(before), "精确重放：不增加观察、要求或检查")
        self.assertEqual(self.ledger().asks(), asks, "也不重复提问")

    def test_basis_change_opens_then_reconfirm_resolves_and_replay_is_deterministic(self) -> None:
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()))
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        opened = self.boundary()
        self.assertIn("basis_recheck", self.open_rules(opened))
        view = self.ros("today")
        self.assertTrue(any(g["commitment_id"] == "alpha" for g in view["today"] + view["decision"]))
        self.ros("admit", "--reconfirm", "j-alpha-scope", answer="y")
        resolved = self.boundary()
        self.assertNotIn("basis_recheck", self.open_rules(resolved))
        self.assertNotIn("confirm_judgment_change", self.open_rules(resolved), "reconfirm is an admission")
        ledger = self.ledger()
        self.assertEqual(ledger.derive_states(), ledger.derive_states(ledger.trajectory()))

    # -- basis re-checks: kept text, section pins, reconfirm by source (12-01) ------------------------
    SECTIONED = "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\n\n## Scope\n\nOcclusion only.\n\n## Log\n\n{log}\n"

    def confirmed_judgment(self, judgment_id: str, basis: str, card: str = "01_knowledge/papers/j.md") -> None:
        refs = []
        for ref in basis.split(" · "):
            refs.append(f"{ref}@{self.boundary().snapshot.resolve(ref)[1][:8]}")
        old = (self.tmp / card).read_text(encoding="utf-8") if (self.tmp / card).exists() else "---\ntitle: Notes\n---\n# Notes\n"
        self.write(card, old + f"\n> [!judgment] {judgment_id}\n> 结论：Keep {judgment_id}\n> 依据：{' · '.join(refs)}\n"
                   "> 承诺：alpha\n> 确认：2026-09-19\n")
        self.ros("admit", "--confirm", judgment_id, answer="y")

    FROZEN_DISPATCH = ("researchos_adapters.dispatch", "researchos_adapters.provider_registry",
                       "researchos_adapters.run_state", "researchos_adapters.claude_code_adapter",
                       "researchos_server.codex_runner")

    def test_ordinary_commands_run_with_the_frozen_dispatch_chain_removed(self) -> None:
        # S3a fence (12-13): only `ros run` / `ros collect` may load the frozen dispatch chain. The child
        # makes those modules unimportable, as if the frozen area were deleted, and walks one session.
        self.write(self.CARD, "---\ntitle: Beta\n---\n# Beta\n\n" + self.DRAFT)
        script = (f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
                  f"for name in {self.FROZEN_DISPATCH!r}: sys.modules[name] = None\n"
                  "import ros\n"
                  f"for argv in (['today'], ['context', 'commitment:beta'], ['close']):\n"
                  f"    code = ros.main(['--root', {str(self.tmp)!r}, '--today', {TODAY.isoformat()!r}, '--json', *argv])\n"
                  "    assert code in (0, 1), (argv, code)\n")
        child = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(child.returncode, 0, "普通 ros 命令不应加载冻结的派发链：\n" + child.stderr[-2000:])

    def test_a_judgment_id_declared_twice_binds_to_neither_whatever_the_order(self) -> None:
        # CR-10 (S2a, 12-13): a conflicting identity fails closed instead of the first block found winning.
        self.confirmed_judgment("j-twice", "01_knowledge/projects/alpha.md", card="01_knowledge/papers/a.md")
        block = (self.tmp / "01_knowledge/papers/a.md").read_text(encoding="utf-8").split("\n> [!judgment]", 1)[1]
        for card in ("01_knowledge/papers/0-first.md", "01_knowledge/papers/z-last.md"):
            self.write(card, "---\ntitle: Copy\n---\n# Copy\n\n> [!judgment]" + block.replace("Keep j-twice", "Another reading"))
            snapshot = build_snapshot(self.tmp, self.config())[0]
            self.assertNotIn("j-twice", snapshot.judgments, "同一个判断编号出现两处：两处都不认，不按读到的先后猜")
            self.assertTrue(any("duplicate judgment id j-twice" in p for p in snapshot.problems))
            self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
            self.assertNotIn("judgment:j-twice", {k for i in self.open_rules(self.boundary()).get("basis_recheck", [])
                                                  for k in [self.boundary().requirements[i]["binding_key"]]})
            self.assertIn("j-twice", self.refusal("admit", "--reconfirm", "j-twice", answer="y"))
            (self.tmp / card).unlink()
            self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v1\n")

    # -- probe B (12-13): a judgment as the premise of another; unknown is not met ----------------------
    def premise_findings(self, accepted: tuple = ("j-basis",)) -> dict:
        from researchos_kernel import rules as rule_table
        snapshot = build_snapshot(self.tmp, self.config())[0]
        rules, _ = rule_table.load_rules(self.tmp, "private", ROOT)
        state = {"admitted_judgments": {}, "confirmed_judgments": {j: {snapshot.judgments[j].block_hash} for j in accepted}}
        found = rule_table.evaluate(snapshot, dict(self.config(), language="en"), rules, state, TODAY)
        return {f.binding_key: f.details for f in found.values() if f.rule_id == "basis_recheck"}

    def write_pair(self, basis_conclusion: str = "A and B were run under the same protocol") -> None:
        pin = lambda ref: f"{ref}@{build_snapshot(self.tmp, self.config())[0].resolve(ref)[1][:8]}"
        card = "01_knowledge/papers/j.md"
        self.write(card, "---\ntitle: Notes\n---\n# Notes\n\n> [!judgment] j-basis\n> 结论：" + basis_conclusion
                   + "\n> 依据：" + pin("01_knowledge/projects/alpha.md") + "\n> 承诺：alpha\n")
        text = (self.tmp / card).read_text(encoding="utf-8")
        self.write(card, text + "\n> [!judgment] j-rec\n> 结论：Recommend A\n> 依据：" + pin("01_knowledge/projects/beta.md")
                   + " · " + pin("j-basis") + "\n> 承诺：alpha\n")

    def test_a_judgment_whose_basis_was_deleted_stays_visible(self) -> None:
        """R11 Q1-04: a pinned source deleted opens no recheck group; state, context and recheck still name it."""
        from researchos_kernel import rules as rule_table
        self.write_pair()
        (self.tmp / "01_knowledge/projects/beta.md").unlink()
        snapshot = build_snapshot(self.tmp, self.config())[0]
        self.assertEqual(rule_table.judgment_status(snapshot, snapshot.judgments["j-rec"]), "unresolved")
        self.assertEqual(rule_table.judgment_status(snapshot, snapshot.judgments["j-basis"]), "")
        self.label_internal("01_knowledge/papers/j.md")
        self.assertEqual([j["unresolved"] for j in self.ros("state", "alpha")["J"] if j["id"] == "j-rec"], [True])
        self.assertEqual(self.ros("recheck")["unresolved"], ["j-rec"])
        self.assertIn("j-rec", self.run_ros("--lang", "en", "recheck", json_out=False)[1])

    def test_a_verified_date_in_the_future_is_not_a_check(self) -> None:
        """R11 Q2-04: last_verified after today used to count as fresh (a negative age)."""
        from researchos_kernel import rules as rule_table
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("- last_verified: 2026-09-18",
                                                                                "- last_verified: 2027-10-01"))
        config = self.config()
        snapshot = build_snapshot(self.tmp, config)[0]
        rules, _ = rule_table.load_rules(self.tmp, "private", ROOT)
        result, why, _ = rule_table.check(snapshot, config, rules["status_verify"], "commitment:alpha", {}, TODAY)
        self.assertEqual((result, why), ("unmet", "last_verified is 376 day(s) in the future"))
        findings = rule_table.evaluate(snapshot, dict(config, language="en"), rules,
                                       {"admitted_judgments": {}, "confirmed_judgments": {}}, TODAY)
        alpha = next(f for f in findings.values() if f.binding_key == "commitment:alpha" and f.rule_id == "status_verify")
        self.assertEqual(alpha.summary, '"Alpha Paper": verified date is in the future')
        self.assertIn("2027-10-01", alpha.details[0])

    def test_a_later_judgment_holds_only_while_its_premise_is_established(self) -> None:
        self.write_pair()
        self.assertEqual(build_snapshot(self.tmp, self.config())[0].resolve("j-basis")[0], "judgment:j-basis")
        self.assertEqual(self.premise_findings(), {}, "前提成立、依据都是当前版本：两步都不进复核")

        unaccepted = self.premise_findings(accepted=())
        self.assertIn("judgment:j-rec", unaccepted, "前提没经她准入或确认：后一步不算成立")
        self.assertTrue(any("has not been admitted or confirmed" in d for d in unaccepted["judgment:j-rec"]))

        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nProtocol v2\n")
        waiting = self.premise_findings()
        self.assertEqual(sorted(waiting), ["judgment:j-basis"], "前提进复核，后一步不另开一项")
        self.assertTrue(any(d.startswith("j-rec takes this judgment as its premise") for d in waiting["judgment:j-basis"]))
        self.assertIn("Recommend A", (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8"), "不替她改写后一步")
        self.assertEqual(self.ros("recheck")["groups"][0]["judgments"][0]["waiting"], ["j-rec"], "复核视图列出等待这一前提的后一步")

    def test_a_premise_that_states_no_basis_leaves_the_later_judgment_undecided(self) -> None:
        self.write_pair()
        card = "01_knowledge/papers/j.md"
        text = re.sub(r"> 依据：[^\n]*\n", "", (self.tmp / card).read_text(encoding="utf-8"), count=1)
        self.write(card, text)
        snapshot = build_snapshot(self.tmp, self.config())[0]
        self.assertEqual(snapshot.judgments["j-basis"].basis, ())
        pin = snapshot.judgments["j-basis"].block_hash[:8]
        self.write(card, re.sub(r"j-basis@[0-9a-f]+", f"j-basis@{pin}", text))
        found = self.premise_findings()
        self.assertEqual(sorted(found), ["judgment:j-rec"], "前提没写依据：前提自己不提，后一步为无从判定")
        self.assertTrue(any("j-basis states no basis" in d for d in found["judgment:j-rec"]))

    def test_a_closed_recheck_reopens_when_the_check_itself_became_stricter(self) -> None:
        """Upgrading from v1.8: the later judgment's item was closed there, and the stricter check finds it again
        on the same sources under the same rule version. It is registered (cause ver), not left as a parse note."""
        from unittest import mock
        from researchos_kernel import rules as rule_table
        self.write_pair()
        card = "01_knowledge/papers/j.md"
        text = re.sub(r"> 依据：[^\n]*\n", "", (self.tmp / card).read_text(encoding="utf-8"), count=1)
        self.write(card, text)
        pin = build_snapshot(self.tmp, self.config())[0].judgments["j-basis"].block_hash[:8]
        self.write(card, re.sub(r"j-basis@[0-9a-f]+", f"j-basis@{pin}", text))
        now = rule_table.open_premises
        lenient = lambda *args: (row for row in now(*args) if not row[1].startswith("premise_unfounded:"))
        with mock.patch.object(rule_table, "open_premises", lenient):  # the check as v1.8 ran it
            self.boundary()
            self.ros("admit", "--confirm", "j-basis", answer="y")
            self.ros("admit", "--confirm", "j-rec", answer="y")
            self.boundary()
        self.assertEqual([row[1] for row in self.causes("basis_recheck")], ["opened"], "旧检查下开过一次，已关闭")
        result = self.boundary()
        self.assertEqual(self.causes("basis_recheck")[-1][1:], ("reopened", "ver", "not_applicable"))
        self.assertFalse(any("no cause holds" in problem for problem in result.problems))
        before = len(self.ledger().trajectory())
        self.boundary()
        self.assertEqual(len(self.ledger().trajectory()), before, "同样的内容再跑一次不追加")

    def test_an_explicit_premise_is_a_judgment_even_when_a_card_has_its_name(self) -> None:
        self.write_pair()
        self.write("01_knowledge/projects/j-basis.md", "---\ntitle: Same name\n---\n# Same name\n")
        snapshot = build_snapshot(self.tmp, self.config())[0]
        self.assertEqual(snapshot.resolve("judgment:j-basis")[0], "judgment:j-basis", "写明 judgment: 只找判断（R8）")
        self.assertEqual(snapshot.resolve("j-basis")[0], "01_knowledge/projects/j-basis.md", "裸名照旧先找卡片")

    def test_a_rewritten_or_withdrawn_premise_reopens_the_later_judgment(self) -> None:
        self.write_pair()
        card = self.tmp / "01_knowledge/papers/j.md"
        text = card.read_text(encoding="utf-8")
        self.write("01_knowledge/papers/j.md", text.replace("same protocol", "same protocol, except the occlusion split"))
        self.assertIn("judgment:j-rec", self.premise_findings(), "前提判断本身改写了：后一步所记的版本对不上，进复核")

        self.write("01_knowledge/papers/j.md", text.split("\n> [!judgment] j-rec")[0].replace("> [!judgment] j-basis", "> [!judgment] j-other")
                   + text[text.index("\n> [!judgment] j-rec"):])
        withdrawn = self.premise_findings(accepted=("j-other",))
        self.assertTrue(any("Basis cannot be resolved: j-basis" in d for d in withdrawn["judgment:j-rec"]), "前提不在了：未知，不算成立")

        self.write("01_knowledge/papers/j.md", text.replace(" · j-basis@", " · j-rec@deadbeef · j-basis@"))
        self.assertIn("judgment:j-rec", self.premise_findings(("j-basis", "j-rec")),
                      "以自己为前提：所记版本永远对不上自己这一块，检查照常结束并进复核")

    # -- probe C (12-13): a set-aside option is proposed for another look when its watched record changes --
    DATA = "---\ntitle: Data\nid: data-status\n---\n# Data\n\n## Status\n\n{status}\n\n## Log\n\n{log}\n"

    def park_with_revisit(self, commitment: str = "") -> None:
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Not released.", log="day one"))
        self.write("draft.md", "> [!judgment] j-park\n> 结论：Hold the field study\n> 依据：01_knowledge/projects/alpha.md\n"
                   "> 放弃的选项：Run the field study now\n> 重看：the dataset is released · 01_knowledge/projects/data.md#Status\n"
                   + (f"> 承诺：{commitment}\n" if commitment else ""))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.CARD)["candidates"][0]
        self.ros("admit", candidate)

    def revisits(self) -> list:
        result = self.boundary()
        return [i for i, st in result.states["issues"].items() if st["status"] in {"open", "deferred"}
                and result.requirements[i]["rule_id"] == "revisit_when"]

    def test_a_revisit_is_proposed_only_when_the_watched_record_changes(self) -> None:
        self.park_with_revisit()
        block = self.boundary().snapshot.judgments["j-park"]
        self.assertTrue(block.revisit[1].version, "准入时像依据一样记下所看记录的版本")
        self.assertEqual(self.revisits(), [], "记录没变：什么都不发生")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Not released.", log="day two"))
        self.write("01_knowledge/projects/unrelated.md", "---\ntitle: Other\n---\n# Other\nNew material\n")
        self.assertEqual(self.revisits(), [], "卡里别处改了、来了无关新材料：不触发")

        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released on 12-20.", log="day two"))
        first = self.revisits()
        self.assertEqual(len(first), 1, "所看的那一节变了：提出一项重看")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()), "和依据复核分开：判断自己的依据没变")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released on 12-21.", log="day two"))
        self.assertEqual(self.revisits(), first, "反复改：始终只有一项")
        self.assertIn("Hold the field study", (self.tmp / self.CARD).read_text(encoding="utf-8"), "只提出重看，不改判断、不恢复工作")

        self.ros("admit", "--reconfirm", "j-park", answer="y")
        self.assertEqual(self.revisits(), [], "仍搁置：重新记下版本，这一项关闭")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Withdrawn again.", log="day two"))
        self.assertEqual(len(self.revisits()), 1)
        issue = self.revisits()[0]
        text = (self.tmp / self.CARD).read_text(encoding="utf-8")
        self.write(self.CARD, re.sub(r"^> (重看|Revisit)[:：].*\n", "", text, flags=re.MULTILINE))
        state = self.boundary().states["issues"][issue]
        self.assertEqual((state["status"], state["reopen_trigger"][:7]), ("waiting", "answer:"),
                         "删掉重看栏不自动关闭（Soul §3：触发条件消失不是检查），转成问她的有界问题")
        question = self.question_of(issue)
        self.assertEqual((question["why"], question["options"]), ("revisit_withdrawn", self.OPTIONS), "可取消，不提供「确立满足」")
        self.ros("answer", question["short_id"], "cancel", "--reason", "no longer watching the release", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "cancelled", "她确认后才关闭，有决定记录")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released.", log="day three"))
        self.assertEqual(self.revisits(), [], "以后不再打开")

    def test_reconfirming_a_changed_basis_does_not_also_close_its_revisit(self) -> None:
        self.park_with_revisit()
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released on 12-20.", log="day one"))
        self.assertEqual(len(self.revisits()), 1)
        self.ros("admit", "--reconfirm", "j-park", answer="y")
        self.assertEqual(len(self.revisits()), 1, "依据变了的那次重确认只处理依据，重看另算，不被顺带关掉（R8）")
        self.ros("admit", "--reconfirm", "j-park", answer="y")
        self.assertEqual(self.revisits(), [], "依据已是当前版本，再确认一次才算仍搁置")

    def test_a_revisit_on_a_parked_or_waiting_item_still_reaches_the_decision_region(self) -> None:
        self.park_with_revisit("beta")
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released on 12-20.", log="day one"))
        view = self.ros("today")
        groups = [g for g in view["decision"] if any(r["rule_id"] == "revisit_when" for r in g["items"])]
        self.assertEqual([g["commitment_id"] for g in groups], ["beta"], "搁置方案该重看：等待中的事项也进待判断（R8）")

    def test_a_revisit_record_that_cannot_be_followed_proposes_nothing(self) -> None:
        self.park_with_revisit()
        text = (self.tmp / self.CARD).read_text(encoding="utf-8")
        from researchos_kernel import rules as rule_table
        rule = rule_table.load_rules(self.tmp, "private", ROOT)[0]["revisit_when"]
        for line in ("the dataset is released", "the dataset is released · nowhere.md#Gone"):  # words only; no version recorded
            self.write(self.CARD, re.sub(r"^> (重看：|Revisit: ).*$", rf"> \g<1>{line}", text, flags=re.MULTILINE))
            snapshot = build_snapshot(self.tmp, self.config())[0]
            self.assertEqual(rule_table.check(snapshot, self.config(), rule, "judgment:j-park", {}, TODAY)[2], "no_record", line)
            self.assertEqual(self.revisits(), [], line)

    def lost_detail(self, lang: str = "zh-CN") -> dict:
        view = json.loads(self.run_ros("today", lang=lang)[1])
        row, = [r for g in view["decision"] for r in g["items"] if r["rule_id"] == "revisit_when"]
        return row

    def test_a_pinned_revisit_record_that_is_lost_is_reported_once_and_never_as_a_change(self) -> None:
        self.park_with_revisit("beta")
        path, same = self.tmp / "01_knowledge/projects/data.md", self.DATA.format(status="Not released.", log="day one")
        self.assertEqual(self.revisits(), [])
        lose = {"删卡": path.unlink, "改节名": lambda: self.write("01_knowledge/projects/data.md", same.replace("## Status", "## Release")),
                "同名歧义": lambda: self.write("01_knowledge/projects/data.md", same + "\n## Status\n\nanother\n")}
        issue = ""
        for why, change in lose.items():
            with self.subTest(why):
                change()
                found = self.revisits()
                self.assertEqual(len(found), 1, why)
                issue = issue or found[0]
                self.assertEqual(found, [issue], "同一条判断始终是同一项")
                self.assertEqual(self.causes("revisit_when")[-1][2], "src", "是来源变了，不是上次漏了")
                row = self.lost_detail()
                self.assertIn("找不到了", row["summary"])
                self.assertIn("data.md#Status", row["details"][0])
                self.assertNotIn("你记录它的地方变了", row["details"][0])
                self.assertIn("cannot be found", self.lost_detail("en")["summary"])
                self.assertFalse(any(option["action"].startswith("ros admit") for option in row["options"]), "找不到的地址不能重新记版本")
                before = len(self.ledger().trajectory())
                self.boundary()
                self.assertEqual(len(self.ledger().trajectory()), before, "反复扫描不追加")
                self.write("01_knowledge/projects/data.md", same)
                self.assertEqual(self.revisits(), [], "同一版回来：解除")
        path.unlink()
        self.assertEqual(self.revisits(), [issue])
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Released on 12-20.", log="day one"))
        self.assertEqual(self.revisits(), [issue], "回来的是另一版：同一项转入正常重看")
        self.assertIn("你记录它的地方变了", self.lost_detail()["details"][0])

    def test_a_lost_revisit_record_leaves_history_and_a_cancelled_item_alone(self) -> None:
        self.park_with_revisit("beta")
        same = self.DATA.format(status="Not released.", log="day one").replace("## Status", "## Release")
        self.write("01_knowledge/projects/data.md", same)
        issue, = self.revisits()
        self.ros("decide", self.lost_detail()["short_id"], "cancel", "--reason", "no longer watched", answer="y")
        self.write("01_knowledge/projects/data.md", same.replace("day one", "day two"))
        self.assertEqual(self.revisits(), [], "取消后，卡里别处改动不再打开")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "cancelled")
        self.ros("admit", "--history", "j-park", answer="y")
        self.write("01_knowledge/projects/data.md", same.replace("## Release", "## Moved"))
        self.assertEqual(self.revisits(), [], "作历史的判断不再看")

    def test_pointing_a_lost_revisit_at_the_new_place_closes_it(self) -> None:
        self.park_with_revisit()
        self.write("01_knowledge/projects/data.md", self.DATA.format(status="Not released.", log="day one"))
        text = (self.tmp / "01_knowledge/projects/data.md").read_text(encoding="utf-8")
        (self.tmp / "01_knowledge/projects/data.md").unlink()
        self.write("01_knowledge/projects/moved.md", text)
        self.assertEqual(len(self.revisits()), 1)
        card = (self.tmp / self.CARD).read_text(encoding="utf-8")
        self.write(self.CARD, card.replace("projects/data.md#Status@", "projects/moved.md#Status@"))
        self.assertEqual(self.revisits(), [], "地址改对、版本没变：解除")
        self.assertIn("confirm_judgment_change", self.open_rules(self.boundary()), "改过的判断仍要她确认，不代签")

    # -- written dates (12-24): one rule for the day a 重看 field ends with and a card's review_date --
    def dated(self, today: date) -> list:
        view = self.ros("today", today=today)
        return [(g["commitment_id"], row) for g in view["decision"] for row in g["items"] if row["rule_id"] == "written_date"]

    def due_card(self, extra: str = "review_date: 2026-10-03\n", path: str = "06_active_context/lease.md") -> str:
        self.write(path, f"---\ntitle: Data licence\nupdated: 2020-01-01\n{extra}---\n# Data licence\n")
        return path

    def test_a_dated_revisit_is_proposed_from_that_day_and_not_before(self) -> None:
        day, before = date(2026, 10, 3), date(2026, 10, 2)
        self.write("draft.md", "> [!judgment] j-lease\n> 结论：Hold the field study\n> 依据：01_knowledge/projects/alpha.md\n"
                   "> 放弃的选项：Run it now\n> 重看：the data licence ends · 2026-10-03\n")
        self.ros("admit", self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.CARD)["candidates"][0])
        block = self.boundary().snapshot.judgments["j-lease"]
        self.assertEqual((block.revisit, block.revisit_date), (("the data licence ends", None), day), "日期不当成记录去钉")
        self.assertEqual(self.dated(before), [], "日子没到：什么都不发生")
        [(owner, row)] = self.dated(day)
        self.assertEqual((owner, row["judgment_id"]), ("", "j-lease"), "不属于任何承诺也进待判断")
        self.assertIn("the data licence ends", row["details"][0])
        issue = row["issue_id"]
        self.assertEqual([row[1:3] for row in self.causes("written_date")], [("opened", "time")], "到日子是时间造成的")
        self.assertEqual([r["issue_id"] for _, r in self.dated(date(2026, 10, 9))], [issue], "之后每天都是同一项")
        self.ros("admit", "--reconfirm", "j-lease", today=day, answer="y")
        self.assertEqual(len(self.dated(day)), 1, "重确认依据不顺带关掉到期的重看")
        self.ros("decide", row["short_id"], "defer", "--until", "2026-10-20", today=day, answer="y")
        self.assertEqual(self.dated(date(2026, 10, 19)), [], "她推到以后：先不列")
        self.assertEqual(len(self.dated(date(2026, 10, 20))), 1, "到了推后的日子再列")
        self.ros("decide", row["short_id"], "cancel", "--reason", "settled", today=date(2026, 10, 20), answer="y")
        self.assertEqual(self.dated(date(2026, 11, 20)), [], "她说不再提醒这个日期：不再打开")

    def test_a_card_reminds_only_on_the_date_written_on_it(self) -> None:
        day = date(2026, 10, 3)
        path = self.due_card(extra="")
        self.assertEqual(self.dated(day), [], "多年没更新，没写日期：不提醒")
        self.due_card()
        self.assertEqual(self.dated(date(2026, 10, 2)), [])
        [(owner, row)] = self.dated(day)
        self.assertEqual((owner, path in row["summary"], "Data licence" in row["summary"]), ("", True, False), "只给路径，不带出标题")
        self.assertIn(path, self.run_ros("today", today=day, json_out=False)[1], "默认的 today 就看得到")
        closing = {"换成以后的日期": lambda: self.due_card("review_date: 2027-01-01\n"),
                   "标成完成": lambda: self.due_card("review_date: 2026-10-03\nstatus: completed\n"),
                   "挪去归档": lambda: (self.tmp / path).unlink()}
        for why, close in closing.items():
            self.due_card()
            [(_, row)] = self.dated(day)
            close()
            self.assertEqual(self.dated(day), [], why)
            self.assertEqual(self.boundary(day).states["issues"][row["issue_id"]]["status"], "resolved", why)
        self.due_card()
        [(_, row)] = self.dated(day)
        self.due_card(extra="")
        state = self.boundary(day).states["issues"][row["issue_id"]]
        self.assertEqual(state["status"], "open", "只删掉日期不算看过：留着等处理")

    def test_a_due_card_is_listed_under_its_commitment_even_a_closed_one(self) -> None:
        day = date(2026, 10, 3)
        self.due_card("review_date: 2026-10-03\ncommitment: beta\n")
        self.assertEqual([owner for owner, _ in self.dated(day)], ["beta"])
        path = self.tmp / self.config()["portfolio"]
        text = path.read_text(encoding="utf-8")
        at = text.index("- id: beta\n")
        path.write_text(text[:at] + text[at:].replace("- state: waiting", "- state: closed", 1), encoding="utf-8")
        self.assertEqual([owner for owner, _ in self.dated(day)], ["beta"], "承诺关了，写明的日子照样提醒")

    def test_a_dated_revisit_without_a_rejected_option_or_a_known_commitment_still_reminds(self) -> None:
        self.write("06_active_context/note.md", "---\ntitle: Note\n---\n# Note\n\n> [!judgment] j-bare\n> 结论：Hold it\n"
                   "> 依据：01_knowledge/projects/alpha.md\n> 承诺：renamed-away\n> 重看：2026-10-03\n")
        self.due_card("review_date: 2026-10-03\ncommitment: renamed-away\n")
        self.assertEqual([owner for owner, _ in self.dated(date(2026, 10, 3))], ["", ""])

    def test_a_revisit_day_that_cannot_be_read_is_reported(self) -> None:
        card = "---\ntitle: Note\n---\n# Note\n\n> [!judgment] j-odd\n> 结论：Hold it\n> 依据：01_knowledge/projects/alpha.md\n> 重看：{}\n"
        for value, odd in (("licence ends · 2026-10-03。", True), ("licence ends · 2026/10/03", True), ("licence ends，2026-10-03", True),
                           ("licence ends · 2026年10月3日", True), ("licence ends · 2026-10-03", False),
                           ("protocol final · 06_active_context/plan-2026-10-03.md#Protocol", False)):
            self.write("06_active_context/note.md", card.format(value))
            self.assertEqual(any("j-odd revisit" in row for row in self.boundary().problems), odd, value)

    def test_a_review_date_that_cannot_be_read_is_reported(self) -> None:
        self.due_card("review_date: after feedback\n")
        problems = self.boundary().problems
        self.assertTrue(any("lease.md: review_date" in row for row in problems), problems)
        self.assertEqual(self.dated(date(2030, 1, 1)), [])

    def on_commitments(self, *blocks: tuple) -> None:
        """Judgments resting on commitments, each (id, basis line), confirmed at the terminal."""
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n" + "".join(
            f"\n> [!judgment] {jid}\n> 结论：{jid} holds\n> 依据：{basis}\n> 承诺：alpha\n" for jid, basis in blocks))
        for jid, _ in blocks:
            self.ros("admit", "--confirm", jid, answer="y")

    def rechecks(self) -> list:
        result = self.boundary()
        return sorted(result.requirements[i]["binding"] for i in self.open_rules(result).get("basis_recheck", []))

    def test_a_fact_writeback_does_not_unpin_a_judgment_on_its_commitment(self) -> None:
        """R9 B2: a basis on a commitment pins its judgment-class content; current_stage, next_step, last_verified
        and the other fact-class fields of the write-class contract are written back without unpinning it."""
        from researchos_adapters.markdown_repo import FACT_FIELDS
        contract = json.loads((ROOT / "09_templates/data_contracts/researchos-write-class-v1.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(FACT_FIELDS), sorted(contract["fact"]["commitment_fields"]), "与写入分类契约的事实字段一致")
        self.on_commitments(("j-on-alpha", f"commitment:alpha@{self.boundary().snapshot.resolve('commitment:alpha')[1][:8]}"))
        self.assertEqual(self.rechecks(), [])
        facts = PORTFOLIO.replace("- next_step: Run the occlusion comparison", "- next_step: Write it up\n- current_stage: drafting") \
            .replace("- last_verified: 2026-09-18", "- last_verified: 2026-09-20").replace("- deadline: 2026-09-22", "- deadline: 2026-09-29")
        self.write("06_active_context/research-portfolio.md", facts)
        self.assertEqual(self.rechecks(), [], "事实字段写回：引用它的判断不失钉")
        self.write("06_active_context/research-portfolio.md", facts.replace("- priority: P0", "- priority: P1"))
        self.assertEqual(self.rechecks(), ["judgment:j-on-alpha"], "判断类字段变了：照常复核")

    def test_recheck_reads_a_commitment_pin_taken_before_fact_fields_left_the_basis(self) -> None:
        """A pin taken under the old version (fact fields included) is still found in Git, and shown as a basis
        reads the commitment now: the diff carries the judgment-class change, not the fact writeback."""
        for argv in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
            subprocess.run(["git", "-C", str(self.tmp), *argv], check=True, capture_output=True)
        self.on_commitments(("j-legacy", f"commitment:alpha@{self.boundary().snapshot.commitments['alpha'].version[:8]}"))
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("- priority: P0", "- priority: P1")
                   .replace("- next_step: Run the occlusion comparison", "- next_step: Write it up"))
        group = next(g for g in self.ros("recheck")["groups"] if g["source"] == "commitment:alpha")
        self.assertEqual((group["diff_from"], group["changed_lines"]), ("git", ["-- priority: P0", "+- priority: P1"]))

    @unittest.skipUnless((ROOT / "scripts/migrate_commitment_pins.py").is_file(), "private one-off migration")
    def test_the_commitment_pin_migration_moves_only_pins_taken_on_the_current_content(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import migrate_commitment_pins as migrate
        legacy = {cid: c.version[:8] for cid, c in self.boundary().snapshot.commitments.items()}
        card = f"01_knowledge/projects/alpha.md@{self.boundary().snapshot.resolve('01_knowledge/projects/alpha.md')[1][:8]}"
        self.on_commitments(("j-current", f"{card} · commitment:alpha@{legacy['alpha']}"),
                            ("j-changed", "commitment:beta@deadbeef"))
        self.assertEqual(self.rechecks(), ["judgment:j-changed", "judgment:j-current"], "换算法后旧钉位全部失配：必须迁移")
        path, ledger = self.tmp / "01_knowledge/papers/j.md", self.ledger()
        text, rows = path.read_text(encoding="utf-8"), len(ledger.trajectory())
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(migrate.main(["--root", str(self.tmp)]), 0)
        line = text.splitlines().index(f"> 依据：{card} · commitment:alpha@{legacy['alpha']}") + 1
        self.assertIn(f"01_knowledge/papers/j.md:{line}: > 依据：{card} · commitment:alpha@{legacy['alpha']}", out.getvalue())
        self.assertIn("left 01_knowledge/papers/j.md", out.getvalue())
        self.assertIn("would move the pins of 1 judgment(s) in 1 file(s); 1 pin(s) left for recheck", out.getvalue())
        self.assertEqual((path.read_text(encoding="utf-8"), len(ledger.trajectory())), (text, rows), "默认只列出，不写")
        with redirect_stdout(io.StringIO()):
            migrate.main(["--root", str(self.tmp), "--apply"])
        self.assertNotIn(legacy["alpha"], path.read_text(encoding="utf-8"))
        self.assertIn("commitment:beta@deadbeef", path.read_text(encoding="utf-8"), "钉住后内容已变的不动，留给复核")
        self.assertEqual(self.rechecks(), ["judgment:j-changed"])
        result = self.boundary()
        self.assertEqual([result.requirements[i]["binding"] for i in self.open_rules(result).get("confirm_judgment_change", [])], [],
                         "改钉后的块沿用旧块的确认，不变成待确认的判断改动")
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("- next_step: Run the occlusion comparison", "- next_step: Write"))
        self.assertEqual(self.rechecks(), ["judgment:j-changed"], "迁移后事实写回不再解钉")
        with redirect_stdout(out := io.StringIO()):
            migrate.main(["--root", str(self.tmp)])
        self.assertIn("would move the pins of 0 judgment(s)", out.getvalue(), "重跑无事可做")

    def test_section_pin_ignores_edits_elsewhere_in_the_card(self) -> None:
        self.write("01_knowledge/projects/alpha.md", self.SECTIONED.format(log="day one"))
        self.confirmed_judgment("j-scope", "01_knowledge/projects/alpha.md#Scope")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()))
        self.write("01_knowledge/projects/alpha.md", self.SECTIONED.format(log="day two"))
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()), "只改了别的节，按节绑定的判断不重开")
        self.write("01_knowledge/projects/alpha.md", self.SECTIONED.format(log="day two").replace("Occlusion only.", "All conditions."))
        self.assertIn("basis_recheck", self.open_rules(self.boundary()), "所绑的那一节变了才重开")
        self.assertEqual(self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md#No such heading"), ("", ""))

    def test_recheck_shows_what_changed_since_the_kept_text(self) -> None:
        self.confirmed_judgment("j-alpha-scope", "01_knowledge/projects/alpha.md")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        view = self.ros("recheck")
        self.assertEqual(view["judgments"], 1)
        group = view["groups"][0]
        self.assertEqual((group["source"], group["diff_from"]), ("01_knowledge/projects/alpha.md", "kept"))
        self.assertIn("-Evidence v1", group["changed_lines"])
        self.assertIn("+Evidence v2", group["changed_lines"])
        self.assertEqual(self.ros("today")["basis_groups"], {"groups": 1, "judgments": 1})
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.ros("decide", issue[:10], "cancel", "--reason", "kept as history", answer="y")
        self.assertEqual(self.ros("recheck")["judgments"], 0, "撤掉复核的判断只作历史，不再列出")
        self.assertEqual(self.ros("today")["basis_groups"], {"groups": 0, "judgments": 0})

    # comparison sheets: what the two sides really ran with
    def sheet(self, sides: str, changes: str = "`method`", english: bool = False) -> str:
        row, line, name = ("What alone changes", "Sides: ", "Comparison: lost targets") if english else ("只换什么", "两边：", "对照单：跟丢次数")
        self.write("01_knowledge/projects/track.md", f"---\ntitle: Track\n---\n# Track\n\n## {name}\n\n| 行 | 写什么 |\n| --- | --- |\n"
                   f"| {row} | {changes} |\n\n" + (f"{line}{sides}\n" if sides else "") + "\n## Later\n\n两边：A `no.json`；B `no.json`\n")
        return f"01_knowledge/projects/track.md#{name}"

    def runs(self, **settings) -> None:
        for name, value in settings.items():
            self.write(f"runs/{name}.json", json.dumps({"method": name[0], "data": {"split": "v2"}, "batch": 8, "lr": 0.1, **value}))

    def test_a_comparison_reports_the_batch_size_nobody_wrote_down(self) -> None:
        self.runs(a={}, b={"batch": 4}, a2={}, b2={"batch": 4})
        found = self.ros("recheck", self.sheet("A `runs/a.json`；B `runs/b.json`"))
        self.assertEqual((found["named"], found["unnamed"], found["mixed"]), (["method"], ["batch"], []))
        self.assertEqual(found["differences"]["batch"], [["8"], ["4"]])
        # the real case: one result in two runs, the first images at 8 and the rest at 4
        self.runs(b={}, b2={"method": "b", "batch": 4})
        ref = self.sheet("A `runs/a.json`；B `runs/b.json` `runs/b2.json`")
        self.assertEqual(self.ros("recheck", ref)["mixed"], ["batch"])
        text = self.run_ros("recheck", ref, json_out=False, lang="zh-CN")[1]
        self.assertIn("同一边的几次运行不一样：batch (8／8+4)", text)
        named = self.ros("recheck", self.sheet("A `runs/a.json`；B `runs/b.json` `runs/b2.json`", "`method`，`batch`"))
        self.assertEqual(named["mixed"], ["batch"], "有一段和另一边跑得一样，写在单子上也不算")
        self.runs(b={"slice": "0:172"}, b2={"method": "b", "slice": "172:341"})
        sides = "A `runs/a.json`；B `runs/b.json` `runs/b2.json`"
        self.assertEqual(self.ros("recheck", self.sheet(sides))["mixed"], ["slice"])
        self.assertEqual(self.ros("recheck", self.sheet(sides, "`method`；分两段跑 `slice`"))["mixed"], [], "写明分段跑，就不再报")

    def test_a_fair_comparison_reports_nothing_beyond_the_sheet(self) -> None:
        self.runs(a={}, b={"lr": 0.10}, c={}, a1={"seed": 1}, a2={"seed": 2}, b1={"seed": 1}, b2={"seed": 2})
        found = self.ros("recheck", self.sheet("A `runs/a.json`；B `runs/b.json`；C `runs/c.json`"))
        self.assertEqual([found[k] for k in ("named", "unnamed", "mixed", "unchanged", "moved")], [["method"], [], [], [], []])
        self.assertEqual(found["differences"]["method"], [['"a"'], ['"b"'], ['"c"']], "多个取值逐个列出")
        seeds = self.ros("recheck", self.sheet("A `runs/a1.json` `runs/a2.json`；B `runs/b1.json` `runs/b2.json`", "`method`；种子 `seed`"))
        self.assertEqual((seeds["named"], seeds["mixed"]), (["method", "seed"], []), "两边用同一组种子，写了就不再报")

    def test_a_comparison_whose_settings_cannot_be_read_is_not_a_pass(self) -> None:
        self.runs(a={}, b={})
        self.write("runs/list.json", "[1]")
        for sides in ("A `runs/a.json`；B `runs/gone.json`", "A `runs/a.json`；B `runs/list.json`", "A `runs/a.json`", ""):
            found = self.ros("recheck", self.sheet(sides))
            self.assertEqual(found["status"], "not_comparable", sides)
            self.assertIn("比不了", self.run_ros("recheck", self.sheet(sides), json_out=False, lang="zh-CN")[1])
        self.assertIn("track.md#nothing", self.refusal("recheck", "01_knowledge/projects/track.md#nothing"))
        self.assertIn("commitment:alpha", self.refusal("recheck", "commitment:alpha"))

    def test_a_comparison_says_when_the_change_did_not_happen_or_a_file_moved_on(self) -> None:
        self.runs(a={"method": "same"}, b={"method": "same", "data": {"split": "v3"}})
        ref = self.sheet("A `runs/a.json`; B `runs/b.json`", english=True)
        code, text, _ = self.run_ros("recheck", ref, json_out=False, lang="en")
        self.assertIn("The sheet says it changes, the settings show no difference: method", text)
        self.assertIn('Not on the sheet: data.split ("v2" / "v3")', text)
        pinned = text.split("Sides: ")[1].strip()
        ref = self.sheet(pinned, "`method`, `data`", english=True)
        self.assertNotIn("replace that line", self.run_ros("recheck", ref, json_out=False, lang="en")[1])
        self.assertEqual((self.ros("recheck", ref)["moved"], self.ros("recheck", ref)["unnamed"]), ([], []))
        self.runs(b={})
        self.assertEqual(len(self.ros("recheck", ref)["moved"]), 1)
        self.assertIn("replace that line", self.run_ros("recheck", ref, json_out=False, lang="en")[1])

    def test_recheck_lists_active_research_first_and_folds_the_rest(self) -> None:
        def judge(name: str, basis: str, owner: str = "") -> None:
            pin = self.boundary().snapshot.resolve(basis)[1][:8]
            self.write(f"01_knowledge/papers/{name}.md", f"---\ntitle: {name}\n---\n# {name}\n\n> [!judgment] {name}\n> 结论：Keep {name}\n"
                       f"> 依据：{basis}@{pin}\n" + (f"> 承诺：{owner}\n" if owner else "") + "> 确认：2026-09-19\n")
            self.ros("admit", "--confirm", name, answer="y")
        for name in ("own", "view"):
            self.write(f"01_knowledge/projects/{name}.md", f"---\ntitle: {name}\n---\n# {name}\nv1\n")
        judge("j-view", "01_knowledge/projects/view.md")
        judge("j-paused", "01_knowledge/projects/view.md", "gamma")
        for name in ("own", "view"):
            self.write(f"01_knowledge/projects/{name}.md", f"---\ntitle: {name}\n---\n# {name}\nv2\n")
        alone = self.ros("recheck")
        self.assertEqual((alone["not_listed"], len(alone["groups"])), ([], 1), "没有在推进的可排前面时，不收起")
        judge("j-rests", "01_knowledge/projects/alpha.md")
        judge("j-own", "01_knowledge/projects/own.md", "alpha")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nv2\n")
        self.write("01_knowledge/projects/own.md", "---\ntitle: own\n---\n# own\nv3\nand\nmany\nmore\nlines\n")
        view = self.ros("recheck")
        self.assertEqual([g["judgments"][0]["id"] for g in view["groups"]], ["j-own", "j-rests"])
        self.assertEqual((view["not_listed"], view["judgments"]), (["j-paused", "j-view"], 4), "总数不变，一条都没关")
        self.assertIn("ros recheck --all", self.run_ros("recheck", json_out=False)[1])
        self.assertEqual((len(self.ros("recheck", "--all")["groups"]), self.ros("recheck", "--all")["not_listed"]), (3, []))

    def test_reconfirm_by_source_leaves_judgments_with_another_changed_basis(self) -> None:
        self.confirmed_judgment("j-one", "01_knowledge/projects/alpha.md")
        self.confirmed_judgment("j-two", "01_knowledge/projects/alpha.md · 01_knowledge/projects/beta.md")
        self.confirmed_judgment("j-three", "01_knowledge/projects/alpha.md")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\nchanged\n")
        done = self.ros("admit", "--reconfirm-source", "01_knowledge/projects/alpha.md", "--except", "j-three", answer="y")
        self.assertEqual(done["reconfirmed"], ["j-one"])
        self.assertEqual(sorted(done["skipped"]), ["j-three", "j-two"], "另一依据也变了的、被排除的都不动")
        left = {group["source"]: [j["id"] for j in group["judgments"]] for group in self.ros("recheck")["groups"]}
        self.assertEqual(sorted(left["01_knowledge/projects/alpha.md"]), ["j-three", "j-two"])
        self.assertNotIn("j-one", [i for ids in left.values() for i in ids])
        both = self.ros("admit", "--reconfirm-source", "01_knowledge/projects/alpha.md,01_knowledge/projects/beta.md",
                        "--except", "j-three", answer="y")
        self.assertEqual(both["reconfirmed"], ["j-two"], "两个变了的来源都列上，才一起确认")
        self.assertEqual(both["skipped"], ["j-three"])

    # -- four source changes (R5 acceptance, 12-13): what the kernel does and does not claim --------
    def recheck_ids(self) -> dict:
        return {group["source"]: sorted(j["id"] for j in group["judgments"]) for group in self.ros("recheck")["groups"]}

    def test_a_changed_source_touches_only_its_own_judgments_and_keeps_one_recheck(self) -> None:
        self.confirmed_judgment("j-on-s", "01_knowledge/projects/alpha.md")
        self.confirmed_judgment("j-on-t", "01_knowledge/projects/beta.md")
        # An effect reversal and a layout-only edit look the same to the kernel: the recorded version moved.
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2: effect reversed\n")
        first = self.open_rules(self.boundary())["basis_recheck"]
        self.assertEqual(self.recheck_ids(), {"01_knowledge/projects/alpha.md": ["j-on-s"]}, "引用另一来源的判断不被碰到")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\n\nEvidence v2: effect reversed\n")
        self.assertEqual(self.open_rules(self.boundary())["basis_recheck"], first, "同一来源再改，还是同一条复核")
        self.assertIn("> 结论：Keep j-on-s", (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8"),
                      "系统不替研究者改写或撤回判断")

    def test_a_deleted_basis_file_keeps_the_recheck_open_and_the_judgment_unchanged(self) -> None:
        self.confirmed_judgment("j-gone", "01_knowledge/projects/alpha.md")
        before = (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8")
        (self.tmp / "01_knowledge/projects/alpha.md").unlink()
        opened = self.boundary()
        self.assertIn("basis_recheck", self.open_rules(opened), "依据读不到不算通过")
        self.assertIn("basis_recheck", self.open_rules(self.boundary(today=TODAY + timedelta(days=30))), "过了时间也不自动关闭")
        self.assertEqual((self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8"), before, "判断原样保留，不被判错")

    def test_an_unregistered_new_paper_raises_no_recheck(self) -> None:
        self.confirmed_judgment("j-keep", "01_knowledge/projects/alpha.md")
        self.write("01_knowledge/papers/new-paper.md", "---\ntitle: A new paper on the same topic\n---\n# New paper\nContradicts alpha.\n")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()), "没被任何判断引用的新文件不触发复核")
        self.assertEqual(self.recheck_ids(), {})

    def test_review_card_lists_changes_and_runs_ticked_items_after_one_answer(self) -> None:
        self.confirmed_judgment("j-keep", "01_knowledge/projects/alpha.md")
        self.confirmed_judgment("j-old", "01_knowledge/projects/beta.md")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v1\n\n")
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\nrewritten\n")
        card = self.tmp / "card.md"
        self.run_ros("recheck", "--card", str(card), lang="zh-CN")  # card words checked in Chinese in both editions
        text = card.read_text(encoding="utf-8")
        self.assertIn("- [x] 重新确认 `j-keep`", text, "只差空行的预先勾上")
        self.assertIn("- [ ] 重新确认 `j-old`", text, "内容变了的不预先勾")
        self.assertIn("+rewritten", text, "卡上写明改了什么")
        card.write_text(text.replace("- [ ] 重新确认 `j-old`", "- [x] 作历史 `j-old`"), encoding="utf-8")
        self.assertIn("a review card runs only from your own terminal", self.refusal("admit", "--card", str(card)))
        self.run_ros("admit", "--card", str(card), answer="y", lang="zh-CN")  # a second question would read no answer and stop
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()), "一次回答：一条重新确认、一条作历史")
        self.assertIn("> 状态：历史（2026-09-20）", (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8"))
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\nrewritten again\n")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()), "定为历史的判断，依据再改也不重开")
        self.assertEqual(self.ros("recheck")["judgments"], 0)
        self.assertIn("ros admit --history", self.run_ros("admit", "--history", "j-keep", expect=1, json_out=False)[1],
                      "代理转述不能把判断定为历史")

    def test_public_recheck_names_the_one_judgment_reconfirm_and_refuses_the_card(self) -> None:
        self.confirmed_judgment("j-pub", "01_knowledge/projects/alpha.md")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        card = self.tmp / "card.md"
        self.run_ros("recheck", "--card", str(card), lang="en")
        self.assertIn("reconfirm `j-pub`: Keep j-pub", card.read_text(encoding="utf-8"), "an English card has no fullwidth colon")
        self.edit_config(runtime_scope="public_starter")
        text = self.run_ros("recheck", json_out=False, lang="en")[1]
        self.assertIn("ros admit --reconfirm <judgment id>", text)
        self.assertNotIn("--reconfirm-source", text, "the copy-only starter refuses reconfirm by source")
        self.assertNotIn("--card", self.run_ros("today", json_out=False, lang="en")[1], "today names no refused card")
        self.assertIn("copy-only", self.refusal("recheck", "--card", str(card)))
        self.assertIn("copy-only", self.refusal("admit", "--card", str(card), answer="y"),
                      "one answer would otherwise report items done while each paste text was hidden")

    def test_hj11_trigger_disappearance_is_not_a_check(self) -> None:
        """Soul §3：触发条件消失不是检查。要求只在声明的检查对其主体成立时关闭。"""
        # The judgment is renamed on the same basis: the finding disappears, but nothing was checked.
        issue = self.undecidable()
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "waiting",
                         "改名（同依据的判断还在）不关闭要求：证据裁不了，以有界问题交给研究者（仍是未关闭要求）")
        absent = [row for row in self.ledger().trajectory() if row["kind"] == "check"
                  and row["payload"]["binding"]["issue_id"] == issue]
        self.assertEqual([row["payload"]["result"] for row in absent], ["unknown"])
        self.assertEqual(absent[0]["payload"]["checked_state_ids"], ["judgment:j-alpha-scope"])
        self.boundary()
        again = [row for row in self.ledger().trajectory() if row["kind"] == "check"
                 and row["payload"]["binding"]["issue_id"] == issue]
        self.assertEqual(len(again), 1, "同一代次只登记一次，重跑不追加")
        self.ros("decide", issue[:10], "cancel", "--reason", "judgment withdrawn", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "cancelled", "由研究者裁定")

    def test_a_recheck_whose_judgment_is_gone_closes_unless_a_judgment_on_the_same_basis_remains(self) -> None:
        """R9 B2: removed outright, the judgment leaves nothing to re-check, so its recheck closes on a recorded
        check instead of waiting forever. A live judgment resting on every basis it was raised on (a rename, wherever
        it sits) keeps it a question; one resting on another basis, or kept only as history, does not."""
        issue = self.undecidable(renamed=False)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved", "判断不在了、也没有同依据的判断：关闭")
        check = [row["payload"] for row in self.ledger().trajectory() if row["kind"] == "check"
                 and row["payload"]["binding"]["issue_id"] == issue][-1]
        self.assertEqual((check["result"], check["checked_state_ids"]), ("met", ["judgment:j-alpha-scope"]), "关闭留有检查记录")
        self.assertEqual(self.asks_for(issue), [], "不再提问")
        self.tearDown(), self.setUp()
        issue = self.undecidable(renamed=False)
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n\n> [!judgment] j-other\n> 结论：y\n"
                   "> 依据：01_knowledge/projects/beta.md · 01_knowledge/projects/alpha.md\n> 状态：历史\n\n"
                   "> [!judgment] j-beta\n> 结论：z\n> 依据：01_knowledge/projects/beta.md\n")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved", "历史判断、别的依据：都不算改名")
        self.tearDown(), self.setUp()
        issue = self.undecidable(renamed=False)
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n\n> [!judgment] j-moved\n> 结论：y\n"
                   "> 依据：01_knowledge/projects/beta.md · 01_knowledge/projects/alpha.md\n")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting", "另一张卡上的判断仍压在同一依据上：可能是改名，交给研究者")
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved", "已在等她回答的一项，依据上再没有判断时也关闭")
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "withdrawn"], "撤回问题，不留悬空")

    def test_hj6_undecidable_unknown_is_asked_once_and_waits_outside_open_work(self) -> None:
        issue = self.undecidable()
        view = self.ros("today")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting",
                         "交给研究者：仍是未关闭要求，等待而非待办")
        self.assertEqual([(a["state"], a["options"]) for a in self.asks_for(issue)], [("asked", self.OPTIONS)],
                         "一个问题、有限选项；机械检查不提供「确立满足」（Soul §3）")
        question = next(q for q in view["questions"] if q["issue_id"] == issue)
        self.assertIn("subject_absent", question["why"])
        for _ in range(3):
            self.boundary()
        self.assertEqual(len(self.asks_for(issue)), 1, "同一依据版本只问一次")
        self.assertIn("after today", self.refusal("answer", question["short_id"], "defer", "--until", "2026-09-10"))
        self.assertIn("real date", self.refusal("answer", question["short_id"], "defer", "--until", "2026-02-30"))
        self.ros("answer", question["short_id"], "defer", "--until", "2026-09-25", answer="y")
        state = self.boundary().states["issues"][issue]
        self.assertEqual((state["status"], state["reopen_trigger"]), ("waiting", "date:2026-09-25"))
        self.assertIn(issue, [row["issue_id"] for row in self.ros("today")["waiting_on_trigger"]], "等待项带触发可见")
        self.assertEqual(self.boundary(today=date(2026, 9, 25)).states["issues"][issue]["status"], "open",
                         "触发点到了才重开")
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "answered"], "回答后不再重问")
        descriptor = self.tmp / "config/extensions/rules/basis-recheck.json"
        data = json.loads(descriptor.read_text(encoding="utf-8"))
        data["version"] = "1.1.0"
        self.write("config/extensions/rules/basis-recheck.json", json.dumps(data))
        self.boundary(today=date(2026, 9, 25))
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "answered", "asked"], "检查改版才重问")

    def test_a_question_on_an_obsolete_basis_version_does_not_hold_work_when_the_ask_budget_is_spent(self) -> None:
        issue = self.undecidable()
        self.boundary()
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting")
        descriptor = self.tmp / "config/extensions/rules/basis-recheck.json"
        data = json.loads(descriptor.read_text(encoding="utf-8"))
        data["version"] = "1.1.0"
        self.write("config/extensions/rules/basis-recheck.json", json.dumps(data))
        spent = run_boundary(self.tmp, self.config(), snapshot_builder=build_snapshot, today=TODAY, ask_room=0)
        self.assertEqual(spent.states["issues"][issue]["status"], "open",
                         "the old question is no longer live (Definition 5.10), so the work is open, not held")
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "withdrawn"])

    def test_an_ownership_move_inside_an_unchanged_scope_is_attributed_to_scope(self) -> None:
        # D5 orders scope before src: a record that changed owner while the scope's roots and members
        # stayed the same is a scope change, even though its file changed too.
        from researchos_kernel.boundary import Attribution
        from researchos_kernel.scope import FrozenScope
        self.boundary()
        spec = self.ledger().read_cursor()["spec"]
        card = "01_knowledge/projects/alpha.md"
        self.assertEqual(spec["owners"][card], "01_knowledge/projects", "the frozen spec records each member's owner")
        frozen = FrozenScope(node=spec["scope_node"], members=frozenset(spec["members"]), cross=(), frozen_at="")
        common = dict(cold=False, snapshot=None, config={}, rules={}, derived={}, frozen=frozen, today=TODAY,
                      sources=dict(spec["sources"], **{card: "changed"}))
        moved = dict(spec["owners"], **{card: "01_knowledge/projects/alpha-family"})
        self.assertEqual(Attribution(spec, owners=moved, **common).coverage("r", {}, [card], {}), ("scope", "not_applicable"))
        self.assertEqual(Attribution(spec, owners=spec["owners"], **common).coverage("r", {}, [card], {}),
                         ("src", "not_applicable"), "the same owner with a changed file is still a source change")

    def test_each_answer_has_its_own_destination(self) -> None:
        issue = self.undecidable()
        question = self.question_of(issue)
        self.assertIn("not offered", self.refusal("answer", question["short_id"], "satisfied", "--reason", "fine"))
        self.assertIn("needs --reason", self.refusal("answer", question["short_id"], "cancel"))
        relayed = json.loads(self.run_ros("answer", question["short_id"], "narrow", expect=1)[1])
        self.assertEqual((relayed["permission_state"], relayed["applied"]), ("invoker_asserted", False), "转述的回答只记提议，不动事项")
        self.assertNotEqual(self.boundary().states["issues"][issue]["reopen_trigger"], "next_specification")
        answered = self.ros("answer", question["short_id"], "narrow", answer="y")
        self.assertEqual(answered["permission_state"], "researcher_decision", "回答如实记录是谁作的决定")
        state = self.boundary().states["issues"][issue]
        self.assertEqual((state["status"], state["reopen_trigger"]), ("waiting", "next_specification"))
        decision = next(r["payload"] for r in reversed(self.ledger().trajectory())
                        if r["kind"] == "decision" and r["payload"]["operation"] == "ask")
        self.assertEqual((decision["issue_id"], decision["detail"]["ask_id"]), (issue, question["ask_id"]),
                         "决定绑定到要求与问题")

    def test_a_question_is_neither_duplicated_nor_lost(self) -> None:
        issue = self.undecidable()
        first = self.question_of(issue)
        # The same code with different wording is the same question (class keys on the reason code).
        self.boundary()
        self.assertEqual(len([a for a in self.asks_for(issue) if a["state"] == "asked"]), 1)
        # Moving the requirement off its question some other way withdraws the question.
        self.ros("decide", issue[:10], "reopen")
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "withdrawn"], "不留悬空的问题")
        # Still undecidable, so it is asked again rather than left open without a question.
        self.boundary()
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "withdrawn", "asked"])
        self.assertEqual(self.question_of(issue)["ask_id"], first["ask_id"])

    def test_a_source_fixable_unknown_stays_open_work_instead_of_a_question(self) -> None:
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        issue = self.open_rules(self.boundary())["status_verify"][0]
        self.write("06_active_context/research-portfolio.md", text.replace("- last_verified: 2026-08-01",
                                                                          "- last_verified: unknown"))
        state = self.boundary().states["issues"][issue]
        self.assertEqual(state["status"], "open", "字段读不出是来源可修的问题，不是研究者才能裁的未知")
        self.assertEqual(self.asks_for(issue), [])

    def test_cc3_unknown_check_never_resolves_and_stays_apart_from_coverage_unknown(self) -> None:
        issue = self.undecidable()
        self.boundary()
        rows = [r["payload"] for r in self.ledger().trajectory() if r["kind"] == "check"
                and r["payload"]["binding"]["issue_id"] == issue]
        self.assertEqual([r["result"] for r in rows], ["unknown"], "未知不写成满足")
        self.assertNotEqual(self.boundary().states["issues"][issue]["status"], "resolved", "未知不关闭要求")
        question = next(q for q in self.ros("today")["questions"] if q["issue_id"] == issue)
        self.ros("answer", question["short_id"], "unsatisfied", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open", "确立不满足：回到待办，是真实工作")
        # Coverage unknown is a different kind: a disabled rule gives not_evaluated and asks nothing.
        descriptor = self.tmp / "config/extensions/rules/status-verify.json"
        data = json.loads(descriptor.read_text(encoding="utf-8"))
        data["enabled"] = False
        self.write("config/extensions/rules/status-verify.json", json.dumps(data))
        off = next(i for i, row in self.boundary().requirements.items() if row["binding"] == "rule:status-verify.json")
        self.ros("decide", off[:10], "confirm", answer="y")  # until then it keeps checking
        self.boundary()
        status = [r["payload"] for r in self.ledger().trajectory() if r["kind"] == "check"
                  and r["payload"]["requirement_id"] == "status_verify"]
        self.assertTrue(status and {r["result"] for r in status} == {"not_evaluated"}, "覆盖未知不写成证据未知")
        self.assertFalse(any(a["detail"].get("rule_id") == "status_verify" for a in
                             (r["payload"] for r in self.ledger().trajectory() if r["kind"] == "ask")), "覆盖未知不提问")

    def test_a_requirement_closes_on_its_declared_check_bound_to_the_current_version(self) -> None:
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.ros("admit", "--reconfirm", "j-alpha-scope", answer="y")
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "resolved")
        met = [row["payload"] for row in self.ledger().trajectory() if row["kind"] == "check"
               and row["payload"]["binding"]["issue_id"] == issue and row["payload"]["result"] == "met"]
        self.assertEqual(len(met), 1)
        self.assertIn("basis_versions_current", met[0]["basis"], "检查写明规则声明的检查")
        self.assertIn("pinned to its current version", met[0]["basis"], "并写明求值结果，而不只是名字")
        self.assertEqual(met[0]["checked_state_ids"], ["judgment:j-alpha-scope"])
        current = result.snapshot.judgments["j-alpha-scope"].block_hash
        row = next(row for row in self.ledger().trajectory() if row["kind"] == "check"
                   and row["payload"]["binding"]["issue_id"] == issue and row["payload"]["result"] == "met")
        self.assertEqual(row["evidence_ids"], [f"judgment:j-alpha-scope@{current}"], "证据是主体的当前版本")

    def test_a_finding_that_disappears_for_another_reason_does_not_pass_its_check(self) -> None:
        """复核反例：承诺停用、职责改变都会让提醒消失，但检查并没有成立。"""
        portfolio = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        issue, status = self.status_of("status_verify", "beta")
        self.assertEqual(status, "open")
        self.write("06_active_context/research-portfolio.md", portfolio.replace("- state: waiting", "- state: paused"))
        self.assertEqual(self.status_of("status_verify", "beta"), (issue, "open"), "停用不等于已核实")
        unmet = [row["payload"] for row in self.ledger().trajectory() if row["kind"] == "check"
                 and row["payload"]["binding"]["issue_id"] == issue and row["payload"]["result"] == "unmet"]
        self.assertEqual(len(unmet), 1)
        self.assertIn("beyond", unmet[0]["basis"])
        view = self.ros("today", "--all")
        self.assertIn(issue[:10], json.dumps(view), "未成立的要求仍然可见")
        self.boundary()
        again = [row for row in self.ledger().trajectory() if row["kind"] == "check"
                 and row["payload"]["binding"]["issue_id"] == issue and row["payload"]["result"] == "unmet"]
        self.assertEqual(len(again), 1, "重跑不追加")

        text = portfolio.replace("### Beta Survey\n\n- id: beta\n- responsibility: lead",
                                 "### Beta Survey\n\n- id: beta\n- responsibility: support")
        issue, status = self.status_of("missing_question", "beta")
        self.assertEqual(status, "open")
        self.write("06_active_context/research-portfolio.md", text)
        self.assertEqual(self.status_of("missing_question", "beta"), (issue, "open"), "改职责不等于写了问题")

    def test_coverage_requirements_are_stable_across_replays(self) -> None:
        descriptor = json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))
        descriptor.update(id="future_rule", trigger={"when": "future_condition"})  # no evaluator in this kernel
        self.write("config/extensions/rules/future-rule.json", json.dumps(descriptor))
        self.boundary()
        counts = []
        for _ in range(3):
            self.boundary()
            counts.append(len(self.ledger().trajectory()))
        self.assertEqual(counts[0], counts[-1], "未变的来源上重跑不追加任何记录")
        coverage = [state["status"] for issue, state in self.boundary().states["issues"].items()
                    if self.boundary().requirements.get(issue, {}).get("binding") == "coverage:future_rule"]
        self.assertEqual(coverage, ["open"], "不可执行的规则留下的覆盖未知不被关闭")

    def test_a_b_a_reopens_and_generation_advances_on_new_read_set(self) -> None:
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        original = (self.tmp / "01_knowledge/projects/alpha.md").read_text(encoding="utf-8")
        self.write("01_knowledge/projects/alpha.md", original + "B\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.write("01_knowledge/projects/alpha.md", original)          # back to A: condition gone
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "resolved")
        self.write("01_knowledge/projects/alpha.md", original + "B\n")   # B again: reopened
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "open")
        self.assertEqual(result.states["issues"][issue]["generation"], 2)
        self.write("01_knowledge/projects/alpha.md", original + "C\n")   # new read set while open
        self.assertEqual(self.boundary().states["issues"][issue]["generation"], 3)

    def test_unadmitted_judgment_is_detected_without_rollback_and_confirm_closes_it(self) -> None:
        self.add_alpha_judgment()
        self.assertIn("confirm_judgment_change", self.open_rules(self.boundary()))
        self.assertTrue((self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8").count("[!judgment]"))
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.assertNotIn("confirm_judgment_change", self.open_rules(self.boundary()))
        text = (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8")
        self.write("01_knowledge/papers/j.md", text.replace("Do not extend", "Extend"))
        self.assertIn("confirm_judgment_change", self.open_rules(self.boundary()), "an edited block needs confirmation again")

    def test_propose_and_admit_writes_block_into_commitment_without_changing_its_version(self) -> None:
        version_before = self.boundary().snapshot.commitments["alpha"].version
        draft = self.tmp / "draft.md"
        draft.write_text("> [!judgment] j-alpha-next\n> 结论：Occlusion first\n> 依据：alpha-project · commitment:alpha\n"
                         "> 放弃的选项：Scale data\n", encoding="utf-8")
        candidate = self.ros("propose", "judgment", "--file", str(draft), "--target", "commitment:alpha")["candidates"][0]
        landed = self.ros("admit", candidate)
        self.assertEqual(landed["path"], "06_active_context/research-portfolio.md")
        result = self.boundary()
        judgment = result.snapshot.judgments["j-alpha-next"]
        self.assertEqual(result.snapshot.commitment_for_judgment(judgment), "alpha")
        self.assertTrue(all(b.version for b in judgment.basis), "basis is pinned on admission")
        self.assertEqual(result.snapshot.commitments["alpha"].version, version_before)
        self.assertIn("j-alpha-next", result.snapshot.commitments["alpha"].judgment_ids())
        rules = self.open_rules(result)
        self.assertNotIn("confirm_judgment_change", rules)
        self.assertNotIn("basis_recheck", rules)
        self.assertIn("already admitted", self.refusal("admit", candidate))

    # rule revision (HJ-5 / HJ-5b / CA-8) --------------------------------------------------------------
    def test_hj5b_rule_revision_records_its_provenance_or_is_refused(self) -> None:
        session = self.ros("today")["session_id"]
        revised = dict(self.status_descriptor(), version="1.1.0")
        self.assertIn("counterevidence", self.refusal("propose", "rule", "--file", self.revision_file(
            revised, session, counterevidence=None)), "缺反例记录不成立")
        self.assertIn("sessions recorded here", self.refusal("propose", "rule", "--file", self.revision_file(
            revised, "session-that-never-was")), "来源 episode 必须真实存在")
        self.assertIn("raise the version", self.refusal("propose", "rule", "--file", self.revision_file(
            dict(revised, version="1.0.0"), session)))
        self.assertIn("rollback_target", self.refusal("propose", "rule", "--file", self.revision_file(
            revised, session, rollback_target="status_verify@0.9.0")))
        cid = self.ros("propose", "rule", "--file", self.revision_file(revised, session))["candidates"][0]
        record = self.ledger().candidates()[cid]["payload"]["revision"]
        self.assertEqual((record["source_episodes"], record["rollback_target"], record["authority"]),
                         ([session], "status_verify@1.0.0", "candidate_only"))
        self.assertEqual(self.status_descriptor()["version"], "1.0.0", "提议不改规则")
        self.assertIn("researcher's terminal", self.refusal("admit", cid), "规则修订只在研究者终端准入，Agent 只能提议")
        done = self.ros("admit", cid, answer="y")
        self.assertEqual((self.status_descriptor()["version"], done["applies_from"]), ("1.1.0", "next_session"))
        effect = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "effect"][-1]
        version = effect["detail"]["rule_version"]
        self.assertEqual((version["supersedes"], version["review_date"][:10]), (["status_verify@1.0.0"], "2026-12-01"))
        self.assertTrue(version["human_disposition_ref"])
        self.assertIn("already admitted", self.refusal("admit", cid))

    def test_ca8_a_revision_does_not_judge_its_own_adoption_or_this_session(self) -> None:
        session = self.ros("today")["session_id"]
        stale = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), session))["candidates"][0]
        self.write("config/extensions/rules/status-verify.json",
                   json.dumps(dict(self.status_descriptor(), summary_en="edited by hand meanwhile")))
        self.assertIn("changed since this revision was proposed", self.refusal("admit", stale, answer="y"),
                      "候选只能修订它提议时的那一版")
        # A new rule adopted mid-session: its work belongs to the next session, not this one's Out.
        strict = dict(self.status_descriptor(), id="verify_strict", version="1.0.0")
        cid = self.ros("propose", "rule", "--file", self.revision_file(strict, session))["candidates"][0]
        self.ros("admit", cid, answer="y")
        checks = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "check"
                  and r["payload"].get("requirement_id") == "rule_revision_admission"]
        self.assertEqual(len(checks), 1)
        self.assertIn("candidate's own checks were not evaluated", checks[0]["basis"])
        self.boundary()  # the new rule now runs and registers its work
        closed = self.ros("close")
        later = [row["issue_id"] for row in closed["completion"]["next_episode"]]
        self.assertTrue(later, "本次会话开始后才生效的规则，其要求属于下一次")
        self.assertNotIn(later[0], [row["issue_id"] for row in closed["completion"]["unfinished"]])

    def test_p5_work_open_at_start_stays_counted_whatever_happens_to_its_rule(self) -> None:
        session = self.ros("today")["session_id"]
        before = {row["issue_id"] for row in self.ros("today")["completion"]["unfinished"]}
        disabled = dict(self.status_descriptor(), version="1.1.0", enabled=False)
        cid = self.ros("propose", "rule", "--file", self.revision_file(disabled, session))["candidates"][0]
        self.ros("admit", cid, answer="y")
        closed = self.ros("close")
        self.assertEqual({row["issue_id"] for row in closed["completion"]["unfinished"]}, before,
                         "开始时就开着的要求始终属于本次，规则被停用也不让它消失")
        self.assertEqual(closed["completion"]["next_episode"], [])
        from researchos_kernel.boundary import completion
        from researchos_kernel.scope import FrozenScope
        states = {"x": {"status": "open", "generation": 1, "rule_version": "9", "summary": ""}}
        report = completion(states, {"x": {"rule_id": "r", "binding": "a.md"}},
                            FrozenScope(node="/", members=frozenset({"a.md"})), today=TODAY,
                            frozen_rules={}, open_at_start={})
        self.assertEqual([r["issue_id"] for r in report["unfinished"]], ["x"], "开始时规则集读不出：不挪任何工作")
        refreshed = {"x": {"status": "open", "generation": 2, "rule_version": "1.1.0", "summary": ""}}
        report = completion(refreshed, {"x": {"rule_id": "r", "binding": "a.md"}},
                            FrozenScope(node="/", members=frozenset({"a.md"})), today=TODAY,
                            frozen_rules={"r": "1.0.0"}, open_at_start={"x": 1})
        self.assertEqual([r["issue_id"] for r in report["unfinished"]], ["x"], "开始时开着的，被新版本刷新也仍属本次")

    def test_rule_admission_is_undone_when_it_cannot_be_recorded_and_files_are_not_taken(self) -> None:
        from unittest import mock
        session = self.ros("today")["session_id"]
        cid = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), session))["candidates"][0]
        original = self.status_descriptor()

        def broken(*args, **kwargs):
            raise OSError("disk full")
        from researchos_kernel.ledger import Ledger
        with mock.patch.object(Ledger, "effect", broken):
            self.assertIn("rolled back", self.refusal("admit", cid, answer="y"))
        self.assertEqual(self.status_descriptor(), original, "记不下来就撤回，规则文件回到原样")
        rows = self.ledger().trajectory()
        self.assertTrue(any(r.get("kind") == "attempt" and r["payload"]["status"] == "failed"
                            and r["payload"]["detail"].get("transaction_id") for r in rows),
                        "账上记下这次修订失败，而不是停在「已写入」")
        self.assertFalse(any(c.get("change") == "rule_revised" for r in rows if r.get("kind") == "effect"
                             for c in r["payload"]["changes"]))
        self.assertIn("below 1000", self.refusal("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1000.0"), session)))
        self.write("config/extensions/rules/foo-bar.json", json.dumps(dict(self.status_descriptor(), id="foobar")))
        self.assertIn("declares another rule", self.refusal("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), id="foo_bar"), session)), "新规则不能占用另一条规则的文件")

    def test_judgment_and_closure_admissions_are_undone_and_journaled_when_they_cannot_be_recorded(self) -> None:
        from unittest import mock

        def broken(*args, **kwargs):
            raise OSError("disk full")
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id="unrecorded", pin=pin))
        judgment = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                            "--target", "commitment:alpha")["candidates"][0]
        self.write(self.EPISODE, self.EPISODE_TEXT)
        closure = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "round ended")["candidates"][0]
        for candidate, path in ((judgment, "06_active_context/research-portfolio.md"), (closure, self.EPISODE)):
            with self.subTest(path=path):
                before = (self.tmp / path).read_bytes()
                with mock.patch.object(ros, "_record_candidate_state", broken):
                    self.assertIn("could not be recorded (disk full)", self.refusal("admit", candidate, answer="y"))
                self.assertEqual((self.tmp / path).read_bytes(), before, "记不下来就撤回，文件回到原样")
                rows = self.ledger().trajectory()
                failed = [r["payload"]["detail"]["transaction_id"] for r in rows
                          if r.get("kind") == "attempt" and r["payload"]["status"] == "failed"]
                undone = [r["payload"]["detail"]["transaction_id"] for r in rows if r.get("kind") == "effect"
                          and r["payload"]["changes"][0]["change"] == "writeback_rolled_back"]
                self.assertTrue(failed and failed[-1] in undone, "回滚记入账本：失败的尝试加回滚效果")
        self.assertNotIn("j-unrecorded", self.ledger().derive_states()["admitted_judgments"],
                         "已回滚的写入不算准入，同一块粘回来也要确认")
        self.assertTrue(all(row["revoked"] for row in self.ledger().closure_receipts().values()), "回执随回滚作废")
        self.assertNotIn(self.EPISODE, {key for key, place in self.boundary().placements.items() if place.closed})
        self.assertEqual(self.ros("admit", judgment)["admission_state"]["mutation_state"], "applied", "候选仍可再准入")
        self.assertTrue(self.ros("admit", closure, answer="y")["closure_receipt"])

    def test_reconfirm_never_admits_a_block_edited_since_its_admission(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        draft = self.tmp / "draft.md"
        draft.write_text(self.RUN_DRAFT.format(id="kept", pin=pin), encoding="utf-8")
        cid = self.ros("propose", "judgment", "--file", str(draft), "--target", "01_knowledge/projects/beta.md")["candidates"][0]
        landed = self.ros("admit", cid)
        path = self.tmp / landed["path"]
        path.write_text(path.read_text(encoding="utf-8").replace("do not transfer yet", "transfer fully"), encoding="utf-8")
        self.assertIn("never admitted or confirmed", self.refusal("admit", "--reconfirm", "j-kept"),
                      "手改过的判断块不能借 reconfirm 变成准入")

    def test_cc6_episode_spec_is_frozen_and_scan_stays_inside_it(self) -> None:
        view = self.ros("today")
        spec = view["spec"]
        self.assertEqual(spec["schema_id"], "researchos-episode-spec-v1")
        for part in ("purpose", "context", "scope_declaration", "rules", "preserve", "authorization", "budget",
                     "scope_extension", "source_versions", "declared_digest"):
            self.assertIn(part, spec, f"Φ_ε 含 {part}")
        self.assertEqual(spec["budget"], {"boundaries": 200, "boundaries_source": "kernel_default"},
                         "预算没声明：强制分量 β^bnd 用内核默认值，并如实注明来源")
        self.assertIn("commitment:responsibility", spec["preserve"])
        stored = [r for r in self.ledger().records("episodes") if r.get("episode_id") == view["session_id"]][0]
        self.assertEqual(stored["detail"]["spec"], spec, "规格随会话开始记录冻结")
        # A rule revised mid-session: the running episode keeps its spec; the next one takes the new one.
        cid = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), view["session_id"]))["candidates"][0]
        self.ros("admit", cid, answer="y")
        again = self.ros("today")
        self.assertEqual(again["session_id"], view["session_id"])
        self.assertEqual(again["spec"]["rules"]["status_verify"], "1.0.0", "运行中的会话不改规格")
        self.assertEqual(again["spec_changes_pending"], ["rules"], "改变的分量如实列出")
        self.ros("close")
        fresh = self.ros("today")
        self.assertNotEqual(fresh["session_id"], view["session_id"])
        self.assertEqual(fresh["spec"]["rules"]["status_verify"], "1.1.0", "规格改变形成新的 episode")
        self.assertNotEqual(fresh["spec"]["declared_digest"], spec["declared_digest"])
        # A focused episode scans inside its own scope: another commitment's work is not its work.
        focused = self.ros("today", "--for", "alpha")
        self.assertEqual(focused["spec"]["scope_declaration"]["narrowed_by"], "commitment:alpha")
        registry = self.boundary().requirements
        mine = [r for r in focused["completion"]["unfinished"]
                if not registry[r["issue_id"]].get("binding", "").startswith("coverage:")]
        self.assertTrue(mine)
        self.assertTrue(all(registry[r["issue_id"]].get("commitment_id") in {"alpha", ""} for r in mine),
                        "收窄的会话只算自己承诺的工作")
        self.assertGreater(focused["completion"]["out_of_scope_open"] + focused["completion"]["unowned_open"], 0)

    def test_cc6_a_focused_session_counts_only_what_falls_inside_it(self) -> None:
        self.assertIn("unknown commitment", self.refusal("today", "--for", "nope"), "不存在的承诺不开会话")
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\n\n"
                   "> [!judgment] j-beta-only\n> 结论：Beta waits\n> 承诺：beta\n")
        descriptor = dict(self.status_descriptor(), id="beta_judgments_unevaluated", evaluates=["judgments"],
                          trigger={"when": "future_condition"})  # declared, but no evaluator in this kernel
        self.write("config/extensions/rules/beta-judgments-unevaluated.json", json.dumps(descriptor))
        focused = self.ros("today", "--for", "alpha")
        registry = self.boundary().requirements
        coverage = [r for r in focused["completion"]["unfinished"]
                    if registry[r["issue_id"]].get("binding") == "coverage:beta_judgments_unevaluated"]
        self.assertEqual(coverage, [], "未评估规则的域不落在本会话范围内，就不挡本次完成")
        whole = self.ros("today")
        self.assertTrue([r for r in whole["completion"]["unfinished"]
                         if registry[r["issue_id"]].get("binding") == "coverage:beta_judgments_unevaluated"],
                        "全范围会话照旧计入")
        members = json.loads(next(self.tmp.rglob(f"sessions/{focused['session_id']}.json")).read_text())["scope_members"]
        self.assertNotIn("06_active_context/research-portfolio.md", members, "组合清单承载所有承诺，不进收窄范围")
        self.assertEqual(focused["spec"]["ask_cap"], {"declared": False}, "没声明提问上限就照实记")
        self.assertTrue(focused["spec"]["source_versions"]["decision_point"], "sv 连到边界的决策截点")
        closed = self.ros("close", "--for", "alpha")
        episode = [r for r in self.ledger().records("episodes") if r.get("end")][-1]
        self.assertEqual(episode["detail"]["budget"]["boundaries"], 200)
        self.assertEqual(episode["detail"]["budget_exhausted"], [])
        self.assertEqual(closed["session_id"], focused["session_id"])

    def test_cc10_ask_cap_holds_from_the_opening_boundary(self) -> None:
        self.edit_config(episode_budget=dict(boundaries=50, asks=1))
        self.orphaned_judgments("one", "two")  # both become undecidable at the session's opening boundary
        view = self.ros("today")
        self.assertEqual(view["spec"]["budget"], {"boundaries": 50, "asks": 1}, "声明的预算随规格冻结")
        self.assertEqual(view["spec"]["ask_cap"], {"asks": 1})
        self.assertEqual(len(self.asked()), 1, "开场边界已属于新会话：提问上限 1 只问一个")
        self.assertEqual(view["budget"]["spent"]["asks"], 1, "开场问的也记在本会话账上，不因同一秒而漏记")
        self.assertIn("asks", view["budget"]["exhausted"])
        self.ros("today")
        self.assertEqual(len(self.asked()), 1, "上限已满：之后的边界也不再问")
        capped = [p for p in ros.Context(self.tmp, TODAY, "").boundary().problems if "ask budget is spent" in p]
        self.assertTrue(capped, "另一个留作待办，并如实报告上限已用尽")
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "budget_stopped", "未完成且预算用尽：记为 budget_stopped，不是研究者喊停")

    def test_cc10_waiting_spends_boundaries_and_an_exhausted_session_stops(self) -> None:
        self.edit_config(episode_budget=dict(boundaries=3))
        for _ in range(5):  # nothing changes between these: waiting is still a boundary each time
            view = self.ros("today")
        self.assertEqual(view["budget"]["spent"]["boundaries"], 3, "用尽后不再记账：计数停在上限")
        self.assertEqual(view["budget"]["exhausted"], ["boundaries"])
        self.assertIn(ros.t("zh-CN", "budget.stopped", session=view["session_id"]).split("，")[0],
                      self.run_ros("today", json_out=False, lang="zh-CN")[1])
        self.orphaned_judgments("one")
        self.ros("today")
        self.assertEqual(self.asked(), [], "预算用尽的会话不再提问")
        self.assertEqual(self.ros("close")["outcome"], "budget_stopped")

    def test_cc10_spend_is_charged_to_its_own_session_only(self) -> None:
        self.edit_config(episode_budget=dict(boundaries=20, asks=5))
        first = self.ros("today", today=date(2026, 9, 18))["session_id"]
        for day in (19, 19, 19, 19, 19):  # later days do not spend an earlier day's session
            self.ros("today", today=date(2026, 9, day))
        self.ros("close", today=date(2026, 9, 19))
        stale = self.ros("close", "--session", first, today=date(2026, 9, 19))
        self.assertEqual(stale["outcome"], "human_stopped", "前一天的会话不被之后的边界耗尽")
        episode = [r for r in self.ledger().records("episodes") if r.get("episode_id") == first and r.get("end")][-1]
        self.assertEqual(episode["detail"]["budget_spent"]["boundaries"], 1, "只记它自己那天的开场边界")
        # Two sessions open at once: a question outside the narrowed one is not charged to it.
        whole = self.ros("today")["session_id"]
        narrow = self.ros("today", "--for", "beta")["session_id"]
        self.orphaned_judgments("one")  # about alpha
        self.ros("today")
        self.assertEqual(len(self.asked()), 1)
        self.assertEqual(ros._session_account(ros.Context(self.tmp, TODAY, ""), whole)[1]["asks"], 1)
        self.assertEqual(ros._session_account(ros.Context(self.tmp, TODAY, ""), narrow)[1]["asks"], 0,
                         "收窄到 beta 的会话不为 alpha 的问题付账")

    def test_cc10_budget_config_is_validated_and_legacy_sessions_are_bounded(self) -> None:
        self.edit_config(episode_budget=dict(boundaries=0, asks="3", reopens=2, calls=9))
        view = self.ros("today")
        self.assertEqual(view["budget"]["limits"],
                         {"boundaries": 200, "reopens": 2, "boundaries_source": "kernel_default"})
        problems = "\n".join(view["budget"]["problems"])
        for key in ("boundaries", "asks", "calls"):
            self.assertIn(f"episode_budget.{key}", problems, "不合法的值不静默丢弃，要报告")
        ctx = ros.Context(self.tmp, TODAY, "")
        ctx.ledger.episode("legacy", start="2026-09-19T00:00:00+00:00",
                           detail={"day": TODAY.isoformat(), "spec": {"budget": {"declared": False}}})
        from researchos_kernel.boundary import DEFAULT_BOUNDARY_BUDGET
        self.assertEqual(ros._session_account(ctx, "legacy")[0]["boundaries"], DEFAULT_BOUNDARY_BUDGET,
                         "旧会话没冻结 β^bnd：today 与 close 都按内核默认计")
        with self.assertRaises(TypeError):
            run_boundary(self.tmp, self.config(), snapshot_builder=build_snapshot, today=TODAY)  # ask_room must be stated

    # a judgment-class field written directly (HJ-12) -------------------------------------------
    def test_admission_rejects_a_draft_pinned_to_an_old_basis(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id="old-basis", pin=pin))
        self.write("01_knowledge/projects/alpha.md", "# Alpha\nEvidence v2\n")
        before = self.ledger().candidates()
        self.assertIn("basis version changed", self.refusal(
            "propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", "commitment:alpha"))
        self.assertEqual(before, self.ledger().candidates())

    def test_proposal_freezes_unpinned_basis_and_admit_rejects_later_change(self) -> None:
        self.write("draft.md", "> [!judgment] j-pinned\n> Conclusion: Compare first\n"
                   "> Basis: 01_knowledge/projects/alpha.md\n")
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "commitment:alpha")["candidates"][0]
        stored = self.ledger().candidates()[candidate]["payload"]["judgment"]
        self.assertTrue(stored["basis"][0][1], "the candidate must bind the observed version")
        before = (self.tmp / "06_active_context/research-portfolio.md").read_bytes()
        self.write("01_knowledge/projects/alpha.md", "# Alpha\nEvidence v2\n")
        self.assertIn("basis version changed", self.refusal("admit", candidate))
        self.assertEqual(before, (self.tmp / "06_active_context/research-portfolio.md").read_bytes())
        self.assertNotEqual("applied", self.ledger().candidates()[candidate]["payload"]["admission_state"]["mutation_state"])

    def test_admission_does_not_overwrite_an_edit_after_planning(self) -> None:
        from unittest import mock
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id="concurrent", pin=pin))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "commitment:alpha")["candidates"][0]
        path = self.tmp / "06_active_context/research-portfolio.md"
        changed = path.read_text(encoding="utf-8") + "\nA concurrent author's note.\n"
        original = ros.plan_admit
        def interleaved(*args, **kwargs):
            planned = original(*args, **kwargs)
            self.write("06_active_context/research-portfolio.md", changed)
            return planned
        with mock.patch.object(ros, "plan_admit", side_effect=interleaved):
            self.assertIn("preimage_conflict", self.refusal("admit", candidate))
        self.assertEqual(changed, path.read_text(encoding="utf-8"))
        self.assertNotEqual("applied", self.ledger().candidates()[candidate]["payload"]["admission_state"]["mutation_state"])

    def test_reconfirm_and_episode_closure_also_reject_interleaved_edits(self) -> None:
        from unittest import mock
        self.admit_alpha_candidate("reconfirm-race")
        candidate = None
        for operation in ("reconfirm", "episode"):
            with self.subTest(operation=operation):
                if operation == "episode":
                    self.write(self.EPISODE, self.EPISODE_TEXT)
                    candidate = self.ros("propose", "episode-close", "--target", self.EPISODE,
                                         "--reason", "fictional round ended")["candidates"][0]
                    owner, path = "plan_episode_close", self.tmp / self.EPISODE
                    argv = ("admit", candidate)
                else:
                    owner, path = "plan_reconfirm", self.tmp / "06_active_context/research-portfolio.md"
                    argv = ("admit", "--reconfirm", "j-reconfirm-race")
                original = getattr(ros, owner)
                changed = path.read_bytes() + b"\nIndependent note.\n"
                def interleaved(*args, **kwargs):
                    planned = original(*args, **kwargs)
                    path.write_bytes(changed)
                    return planned
                with mock.patch.object(ros, owner, side_effect=interleaved):
                    self.assertIn("preimage_conflict", self.refusal(*argv, answer="y"))
                self.assertEqual(changed, path.read_bytes())

    def test_new_admission_preserves_crlf_source_outside_the_added_block(self) -> None:
        path = self.tmp / "01_knowledge/projects/alpha.md"
        before = b"---\r\ntitle: Alpha\r\n---\r\n# Alpha\r\nEvidence.\r\n"
        path.write_bytes(before)
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id="crlf", pin=pin))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "01_knowledge/projects/alpha.md")["candidates"][0]
        self.ros("admit", candidate)
        self.assertTrue(path.read_bytes().startswith(before), "existing source line endings must not be normalized")

    def test_public_copy_fallback_refuses_stale_basis_without_writing(self) -> None:
        self.edit_config(runtime_scope="public_starter")
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write("draft.md", self.RUN_DRAFT.format(id="public-stale", pin=pin))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "commitment:alpha")["candidates"][0]
        before = (self.tmp / "06_active_context/research-portfolio.md").read_bytes()
        planned = self.ros("admit", candidate)
        self.assertFalse(planned["promoted"])
        self.write("01_knowledge/projects/alpha.md", "# Alpha\nChanged evidence\n")
        self.assertIn("basis version changed", self.refusal("admit", candidate))
        self.assertEqual(before, (self.tmp / "06_active_context/research-portfolio.md").read_bytes())

    def test_missing_or_unknown_runtime_scope_runs_as_the_copy_only_public_starter(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        portfolio = self.tmp / "06_active_context/research-portfolio.md"
        for scope in (None, "Private", "Personal_Vault", "personal-vault"):
            with self.subTest(scope=scope):
                config = self.config()
                config.pop("runtime_scope", None)
                if scope is not None:
                    config["runtime_scope"] = scope
                self.write("config/ros.json", json.dumps(config))
                self.write("draft.md", self.RUN_DRAFT.format(id=f"scope-{len(self.ledger().candidates())}", pin=pin))
                candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                                     "--target", "commitment:alpha")["candidates"][0]
                before = portfolio.read_bytes()
                planned = self.ros("admit", candidate, answer="n")  # no question is asked: the diff is shown
                self.assertFalse(planned["promoted"])
                self.assertEqual(before, portfolio.read_bytes())

    def test_a_personal_vault_writes_what_is_accepted_and_never_calls_a_model(self) -> None:
        """A vault of one's own admits like the private installation and dispatches like the public starter."""
        self.edit_config(runtime_scope="personal_vault", providers={"codex": {"dispatchable": True}, "claude_code": {"dispatchable": True}})
        card = self.tmp / self.CARD
        before = card.read_bytes()
        self.assertTrue(self.ros("admit", self.propose_beta(), answer="n")["declined"])
        self.assertEqual(before, card.read_bytes(), "a no at the terminal writes nothing")
        landed = self.ros("admit", self.propose_beta(), answer="y")
        self.assertIn(b"[!judgment] j-beta-next", card.read_bytes())
        self.assertEqual(self.admit_decisions()[-1]["payload"]["permission_state"], "researcher_decision")
        self.ros("admit", "--rollback", landed["transaction_id"], answer="y")
        self.assertEqual(before, card.read_bytes(), "a write is undone whole")
        relayed = self.ros("admit", self.propose_beta())
        self.assertTrue(relayed["transaction_id"])
        self.assertIn("[!judgment] j-beta-next", card.read_text(encoding="utf-8"))
        self.assertTrue(self.ros("today")["relayed_unconfirmed"], "a relayed yes is written and still waits for the researcher")
        for provider in ("codex", "claude_code"):
            self.assertIsNone(dispatchable(ros.Context(self.tmp, TODAY, ""), provider), "declaring it does not turn it on")
            self.assertIn("copy_packet", self.refusal("run", "judgment", "--target", "commitment:alpha", "--executor", f"provider:{provider}"))

    def test_a_personal_vault_reviews_a_changed_source_like_the_private_installation(self) -> None:
        self.confirmed_judgment("j-pv", "01_knowledge/projects/alpha.md")
        self.confirmed_judgment("j-pv2", "01_knowledge/projects/alpha.md")
        self.edit_config(runtime_scope="personal_vault")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.assertIn("basis_recheck", self.open_rules(self.boundary()), "the public edition's rules run in a personal vault")
        self.assertIn("--reconfirm-source", self.run_ros("recheck", json_out=False, lang="en")[1])
        card = self.tmp / "card.md"
        self.run_ros("recheck", "--card", str(card), lang="en")
        card.write_text(card.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
        self.run_ros("admit", "--card", str(card), answer="y", lang="en")
        self.assertEqual(self.ros("recheck")["judgments"], 0, "one answer covers the ticked judgments")
        self.assertTrue(self.ros("admit", "--history", "j-pv", answer="y"))

    def test_every_write_of_one_answer_shows_its_receipt(self) -> None:
        """A card and a reconfirmation by source give the undo command of each write, last first."""
        self.confirmed_judgment("j-pv", "01_knowledge/projects/alpha.md")
        self.confirmed_judgment("j-pv2", "01_knowledge/projects/alpha.md")
        self.edit_config(runtime_scope="personal_vault")
        source = "01_knowledge/projects/alpha.md"
        self.write(source, "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.boundary()
        relayed = self.run_ros("admit", "--reconfirm-source", source, json_out=False, lang="en", expect=1)[1]
        self.assertIn("Nothing was written", relayed)
        self.assertNotIn("No judgment under", relayed)
        before = {p: p.read_bytes() for p in self.tmp.rglob("*.md")}
        text = self.run_ros("admit", "--reconfirm-source", source, answer="y\ny\n", json_out=False, lang="en")[1]
        undo = re.findall(r"--rollback (\S+)", text)
        self.assertEqual(2, len(undo), text)
        for transaction in undo:  # in the order shown
            self.ros("admit", "--rollback", transaction, answer="y")
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        card = self.tmp / "card.md"
        self.run_ros("recheck", "--card", str(card), lang="en")
        shown = card.read_text(encoding="utf-8")
        self.assertIn(f"--root {self.tmp.resolve()} admit --card", shown)
        card.write_text(shown.replace("- [ ]", "- [x]"), encoding="utf-8")
        text = self.run_ros("admit", "--card", str(card), answer="y", json_out=False, lang="en")[1]
        self.assertEqual(2, len(re.findall(r"--rollback (\S+)", text)), text)

    def test_a_write_that_cannot_be_committed_still_gives_its_receipt(self) -> None:
        self.edit_config(runtime_scope="personal_vault")
        landed = self.ros("admit", self.propose_beta(), "--commit", answer="y")  # the vault is no Git repository
        self.assertEqual("", landed["commit"])
        self.assertTrue(landed["transaction_id"])
        self.assertIn("[!judgment] j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"))

    def test_close_says_a_relayed_judgment_was_confirmed_since(self) -> None:
        self.ros("today")
        self.ros("admit", self.propose_beta())
        self.ros("admit", "--confirm", "j-beta-next", answer="y")
        text = self.run_ros("close", json_out=False, lang="en")[1]
        self.assertIn("then confirmed by you", text)
        self.assertNotIn("not your answer at the terminal", text)

    def test_a_config_that_is_not_json_is_named(self) -> None:
        self.ros("today")
        self.write("config/ros.json", '{"language": "en",\n')
        self.assertIn("is not valid JSON (line", self.refusal("today"))

    def test_a_vault_that_borrows_its_rules_takes_no_single_rule_file(self) -> None:
        """One rule file in the vault would hide every rule it borrows from the installation."""
        rules = self.tmp / "config/extensions/rules"
        self.edit_config(runtime_scope="personal_vault")
        session = self.ros("today")["session_id"]
        candidate = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), session))["candidates"][0]
        shutil.rmtree(rules)
        self.assertIn("config/extensions/rules", self.refusal("admit", candidate, answer="y"))
        self.assertFalse(rules.exists())

    def test_answering_cancel_or_satisfied_closes_a_requirement_only_at_the_terminal(self) -> None:
        issue = self.undecidable()
        question = self.question_of(issue)
        relayed = json.loads(self.run_ros("answer", question["short_id"], "cancel", "--reason", "relayed", expect=1)[1])
        self.assertFalse(relayed["applied"])
        self.assertEqual("invoker_asserted", relayed["permission_state"])
        self.assertEqual("waiting", self.ledger().derive_states()["issues"][issue]["status"])
        self.assertEqual("asked", self.ledger().asks()[question["ask_id"]]["state"])
        self.ros("answer", question["short_id"], "cancel", "--reason", "withdrawn at the terminal", answer="y")
        self.assertEqual("cancelled", self.ledger().derive_states()["issues"][issue]["status"])

    def test_bl1_admitted_field_changes_do_not_require_a_second_confirmation(self) -> None:
        self.ros("today")
        self.admit_alpha_candidate("first")
        self.admit_alpha_candidate("second")  # two legitimate writes must compose, not overwrite coverage
        closed, text = self.capture_ros("--lang", "zh-CN", "close")
        self.assertEqual(closed["judgment_fields"], [])
        self.assertTrue(all(row["admitted"] for row in closed["judgment_changes"]))
        self.assertEqual(text.count("本次会话已准入"), 2)
        self.assertFalse([row for row in closed["completion"]["unfinished"]
                          if self.binding(row["issue_id"]).startswith("field:")])
        self.assertFalse([row for row in self.ros("today")["completion"]["unfinished"]
                          if self.binding(row["issue_id"]).startswith("field:")])

    def test_bl1_hand_edits_after_admission_still_need_field_confirmation(self) -> None:
        self.ros("today")
        self.admit_alpha_candidate("first")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        text = text.replace("- judgments: j-first", "- judgments: j-first, j-manual")
        text = text.replace("- state: mainline", "- state: queued").replace("- priority: P0", "- priority: P1")
        text = text.replace("Does method A transfer under occlusion?", "A manually changed question?")
        self.write("06_active_context/research-portfolio.md", text)
        self.admit_alpha_candidate("second")  # a later legitimate admission cannot launder the manual delta
        closed = self.ros("close")
        self.assertEqual({r["field"] for r in closed["judgment_fields"]},
                         {"judgments", "question", "state", "priority"})
        pending = [row for row in closed["completion"]["unfinished"]
                   if self.binding(row["issue_id"]).startswith("field:")]
        self.assertEqual(len(pending), 3, "the judgments line is recorded: each judgment has its own confirmation")
        from researchos_adapters.change_view import render_close
        ids = sorted(row["issue_id"][:10] for row in pending)
        batch = next(line for line in render_close("en", closed, "", True).splitlines() if "together" in line)
        self.assertEqual(sorted(batch.split("ros decide ")[1].split(" confirm")[0].split()), ids,
                         "close gives one line that confirms every field change with one answer")
        for row in pending:
            self.ros("decide", row["short_id"], "confirm", answer="y")
        self.assertFalse([row for row in self.ros("today")["completion"]["unfinished"]
                          if self.binding(row["issue_id"]).startswith("field:")])

    def test_a_hand_edit_of_the_judgments_line_is_listed_and_recorded_never_asked(self) -> None:
        path = "06_active_context/research-portfolio.md"
        self.ros("today")
        self.admit_alpha_candidate("first")
        self.write(path, (self.tmp / path).read_text(encoding="utf-8").replace("- judgments: j-first", "- judgments: j-first, j-manual"))
        closed, text = self.capture_ros("--lang", "zh-CN", "close")
        self.assertEqual([(r["field"], r["answered"]) for r in closed["judgment_fields"]], [("judgments", "not_asked")])
        self.assertIn("只记录，不用你确认", text)
        self.admit_alpha_candidate("second")
        self.assertNotIn("field:alpha#judgments", self.listed_fields(self.ros("today")))

    def test_decide_confirms_several_field_changes_after_one_answer(self) -> None:
        self.ros("today")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        text = text.replace("- state: mainline", "- state: waiting").replace("- priority: P0", "- priority: P1")
        self.write("06_active_context/research-portfolio.md", text)
        closed = self.ros("close")
        ids = [row["short_id"] for row in closed["completion"]["unfinished"]
               if self.binding(row["issue_id"]).startswith("field:")]
        self.assertEqual(len(ids), 2)
        # relayed (no terminal): refused before anything moves
        self.assertIn("own terminal", self.refusal("decide", *ids, "confirm"))
        # several ids are only for confirm
        self.assertIn("only for confirm", self.refusal("decide", *ids, "reopen"))
        self.assertEqual(len([row for row in self.ros("today")["completion"]["unfinished"]
                              if self.binding(row["issue_id"]).startswith("field:")]), 2)
        out = self.ros("decide", *ids, "confirm", answer="y")  # one answer for both
        self.assertEqual(len(out["done"]), 2)
        self.assertFalse(out["failed"])
        self.assertFalse([row for row in self.ros("today")["completion"]["unfinished"]
                          if self.binding(row["issue_id"]).startswith("field:")])
        confirmed = [r["payload"] for r in self.ledger().records()
                     if r.get("kind") == "decision" and r["payload"].get("detail", {}).get("action") == "field_confirmed"]
        self.assertEqual(len(confirmed), 2)  # each item recorded on its own
        self.assertTrue(all(r["permission_state"] == "researcher_decision" for r in confirmed))

    def test_bl1_rolled_back_admission_cannot_cover_a_manually_restored_field(self) -> None:
        self.ros("today")
        admitted = self.admit_alpha_candidate("first")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.ros("admit", "--rollback", admitted["transaction_id"])
        self.write("06_active_context/research-portfolio.md", text)
        closed = self.ros("close")
        self.assertEqual([r["field"] for r in closed["judgment_fields"]], ["judgments"])
        self.assertFalse(closed["judgment_changes"][0]["admitted"])

    def test_bl1_past_session_admission_cannot_cover_a_later_manual_field_write(self) -> None:
        self.ros("today")
        self.admit_alpha_candidate("first")
        self.ros("close")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md", text.replace("- judgments: j-first\n", ""))
        self.ros("today")
        self.write("06_active_context/research-portfolio.md", text)
        closed = self.ros("close")
        self.assertEqual([r["field"] for r in closed["judgment_fields"]], ["judgments"])

    def test_bl1_missing_or_incomplete_receipts_do_not_exempt_fields(self) -> None:
        from copy import deepcopy
        from unittest.mock import patch
        session = self.ros("today")["session_id"]
        self.admit_alpha_candidate("first")
        ctx = ros.Context(self.tmp, TODAY, "")
        changes = [{"commitment_id": "alpha", "field": "judgments", "before": "", "after": "j-first"}]
        records = ctx.ledger.records()
        self.assertEqual(ctx.ledger.unadmitted_field_changes(changes, session), [])
        for missing in ("field_receipt", "applied_attempt", "admit_decision", "candidate_receipt"):
            with self.subTest(missing=missing):
                damaged = deepcopy(records)
                if missing == "applied_attempt":
                    damaged = [r for r in damaged if r.get("kind") != "attempt"]
                elif missing == "admit_decision":
                    damaged = [r for r in damaged if r.get("kind") != "decision"]
                else:
                    for row in damaged:
                        detail = row.get("payload", {}).get("detail", {})
                        if row.get("kind") == "effect" and detail.get("how") == "admit_candidate":
                            detail.pop("commitment_field_change" if missing == "field_receipt" else "receipt_id", None)
                with patch.object(ctx.ledger, "records", return_value=damaged):
                    self.assertEqual(ctx.ledger.unadmitted_field_changes(changes, session), changes)
        changes[0]["after"] = "j-first, j-manual"
        self.assertEqual(ctx.ledger.unadmitted_field_changes(changes, session), changes,
                         "a later hand edit of the same field is not the receipted value")

    def test_hj12_a_directly_written_judgment_field_stays_open_until_confirmed(self) -> None:
        self.ros("today")
        self.write("06_active_context/research-portfolio.md",
                   PORTFOLIO.replace("- question: Does method A transfer under occlusion?",
                                     "- question: Does method A transfer to night scenes?"))
        closed = self.ros("close")
        self.assertEqual([(r["commitment_id"], r["field"]) for r in closed["judgment_fields"]], [("alpha", "question")])
        self.assertFalse(closed["completion"]["done"], "改动发生在本次会话：本次就不得报完成，不是推给下一次")
        self.assertEqual(closed["completion"]["next_episode"], [], "它不是会话中途换了规则产生的工作")
        self.assertTrue([row for row in closed["completion"]["unfinished"]
                         if self.binding(row["issue_id"]).startswith("field:")])
        view = self.ros("today")
        pending = [row for row in view["completion"]["unfinished"] if self.binding(row["issue_id"]).startswith("field:")]
        self.assertEqual([self.binding(row["issue_id"]) for row in pending], ["field:alpha#question"],
                         "收尾列一行不算确认：留一条要求盯着")
        self.assertFalse(self.ros("close")["completion"]["done"], "未确认之前，这件事不算完成")
        # Confirming closes it, and only it.
        self.ros("today")
        relayed = json.loads(self.run_ros("decide", pending[0]["short_id"], "confirm", expect=1)[1])
        self.assertEqual((relayed["applied"], relayed["permission_state"]), (False, "invoker_asserted"),
                         "代理转述的确认不关闭要求")
        self.assertTrue([row for row in self.ros("today")["completion"]["unfinished"]
                         if self.binding(row["issue_id"]).startswith("field:")], "非终端确认后仍开着")
        self.ros("decide", pending[0]["short_id"], "confirm", answer="y")
        after = self.ros("today")
        self.assertFalse([row for row in after["completion"]["unfinished"]
                          if self.binding(row["issue_id"]).startswith("field:")], "确认之后才关闭")
        requested = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "decision"
                     and r["payload"].get("detail", {}).get("action") == "confirm_not_applied"]
        self.assertEqual(requested[0]["permission_state"], "invoker_asserted", "不在研究者终端上的确认照实记为代答")
        self.assertTrue(requested[0]["detail"]["decision_evidence"].startswith("channel:non_tty"))
        # A later edit of the same field is a new generation: confirming once does not cover it.
        self.write("06_active_context/research-portfolio.md",
                   PORTFOLIO.replace("- question: Does method A transfer under occlusion?",
                                     "- question: Does method A transfer to rain?"))
        self.ros("close")
        again = self.ros("today")
        self.assertTrue([row for row in again["completion"]["unfinished"]
                         if self.binding(row["issue_id"]).startswith("field:")], "改一次确认一次：新的值要重新确认")
        # today offers confirming first, not only the two ways of disposing of it.
        row = next(r for r in again["completion"]["unfinished"] if self.binding(r["issue_id"]).startswith("field:"))
        shown = next(item for group in again["decision"] + again["today"] for item in group["items"]
                     if item["issue_id"] == row["issue_id"])
        self.assertEqual(shown["options"][0]["action"], f"ros decide {row['short_id']} confirm")
        from researchos_kernel.messages import t as message
        lang = self.config().get("language", "zh-CN")
        self.assertEqual(shown["details"], [message(lang, "field.detail")], "说明写的是「请确认这次写入」，不是检查不成立")
        # confirm closes a field change, nothing else: a requirement with a declared check is not
        # closed by saying it is fine (Soul §3).
        other = next(r for r in again["completion"]["unfinished"]
                     if not self.binding(r["issue_id"]).startswith("field:"))
        self.assertIn("confirm is for a judgment-class field, rule file or access change",
                      self.refusal("decide", other["short_id"], "confirm"))
        # ... and nothing is confirmed twice: once resolved, there is nothing open to confirm.
        self.ros("decide", row["short_id"], "confirm", answer="y")
        confirmed = [r["payload"] for r in self.ledger().trajectory()
                     if r.get("kind") == "decision" and r["payload"].get("detail", {}).get("action") == "field_confirmed"]
        self.assertEqual((confirmed[-1]["permission_state"], confirmed[-1]["detail"]["decision_evidence"]),
                         ("researcher_decision", "terminal_confirmation"), "只有终端作答才记为研究者的决定")
        self.assertIn("nothing open to confirm", self.refusal("decide", row["short_id"], "confirm"))

    def test_a_confirmed_field_value_is_not_asked_again_by_a_later_close(self) -> None:
        """R9 B3: an older session closed later lists the same change again; the value she confirmed stays
        confirmed. A different value is a new generation and is asked again."""
        self.ros("today")
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("- priority: P0", "- priority: P2"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]).startswith("field:"))
        self.ros("decide", row["short_id"], "confirm", answer="y")
        issue, ledger = row["issue_id"], self.ledger()
        rule = {"rule_id": ros.FIELD_CONFIRMATION, "rule_version": ros.KERNEL_VERSION, "purpose_version": ros.PURPOSE_VERSION}
        again = lambda value: ledger.open_field_confirmations(
            [{"commitment_id": "alpha", "field": "priority", "before": "P0", "after": value}],
            ledger.derive_states()["issues"], ledger.requirements(), rule=rule, summary=lambda r: "priority")
        self.assertEqual(again("P2"), [], "已确认的同一个值：不重开")
        self.assertEqual(ledger.derive_states()["issues"][issue]["status"], "resolved")
        self.assertEqual(again("P3"), [issue], "值变了：新一代，重开")
        self.assertEqual(ledger.derive_states()["issues"][issue]["status"], "open")

    def test_b8_only_the_terminal_closes_a_requirement_by_decide(self) -> None:
        issue = self.open_rules(self.boundary())["missing_question"][0]

        def reasons() -> list:
            return [r["payload"]["reason"] for r in self.ledger().trajectory()
                    if r.get("kind") == "issue_transition" and r["payload"]["issue_id"] == issue][-1:]
        before = reasons()
        relayed = json.loads(self.run_ros("decide", issue[:10], "cancel", "--reason", "relayed from chat", expect=1)[1])
        self.assertEqual((relayed["applied"], relayed["status"]), (False, "open"), "代理转述的取消不关闭要求")
        self.assertEqual(reasons(), before, "要求保持原状态")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open")
        decision = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "decision"][-1]
        self.assertEqual((decision["permission_state"], decision["detail"]["action"]),
                         ("invoker_asserted", "cancel_not_applied"), "照实记下这次转述")
        text = self.run_ros("decide", issue[:10], "cancel", "--reason", "x", json_out=False, lang="en", expect=1)[1]
        self.assertIn("at the terminal", text, "输出明确提示需要研究者在终端确认")
        self.ros("decide", issue[:10], "cancel", "--reason", "decided here", answer="y")
        self.assertEqual(reasons(), ["researcher_decision:cancel"])
        self.assertRegex(self.refusal("decide", issue[:10], "reopen", answer="n"), "declined|在终端拒绝了")
        self.assertEqual(reasons(), ["researcher_decision:cancel"], "终端上拒绝：什么都不记")
        self.ros("decide", issue[:10], "reopen")
        self.assertEqual(reasons(), ["invoker_asserted:reopen"], "重开照常允许，照实记通道")

    def test_cc11_the_three_unknowns_are_counted_apart_and_none_stands_in_for_another(self) -> None:
        # (1) evidence unknown only the researcher can decide: the judgment's basis is gone.
        self.orphaned_judgments("one")
        # (2) coverage unknown: a declared rule whose descriptor cannot be read never ran.
        descriptor = next(path for path in (self.tmp / "config/extensions/rules").glob("*.json")
                          if json.loads(path.read_text(encoding="utf-8"))["id"] == "deadline_warning")
        descriptor.write_text("{ broken", encoding="utf-8")
        view = self.ros("today")
        kinds = view["completion"]["unknown_kinds"]
        self.assertGreaterEqual(kinds["evidence_researcher"], 1, "只能由研究者裁定的未知：作为问题提出")
        self.assertGreaterEqual(kinds["coverage_unevaluated"], 1, "覆盖未知：规则没跑过，不是证据未知")
        self.assertEqual(len(view["questions"]), 1, "覆盖未知不会被当成问题问出去")
        coverage_issue = next(issue for issue, requirement in
                              ros.Context(self.tmp, TODAY, "").boundary().requirements.items()
                              if str(requirement.get("binding", "")).startswith("coverage:"))
        checks = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "check"
                  and r["payload"]["binding"]["issue_id"] == coverage_issue]
        self.assertEqual({c.get("reason_code", "") for c in checks}, {"coverage_unevaluated"}, "未知的类别记在记录上")
        # (3) run observation unknown: dispatched, never reported back.
        run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet")["run_id"]
        after = self.ros("today")["completion"]
        self.assertEqual(after["runs_unknown"], [run])
        self.assertEqual(after["unknown_kinds"]["run_observation"], 1)
        self.assertEqual(len(self.asked()), after["unknown_kinds"]["evidence_researcher"],
                         "运行观测未知不变成问题，也不计进证据未知")

    def test_cc11_a_kind_is_neither_overwritten_nor_lost_on_the_next_boundary(self) -> None:
        self.orphaned_judgments("one")
        first = self.ros("today")["completion"]["unknown_kinds"]
        self.assertEqual(first["evidence_researcher"], 1)
        # (a) the requirement's rule is switched off while its question is still unanswered: the
        # blocker is still the researcher, and a disabled rule is out of spec, not coverage unknown.
        descriptor = next(path for path in (self.tmp / "config/extensions/rules").glob("*.json")
                          if json.loads(path.read_text(encoding="utf-8"))["id"] == "basis_recheck")
        rule = json.loads(descriptor.read_text(encoding="utf-8"))
        descriptor.write_text(json.dumps(dict(rule, enabled=False)), encoding="utf-8")
        kinds = self.ros("today")["completion"]["unknown_kinds"]
        self.assertEqual(kinds["evidence_researcher"], 1, "问题还没回答：类别不被后一轮的分支覆盖")
        self.assertEqual(kinds["coverage_unevaluated"], 0, "刻意关掉的规则是规格之外，不是没看过的输入")
        descriptor.write_text(json.dumps(rule), encoding="utf-8")
        # (b) the finding comes back, so the requirement is not re-checked this round; its kind must
        # not vanish, because the question is still open.
        for _ in range(3):
            view = self.ros("today")
        self.assertEqual(view["completion"]["unknown_kinds"]["evidence_researcher"], 1, "未知的类别不会在下一轮消失")
        self.assertEqual(len(view["questions"]), 1)

    def test_cc11_the_coverage_triple_is_a_partition_and_next_episode_work_is_not_counted(self) -> None:
        for path in (self.tmp / "config/extensions/rules").glob("*.json"):
            rule = json.loads(path.read_text(encoding="utf-8"))
            if rule["id"] in {"missing_question", "status_verify"}:
                path.write_text(json.dumps(dict(rule, check=[])), encoding="utf-8")  # declared, never runs
        kinds = self.ros("today", "--for", "beta")["completion"]["unknown_kinds"]
        triple = kinds["coverage_unevaluated"] + kinds["own_undefined"] + kinds["out_of_scope"]
        self.assertEqual(triple, kinds["coverage_unevaluated"] + kinds["own_undefined"] + kinds["out_of_scope"])
        opened = {row["issue_id"] for row in self.ros("today", "--for", "beta")["completion"]["unfinished"]}
        self.assertLessEqual(kinds["coverage_unevaluated"], len(opened),
                             "范围外的要求只算在「范围外」，不再算一次「范围内未评估」")
        from researchos_kernel.boundary import completion
        report = completion({"x": {"status": "open", "generation": 1, "rule_version": "2"}},
                            {"x": {"binding": "commitment:a", "rule_id": "r"}}, None, today=TODAY,
                            frozen_rules={"other": "1"}, open_at_start={}, unknowns={"x": "evidence_researcher"})
        self.assertEqual([row["issue_id"] for row in report["next_episode"]], ["x"])
        self.assertEqual(report["unknown_kinds"]["evidence_researcher"], 0, "属于下一次的工作不算这次的未知")

    def test_cc11_a_run_whose_side_effects_are_unknown_is_not_a_receipt(self) -> None:
        self.ros("today")
        run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet")["run_id"]
        decision = next(r for r in self.ledger().trajectory()
                        if r["payload"].get("detail", {}).get("run_id") == run
                        and r["payload"]["detail"].get("action") == "run_dispatched")
        self.ledger().attempt(decision["id"], "failed", [], detail={"run_id": run, "error": "provider_lost",
                                                                    "side_effects": "unknown", "retryable": False})
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertEqual(ctx.ledger.unresolved_runs(""), [run], "发出去之后失败、副作用未知：这正是运行观测未知")
        self.cancel_unfinished(self.ros("today"))
        self.assertEqual(self.ros("close")["outcome"], "human_stopped")
        # The researcher's way out: state that no answer will come. The unknown is recorded, not erased.
        self.ros("today")
        self.ros("collect", run, "--abandon", "--reason", "the packet was never sent")
        abandoned = [r["payload"] for r in self.ledger().trajectory()
                     if r.get("kind") == "attempt" and r["payload"].get("status") == "abandoned"]
        self.assertEqual(abandoned[0]["detail"]["side_effects"], "unknown", "放弃不是回执：未知照记")
        self.assertEqual(self.ledger().unresolved_runs(""), [])
        self.cancel_unfinished(self.ros("today"))
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "complete", "记下未知之后，会话可以收尾")
        episode = [r for r in self.ledger().records("episodes") if r.get("end")][-1]
        self.assertIn("unknown_kinds", episode["detail"], "账上要看得出这次为什么没完成")

    def test_cc11_a_dispatched_run_that_never_reported_is_not_completion(self) -> None:
        self.ros("today")
        run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet")["run_id"]
        self.cancel_unfinished(self.ros("today"))  # every requirement decided; only the run is unknown
        self.assertIn(run, self.run_ros("today", json_out=False, lang="zh-CN")[1], "today 就把它单列出来，不混进问题或覆盖未知")
        closed = self.ros("close")
        self.assertEqual(closed["completion"]["runs_unknown"], [run])
        self.assertFalse(closed["completion"]["done"], "派出去的运行没有回执：做没做过都不知道，不能报完成")
        self.assertEqual(closed["outcome"], "human_stopped")

    def test_every_date_argument_is_a_real_day_and_never_in_the_past(self) -> None:
        issue = self.open_rules(self.boundary())["missing_question"][0]
        for bad in ("2026-02-30", "2026-9-30", "soon"):
            self.assertIn("real date", self.refusal("decide", issue[:10], "defer", "--until", bad), bad)
        for early in ("2026-09-10", TODAY.isoformat()):
            self.assertIn("after today", self.refusal("decide", issue[:10], "defer", "--until", early), early)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open", "拒绝的日期什么都不记")

    def test_cc10_each_round_rechecks_every_open_requirement(self) -> None:
        issue = self.open_rules(self.boundary())["missing_question"][0]
        self.write("06_active_context/research-portfolio.md",
                   PORTFOLIO.replace("- next_step: Wait for reviews", "- next_step: Wait for reviews\n- question: Will the reviews land?"))
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved",
                         "下一轮重核：来源修好了，检查成立即关闭")

    def test_hj5_rejection_and_neglect_never_change_a_rule(self) -> None:
        rules_dir = self.tmp / "config/extensions/rules"
        before = {p.name: p.read_bytes() for p in rules_dir.glob("*.json")}
        config_before = (self.tmp / "config/ros.json").read_bytes()
        for day in (20, 21, 22):
            view = self.ros("today", today=date(2026, 9, day))
            for row in view["completion"]["unfinished"]:  # every finding cancelled, day after day
                self.ros("decide", row["short_id"], "cancel", "--reason", "not now", today=date(2026, 9, day), answer="y")
            self.ros("close", today=date(2026, 9, day))
        self.assertEqual({p.name: p.read_bytes() for p in rules_dir.glob("*.json")}, before,
                         "拒绝、忽略不构成训练信号：规则一个字节不变")
        self.assertEqual((self.tmp / "config/ros.json").read_bytes(), config_before)

    # one disposition per commitment (CC-5) and delegation (HJ-7) --------------------------------------
    def test_cc5_one_commitment_one_disposition_and_next_step_nothing_guessed(self) -> None:
        doubled = PORTFOLIO.replace("- next_step: Run the occlusion comparison",
                                    "- next_step: Run the occlusion comparison\n- next_step: Write the paper")
        doubled += "\n### Beta Again\n\n- id: beta\n- responsibility: support\n- state: queued\n"
        self.boundary()  # beta's work is registered while its identity is still unique
        self.write("06_active_context/research-portfolio.md", doubled)
        result = self.boundary()
        commitments = result.snapshot.commitments
        self.assertEqual(commitments["alpha"].get("next_step"), "", "两个下一步：不猜，视为未写")
        self.assertNotIn("beta", commitments, "同一 id 两处：身份不唯一，哪一处都不读")
        self.assertTrue(any("next_step more than once" in p for p in result.problems))
        self.assertTrue(any("declared 2 times" in p for p in result.problems))
        self.assertIn("gamma", commitments, "其余承诺照常：系统可多线程")
        # Its open work stays open work (fixed in the portfolio), never a question that could close it.
        states = result.states["issues"]
        beta_work = [i for i, r in result.requirements.items() if r.get("commitment_id") == "beta"]
        self.assertTrue(beta_work)
        self.assertTrue(all(states[i]["status"] == "open" for i in beta_work), "身份不唯一不是研究者要回答的问题")
        from researchos_adapters.markdown_repo import commitment_block_span, parse_portfolio
        self.assertEqual(commitment_block_span(doubled, "beta"), (-1, -1), "写入方也不在两处之间挑一处")
        # Only the commitment list counts; an example elsewhere in the file is not a commitment.
        example = PORTFOLIO + "\n## Update Rule\n\n### Example\n\n- id: alpha\n- state: closed\n"
        self.assertEqual(parse_portfolio(example)["alpha"].get("state"), "mainline")
        problems = []
        parse_portfolio(PORTFOLIO.replace("- id: gamma", "- id: gamma\n- id: delta"), problems)
        self.assertTrue(any("declares id more than once" in p for p in problems), "一块两个 id 也要报告")
        # A portfolio field is prose: "#1234" is a submission number, not a comment (frontmatter keeps comments).
        numbered = PORTFOLIO.replace("- next_step: Run the occlusion comparison", "- next_step: Answer ICASSP 2027 #1234 reviews")
        self.assertEqual(parse_portfolio(numbered)["alpha"].get("next_step"), "Answer ICASSP 2027 #1234 reviews")
        problems = []
        parse_portfolio(PORTFOLIO.replace("- id: gamma\n", ""), problems)
        self.assertTrue(any("has no id" in p for p in problems), "承诺清单里缺 id 的块不能悄悄掉出计数")
        problems = []
        parse_portfolio(PORTFOLIO + "\n## Update Rule\n\n### Example\n\n- state: closed\n", problems)
        self.assertFalse(any("has no id" in p for p in problems), "清单外的示例不算")

    def test_cc5_admission_writes_into_the_block_the_reader_read(self) -> None:
        template = "## Template\n\n### Example\n\n- id: alpha\n- state: closed\n\n"
        portfolio = PORTFOLIO.replace("## Responsibility Items", template + "## Responsibility Items")
        self.write("06_active_context/research-portfolio.md", portfolio)
        from researchos_adapters.markdown_repo import commitment_block_span, parse_portfolio
        start, end = commitment_block_span(portfolio, "alpha")
        self.assertTrue(portfolio[start:end].startswith("### Alpha Paper"), "写入方取读取方读到的那一块")
        self.assertEqual(parse_portfolio(portfolio)["alpha"].span, (start, end))
        self.admit_alpha_candidate("into-real")
        after = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.assertIn(template, after, "模板块原样不动")
        self.assertEqual(parse_portfolio(after)["alpha"].get("judgments"), "j-into-real")
        self.assertIn("j-into-real", self.boundary().states["admitted_judgments"])

    def test_hj7_only_bounded_reversible_fact_maintenance_is_delegated(self) -> None:
        from researchos_kernel.rules import load_rules
        base = json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))
        fact = dict(base, id="refresh_verified", resolver="script")
        judgment = dict(base, id="rewrite_question", resolver="script",
                        expect={"result": "writeback", "write_scope": ["commitment:question"]})
        wide = dict(base, id="global_touch", resolver="script", scope_selector="global")
        for name, descriptor in (("refresh-verified", fact), ("rewrite-question", judgment), ("global-touch", wide)):
            self.write(f"config/extensions/rules/{name}.json", json.dumps(descriptor))
        rules, problems = load_rules(self.tmp, "private", ROOT)
        self.assertEqual(rules["refresh_verified"]["resolver"], "script", "有界、可逆、只写事实字段：可委托")
        self.assertEqual(rules["rewrite_question"]["resolver"], "human", "写判断类字段：开放式判断，进复核")
        self.assertEqual(rules["global_touch"]["resolver"], "human", "范围不是自己的：不委托")
        self.assertTrue(any("commitment:question" in p for p in problems))
        # An allowlist: every other spelling of a judgment-class or unbounded write is refused too.
        from researchos_kernel.rules import delegation_problems, write_class
        classes = write_class(self.tmp, ROOT)
        for name, change in (("basis block", {"expect": {"result": "writeback", "write_scope": ["judgment_block:basis"]}}),
                             ("portfolio file", {"expect": {"result": "writeback",
                                                            "write_scope": ["06_active_context/research-portfolio.md"]}}),
                             ("unbounded", {"expect": {"result": "writeback", "write_scope": []}}),
                             ("model output", {"executor": "model"}),
                             ("no auto-start bound", {"pre": {}})):
            self.assertTrue(delegation_problems(dict(fact, **change), classes), f"{name} 不可委托")
        self.assertEqual(delegation_problems(fact, classes), [])
        # The gate and a proposal refuse it before anything is scheduled.
        import validate_task_extensions
        if hasattr(validate_task_extensions, "validate_scheduler_rules"):  # the edition's gate checks rules
            self.assertTrue(any("rewrite_question" in f and "not delegable" in f
                                for f in validate_task_extensions.validate_scheduler_rules(self.tmp)))
        session = self.ros("today")["session_id"]
        self.assertIn("only for bounded, reversible fact maintenance", self.refusal("propose", "rule", "--file", self.revision_file(
            dict(judgment, id="status_verify", version="2.0.0"), session)))

    def test_a_relayed_post_hoc_confirmation_leaves_the_request_open(self) -> None:
        self.add_alpha_judgment()  # written straight into a card: no prior authorization
        issue = self.open_rules(self.boundary())["confirm_judgment_change"][0]
        code, out, _ = self.run_ros("admit", "--confirm", "j-alpha-scope", expect=1)
        self.assertFalse(json.loads(out)["applied"])
        result = self.boundary()
        self.assertNotEqual(result.states["issues"][issue]["status"], "resolved", "代理转述不关闭确认要求")
        self.assertNotIn("j-alpha-scope", result.states.get("confirmed_judgments", {}))
        decision = self.admit_decisions()[-1]
        self.assertEqual((decision["payload"]["permission_state"], decision["payload"]["detail"]["action"]),
                         ("invoker_asserted", "confirm_not_applied"))

    # break-glass (HJ-8) ------------------------------------------------------------------------------
    def test_hj8_post_hoc_confirmation_closes_only_the_confirmation_requirement(self) -> None:
        self.add_alpha_judgment()  # written straight into a card: no prior authorization
        issue = self.open_rules(self.boundary())["confirm_judgment_change"][0]
        done = self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.assertEqual(done["admission_state"]["mutation_state"], "not_requested", "没有经准入链的修改")
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "resolved", "确认要求关闭")
        self.assertNotIn("j-alpha-scope", result.states["admitted_judgments"], "事后确认不算准入")
        self.assertIn("j-alpha-scope", result.states["confirmed_judgments"])
        effect = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "effect"][-1]
        self.assertEqual((effect["changes"][0]["change"], effect["detail"]["authorization"]),
                         ("direct_change_confirmed", "post_hoc_break_glass"))
        # Other requirements on the block are untouched: a basis change still asks for a re-check.
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.assertIn("basis_recheck", self.open_rules(self.boundary()))
        # A reconfirm re-pins the basis; it cannot promote a confirmed block into an admission.
        self.ros("admit", "--reconfirm", "j-alpha-scope", answer="y")
        states = self.boundary().states
        self.assertNotIn("j-alpha-scope", states["admitted_judgments"], "reconfirm 不能把事后确认洗成准入")
        self.assertIn("already confirmed", self.refusal("admit", "--confirm", "j-alpha-scope"), "同一版本不重复确认")
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n\n> [!judgment] j-never\n> 结论：x\n"
                   "> 依据：01_knowledge/projects/alpha.md\n")
        self.assertIn("never admitted or confirmed", self.refusal("admit", "--reconfirm", "j-never"))
        # A record written before this distinction by the same path reads the same way.
        legacy = self.ledger()
        with legacy.lock():
            legacy.effect("", [{"object_id": "j-legacy", "content_id": "h", "change": "judgment_admitted", "path": "x.md"}],
                          detail={"how": "confirm_existing_block"})
        states = legacy.derive_states()
        self.assertNotIn("j-legacy", states["admitted_judgments"])
        self.assertIn("j-legacy", states["confirmed_judgments"])

    # Session axis (CC-5b) --------------------------------------------------------------------------
    def test_cc5b_one_intent_per_session_and_switching_never_overwrites_another(self) -> None:
        from unittest import mock
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        whole = self.ros("today")["session_id"]
        cache = next(self.tmp.rglob(f"sessions/{whole}.json"))
        kept = cache.read_bytes()
        with mock.patch.object(ros, "SESSION_KEEP", 0):
            focused = self.ros("today", "--for", "alpha")["session_id"]
        self.assertNotEqual(whole, focused, "另一个意图开自己的会话")
        self.assertEqual(cache.read_bytes(), kept, "切换选中项不改动另一个会话的起点，也不清掉仍开着的会话缓存")
        self.assertEqual(self.ros("today")["session_id"], whole, "同一意图同一天：延续")
        self.assertEqual(self.ros("today", "--for", "alpha")["session_id"], focused)
        # Drafts bind to the session whose intent they serve; nothing guesses between two.
        draft = self.tmp / "draft.md"
        draft.write_text(self.RUN_DRAFT.format(id="focused", pin=pin), encoding="utf-8")
        cid = self.ros("propose", "judgment", "--file", str(draft), "--target", "commitment:alpha")["candidates"][0]
        self.assertEqual(self.ledger().candidates()[cid]["payload"]["session_id"], focused)
        draft.write_text(self.RUN_DRAFT.format(id="whole", pin=pin), encoding="utf-8")
        cid = self.ros("propose", "judgment", "--file", str(draft), "--target", "01_knowledge/projects/beta.md")["candidates"][0]
        self.assertEqual(self.ledger().candidates()[cid]["payload"]["session_id"], whole)
        self.assertIn("Several sessions are open", self.refusal("close", lang="en"))
        closed = self.ros("close", "--for", "alpha")
        self.assertEqual(closed["session_id"], focused)
        self.assertEqual(ros._session_state(ros.Context(self.tmp, TODAY, ""), whole), "open", "只结束被点名的会话")
        run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet")
        dispatched = [r for r in self.ledger().trajectory() if r["payload"].get("detail", {}).get("run_id") == run["run_id"]
                      and r["payload"]["detail"].get("action") == "run_dispatched"]
        self.assertEqual(dispatched[0]["episode_id"], whole, "它的会话结束后，这个意图落回全范围会话")

    def test_session_is_the_ledgers_and_a_lost_cache_is_reported_not_passed(self) -> None:
        session = self.ros("today")["session_id"]
        self.cancel_unfinished(self.ros("today"))
        next(self.tmp.rglob(f"sessions/{session}.json")).unlink()  # the cache, not the session
        closed = self.ros("close")
        self.assertEqual(closed["session_id"], session, "会话由账本确认，不靠缓存文件")
        self.assertEqual(closed["outcome"], "human_stopped", "起点缓存丢了：不能判完成")
        self.assertTrue(closed["note"], "如实说明起点缓存不在")
        self.assertEqual(self.ledger().records("episodes")[-1]["detail"]["note"], closed["note"])
        self.assertEqual(ros._session_state(ros.Context(self.tmp, TODAY, ""), session), "ended")
        self.assertIn("No session open today", self.refusal("close", lang="en"))
        self.assertIn("already ended", self.refusal("close", "--session", session, lang="en"))

    def test_sessions_from_earlier_days_are_named_never_guessed(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        old = self.ros("today", "--for", "alpha", today=date(2026, 9, 19))["session_id"]
        self.assertIn("No session open today", self.refusal("close", lang="en"), "裸 close 不去收前一天的会话")
        view = self.ros("today")
        self.assertEqual(view["stale_sessions"], [old], "今日里列出前几天没收尾的会话")
        draft = self.tmp / "draft.md"
        draft.write_text(self.RUN_DRAFT.format(id="card", pin=pin), encoding="utf-8")
        focused = self.ros("today", "--for", "alpha")["session_id"]
        got = self.ros("propose", "judgment", "--file", str(draft), "--target", "01_knowledge/projects/alpha.md")
        self.assertEqual(got["session_id"], focused, "承诺的来源卡片按该承诺归属会话")
        self.assertIn("Several sessions are open", self.refusal("close", lang="en"))
        self.ros("close", "--for", "alpha")
        self.ros("close")
        self.assertEqual(self.ros("close", "--session", old)["session_id"], old, "前一天的会话点名才收")
        self.assertIn("already ended", self.refusal("close", "--session", old, lang="en"), "一个会话只结束一次")

    def test_a_lost_cache_still_lists_judgments_awaiting_confirmation(self) -> None:
        session = self.ros("today")["session_id"]
        self.add_alpha_judgment()  # written straight into a card, never admitted
        next(self.tmp.rglob(f"sessions/{session}.json")).unlink()
        closed = self.ros("close")
        self.assertIn("j-alpha-scope", [row["judgment_id"] for row in closed["judgment_changes"]],
                      "起点缓存丢了，未准入的判断块照样列出待确认")
        self.assertTrue(closed["note"])

    # executors (CR-3 / CR-9 / CA-2 / CA-2b) ------------------------------------------------------
    def test_cr3_a_real_backend_dispatches_only_when_declared_and_only_inside_the_launch_boundary(self) -> None:
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertIsNone(dispatchable(ctx, "codex"), "没有声明就不可派发：派发会把上下文送出去，默认不做")
        for value in (False, "false", "true", 1, None):
            self.edit_config(providers={"codex": {"dispatchable": value}})
            self.assertIsNone(dispatchable(ros.Context(self.tmp, TODAY, ""), "codex"))
        self.edit_config(providers={"codex": {"dispatchable": True, "reasoning": "low"}})
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.assertIsNotNone(dispatchable(ros.Context(self.tmp, TODAY, ""), "codex"))
        self.assertIsNone(dispatchable(ros.Context(self.tmp, TODAY, ""), "other"), "只有本版带的参考适配器")
        public = ros.Context(self.tmp, TODAY, "")
        public.runtime_scope = "public_starter"
        self.assertIsNone(dispatchable(public, "codex"), "公开版只抄不发")
        self.ros("today")
        draft = self.RUN_DRAFT.format(id="local", pin=pin)
        output = "\n".join(json.dumps(event) for event in [
            {"type": "thread.started", "thread_id": "fixture-thread"},
            {"type": "item.completed", "item": {"type": "command_execution", "aggregated_output": draft}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Inspecting the evidence."}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": draft}},
            {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 20}},
        ])
        before = self.repository_files()
        resolve, runner, seen = self.local_codex(output)
        with resolve, runner:
            run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:codex")
        self.assertTrue(run["candidates"], "回来的草稿走的还是候选那条路，不直接写入")
        self.assertEqual(len(run["candidates"]), 1, "工具输出与中间消息不能被重复提案")
        self.assertEqual(self.repository_files(), before, "收回结果不等于准入")
        self.assertNotIn("j-local", self.boundary().snapshot.judgments)
        self.ros("admit", run["candidates"][0])
        self.assertIn("j-local", self.boundary().snapshot.judgments, "测试夹具显式确认后才写入")
        profile = " ".join(seen["args"])
        self.assertIn('default_permissions="researchos-runner-v1"', profile)
        self.assertIn("network={enabled=false}", profile, "断网")
        self.assertIn('":root"="deny"', profile)
        self.assertIn(f'"{seen["cwd"]}"="read"', profile, "仅允许空临时工作目录")
        self.assertNotIn(f'"{os.path.realpath(self.tmp)}"="read"', profile, "不能绕过上下文筛选去读仓库")
        self.assertNotIn(f'"{ROOT.resolve()}"="read"', profile, "安装根也不能成为旁路")

        self.assertFalse(Path(seen["cwd"]).exists(), "完成后清除临时目录")
        self.assertIn(".aws", profile, "凭据目录明确 deny")
        self.assertIn("--ignore-user-config", seen["args"])
        self.assertNotIn(str(Path.home() / ".codex"), seen["env"].get("CODEX_HOME", ""), "用一次性的私有 home")
        self.assertIn("alpha", seen["prompt"], "执行者只拿到上下文构建器交付的材料")

    def test_cr3_claude_code_backend_dispatches_inside_the_same_boundary_answer_only(self) -> None:
        """The second local reference adapter: declared the same way, bounded the same way, answers only."""
        from unittest import mock
        self.edit_config(providers={"claude_code": {"dispatchable": True, "reasoning": "low"}})
        self.assertIsNotNone(dispatchable(ros.Context(self.tmp, TODAY, ""), "claude_code"))
        public = ros.Context(self.tmp, TODAY, "")
        public.runtime_scope = "public_starter"
        self.assertIsNone(dispatchable(public, "claude_code"), "公开版只抄不发")
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.ros("today")
        draft = self.RUN_DRAFT.format(id="claude", pin=pin)
        output = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": draft,
                             "session_id": "fixture", "num_turns": 1})
        seen = {}

        def run(runner, args, timeout=90, input_text=None, env=None):
            seen.update({"args": list(args), "env": dict(env or {}), "prompt": input_text or "", "cwd": str(runner.root)})
            return {"ok": True, "returncode": 0, "seconds": 0.1, "stdout": output}
        before = self.repository_files()
        with mock.patch("researchos_adapters.claude_code_adapter.resolve_claude_executable", lambda *a, **k: Path("/nonexistent/claude")), \
                mock.patch("researchos_adapters.command_runner.CommandRunner.run", run), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret"}):
            run_result = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:claude_code")
        self.assertEqual(len(run_result["candidates"]), 1, "回来的草稿走候选那条路，不直接写入")
        self.assertEqual(self.repository_files(), before, "收回结果不等于准入")
        self.assertNotIn("j-claude", self.boundary().snapshot.judgments)
        self.ros("admit", run_result["candidates"][0])
        self.assertIn("j-claude", self.boundary().snapshot.judgments, "显式确认后才写入")
        self.assertIn("--restricted", seen["args"], "不读用户、项目与本地设置文件，因而不加载其中的 hooks 与插件")
        self.assertNotIn("--bare", seen["args"], "--bare 只认 API key，订阅登录会被当成未登录")
        self.assertEqual("", seen["args"][seen["args"].index("--tools") + 1], "不开任何工具：上下文已在提示里")
        self.assertIn("--strict-mcp-config", seen["args"])
        self.assertNotEqual(os.path.realpath(self.tmp), os.path.realpath(seen["cwd"]), "不能绕过上下文筛选去读仓库")
        self.assertNotEqual(str(ROOT.resolve()), seen["cwd"], "安装根也不能成为旁路")
        self.assertNotEqual(str(Path.home() / ".claude"), seen["env"].get("CLAUDE_CONFIG_DIR"), "私有配置目录，不是用户自己的")
        self.assertNotIn("ANTHROPIC_API_KEY", seen["env"], "不转发任何 API key；登录是研究者自己的")
        self.assertIn("Occlusion results do not transfer yet", seen["prompt"] + output)

    def test_cr3_cli_without_a_final_judgment_never_proposes_tool_output(self) -> None:
        self.edit_config(providers={"codex": {"dispatchable": True}})
        self.ros("today")
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        draft = self.RUN_DRAFT.format(id="not-an-answer", pin=pin)
        tool_output = json.dumps({"type": "item.completed", "item": {
            "type": "command_execution", "aggregated_output": draft}})
        withdrawn = "\n".join(json.dumps({"type": "agent_message", "text": text}) for text in
                              (draft, "Withdraw the earlier draft; there is not enough evidence."))
        outputs = [draft, tool_output, "not json\n[]\nnull\n42\n", withdrawn,
                   tool_output + "\n" + json.dumps({"type": "agent_message", "text": "No judgment."})]
        for output in outputs:
            with self.subTest(output=output):
                resolve, runner, _ = self.local_codex(output)
                with resolve, runner:
                    run = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha",
                                              "--executor", "provider:codex", expect=1)[1])
                self.assertEqual((run["result"], run["candidates"]), ("invalid", []))
                self.assertIn(run["run_id"], self.ledger().unresolved_runs(""))
        self.assertFalse(self.ledger().candidates())

    def test_cr3_cli_timeout_and_interruption_record_unknown_effects(self) -> None:
        from unittest import mock
        from researchos_adapters.run_state import run_state_ledger
        self.edit_config(providers={"codex": {"dispatchable": True}})
        self.edit_config(run_timeout=123)
        self.ros("today")
        for effect, expected_error in ((subprocess.TimeoutExpired("fixture-codex", 1), "runner_execution_failed"),
                                       (KeyboardInterrupt(), "provider_interrupted")):
            with self.subTest(error=expected_error), mock.patch(
                    "researchos_adapters.provider_adapter.resolve_codex_executable", return_value=Path("/nonexistent/codex")), \
                    mock.patch("researchos_adapters.command_runner.subprocess.run", side_effect=effect) as launched:
                failed = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha",
                                             "--executor", "provider:codex", expect=1)[1])
                self.assertEqual(launched.call_args.kwargs["timeout"], 123)
            self.assertEqual((failed["error"], failed["lifecycle"]["side_effects"]), (expected_error, "unknown"))
            ledger = run_state_ledger(self.tmp / RUN_LOG, "private")
            self.assertFalse(ledger.recovery(failed["run_id"])["retry_allowed"])
            self.assertIn(failed["run_id"], self.ledger().unresolved_runs(""))

    def test_cc11_provider_unknown_can_be_explicitly_closed_without_fabricating_a_result(self) -> None:
        from researchos_adapters.run_state import run_state_ledger
        self.ros("today")
        before = self.repository_files()
        for ok in (False, True):
            patch, _ = self.fake_provider("No usable judgment.", ok=ok)
            with patch:
                run = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha",
                                          "--executor", "provider:fake", expect=1)[1])
            self.assertIn(run["run_id"], self.ledger().unresolved_runs(""))
            self.assertIn("needs --reason", self.refusal("collect", run["run_id"], "--abandon"))
            # A local file cannot replace a provider response or impersonate its provenance.
            self.assertIn("no copy-packet run", self.refusal("collect", run["run_id"], "--file", "unused.md"))
            abandoned = self.ros("collect", run["run_id"], "--abandon", "--reason", "Stopped; effects remain unknown.")
            self.assertEqual((abandoned["result"], abandoned["side_effects"]), ("abandoned", "unknown"))
            self.assertNotIn(run["run_id"], self.ledger().unresolved_runs(""))
            self.assertIn("already resolved", self.refusal("collect", run["run_id"], "--abandon", "--reason", "again"))
            ledger = run_state_ledger(self.tmp / RUN_LOG, "private")
            self.assertFalse(ledger.recovery(run["run_id"])["retry_allowed"], "结案未知不等于批准重发")
        self.assertFalse(self.ledger().candidates())
        self.assertEqual(before, self.repository_files())
        self.assertIn("no run", self.refusal("collect", "foreign-run", "--abandon", "--reason", "not ours"))

    def test_cr3_a_boundary_that_cannot_be_built_launches_nothing(self) -> None:
        from unittest import mock
        from researchos_adapters.runner_permissions import RunnerPermissionError
        self.edit_config(providers={"codex": {"dispatchable": True}})
        self.ros("today")
        def refuse(**kwargs):
            raise RunnerPermissionError("cannot verify")
        with mock.patch("researchos_adapters.runner_permissions.runner_launch_permissions", refuse):
            failed = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:codex", expect=1)[1])
        self.assertEqual(failed["error"], "runner_boundary_unavailable")
        self.assertEqual(failed["lifecycle"]["side_effects"], "none", "边界建不起来就没发出去，可以重试")
        self.assertEqual(self.ledger().unresolved_runs(""), [],
                         "什么都没发生：不是运行观测未知")

    def test_cr3_fake_provider_and_scripted_session_agent_share_one_protocol(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.ros("today")
        before = self.repository_files()
        # The scripted session Agent: context out, drafts in, through ros.
        pack = self.ros("context", "commitment:alpha")["pack"]
        draft = self.tmp / "draft.md"
        draft.write_text(self.RUN_DRAFT.format(id="agent", pin=pin), encoding="utf-8")
        by_agent = self.ros("propose", "judgment", "--file", str(draft), "--target", "commitment:alpha")["candidates"]
        # The fake provider: the same context builder, the same candidate path.
        patch, seen = self.fake_provider(self.RUN_DRAFT.format(id="provider", pin=pin))
        with patch:
            run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:fake")
        from researchos_adapters.provider_adapter import ExecutionRequest
        self.assertIsInstance(seen[0], ExecutionRequest)
        self.assertIsNone(seen[0].extension, "中立请求不携带任何后端私有字段")
        self.assertIn(pack.split("\n", 1)[0], seen[0].prompt, "执行者只从同一个上下文构建器取材料")
        candidates = self.ledger().candidates()
        agent, provider = candidates[by_agent[0]], candidates[run["candidates"][0]]
        self.assertEqual(set(agent["envelope"]), set(provider["envelope"]), "同一种候选")
        self.assertEqual((agent["payload"]["executor"], provider["payload"]["executor"]), ("session_agent", "provider:fake"))
        self.assertEqual(provider["payload"]["run_id"], run["run_id"])
        for row in (agent, provider):
            self.assertEqual(row["payload"]["admission_state"]["decision_state"], "proposed", "只是候选，未准入")
        self.assertEqual(self.repository_files(), before, "越权写入为 0：没有一张卡片被改动")
        # Five axes: completed run, writeback result, proposed admission -> review; the session stays open.
        self.assertEqual(run["lifecycle"]["derived"]["state"], "result_ready")
        self.assertEqual(run["lifecycle"]["derived"]["primary_action"], "open_review")
        from researchos_adapters.run_state import run_state_ledger
        record = run_state_ledger(self.tmp / RUN_LOG, "private").reconcile(client_request_id=run["run_id"])
        self.assertEqual((record["run_state"], record["side_effects"]), ("completed", "unknown"),
                         "返回了结果不等于证实没有别的影响")
        attempts = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "attempt"
                    and run["candidates"][0] in r["payload"].get("output_ids", [])]
        self.assertEqual(len(attempts), 1, "一次运行一条 attempt，挂在它的派发决定下")
        self.assertTrue(attempts[0]["decision_id"])
        self.assertEqual(ros._session_state(ros.Context(self.tmp, TODAY, ""), self.ros("today")["session_id"]), "open",
                         "运行完成不结束会话")

    def test_ca2_failed_or_unparseable_run_is_stated_as_it_is_and_never_resent(self) -> None:
        self.ros("today")
        patch, _ = self.fake_provider(ok=False)
        with patch:
            failed = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:fake", expect=1)[1])
        self.assertEqual(failed["error"], "fake_failed")
        self.assertEqual(failed["lifecycle"]["derived"]["state"], "failed_needs_impact_check",
                         "失败且影响未知：先核对影响")
        from researchos_adapters.run_state import run_state_ledger
        ledger = run_state_ledger(self.tmp / RUN_LOG, "private")
        recovery = ledger.recovery(failed["run_id"])
        self.assertEqual((recovery["action"], recovery["retry_allowed"]), ("check_effects", False))
        self.assertFalse(ledger.claim_dispatch(failed["run_id"]), "unknown 只核对不重发")
        patch, _ = self.fake_provider("I think the method is fine.")
        with patch:
            invalid = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:fake", expect=1)[1])
        self.assertEqual((invalid["result"], invalid["candidates"]), ("invalid", []), "读不出判断块：结果无效，照实说")
        self.assertEqual(invalid["lifecycle"]["derived"]["state"], "failed_needs_impact_check")
        # One good block and one bad one: all or none, never a half-recorded result.
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        mixed = self.RUN_DRAFT.format(id="good", pin=pin) + "\n" + self.RUN_DRAFT.format(id="bad", pin=pin).replace(
            "01_knowledge/projects/alpha.md", "01_knowledge/nowhere.md")
        before = set(self.ledger().candidates())
        patch, _ = self.fake_provider(mixed)
        with patch:
            half = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:fake", expect=1)[1])
        self.assertEqual(half["result"], "invalid")
        self.assertEqual(set(self.ledger().candidates()), before, "无效结果不留下可准入的候选")

    def test_ca2_nothing_launched_is_retryable_and_undispatchable_records_nothing(self) -> None:
        self.ros("today")
        before = len(self.ledger().trajectory())
        self.assertIn("not dispatchable", self.refusal("run", "judgment", "--target", "commitment:alpha",
                                                       "--executor", "provider:codex"))
        self.assertEqual(len(self.ledger().trajectory()), before, "派不出去：不记外发、不留运行、不留孤立决定")
        from unittest import mock
        from researchos_adapters.provider_adapter import ProviderExecution

        class Missing:
            def execute(self, request):
                return ProviderExecution("codex", False, "unavailable", 0.0, "", "codex_cli_missing")
        with mock.patch.object(dispatch, "provider_for", lambda config, scope, pid: Missing()):
            missing = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:codex", expect=1)[1])
        self.assertEqual(missing["lifecycle"]["derived"]["state"], "failed_retryable", "启动前就失败：什么都没发出，可重试")
        from researchos_adapters.run_state import run_state_ledger
        self.assertTrue(run_state_ledger(self.tmp / RUN_LOG, "private").recovery(missing["run_id"])["retry_allowed"])

        class Crashing:
            def execute(self, request):
                raise RuntimeError("backend exploded")
        with mock.patch.object(dispatch, "provider_for", lambda config, scope, pid: Crashing()):
            crashed = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "provider:x", expect=1)[1])
        self.assertEqual(crashed["lifecycle"]["derived"]["state"], "failed_needs_impact_check",
                         "后端异常也落成失败，不会永远停在 running")

    def test_an_answer_without_versions_is_checked_against_what_was_sent(self) -> None:
        ref, answer = "01_knowledge/projects/alpha.md", self.tmp / "answer.md"
        card, original = self.tmp / ref, (self.tmp / ref).read_text(encoding="utf-8") + "\n## Data\nRun one.\n"
        card.write_text(original, encoding="utf-8")
        draft = "> [!judgment] j-{id}\n> 结论：Occlusion results do not transfer yet\n> 依据：{basis}\n{more}"

        def version(name: str = ref) -> str:
            return self.boundary().snapshot.resolve(name)[1][:8]

        def sent() -> str:
            return self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", answer="y")["run_id"]

        def back(run: str, name: str, basis: str, more: str = "", code: int = 0) -> dict:
            answer.write_text(draft.format(id=name, basis=basis, more=more), encoding="utf-8")
            return json.loads(self.run_ros("collect", run, "--file", str(answer), expect=code)[1])

        def kept(got: dict) -> dict:
            return self.ledger().candidates()[got["candidates"][0]]["payload"]

        self.ros("today")
        before = version()
        got = back(sent(), "same", f"{ref} · {ref}#Data", f"> 重看：when it is redone · {ref}\n")
        self.assertEqual([[name, pin[:8]] for name, pin in kept(got)["judgment"]["basis"]], [[ref, before], [f"{ref}#Data", version(f"{ref}#Data")]], "没改过就照常通过")
        self.assertTrue(kept(got)["judgment"]["fields"]["revisit"].endswith(f"{ref}@{before}"), "重看里的依据也写上发出时的版本")
        run = sent()
        card.write_text(original + "\nThe comparison was redone.\n", encoding="utf-8")
        for name, basis, more in (("bare", ref, ""), ("section", f"{ref}#Data", ""), ("stale", f"{ref}@{before}", ""), ("mixed", f"commitment:alpha, {ref}", ""),
                                  ("revisit", "commitment:alpha", f"> 重看：when it is redone · {ref}\n")):
            got = back(run, name, basis, more, code=1)
            self.assertEqual((got["candidates"], got["lifecycle"]["run"]), ([], "running"), name)
            self.assertIn("basis version changed", got["problem"], name)
        self.assertIn("cannot be checked", back(run, "unsent", f"{ref}@{version()} · {self.CARD}", code=1)["problem"], "同一行里有一条没发过，也整条退回")
        self.assertIn(f"{ref}@{version()}", json.dumps(kept(back(run, "reread", f"{ref}@{version()}"))), "写明新版本就是读过新版本")
        candidate = back(sent(), "later", ref)["candidates"][0]
        card.write_text(original, encoding="utf-8")
        self.assertIn("basis version changed", self.refusal("admit", candidate), "候选之后再变，仍在准入时拦下")

    def test_the_version_sent_is_the_one_the_packet_was_built_from(self) -> None:
        from unittest import mock
        ref, answer = "01_knowledge/projects/alpha.md", self.tmp / "answer.md"
        built = context_pack.build_context_pack

        def then_edited(*args, **kwargs):  # the card changes between building the packet and recording its dispatch
            pack = built(*args, **kwargs)
            (self.tmp / ref).write_text("---\ntitle: Alpha\nid: alpha-project\nsensitivity: internal\n---\n# Alpha\nEvidence v2\n\n## Data\nRun two.\n", encoding="utf-8")
            return pack

        with (self.tmp / ref).open("a", encoding="utf-8") as handle:
            handle.write("\n## Data\nRun one.\n")
        self.ros("today")
        with mock.patch.object(ros, "build_context_pack", then_edited):
            run = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", answer="y")["run_id"]
        for name, basis in (("whole", ref), ("part", f"{ref}#Data")):
            answer.write_text(f"> [!judgment] j-{name}\n> 结论：Old text\n> 依据：{basis}\n", encoding="utf-8")
            self.assertIn("basis version changed", json.loads(self.run_ros("collect", run, "--file", str(answer), expect=1)[1])["problem"])

    def test_a_missing_or_empty_sent_version_refuses_an_unversioned_answer(self) -> None:
        from researchos_adapters.writeback import WritebackError, as_sent
        ref = "01_knowledge/projects/alpha.md"
        with (self.tmp / ref).open("a", encoding="utf-8") as handle:
            handle.write("\n## Data\nRun one.\n")
        snapshot = self.boundary().snapshot
        for line in (f"> 依据：{ref}\n", f"> 依据：{ref}#Data\n", f"> 依据：commitment:alpha@{snapshot.resolve('commitment:alpha')[1][:8]}\n> 重看：later · {ref}\n"):
            draft = parse_judgments(f"> [!judgment] j-old\n> 结论：Old\n{line}", "x.md")[0][0]
            for sent in ({}, {ref: ""}, {ref: None}):  # a run from before versions were kept, or a record that lost one
                with self.assertRaisesRegex(WritebackError, "cannot be checked"):
                    as_sent(snapshot, draft, sent)
            as_sent(snapshot, draft, {ref: snapshot.resolve(ref)[1]})

    def test_copy_packet_round_trip_and_executor_provenance_is_not_forgeable(self) -> None:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.assertIn("session opened today", self.refusal("run", "judgment", "--target", "commitment:alpha",
                                                           "--executor", "copy_packet"))
        self.ros("today")
        sent = self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet")
        self.assertIn("[!judgment]", Path(sent["packet"]).read_text(encoding="utf-8"))
        self.assertEqual(sent["lifecycle"]["derived"]["state"], "verify_delivery", "交出去的包：送达未知，只核对")
        delivered = [r["payload"]["detail"] for r in self.ledger().trajectory()
                     if r["payload"].get("detail", {}).get("action") == "context_delivered"][-1]
        self.assertEqual(delivered["service"], "unknown", "任务包只是本地文件：去向未知，不记为已外发")
        answer = self.tmp / "answer.md"
        answer.write_text("not a judgment", encoding="utf-8")
        unreadable = json.loads(self.run_ros("collect", sent["run_id"], "--file", str(answer), expect=1)[1])
        self.assertEqual(unreadable["lifecycle"]["run"], "running", "读不出的回答不终结运行，可再交一次")
        closed = self.ros("close")
        self.assertIn(sent["run_id"], closed["open_runs"], "会话结束不结束运行，收尾时列出仍在追踪的运行")
        answer.write_text(self.RUN_DRAFT.format(id="copied", pin=pin), encoding="utf-8")
        got = self.ros("collect", sent["run_id"], "--file", str(answer))
        self.assertEqual(got["lifecycle"]["derived"]["state"], "late_result_ready", "会话结束后才到的结果")
        self.assertEqual(self.ledger().candidates()[got["candidates"][0]]["payload"]["executor"], "copy_packet")
        self.assertIn("already collected", self.refusal("collect", sent["run_id"], "--file", str(answer)))
        self.assertIn("no copy-packet run", self.refusal("collect", "ros-run-forged", "--file", str(answer)))
        self.assertIn("ros run", self.refusal("propose", "judgment", "--file", str(answer), "--target",
                                              "commitment:alpha", "--executor", "provider:fake"),
                      "会话不能冒称 provider 的产出")
        self.assertIn("session Agent", self.refusal("run", "judgment", "--target", "commitment:alpha",
                                                    "--executor", "session_agent"))

    def test_cr18_closing_an_episode_is_a_receipted_decision(self) -> None:
        self.labelled = False
        self.write(self.EPISODE, self.EPISODE_TEXT)
        path = self.tmp / self.EPISODE
        self.assertIn(self.EPISODE, self.live())

        # A hand edit is not a decision: without a receipt the episode stays in scope and is reported.
        self.write(self.EPISODE, self.EPISODE_TEXT.replace("open", "closed"))
        result = self.boundary()
        self.assertIn(self.EPISODE, result.scope.members, "改字段不推定关闭")
        self.assertTrue(any(self.EPISODE in problem and "without episode_closure_receipt" in problem
                            for problem in result.problems))
        self.write(self.EPISODE, self.EPISODE_TEXT)

        # The closure is a candidate first: nothing is written before admission.
        self.refusal("propose", "episode-close", "--target", "01_knowledge/projects/alpha.md", "--reason", "x")
        candidate = self.ros("propose", "episode-close", "--target", self.EPISODE,
                             "--reason", "round finished")["candidates"][0]
        self.assertEqual(path.read_text(encoding="utf-8"), self.EPISODE_TEXT)
        self.assertIn(self.EPISODE, self.live())

        closed = self.ros("admit", candidate, answer="y")
        receipt_id = closed["closure_receipt"]
        self.assertTrue(receipt_id.startswith("episode-close-"))
        self.assertTrue(path.exists(), "关闭是退出取值范围，不是删除")
        text = path.read_text(encoding="utf-8")
        self.assertIn(f"episode_closure_receipt: {receipt_id}\n", text, "回执 id 写回来源 frontmatter")
        self.assertTrue(text.endswith("---\n# Round 1\nWhat this round found.\n"), "正文逐字保留")
        result = self.boundary()
        self.assertNotIn(self.EPISODE, result.scope.members, "关闭后退出 cl(n)")
        self.assertFalse([p for p in result.problems if self.EPISODE in p])
        self.assertEqual(result.snapshot.resolve(self.EPISODE)[0], self.EPISODE, "仍可作为历史证据被引用")

        # The receipt can be looked up and binds candidate, attempt, admission, staging and a met check.
        receipt = self.ros("receipt", receipt_id)
        self.assertEqual((receipt["episode"], receipt["identity"], receipt["reason"], receipt["candidate_id"],
                          receipt["checks"], receipt["revoked"]),
                         (self.EPISODE, "round-1", "round finished", candidate, ["met"], False))
        self.assertEqual(receipt["candidate_type"], "episode_close")
        self.assertTrue(receipt["attempt_id"], "关闭回执绑定提议时的 attempt")
        self.assertEqual(receipt["admission_state"]["decision_state"], "accepted")
        self.assertTrue(receipt["staging_receipt_id"].startswith("filesystem:"))
        self.refusal("receipt", "episode-close-forged")
        self.refusal("propose", "episode-close", "--target", self.EPISODE, "--reason", "again")
        self.refusal("admit", candidate)

        # Copying a receipt into another file closes neither: one receipt, one record.
        other = "01_knowledge/projects/rounds/round-2.md"
        self.write(other, text.replace("Round 1", "Round 2"))
        result = self.boundary()
        self.assertLessEqual({self.EPISODE, other}, result.scope.members)
        self.assertTrue(any("claimed by 2 records" in p for p in result.problems))
        (self.tmp / other).unlink()

        # A clean clone has no ledger: the source still says closed, and the gap is reported.
        ledger_dir = self.ledger().path.parent
        shutil.move(str(ledger_dir), str(self.tmp / "ledger-aside"))
        result = self.boundary()
        self.assertNotIn(self.EPISODE, result.scope.members, "被 Git 忽略的账缺席不重开情节")
        self.assertTrue(any("cannot be verified" in p for p in result.problems))
        shutil.rmtree(ledger_dir)
        shutil.move(str(self.tmp / "ledger-aside"), str(ledger_dir))

        # Reversible through the same staging owner; the rollback revokes the receipt for good.
        self.ros("admit", "--rollback", closed["transaction_id"], answer="y")  # she closed it at her terminal; undoing needs it too
        self.assertEqual(path.read_text(encoding="utf-8"), self.EPISODE_TEXT)
        self.assertIn(self.EPISODE, self.live())
        self.assertTrue(self.ros("receipt", receipt_id)["revoked"])
        self.write(self.EPISODE, text)  # e.g. a git checkout of the closed version
        result = self.boundary()
        self.assertIn(self.EPISODE, result.scope.members, "撤销的回执不能再关闭它")
        self.assertTrue(any("revoked" in p for p in result.problems))
        self.write(self.EPISODE, self.EPISODE_TEXT)

        # A location change neither closes an open episode nor reopens a closed one.
        moved = "01_knowledge/projects/archive/round-1.md"
        (self.tmp / moved).parent.mkdir(parents=True)
        path.rename(self.tmp / moved)
        self.assertIn(moved, self.live(), "移入 archive 目录不推定关闭")
        candidate = self.ros("propose", "episode-close", "--target", moved, "--reason", "round finished")["candidates"][0]
        self.ros("admit", candidate, answer="y")
        again = "01_knowledge/projects/later/round-1.md"
        (self.tmp / again).parent.mkdir(parents=True)
        (self.tmp / moved).rename(self.tmp / again)
        result = self.boundary()
        self.assertNotIn(again, result.scope.members, "身份不含目录：搬动已关闭的情节不重开它")
        self.assertFalse([p for p in result.problems if again in p])

    def test_a_closure_keeps_crlf_and_undoes_itself_when_it_cannot_be_recorded(self) -> None:
        crlf = self.EPISODE_TEXT.replace("\n", "\r\n")
        (self.tmp / self.EPISODE).parent.mkdir(parents=True, exist_ok=True)
        (self.tmp / self.EPISODE).write_bytes(crlf.encode("utf-8"))
        candidate = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "done")["candidates"][0]
        original = Ledger.effect

        def broken(*args, **kwargs):
            raise OSError("disk full")
        Ledger.effect = broken
        try:
            message = self.refusal("admit", candidate, answer="y")
        finally:
            Ledger.effect = original
        self.assertIn("rolled back", message)
        self.assertEqual((self.tmp / self.EPISODE).read_bytes(), crlf.encode("utf-8"), "未记账的写入被撤回")
        self.assertFalse(self.ledger().candidates()[candidate]["payload"].get("admitted"))
        self.ros("admit", candidate, answer="y")
        landed = (self.tmp / self.EPISODE).read_bytes().decode("utf-8")
        self.assertNotIn("\n", landed.replace("\r\n", ""), "行尾保持 CRLF")
        self.assertTrue(landed.endswith("---\r\n# Round 1\r\nWhat this round found.\r\n"))
        self.assertNotIn(self.EPISODE, self.live())

    def test_propose_and_admit_read_episode_state_the_same_way(self) -> None:
        self.write(self.EPISODE, "---\ntitle: R\nepisode_state: open\nepisode_state: open  # still\n---\n# R\n")
        self.refusal("propose", "episode-close", "--target", self.EPISODE, "--reason", "x")
        self.write(self.EPISODE, "---\ntitle: R\nepisode_state: in-progress\n---\n# R\n")
        self.refusal("propose", "episode-close", "--target", self.EPISODE, "--reason", "x")

    def test_a_closure_proposal_binds_the_version_it_was_made_on(self) -> None:
        self.write(self.EPISODE, self.EPISODE_TEXT)
        candidate = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "done")["candidates"][0]
        self.write(self.EPISODE, self.EPISODE_TEXT + "A late finding.\n")
        self.refusal("admit", candidate, answer="y")
        self.assertIn(self.EPISODE, self.live(), "过期的提议不落地")
        self.assertIn("A late finding.", (self.tmp / self.EPISODE).read_text(encoding="utf-8"))

    # admission chain (HJ-2 / HJ-3 / HJ-3b) ---------------------------------------------------------
    def test_hj1_ros_admission_requires_human_decision_record(self) -> None:
        candidate = self.propose_beta()
        self.assertEqual(self.admit_decisions(), [], "提议本身不是决定")
        self.assertFalse(any(row["kind"] == "effect" for row in self.ledger().trajectory()), "提议不产生效果")

        # Run by an agent or script (no terminal): recorded as asserted by the invoker, not as the researcher's.
        self.ros("admit", candidate)
        rows = self.ledger().trajectory()
        decision = self.admit_decisions()[-1]
        self.assertEqual(decision["payload"]["permission_state"], "invoker_asserted")
        self.assertTrue(decision["payload"]["detail"]["decision_evidence"].startswith("channel:non_tty"))
        self.assertEqual(decision["payload"]["candidate_ids"], [candidate])
        effect = next(row for row in rows if row["kind"] == "effect"
                      and row["payload"]["changes"][0]["change"] == "judgment_admitted")
        attempt = next(row for row in rows if row["id"] == effect["payload"]["attempt_id"])
        self.assertEqual((attempt["kind"], attempt["payload"]["decision_id"], attempt["payload"]["status"]),
                         ("attempt", decision["id"], "applied"), "决定 → 尝试 → 效果")
        self.assertLess(rows.index(decision), rows.index(attempt))
        self.assertLess(rows.index(attempt), rows.index(effect))

        # A target that is not there is refused before anything is decided.
        before = len(self.admit_decisions())
        self.refusal("admit", "--confirm", "j-does-not-exist")
        self.refusal("admit", "--reconfirm", "j-nope")
        self.assertEqual(len(self.admit_decisions()), before, "被拒的准入不留下决定")

    def test_only_a_terminal_answer_is_recorded_as_the_researchers_decision(self) -> None:
        self.add_alpha_judgment()

        self.assertRegex(self.refusal("admit", "--confirm", "j-alpha-scope", answer="n"), "declined|在终端拒绝了")
        self.assertEqual(self.admit_decisions(), [], "终端拒绝即不准入，也不留决定")
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        decision = self.admit_decisions()[-1]
        self.assertEqual((decision["payload"]["permission_state"], decision["payload"]["detail"]["decision_evidence"]),
                         ("researcher_decision", "terminal_confirmation"))

    def test_a_relayed_admission_is_labelled_relayed_in_admit_and_close(self) -> None:
        """Soul §3：代理转述的准入照常算准入，但 admit 与 close 都要说是转述，不说成研究者本人的回答。"""
        self.ros("today")
        relayed = self.ros("admit", self.propose_beta())
        self.assertTrue(relayed["relayed"])
        text = self.run_ros("close", json_out=False)[1]
        line = next(row for row in text.splitlines() if relayed["judgment_id"] in row and "invoker_asserted" in row)
        self.assertRegex(line, "本次会话已准入|admitted in this session")

    def ros_expect_1(self, *argv: str) -> dict:
        return json.loads(self.run_ros(*argv, expect=1)[1])

    def basis_finding(self, judgment_id: str) -> bool:
        return any(f.rule_id == "basis_recheck" and f.binding_key == f"judgment:{judgment_id}"
                   for f in self.boundary().findings.values())

    def test_a_relayed_admission_is_rechecked_and_says_it_is_not_yet_confirmed(self) -> None:
        """v1.8.1 (Shiyu 12-23, changes 12-18 ①): a relayed judgment is listed for her confirmation, and a changed
        basis is raised on it at once, marked as not yet confirmed; a judgment resting on it is told."""
        self.ros("today")
        jid = self.ros("admit", self.propose_beta())["judgment_id"]
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], [jid])
        self.assertFalse(self.basis_finding(jid), "依据没变：转述本身不开复核")
        self.write(self.CARD, (self.tmp / self.CARD).read_text(encoding="utf-8") + "\nReviews are back\n")
        self.assertTrue(self.basis_finding(jid), "转述准入、她未确认：依据变了照样提出来")
        details = next(f.details for f in self.boundary().findings.values() if f.binding_key == f"judgment:{jid}")
        self.assertTrue(any("代理转述准入" in d or "agent's relay" in d for d in details), details)
        self.assertIn(f"ros admit --confirm {jid}", self.run_ros("--lang", "en", "today", json_out=False)[1])
        self.assertFalse(self.ros_expect_1("admit", "--confirm", jid)["applied"], "代理转述的确认不生效")
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], [jid])
        self.ros("admit", "--confirm", jid, answer="y")
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], [])
        self.assertTrue(self.basis_finding(jid), "确认的是这条判断，不是变过的依据：复核仍开着")

    def test_a_relayed_admission_is_written_as_relayed_until_she_confirms_it(self) -> None:
        """The card travels without the ledger: only her own confirmation is written as one, and it keeps the admission."""
        self.ros("today")
        relayed = self.ros("admit", self.propose_beta())
        block = lambda: self.boundary().snapshot.judgments[relayed["judgment_id"]]
        before = block()
        self.assertRegex(before.fields["confirmed"], "待本人确认|awaiting the researcher")
        self.ros_expect_1("admit", "--confirm", before.id)
        self.assertEqual(block().raw, before.raw, "代理转述的确认不改卡")
        self.ros("admit", "--confirm", before.id, answer="y")
        after = block()
        self.assertEqual(after.fields["confirmed"], TODAY.isoformat())
        self.assertEqual((after.basis, after.conclusion), (before.basis, before.conclusion), "只改确认一行")
        states = self.boundary().states
        for kind in ("admitted_judgments", "confirmed_judgments"):
            self.assertIn(after.block_hash, states[kind][after.id], kind)
        self.assertFalse(self.open_rules(self.boundary()).get("confirm_judgment_change"), "改写的确认行不再要她确认一次")

    def test_a_judgment_resting_on_a_relayed_premise_hears_that_its_basis_changed(self) -> None:
        self.ros("today")
        draft = self.tmp / "draft.md"
        for jid, basis, answer in (("j-p", "01_knowledge/projects/alpha.md", None), ("j-down", "judgment:j-p", "y")):
            draft.write_text(f"> [!judgment] {jid}\n> 结论：{jid}\n> 依据：{basis}\n", encoding="utf-8")
            cid = self.ros("propose", "judgment", "--file", str(draft), "--target", self.CARD)["candidates"][0]
            self.ros("admit", cid, **({"answer": answer} if answer else {}))
        self.assertFalse(self.basis_finding("j-p") or self.basis_finding("j-down"))
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        found = [f for f in self.boundary().findings.values() if f.rule_id == "basis_recheck"]
        self.assertEqual([f.binding_key for f in found], ["judgment:j-p"], "只列前提一项，下游写在它下面")
        self.assertTrue(any(d.startswith("j-down") for d in found[0].details), found[0].details)

    def test_a_requirement_closed_by_a_revised_rule_records_the_version_that_closed_it(self) -> None:
        issue = self.open_rules(self.boundary())["deadline_warning"][0]
        path = "config/extensions/rules/deadline-warning.json"
        data = json.loads((self.tmp / path).read_text(encoding="utf-8"))
        data["trigger"]["days"], data["version"] = 1, "1.1.0"
        self.write(path, json.dumps(data))
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved")
        rows = [r["payload"] for r in self.ledger().trajectory() if r["payload"].get("binding", {}).get("issue_id") == issue]
        self.assertEqual({r["binding"]["rule_version"] for r in rows if r.get("result") == "met" or r.get("to") == "resolved"}, {"1.1.0"})
        self.assertEqual(self.ledger().requirements()[issue]["rule_version"], "1.0.0", "登记时的版本照旧留着")

    def test_a_terminal_admission_opens_a_basis_recheck_as_before(self) -> None:
        self.ros("today")
        jid = self.ros("admit", self.propose_beta(), answer="y")["judgment_id"]
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], [])
        self.write(self.CARD, (self.tmp / self.CARD).read_text(encoding="utf-8") + "\nReviews are back\n")
        self.assertTrue(self.basis_finding(jid))

    def test_a_terminal_admission_is_not_labelled_relayed(self) -> None:
        self.ros("today")
        mine = self.ros("admit", self.propose_beta(), answer="y")
        self.assertFalse(mine["relayed"])
        closed = self.ros("close")
        self.assertTrue(all(not row.get("relayed") for row in closed["judgment_changes"]))

    def test_a_candidate_declined_at_the_terminal_is_recorded_rejected_and_listed_at_close(self) -> None:
        """Soul §1：研究者在终端对候选答否也是她的决定，记录在案，候选终止为 rejected，来源不变。"""
        self.ros("today")
        candidate = self.propose_beta()
        card = (self.tmp / self.CARD).read_bytes()
        before = len(self.ledger().trajectory())
        out = self.ros("admit", candidate, answer="n")
        rows = self.ledger().trajectory()
        self.assertEqual(len(rows), before + 1, "只记一条决定，没有尝试或效果")
        decision = rows[-1]
        self.assertEqual(decision["id"], out["decision_id"])
        payload = decision["payload"]
        self.assertEqual((decision["kind"], payload["operation"], payload["permission_state"],
                          payload["detail"]["decision_evidence"], payload["detail"]["action"], payload["candidate_ids"]),
                         ("decision", "retire", "researcher_decision", "terminal_declined", "candidate_rejected",
                          [candidate]))
        stored = self.ledger().candidates()[candidate]["payload"]
        self.assertEqual((stored["admission_state"]["decision_state"], stored["admission_state"]["mutation_state"],
                          stored["declined_by"]), ("rejected", "not_requested", decision["id"]))
        self.assertEqual((self.tmp / self.CARD).read_bytes(), card, "拒绝不写入来源")
        # A declined candidate stays declined: admitting it again, at the terminal or not, needs a new proposal.
        self.assertIn("propose again", self.refusal("admit", candidate, answer="y"))
        self.assertIn("propose again", self.refusal("admit", candidate))
        self.assertEqual(len(self.ledger().trajectory()), before + 1)
        self.assertEqual((self.tmp / self.CARD).read_bytes(), card)
        data, text = self.capture_ros("close")
        self.assertEqual([(r["candidate_id"], r["how"], r["object_id"]) for r in data["declined_candidates"]],
                         [(candidate, "admit_candidate", "j-beta-next")])
        self.assertIn(candidate, text)
        self.assertEqual(data["pending_candidates"], [], "a declined candidate is decided, not pending")

    def test_close_lists_candidates_returned_in_the_session_and_not_yet_decided(self) -> None:
        self.ros("today")
        candidate = self.propose_beta()
        card = (self.tmp / self.CARD).read_bytes()
        stored = self.ledger().candidates()[candidate]["payload"]["judgment"]
        data, text = self.capture_ros("close")
        self.assertEqual(data["pending_candidates"], [{"candidate_id": candidate, "target": self.CARD, "judgment_id": "j-beta-next",
                                                       "conclusion": stored["fields"]["conclusion"], "basis": [ref for ref, _ in stored["basis"]]}])
        self.assertIn(candidate, text)
        self.assertEqual((self.tmp / self.CARD).read_bytes(), card, "listing a candidate decides nothing")

    def test_declining_a_closure_a_rule_revision_or_a_public_admission_at_the_terminal(self) -> None:
        self.labelled = False
        session = self.ros("today")["session_id"]
        self.write(self.EPISODE, self.EPISODE_TEXT)
        closure = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "done")["candidates"][0]
        rule = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), session))["candidates"][0]
        for candidate in (closure, rule):
            self.assertTrue(self.ros("admit", candidate, answer="n")["declined"])
            self.assertEqual(self.ledger().candidates()[candidate]["payload"]["admission_state"]["decision_state"],
                             "rejected")
        self.assertEqual((self.tmp / self.EPISODE).read_text(encoding="utf-8"), self.EPISODE_TEXT)
        self.assertEqual(self.status_descriptor()["version"], "1.0.0", "拒绝不改规则")
        # The public starter admits nothing, so it asks nothing: it shows the planned change and records nothing.
        self.edit_config(runtime_scope="public_starter")
        public = self.propose_beta()
        before = self.ledger().trajectory()
        self.assertFalse(self.ros("admit", public, answer="n")["promoted"])
        self.assertEqual(before, self.ledger().trajectory())
        self.assertEqual(self.ledger().candidates()[public]["payload"]["admission_state"]["decision_state"], "proposed")

    def test_a_refused_write_is_recorded_as_a_refused_attempt(self) -> None:
        candidate = self.propose_beta()
        original = ros._write_through_staging

        def refuse(*args, **kwargs):
            raise ros.FilesystemStagingError("filesystem_staging_invalid")
        ros._write_through_staging = refuse
        try:
            self.refusal("admit", candidate)
        finally:
            ros._write_through_staging = original
        decision = self.admit_decisions()[-1]
        attempts = [row for row in self.ledger().trajectory()
                    if row["kind"] == "attempt" and row["payload"]["decision_id"] == decision["id"]]
        self.assertEqual([row["payload"]["status"] for row in attempts], ["refused"], "失败如实记账")
        self.assertFalse(any(row["kind"] == "effect" and row["payload"]["attempt_id"] == attempts[0]["id"]
                             for row in self.ledger().trajectory()))

    def test_the_public_starter_shows_a_write_instead_of_making_it(self) -> None:
        """公开 starter 不准入长期来源，写入以复制回退呈现。"""
        self.edit_config(runtime_scope="public_starter")
        before = (self.tmp / self.CARD).read_bytes()
        candidate = self.propose_beta()
        shown = self.ros("admit", candidate)
        self.assertEqual(shown["promoted"], False)
        self.assertIn("+> [!judgment] j-beta-next", shown["planned_diff"])
        self.assertEqual((self.tmp / self.CARD).read_bytes(), before, "未写入")
        self.assertEqual(self.admit_decisions(), [], "未作决定")
        self.assertEqual(self.ledger().candidates()[candidate]["payload"]["admission_state"]["mutation_state"],
                         "not_requested")

    def paste(self, relative: str, steps: list, printed: str) -> None:
        """Do what the printed steps say, as a person with an editor would: only text that was printed is pasted."""
        lines = (self.tmp / relative).read_text(encoding="utf-8").splitlines()
        for step in steps:
            self.assertIn("\n\n" + step["text"] + "\n", printed, "the text to paste is printed whole, on its own lines")
            text = step["text"].splitlines()
            if step["action"] in {"replace", "replace_block"}:
                self.assertEqual(lines[step["first_line"] - 1], step["was"])
                lines[step["first_line"] - 1:step["last_line"]] = text
            else:
                self.assertEqual(lines[step["after_line"] - 1], step["was"])
                lines[step["after_line"]:step["after_line"]] = text if step["action"] == "insert_line_after" else ["", *text, ""]
        self.write(relative, "\n".join(lines) + "\n")

    def assert_pasted_as_planned(self, relative: str, shown: dict) -> None:
        added = [line[1:] for line in shown["planned_diff"].splitlines()
                 if line.startswith("+") and not line.startswith("+++") and line[1:].strip()]
        pasted = (self.tmp / relative).read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in added if line not in pasted], [], "every planned line is in the file")

    def test_the_public_starter_prints_text_that_pastes_back_and_confirms(self) -> None:
        """After the diff, the copy fallback prints the whole judgment block and the judgments: line with where
        each goes; pasted as printed, `ros admit --confirm` takes effect. The diff stays, for checking."""
        from researchos_kernel.rules import PURPOSE_VERSION
        portfolio = "06_active_context/research-portfolio.md"
        self.edit_config(runtime_scope="public_starter")
        self.ros("today")
        # A card: the block goes after the last line, under a new Judgments heading.
        shown, text = self.capture_ros("--lang", "zh-CN", "admit", self.propose_beta())
        self.assertIn("+> [!judgment] j-beta-next", text, "the diff is kept")
        self.assertLess(text.index("+> [!judgment] j-beta-next"), text.index("要贴的文本在下面"), "the text to paste follows the diff")
        self.assertIn(f"照上面的说明把文本贴进 {self.CARD} 并保存", text)
        self.assertEqual([step["action"] for step in shown["paste"]], ["insert_after", "insert_after"])
        self.assertIn("2. 在第 5 行（# Beta）之后贴入下面这段，前后各留一个空行：\n\n## Judgments\n", text)
        self.assertTrue(shown["paste"][0]["text"].startswith("> [!judgment] j-beta-next\n> 结论：Survey the reviewers first\n"))
        self.paste(self.CARD, shown["paste"], text)
        self.assert_pasted_as_planned(self.CARD, shown)
        self.assertEqual(self.ros("admit", "--confirm", "j-beta-next", answer="y")["judgment_id"], "j-beta-next")
        # A commitment without a judgments: line: the block at the end of the item, the line under its last field.
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        for name, line_step, was in (("one", "insert_line_after", "- source_path: 01_knowledge/projects/alpha.md"),
                                     ("two", "replace", "- judgments: j-one")):
            self.write("draft.md", self.RUN_DRAFT.format(id=name, pin=pin))
            candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", "commitment:alpha")["candidates"][0]
            shown, text = self.capture_ros("--lang", "en", "admit", candidate)
            self.assertEqual([(step["action"], step["was"]) for step in shown["paste"]][-1], (line_step, was))
            self.assertEqual(shown["paste"][-1]["text"], "- judgments: j-one" + ", j-two" * (name == "two"))
            self.assertTrue(shown["paste"][0]["text"].startswith(f"> [!judgment] j-{name}\n"))
            self.assertIn("The text to paste is below (the diff above is only for checking", text)
            self.assertIn(f"paste the text into {portfolio} as described above and save, then run ros admit --confirm j-{name}", text)
            self.paste(portfolio, shown["paste"], text)
            self.assert_pasted_as_planned(portfolio, shown)
            self.assertEqual(self.ros("admit", "--confirm", f"j-{name}", answer="y")["judgment_id"], f"j-{name}")
            self.assertNotIn("field:alpha#judgments", self.listed_fields(self.ros("today")))
        # A reconfirmation: the whole block is replaced, not single lines of it.
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        new_pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        for lang, said in (("zh-CN", "行的判断块 j-one 整块换成下面这段："), ("en", "Replace the whole judgment block j-one at line(s) ")):
            shown, text = self.capture_ros("--lang", lang, "admit", "--reconfirm", "j-one")
            self.assertIn(said, text)
        (step,) = shown["paste"]
        self.assertEqual((step["action"], step["was"], step["last_line"] - step["first_line"]), ("replace_block", "> [!judgment] j-one", 3))
        self.assertIn(f"01_knowledge/projects/alpha.md@{new_pin}", step["text"])
        self.assertTrue(step["text"].startswith("> [!judgment] j-one\n> Conclusion: Occlusion results do not transfer yet\n"), "the conclusion is untouched")
        self.paste(portfolio, shown["paste"], text)
        self.assert_pasted_as_planned(portfolio, shown)
        blocks = {j.id: j.raw for j in parse_judgments((self.tmp / portfolio).read_text(encoding="utf-8"), portfolio)[0]}
        self.assertEqual(blocks["j-one"], step["text"], "the old block is gone and the printed one stands in its place")
        self.assertEqual(sorted(blocks), ["j-one", "j-two"])
        self.assertEqual(self.ros("admit", "--confirm", "j-one", answer="y")["judgment_id"], "j-one")
        self.assertIn("already confirmed or admitted", self.refusal("admit", "--confirm", "j-one", answer="y"))

    def test_the_private_admission_writes_and_prints_no_text_to_paste(self) -> None:
        shown, text = self.capture_ros("--lang", "zh-CN", "admit", self.propose_beta())
        self.assertNotIn("paste", shown)
        self.assertNotIn("要贴的文本", text)
        self.assertIn("> [!judgment] j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"), "it is written, as before")

    def test_hj2_ros_propose_creates_candidate_envelope_not_private_candidate_store(self) -> None:
        candidate = self.propose_beta()
        ledger = self.ledger()
        self.assertFalse((self.tmp / "06_active_context/work_state/ros/candidates").exists(), "没有私有候选目录")
        self.assertTrue(ledger.candidates_path.exists() and ledger.candidates_path in ledger.family())
        record = ledger.candidates()[candidate]
        envelope = record["envelope"]
        self.assertEqual((envelope["candidate_type"], envelope["required_confirmation"]), ("judgment", "researcher"))
        axes = record["payload"]["admission_state"]
        three = ("decision_state", "mutation_state", "validation_state")
        self.assertEqual({k: axes[k] for k in three},
                         {"decision_state": "proposed", "mutation_state": "not_requested",
                          "validation_state": "unvalidated"}, "提议时就是 proposed")
        self.assertEqual({k: envelope["admission_state"][k] for k in three}, {k: axes[k] for k in three},
                         "每条候选只有一份准入状态")
        self.ros("admit", candidate)
        record = self.ledger().candidates()[candidate]
        axes = record["payload"]["admission_state"]
        self.assertEqual({k: record["envelope"]["admission_state"][k] for k in three}, {k: axes[k] for k in three})
        self.assertEqual((axes["decision_state"], axes["mutation_state"], axes["validation_state"],
                          axes["authority_role"]), ("accepted", "applied", "passed", "normative"), "四轴分立")
        payload = self.ledger().candidates()[candidate]["payload"]
        self.assertFalse({"admitted", "confirmed"} & set(payload), "不存合并的「已确认」状态")
        self.assertIn("already admitted (applied)", self.refusal("admit", candidate))

    def test_hj3_candidate_is_visible_before_any_source_write(self) -> None:
        before = (self.tmp / self.CARD).read_bytes()
        candidate = self.propose_beta()
        self.assertEqual((self.tmp / self.CARD).read_bytes(), before, "提议不写来源")
        self.assertNotIn("j-beta-next", self.boundary().snapshot.judgments)
        self.assertEqual(self.ledger().candidates()[candidate]["envelope"]["summary"], "Survey the reviewers first")
        self.ros("admit", candidate)
        self.assertIn("j-beta-next", self.boundary().snapshot.judgments, "准入后才进入来源")

    def test_staged_card_is_discarded_on_a_locked_conflict(self) -> None:
        from unittest.mock import patch
        from researchos_adapters import filesystem_staging as owner
        target = self.tmp / self.CARD
        original = target.read_bytes()
        later = original + b"later edit"
        lock = owner.runtime_state_transaction
        staged = []

        def race(**kwargs):
            staged.extend(self.tmp.rglob(".artifact-staging/*"))
            target.write_bytes(later)
            return lock(**kwargs)

        with patch.object(owner, "runtime_state_transaction", race), self.assertRaisesRegex(
                ros.FilesystemStagingError, "filesystem_staging_conflict"):
            ros._write_through_staging(ros.Context(self.tmp, TODAY), self.CARD, "pending words",
                                       run_id="race", expected_digest=hashlib.sha256(original).hexdigest())
        self.assertTrue(staged)
        self.assertEqual(target.read_bytes(), later)
        self.assertFalse(any(folder.exists() for folder in staged))

    def test_hj3b_ros_admit_writes_through_staging_with_rollback_receipt(self) -> None:
        before = (self.tmp / self.CARD).read_bytes()
        candidate = self.propose_beta()
        landed = self.ros("admit", candidate)
        after = (self.tmp / self.CARD).read_bytes()
        stored = self.tmp / "06_active_context/work_state/.artifact-rollbacks" / landed["transaction_id"] / "receipt.json"
        receipt = json.loads(stored.read_text(encoding="utf-8"))
        self.assertEqual(receipt["receipt_id"], landed["receipt_id"])
        change = next(c for c in receipt["changes"] if c["path"] == self.CARD)
        self.assertEqual((change["prior_digest"], change["new_digest"]),
                         (hashlib.sha256(before).hexdigest(), hashlib.sha256(after).hexdigest()), "精确目标与前后哈希")
        effects = [row for row in self.ledger().trajectory() if row["kind"] == "effect"
                   and row["payload"]["detail"].get("receipt_id") == landed["receipt_id"]]
        self.assertEqual(len(effects), 1, "账里的 effect 绑定回执")

        self.ros("admit", "--rollback", landed["transaction_id"])
        self.assertEqual((self.tmp / self.CARD).read_bytes(), before, "回滚恢复前像")
        self.assertNotIn("j-beta-next", self.boundary().snapshot.judgments)
        trajectory = self.ledger().trajectory()
        self.assertTrue(any(row["id"] == effects[0]["id"] for row in trajectory), "回滚不删历史")
        self.assertTrue(any(row["kind"] == "effect" and any(c["change"] == "writeback_rolled_back"
                                                            for c in row["payload"]["changes"]) for row in trajectory))
        axes = self.ledger().candidates()[candidate]["payload"]["admission_state"]
        self.assertEqual(axes["mutation_state"], "rolled_back", "候选的修改轴记下回滚")
        self.assertIn("already admitted (rolled_back)", self.refusal("admit", candidate))

        # The ledger's admitted set honours the rollback: the same block pasted back needs confirming.
        self.write(self.CARD, after.decode("utf-8"))
        self.assertIn("confirm_judgment_change", self.open_rules(self.boundary()), "回滚过的准入不算准入")

    def test_the_public_starter_refuses_to_roll_back_a_write(self) -> None:
        # align-v8 L1: a rollback receipt left by an earlier private run must not let the copy-only starter write.
        landed = self.ros("admit", self.propose_beta())
        after = (self.tmp / self.CARD).read_bytes()
        self.edit_config(runtime_scope="public_starter")
        self.assertIn("copy-only", self.refusal("admit", "--rollback", landed["transaction_id"]))
        self.assertEqual((self.tmp / self.CARD).read_bytes(), after, "公开 starter 不回滚来源")

    # completion and Out (CC-7 / CC-8) -------------------------------------------------------------
    def test_cc7_run_reports_complete_only_when_scope_is_closed_or_held(self) -> None:
        view = self.ros("today")
        self.assertFalse(view["completion"]["done"])
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "human_stopped", "未完成时收尾：如实记为研究者喊停")
        self.assertTrue(closed["completion"]["unfinished"], "逐项列出未完成的要求")
        self.assertEqual(closed["scope"]["scope_node"], "/", "完成报告给出归属节点")
        self.assertIn("coverage_unknown_in_scope", closed["coverage"], "与两类覆盖未知及分母")
        episode = [r for r in self.ledger().records("episodes") if r.get("end")][-1]
        self.assertEqual(episode["outcome"], "human_stopped", "结果分类记入账")

        view = self.ros("today", today=date(2026, 9, 21))
        self.cancel_unfinished(view)
        self.assertEqual(self.ros("close", today=date(2026, 9, 21))["outcome"], "complete", "范围内全部关闭")

    def test_complete_with_held_lists_each_held_item(self) -> None:
        issue = self.undecidable()  # asked about a judgment that no longer exists: its key left the scope
        view = self.ros("today")
        deferred = next(row for row in view["completion"]["unfinished"])
        self.ros("decide", deferred["short_id"], "defer", "--until", "2026-09-30", answer="y")
        self.cancel_unfinished(self.ros("today"))
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "complete_with_held", "等待已登记触发的要求不阻塞完成，但如实保留")
        self.assertEqual([(row["issue_id"], row["kind"], row["trigger"]) for row in closed["held"]],
                         [(deferred["issue_id"], "trigger", "date:2026-09-30")], "每项附重开触发")
        self.assertGreaterEqual(closed["completion"]["unowned_open"], 1,
                                "主体已不存在的问题归属无定义（D0 第二类），单独计数，既不在范围内也不算范围外")
        self.assertIn(issue[:10], [row["short_id"] for row in closed["completion"]["unowned"]])
        self.assertTrue(closed["pending_questions"], "仍待回答的问题逐项列出，不论是否在本次范围内")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting")

    def test_cc7_defer_channel_controls_completion_and_terminal_decline_does_not_write(self) -> None:
        view = self.ros("today")
        item = view["completion"]["unfinished"][0]
        issue = item["issue_id"]
        self.cancel_unfinished(view, keep=(issue,))
        self.ros("decide", item["short_id"], "defer", "--until", "2026-09-30")
        report = self.ros("today")["completion"]
        self.assertFalse(report["done"])
        self.assertIn(issue, [r["issue_id"] for r in report["unfinished"]])
        self.assertEqual(self.ledger().derive_states()["issues"][issue]["status"], "open",
                         "代理转述的延期不改变状态：deferred 只由研究者直接进入（A10）")
        decision = [r["payload"] for r in self.ledger().trajectory() if r["kind"] == "decision"][-1]
        self.assertEqual((decision["operation"], decision["permission_state"], decision["detail"]["in_effect"]),
                         ("defer", "invoker_asserted", False), "只记一条提议")
        self.assertIn("channel:non_tty", decision["detail"]["decision_evidence"])
        before = self.ledger().trajectory()
        self.assertRegex(self.refusal("decide", item["short_id"], "defer", "--until", "2026-09-30", answer="n"), "declined|在终端拒绝了")
        self.assertEqual(before, self.ledger().trajectory())
        self.ros("decide", item["short_id"], "defer", "--until", "2026-09-30", answer="y")
        report = self.ros("today")["completion"]
        self.assertTrue(report["done"])
        self.assertEqual([r["issue_id"] for r in report["waiting"]], [issue])
        decision = self.ledger().derive_states()["issues"][issue]["decision"]
        self.assertEqual((decision["permission_state"], decision["detail"]["decision_evidence"]),
                         ("researcher_decision", "terminal_confirmation"))
        self.assertEqual(self.ros("close")["outcome"], "complete_with_held")
        # Old decide defer records claimed researcher permission without channel evidence.
        from researchos_kernel.boundary import completion
        from researchos_kernel.scope import FrozenScope
        state = self.ledger().derive_states()["issues"][issue]
        state["decision"]["detail"].pop("decision_evidence")
        frozen = FrozenScope(node="/", members=frozenset({self.binding(issue)}), cross=(), frozen_at="")
        self.assertFalse(completion({issue: state}, self.ledger().requirements(), frozen, today=TODAY)["done"])

    def test_cc7_researcher_answers_narrow_and_defer_allow_waiting_but_invoker_answers_do_not(self) -> None:
        from researchos_kernel.boundary import completion, outcome
        from researchos_kernel.scope import FrozenScope
        issue = self.undecidable()
        question = self.question_of(issue)
        frozen = FrozenScope(node="/", members=frozenset({"judgment:j-alpha-scope"}), cross=(), frozen_at="")
        before = self.ledger().records_path.read_bytes()
        for option in ("narrow", "defer"):
            for terminal in (False, True):
                with self.subTest(option=option, terminal=terminal):
                    self.ledger().records_path.write_bytes(before)
                    args = ("answer", question["short_id"], option)
                    if option == "defer":
                        args += ("--until", "2026-09-30")
                    self.run_ros(*args, answer="y" if terminal else None, expect=0 if terminal else 1)  # a relayed answer moves nothing
                    state = self.ledger().derive_states()["issues"][issue]
                    if not terminal:  # nothing moved: the question is still hers to answer
                        self.assertTrue(state["reopen_trigger"].startswith("answer:"), state)
                        continue
                    report = completion({issue: state}, self.ledger().requirements(), frozen, today=TODAY)
                    self.assertEqual(report["done"], terminal)
                    self.assertEqual(len(report["waiting"]), int(terminal))
                    self.assertEqual(outcome(report, stopped_by_researcher=True),
                                     "complete_with_held" if terminal else "human_stopped")

    def test_cc7_special_requirements_exclude_done_in_every_unclosed_state(self) -> None:
        from researchos_kernel.boundary import completion, outcome
        from researchos_kernel.ledger import binding
        from researchos_kernel.scope import FrozenScope
        frozen = FrozenScope(node="/", members=frozenset({"commitment:alpha", "judgment:j"}), cross=(), frozen_at="")
        cases = [("spec:previous-unrecomputable", "", {}), ("field:alpha#question", "", {}),
                 ("judgment:j", "confirm_judgment_change", {}), ("coverage:future_rule", "future_rule", {}),
                 ("commitment:alpha", "future_rule", {"special": "coverage_unevaluated"})]
        for subject, rule, unknowns in cases:
            for status in ("open", "deferred", "waiting", "held", "resolved", "cancelled"):
                with self.subTest(subject=subject, status=status):
                    bound = binding("special", 1)
                    self.ledger().transition(bound, "open", "opened", requirement={"binding": subject, "rule_id": rule})
                    self.ledger().decision("defer" if status == "deferred" else "ask", bound=bound,
                                           permission_state="researcher_decision",
                                           detail={"until": "2026-09-30", "how": "answer:defer",
                                                   "decision_evidence": "terminal_confirmation"})
                    self.ledger().transition(bound, "waiting" if status == "held" else status, "test",
                                             until="2026-09-30",
                                             reopen_trigger="answer:pending" if status == "held" else "date:2026-09-30")
                    state = self.ledger().derive_states()["issues"]["special"]
                    report = completion({"special": state}, self.ledger().requirements(), frozen,
                                        today=TODAY, unknowns=unknowns)
                    closed = status in {"resolved", "cancelled"}
                    self.assertEqual(report["done"], closed)
                    self.assertEqual(outcome(report, stopped_by_researcher=True), "complete" if closed else "human_stopped")
                    if not closed:
                        self.assertEqual(outcome(report, stopped_by_researcher=False, exhausted_components=["bnd"]),
                                         "budget_stopped")

    def test_cc7_executor_wait_and_defer_cannot_reuse_researcher_permission(self) -> None:
        from researchos_kernel.boundary import completion
        from researchos_kernel.ledger import binding
        from researchos_kernel.scope import FrozenScope
        frozen = FrozenScope(node="/", members=frozenset({"commitment:alpha"}), cross=(), frozen_at="")
        bound = binding("work", 1)
        self.ledger().transition(bound, "open", "opened", requirement={"binding": "commitment:alpha"})
        self.ledger().decision("defer", bound=bound, permission_state="researcher_decision", detail={"until": "2026-09-30", "decision_evidence": "terminal_confirmation"})
        self.ledger().transition(bound, "deferred", "researcher_decision:defer", until="2026-09-30")
        report = completion(self.ledger().derive_states()["issues"], self.ledger().requirements(), frozen, today=TODAY)
        self.assertTrue(report["done"])
        for status, trigger in (("waiting", "event:in-scope-dependency"), ("deferred", "")):
            with self.subTest(status=status):
                self.ledger().transition(bound, status, "executor", until="2026-09-30", reopen_trigger=trigger)
                report = completion(self.ledger().derive_states()["issues"], self.ledger().requirements(), frozen, today=TODAY)
                self.assertFalse(report["done"])
                self.assertEqual(report["waiting"], [])
        # A decision for an older generation must not justify a newer transition either.
        self.ledger().decision("defer", bound=bound, permission_state="researcher_decision", detail={"until": "2026-09-30", "decision_evidence": "terminal_confirmation"})
        self.ledger().transition(binding("work", 2), "deferred", "executor", until="2026-09-30")
        self.assertFalse(completion(self.ledger().derive_states()["issues"], self.ledger().requirements(), frozen,
                                    today=TODAY)["done"])

    def test_close_without_frozen_scope_is_never_complete(self) -> None:
        view = self.ros("today")
        self.cancel_unfinished(view)
        session = next(self.tmp.rglob(f"sessions/{view['session_id']}.json"))
        payload = json.loads(session.read_text(encoding="utf-8"))
        payload.pop("scope_members", None)  # a snapshot written before scopes were frozen
        session.write_text(json.dumps(payload), encoding="utf-8")
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "human_stopped", "没有冻结范围就无从判定完成")
        self.assertFalse(closed["completion"]["scope_frozen"])

    def test_repeated_today_keeps_the_session_and_its_frozen_scope(self) -> None:
        first = self.ros("today")
        again = self.ros("today")
        self.assertEqual(first["session_id"], again["session_id"], "同日再次 today 延续同一会话（H7：范围不重冻）")
        starts = [r for r in self.ledger().records("episodes") if r.get("episode_id") == first["session_id"] and r.get("start")]
        self.assertEqual(len(starts), 1)
        self.ros("close")
        self.assertNotEqual(self.ros("today")["session_id"], first["session_id"], "收尾之后开新会话")

    def test_passed_defer_date_is_work_not_handover(self) -> None:
        view = self.ros("today")
        deferred = view["completion"]["unfinished"][0]
        self.ros("decide", deferred["short_id"], "defer", "--until", "2026-09-21")
        self.cancel_unfinished(self.ros("today"), keep=(deferred["issue_id"],))
        closed = self.ros("close", "--session", view["session_id"], today=date(2026, 9, 22))
        self.assertEqual(closed["outcome"], "human_stopped", "延期日期已到，这项又是待办")
        self.assertIn(deferred["issue_id"], [r["issue_id"] for r in closed["completion"]["unfinished"]])

    def test_completion_classifies_handover_and_closures_conservatively(self) -> None:
        from researchos_kernel.boundary import completion
        from researchos_kernel.scope import FrozenScope, Placement
        frozen = FrozenScope(node="/", members=frozenset({"a.md", "b.md"}), cross=(), frozen_at="")
        states = {"w": {"status": "waiting", "reopen_trigger": "", "summary": ""},
                  "u": {"status": "open", "summary": ""}}
        requirements = {"w": {"binding": "a.md"}, "u": {"binding": "c.md"}}
        forged = Placement(key="c.md", scope="/x", episode_state="closed", closure_receipt="r", verified=False)
        report = completion(states, requirements, frozen, today=TODAY, placements={"c.md": forged})
        self.assertEqual({r["issue_id"] for r in report["unfinished"]}, {"w", "u"},
                         "无触发的等待不算移交；未核实的关闭回执不把工作挤出范围")
        self.assertFalse(report["done"])
        empty = completion({}, {}, FrozenScope(node="/", members=frozenset(), cross=(), frozen_at=""), today=TODAY)
        self.assertFalse(empty["done"], "空范围不报完成")

    def test_cc8_partial_scan_never_reports_goal_completion(self) -> None:
        descriptor = json.loads((self.tmp / "config/extensions/rules/status-verify.json").read_text(encoding="utf-8"))
        descriptor.update(id="future_rule", trigger={"when": "future_condition"})  # no evaluator in this kernel
        self.write("config/extensions/rules/future-rule.json", json.dumps(descriptor))
        view = self.ros("today")
        coverage = [row["issue_id"] for row in view["completion"]["unfinished"]
                    if self.boundary().requirements.get(row["issue_id"], {}).get("binding", "").startswith("coverage:")]
        self.assertTrue(coverage, "声明却未评估的规则登记为覆盖未知要求")
        self.cancel_unfinished(view, keep=coverage)
        closed = self.ros("close")
        self.assertEqual(closed["outcome"], "human_stopped", "有输入未被评估，局部扫描不等于目标完成")
        # A requirement born after the session started is not this session's work (scope frozen at today).
        self.ros("today", today=date(2026, 9, 21))
        self.add_commitment("### Late\n\n- id: late\n- responsibility: lead\n- state: mainline\n"
                            "- source_path: 01_knowledge/projects/late.md\n")
        closed = self.ros("close", today=date(2026, 9, 21))
        self.assertGreaterEqual(closed["completion"]["out_of_scope_open"], 1, "范围外未决单列")
        self.assertNotIn("late", json.dumps(closed["completion"]["unfinished"]))
        # Interrupted work is not lost: the next session still carries the unfinished requirement.
        self.assertIn(coverage[0], [r["issue_id"] for r in self.ros("today", today=date(2026, 9, 22))["completion"]["unfinished"]])

    def test_a_closed_episode_derives_no_new_requirements(self) -> None:
        pinned = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        self.write(self.EPISODE, self.EPISODE_TEXT + f"\n> [!judgment] j-ep\n> 结论：x\n> 依据：01_knowledge/projects/alpha.md@{pinned}\n")
        self.ros("admit", "--confirm", "j-ep", answer="y")
        candidate = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "done")["candidates"][0]
        self.ros("admit", candidate, answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        result = self.boundary()
        recheck = [i for i, st in result.states["issues"].items()
                   if result.requirements.get(i, {}).get("binding") == "judgment:j-ep"
                   and result.requirements[i].get("rule_id") == "basis_recheck"]
        self.assertEqual(recheck, [], "已关闭情节退出 cl(n)：依据变了也不再导出复查要求（D0）")
        self.assertGreaterEqual(result.suppressed, 1)

    def test_close_separates_fact_and_judgment_changes(self) -> None:
        self.ros("today")
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\n---\n# Beta\nnew fact\n")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        text = text.replace("- next_step: Wait for reviews", "- next_step: Wait for reviews\n- question: What do reviewers dispute?")
        text = text.replace("- last_verified: 2026-08-01", "- last_verified: 2026-09-20")
        self.write("06_active_context/research-portfolio.md", text)
        self.add_alpha_judgment()
        closed = self.ros("close")
        self.assertIn("01_knowledge/projects/beta.md", closed["fact_files"])
        self.assertEqual([(r["commitment_id"], r["field"]) for r in closed["judgment_fields"]], [("beta", "question")])
        self.assertIn(("beta", "last_verified"), [(r["commitment_id"], r["field"]) for r in closed["fact_fields"]])
        self.assertEqual([r["judgment_id"] for r in closed["judgment_changes"]], ["j-alpha-scope"])

    def test_today_explains_exact_changes_and_related_requirements(self) -> None:
        self.ros("today", "--for", "alpha")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\nEvidence v2\n")
        self.write("01_knowledge/projects/new.md", "---\ntitle: New\n---\nA new fact\n")
        (self.tmp / "01_knowledge/projects/beta.md").unlink()
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("2026-09-22", "2026-09-23"))
        view, text = self.capture_ros("--lang", "zh-CN", "today", "--for", "alpha")
        details = view["change_details"]
        self.assertEqual((details["baseline"], details["scope"]), ("previous_boundary", "observed_graph"))
        rows = {r["ref"]: r for r in details["items"]}
        self.assertEqual(rows["01_knowledge/projects/alpha.md"]["change"], "modified")
        self.assertEqual(rows["01_knowledge/projects/new.md"]["change"], "added")
        self.assertEqual(rows["01_knowledge/projects/beta.md"]["change"], "removed")
        self.assertEqual(rows["01_knowledge/projects/alpha.md"]["title"], "Alpha")
        self.assertTrue(rows["commitment:alpha"]["related_requirements"])
        self.assertTrue(rows["01_knowledge/projects/alpha.md"]["related_requirements"],
                        "the source card exposes its commitment's current pending requirements")
        self.assertIn("相对上一次 ros 命令", text)
        self.assertIn("上一次 ros 命令以来的变化", text)  # --for must not mislabel global observations as focused changes.
        self.assertNotIn("不一定由这次变化引起", text, "related items are listed under To decide, not repeated here")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\nEvidence v3\n")
        self.assertIn("不一定由这次变化引起", self.capture_ros("--lang", "zh-CN", "today", "--for", "alpha", "--all")[1])
        self.assertEqual(view["changed"], {kind: sum(r["change"] == kind for r in rows.values())
                                           for kind in ("added", "modified", "removed")})
        self.assertEqual(self.ros("today", "--for", "alpha")["change_details"]["items"], [])

    def test_today_change_list_is_complete_in_json_and_all_with_visible_truncation(self) -> None:
        self.ros("today")
        for i in range(12):
            self.write(f"01_knowledge/projects/new-{i:02}.md", f"---\ntitle: New {i}\n---\nFact\n")
        view, text = self.capture_ros("--lang", "en", "today")
        self.assertEqual(len(view["change_details"]["items"]), 12)
        self.assertIn("2 more changes not expanded", text)
        self.assertIn("Added/newly observed: New 0", text)
        self.assertNotIn("new-11.md", text)
        # Advance again: --all must show every change in this invocation, not recover an old cursor.
        for i in range(12):
            self.write(f"01_knowledge/projects/new-{i:02}.md", f"---\ntitle: New {i}\n---\nChanged\n")
        view, text = self.capture_ros("--lang", "en", "today", "--all")
        self.assertEqual(len(view["change_details"]["items"]), 12)
        self.assertIn("new-11.md", text)
        self.assertNotIn("more changes not expanded", text)

    def test_close_explains_file_deletion_and_fact_field_values_without_admission(self) -> None:
        self.ros("today")
        self.write("01_knowledge/projects/new.md", "---\ntitle: New\n---\nFact\n")
        (self.tmp / "01_knowledge/projects/beta.md").unlink()
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace(
            "- next_step: Wait for reviews", "- next_step: Read returned reviews").split("### Gamma Closed")[0])
        # An intervening command advances the graph cursor, not the frozen session baseline.
        self.ros("today")
        before_candidates = self.ledger().candidates()
        closed, text = self.capture_ros("--lang", "en", "close")
        details = closed["change_details"]
        self.assertTrue(details["baseline_available"])
        self.assertEqual(details["baseline"], "session_start")
        self.assertEqual(details["removed_commitments"], ["gamma"])
        changes = {r["ref"]: r["change"] for r in details["files"]}
        self.assertEqual(changes["01_knowledge/projects/new.md"], "added")
        self.assertEqual(changes["01_knowledge/projects/beta.md"], "removed")
        self.assertIn("Wait for reviews → Read returned reviews", text)
        self.assertIn("Commitment gamma is absent", text)
        self.assertEqual(closed["judgment_fields"], [])
        self.assertEqual(self.ledger().candidates(), before_candidates)

    def test_close_unknown_baseline_does_not_claim_no_changes(self) -> None:
        session = self.ros("today")["session_id"]
        next(self.tmp.rglob(f"sessions/{session}.json")).unlink()
        closed, text = self.capture_ros("--lang", "en", "close")
        self.assertFalse(closed["change_details"]["baseline_available"])
        self.assertIsNone(closed["change_details"]["files"])
        self.assertIsNone(closed["change_details"]["removed_commitments"])
        self.assertNotEqual(closed["outcome"], "complete")
        changes_section = text.split("File changes since the session started", 1)[1].split("Fact-class changes", 1)[0]
        self.assertIn(closed["note"], changes_section)
        self.assertNotIn("  None", changes_section)

    def test_close_lists_all_files_and_chinese_fact_values(self) -> None:
        self.ros("today")
        for i in range(12):
            self.write(f"01_knowledge/projects/new-{i:02}.md", f"---\ntitle: New {i}\n---\nFact\n")
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("Wait for reviews", "Read reviews"))
        closed, text = self.capture_ros("--lang", "zh-CN", "close")
        self.assertEqual(len(closed["change_details"]["files"]), 12)  # portfolio fields have their own projection
        self.assertIn("new-11.md", text)
        self.assertIn("承诺 beta 的 next_step：Wait for reviews → Read reviews", text)

    def test_decide_defer_hides_until_date_and_cancel_binds_one_read_set(self) -> None:
        issue = self.open_rules(self.boundary())["status_verify"][0]
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25")
        view = self.ros("today")
        work = lambda v: json.dumps([v["today"], v["decision"], v["needs_review"], v["network"]])
        self.assertIn(issue, work(view), "代理转述的延期没有生效：照常列出")
        self.assertIn(issue, [row["issue_id"] for row in view["completion"]["unfinished"]], "非终端延期仍是未完成工作")
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25", answer="y")
        view = self.ros("today")
        self.assertNotIn(issue, work(view), "研究者在终端确认的延期，期间不作为待办出现")
        self.assertNotIn(issue, [row["issue_id"] for row in view["completion"]["unfinished"]])
        later = self.ros("today", today=date(2026, 9, 26))
        self.assertIn(issue, work(later))
        self.ros("decide", issue[:10], "cancel", "--reason", "survey paused", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "cancelled")

    def test_a_relayed_defer_says_it_is_not_in_effect_and_today_still_names_the_item(self) -> None:
        """An agent running `ros decide … defer` through a pipe is told, as with `ros admit --confirm`, that
        the call is only recorded as relayed and which line the researcher runs; `today` keeps listing the
        item, so its count never points at a commitment with no name."""
        view = self.ros("today")
        item = view["completion"]["unfinished"][0]
        short = item["short_id"]
        for lang, told in (("zh-CN", ("未生效", "代理转述（invoker_asserted）", "仍算待办", "在自己的终端运行")),
                           ("en", ("Not in effect", "asserted by the invoker", "still counts as to do", "in their own terminal"))):
            code, text, asked = self.run_ros("decide", short, "defer", "--until", "2026-09-30", json_out=False, lang=lang)
            self.assertEqual((code, asked), (0, ""), "no terminal: nothing is asked")
            for phrase in (*told, f"ros decide {short} defer --until 2026-09-30"):
                self.assertIn(phrase, text)
            self.assertNotIn(ros.t(lang, "decide.done", id=short, action="defer"), text)
        relayed = self.ros("decide", short, "defer", "--until", "2026-09-30", "--reason", "after the camera ready")
        self.assertEqual((relayed["permission_state"], relayed["in_effect"]), ("invoker_asserted", False))
        self.assertIn('--reason "after the camera ready"',
                      self.run_ros("decide", short, "defer", "--until", "2026-09-30", "--reason", "after the camera ready",
                                   json_out=False, lang="en")[1])
        for lang in ("zh-CN", "en"):
            for flags in ((), ("--all",)):
                data, text = self.capture_ros("--lang", lang, "today", *flags)
                self.assertIn(item["issue_id"], [row["issue_id"] for row in data["completion"]["unfinished"]])
                self.assertIn(f"[{short}]", text, "the item is still listed where it was")
                shown = {row["issue_id"] for group in data["today"] + data["decision"] + data["needs_review"]
                         for row in group["items"]} | {row["issue_id"] for row in data["network"] + data["waiting_on_trigger"]}
                self.assertEqual([row["short_id"] for row in data["completion"]["unfinished"] if row["issue_id"] not in shown],
                                 [], "every item counted as to do is listed somewhere with its commitment")
                self.assertNotIn("在里", text)
                self.assertNotIn(", in ;", text)
        confirmed, text, _ = self.run_ros("decide", short, "defer", "--until", "2026-09-30", json_out=False, lang="zh-CN", answer="y")
        self.assertEqual(text.strip(), ros.t("zh-CN", "decide.done", id=short, action="defer"), "at the terminal it is simply recorded")
        data, text = self.capture_ros("--lang", "zh-CN", "today", "--all")
        self.assertNotIn(f"[{short}]", text, "deferred by the researcher: off the lists until its date")
        self.assertIn(item["issue_id"], [row["issue_id"] for row in data["completion"]["waiting"]])

    def test_a_relayed_defer_leaves_a_waiting_question_as_it_was(self) -> None:
        """A10: a relayed deferral is only a proposal: it neither defers the item nor withdraws its question."""
        issue = self.undecidable()
        self.boundary()
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-30")
        state = self.boundary().states["issues"][issue]
        self.assertEqual((state["status"], state["reopen_trigger"][:7]), ("waiting", "answer:"))
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked"], "问题照旧等她回答")

    def test_an_unevaluated_rule_never_resolves_its_own_requirements(self) -> None:
        """A broken, disabled or out-of-scope descriptor says nothing about the requirements it opened."""
        issue = self.open_rules(self.boundary())["deadline_warning"][0]
        descriptor = next(p for p in (self.tmp / "config/extensions/rules").glob("*.json")
                          if json.loads(p.read_text(encoding="utf-8"))["id"] == "deadline_warning")
        descriptor.write_text("{ broken", encoding="utf-8")
        result = self.boundary()
        self.assertEqual(result.states["issues"][issue]["status"], "open", "a broken rule must not close its issues")
        self.assertTrue(any("deadline-warning" in problem or "deadline_warning" in problem
                            for problem in result.problems))
        checks = [row for row in self.ledger().trajectory() if row["kind"] == "check"]
        self.assertEqual(checks[-1]["payload"]["result"], "not_evaluated")

    def test_a_new_due_date_advances_the_same_requirement(self) -> None:
        """Identity is the commitment, not the date; otherwise a deferral is lost to a locator change."""
        issue = self.open_rules(self.boundary())["deadline_warning"][0]
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "deferred")
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md", text.replace("2026-09-22", "2026-09-23"))
        result = self.boundary()
        self.assertEqual(self.open_rules(result)["deadline_warning"], [issue], "no second requirement is minted")
        self.assertEqual(result.states["issues"][issue]["status"], "deferred", "a moved date does not end her deferral")
        self.assertEqual(self.boundary(date(2026, 9, 25)).states["issues"][issue]["generation"], 2)

    def test_a_second_rule_of_an_existing_kind_is_one_json_file(self) -> None:
        """Rule seam: the kernel runs a descriptor by its declared condition (trigger.when) and reads its
        parameters from it, so a 14-day deadline warning beside the 7-day one is a JSON file, no kernel change."""
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md", text.replace("2026-09-22", "2026-10-01"))  # 11 days out
        descriptor = json.loads((self.tmp / "config/extensions/rules/deadline-warning.json").read_text(encoding="utf-8"))
        self.write("config/extensions/rules/deadline-warning-14.json", json.dumps(dict(
            descriptor, id="deadline_warning_14", trigger=dict(descriptor["trigger"], days=14))))
        rules = self.open_rules(self.boundary())
        self.assertNotIn("deadline_warning", rules, "11 天后到期：在 7 天窗口之外")
        self.assertEqual(len(rules["deadline_warning_14"]), 1, "但在 14 天窗口之内")

    def vault_files(self) -> dict:
        """Every vault file outside ros's own records (the runtime directory and the ledger's folder), with its bytes."""
        own = {self.tmp / self.config()["runtime_dir"], (self.tmp / self.config()["requirement_ledger"]).parent}
        return {path: path.read_bytes() for path in self.tmp.rglob("*")
                if path.is_file() and not own & set(path.parents)}

    def test_hj4_triage_reads_the_portfolio_and_writes_nothing(self) -> None:
        before = self.vault_files()
        view = self.ros("today")
        self.assertEqual(set(view) - {"session_id", "kernel_version", "changed", "transitions", "stale_sessions",
                                      "spec", "spec_proposed", "spec_changes_pending", "budget", "change_details",
                                      "portfolio_problems", "basis_groups", "relayed_unconfirmed", "replaced_still_live",
                                      "services", "joined"},
                         {"today", "decision", "support", "questions", "waiting_on_trigger", "needs_review", "network",
                          "total_open", "completion"},
                         "没有排期、提议或「以后」：今日只从研究组合派生")
        self.assertEqual(self.vault_files(), before, "分流只读研究组合，不写任何库文件")
        self.assertEqual(self.today_ids(view), {"alpha": "mainline"}, "主责推进中的项进今日，不用谁来排")
        self.assertIn("deadline_warning", [row["rule_id"] for row in view["today"][0]["items"]], "要求挂在事项里")
        beta = [g for g in view["needs_review"] if g["commitment_id"] == "beta"]
        self.assertTrue(beta and "status_verify" in [r["rule_id"] for r in beta[0]["items"]], "等待中的事项不占今日")
        self.assertEqual(self.ledger().candidates(), {})
        self.assertFalse(any(r["kind"] == "decision" for r in self.ledger().trajectory()))

    def test_cr11_today_derives_only_from_the_research_portfolio(self) -> None:
        """Today = lead items in mainline plus any open item whose deadline has come, ordered by priority, deadline,
        then a YYYY-MM-DD target_date; support items in mainline fold into one line; there is no second schedule."""
        self.add_commitment(
            "### Delta Lead\n\n- id: delta\n- responsibility: lead\n- state: mainline\n- priority: P1\n- question: Q?\n"
            "- next_step: Draft the intro\n- last_verified: 2026-09-19\n- stale_after_days: 30\n- target_date: 2026-10-01\n\n"
            "### Eta Lead\n\n- id: eta\n- responsibility: lead\n- state: mainline\n- priority: P1\n- question: Q?\n"
            "- next_step: Plan the study\n- last_verified: 2026-09-19\n- stale_after_days: 30\n- target_date: 2026-09-25\n\n"
            "### Sigma Support\n\n- id: sigma\n- responsibility: support\n- state: mainline\n- priority: P0\n- question: Q?\n"
            "- next_step: Review the draft\n- last_verified: 2026-09-19\n- stale_after_days: 30\n\n"
            "### Omega Overdue\n\n- id: omega\n- responsibility: support\n- state: waiting\n- priority: P2\n- deadline: 2026-09-18\n\n"
            "### Eps Closed\n\n- id: eps\n- responsibility: lead\n- state: closed\n- deadline: 2026-09-10\n\n"
            "### Zeta Target\n\n- id: zeta\n- responsibility: lead\n- state: queued\n- target_date: 2026-09-19\n")
        view = self.ros("today")
        self.assertEqual([g["commitment_id"] for g in view["today"]], ["alpha", "eta", "delta", "omega"],
                         "按优先级、再按截止、再按目标日排；截止已过的协作项也进今日")
        self.assertEqual([g["commitment_id"] for g in view["support"]], ["sigma"], "协作推进中的项折叠，不进今日")
        listed = {g["commitment_id"] for g in view["today"] + view["decision"]}
        self.assertFalse({"sigma", "eps", "zeta"} & listed, "协作、已关闭与只有目标日的项都不进今日")
        for scope in ("private", "public_starter"):  # the same derivation in both editions
            self.edit_config(runtime_scope=scope)
            en = self.run_ros("today", json_out=False, lang="en")[1]
            self.assertIn("Today (from the research portfolio: lead items in mainline and items whose deadline has come, "
                          "4 commitment(s))\n  ■ Alpha Paper  [due in 2 day(s)]\n", en)
            self.assertIn("  ■ Omega Overdue  [waiting, deadline passed 2 day(s) ago]\n", en)
            self.assertIn("  ■ Eta Lead\n", en, "没有截止（目标日不算）：不标天数")
            self.assertIn("  ■ Delta Lead\n    (nothing to review) next step: Draft the intro\n", en)
            self.assertIn("1 support item(s) in mainline, not in Today (ros today --all lists them)\n", en)
            self.assertNotIn("Sigma Support", en, "折叠的协作项不列名")
            expanded = self.run_ros("today", "--all", json_out=False, lang="en")[1]
            self.assertIn("Support items in mainline (1 commitment(s), not in Today)\n  ■ Sigma Support\n", expanded,
                          "--all 展开折叠的协作项")
            zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
            self.assertIn("今日（来自研究组合：主责推进中与截止已到的项，4 项承诺）\n  ■ Alpha Paper  ［截止还有 2 天］\n", zh)
            self.assertIn("  ■ Omega Overdue  ［等待、截止已过 2 天］\n", zh)
            self.assertIn("协作推进中 1 项，不进今日（ros today --all 展开）\n", zh)
        self.assertEqual(sorted(p.name for p in self.tmp.rglob("*schedule*")), [], "没有第二份日程文件")

    def test_a_lead_item_without_a_next_step_or_with_an_overdue_check_goes_to_to_decide(self) -> None:
        self.add_commitment("### Delta\n\n- id: delta\n- responsibility: lead\n- state: mainline\n- question: Is the intro right?\n"
                            "- last_verified: 2026-09-19\n- stale_after_days: 30\n\n"
                            "### Kappa\n\n- id: kappa\n- responsibility: lead\n- state: mainline\n- question: Does it hold?\n"
                            "- next_step: Rerun the baseline\n- last_verified: 2026-08-01\n- stale_after_days: 14\n")
        view = self.ros("today")
        self.assertEqual({g["commitment_id"]: g["reasons"] for g in view["decision"]},
                         {"delta": ["no_next_step"], "kappa": ["stale"]})
        self.assertEqual(self.today_ids(view), {"alpha": "mainline", "delta": "mainline", "kappa": "mainline"},
                         "主责推进中的项始终在今日，待判断不把它挤走")
        kappa = next(g for g in view["today"] if g["commitment_id"] == "kappa")
        waiting = next(g for g in view["decision"] if g["commitment_id"] == "kappa")["items"]
        self.assertEqual((kappa["items"], kappa["pending"]), ([], len(waiting)), "事项只在待判断下列一次，今日只报条数")
        en = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertIn("  ■ Delta  [no next step]\n    (nothing to review, and no next step: write next_step in the research "
                      "portfolio)\n", en)
        self.assertIn("  ■ Kappa  [verification overdue]\n", en)
        self.assertIn("  ■ Delta  ［没有下一步］\n", self.run_ros("today", json_out=False, lang="zh-CN")[1])
        self.assertIn(f"next step: Rerun the baseline ({len(waiting)} item(s) waiting on you, listed under To decide)\n", en)
        # Writing the next step (a fact-class field) is what takes it off To decide; nothing is scheduled.
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md",
                   text.replace("- question: Is the intro right?\n", "- question: Is the intro right?\n- next_step: Draft the intro\n"))
        self.assertNotIn("delta", self.decision_ids(self.ros("today")))

    def test_a_way_of_handling_shared_by_three_items_is_written_once_at_the_end(self) -> None:
        def lead(n: int) -> str:
            return f"### Lead {n}\n\n- id: lead-{n}\n- responsibility: lead\n- state: mainline\n- next_step: Go on\n- last_verified: 2026-09-19\n- stale_after_days: 30\n\n"
        write = "A Write the question → "
        self.add_commitment(lead(1) + lead(2))
        en = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertEqual(en.count(write), 2, "两条：办法写在各自下面，命令可以直接复制")
        self.assertNotIn("How to handle them", en)
        self.add_commitment(lead(3))
        view, en = self.capture_ros("--lang", "en", "today")
        rows = [row for group in view["today"] + view["decision"] for row in group["items"] if row["rule_id"] == "missing_question"]
        self.assertEqual((len(rows), en.count(write)), (3, 1), "三条起：同一种办法只在文末写一次")
        number = re.search(r"\((\d+)\) " + re.escape(write), en).group(1)
        for row in rows:
            self.assertIn(f"[{row['short_id']}] {row['summary']} ({number})\n", en, "每条仍有自己的编号，并指向文末的办法")
        self.assertIn("B Defer → ros decide <item> defer --until <date>", en)

    def test_the_record_stream_is_parsed_once_and_never_served_stale(self) -> None:
        from unittest import mock
        self.ros("today")
        ledger = self.ledger()
        before = ledger.records()
        with mock.patch.object(type(ledger), "_lines", side_effect=AssertionError("parsed twice")):
            self.assertEqual(ledger.records(), before)
        before.clear()  # the list is the caller's
        rows = ledger.records()
        self.assertTrue(rows)
        with ledger.records_path.open("a", encoding="utf-8") as stream:  # another process appends
            stream.write(json.dumps(rows[-1]) + "\n")
        self.assertEqual(len(ledger.records()), len(rows) + 1)

    def test_attend_is_an_unknown_command(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            ros.main(["--root", str(self.tmp), "attend", "alpha", "today"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("invalid choice: 'attend'", stderr.getvalue())

    def test_context_excludes_private_nodes_and_records_delivery(self) -> None:
        self.label_internal("01_knowledge/projects/alpha.md", "06_active_context/research-portfolio.md")
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\nsensitivity: internal\n---\n> [!judgment] j-s\n> 结论：x\n"
                   "> 依据：01_knowledge/papers/secret.md · alpha-project\n> 承诺：alpha\n")
        pack = self.ros("context", "commitment:alpha")
        self.assertIn("01_knowledge/projects/alpha.md", pack["delivered"])
        self.assertEqual(pack["excluded"], [{"ref": ros.t("en", "withheld") if self.config().get("language") == "en" else ros.t("zh-CN", "withheld"), "reason": "sensitivity:private"}])
        self.assertNotIn("# Secret", pack["pack"])
        records = self.ledger().trajectory()
        self.assertTrue(any(r["payload"].get("detail", {}).get("action") == "context_delivered" for r in records))

    # context receipt and egress (HJ-10 / CR-2) -------------------------------------------------------
    def test_hj10_context_egress_is_confirmed_and_recorded_before_delivery(self) -> None:
        self.context_fixture()
        self.write("01_knowledge/papers/odd.md", "---\ntitle: Odd\nsensitivity: confidential\n---\n# Odd\nODD_BODY\n")
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n> [!judgment] j-k\n> 结论：y\n"
                   "> 依据：01_knowledge/papers/odd.md\n> 承诺：alpha\n")
        plain = self.context("commitment:alpha")
        reasons = [row["reason"] for row in plain["excluded"]]
        self.assertIn("sensitivity:private", reasons)
        self.assertIn("sensitivity:confidential", reasons, "无法识别的级别一律排除")
        self.assertTrue(any(reason.startswith("sensitivity:sensitive") for reason in reasons))
        for name in ("secret.md", "odd.md", "touchy.md"):
            self.assertNotIn(name, json.dumps(plain["excluded"]), "没点名的受限来源只报数和原因")
        self.assertNotIn("ODD_BODY", plain["pack"])
        self.assertEqual(plain["service"], "unknown", "服务无法识别时去向记为未知")
        alpha = next(row for row in plain["context_receipt"]["sources"]
                     if row["ref_digest"] == hashlib.sha256(b"01_knowledge/projects/alpha.md").hexdigest())
        self.assertEqual(alpha["delivery"]["state"], "delivered")
        self.assertEqual(alpha["egress"]["state"], "unknown", "不把未识别的去向写成已外发")

        # An Agent cannot approve itself: there is no flag; only the researcher's terminal counts.
        self.assertIn("unrecognized arguments", self.run_ros("context", "commitment:alpha", "--allow-sensitive",
                                                         expect=SystemExit)[2])
        from unittest import mock
        with mock.patch.object(context_pack, "terminal_confirms", lambda ref, label, destination, lang: True):
            confirmed = self.context("commitment:alpha", "--service", "claude")
        self.assertIn("01_knowledge/papers/touchy.md", confirmed["delivered"])
        touchy = next(row for row in confirmed["context_receipt"]["sources"]
                      if row["ref_digest"] == hashlib.sha256(b"01_knowledge/papers/touchy.md").hexdigest())
        self.assertEqual(touchy["authorization"]["evidence_ref"], "researcher_terminal_confirmation")
        self.assertEqual(touchy["egress"], {"state": "unknown", "evidence_ref": ""},
                         "自报的服务名不是外发的证据")
        self.assertEqual((confirmed["service"], confirmed["service_claim"]), ("session_agent:claude", "flag:--service"), "说法和来源照记")
        self.assertIn("short name", self.refusal("context", "commitment:alpha", "--service", "x" * 200))

    def test_a_private_portfolio_keeps_its_commitments_and_judgments_home(self) -> None:
        self.label_internal()
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        text = text.replace("sensitivity: internal\n", "sensitivity: private\n", 1)
        text = text.replace("- source_path: 01_knowledge/projects/alpha.md",
                            "- source_path: 01_knowledge/projects/alpha.md\n- note: PRIVATE_PORTFOLIO_NOTE\n\n"
                            "> [!judgment] j-p\n> 结论：PORTFOLIO_JUDGMENT_SECRET\n> 依据：alpha-project\n", 1)
        self.write("06_active_context/research-portfolio.md", text)
        out = self.context("commitment:alpha", "--service", "claude")
        self.assertNotIn("PRIVATE_PORTFOLIO_NOTE", out["pack"])
        self.assertNotIn("PORTFOLIO_JUDGMENT_SECRET", out["pack"])
        reasons = {row["ref"]: row["reason"] for row in out["excluded"]}
        self.assertEqual(reasons.get("commitment:alpha"), "sensitivity:private", "点了名的说明是哪一条")
        self.assertNotIn("judgment:j-p", reasons, "没点名的不报判断标识")
        self.assertEqual([row["reason"] for row in out["excluded"]].count("sensitivity:private"), 2)
        self.assertIn("01_knowledge/projects/alpha.md", out["delivered"])

    def test_a_private_portfolio_can_declare_the_fields_it_releases(self) -> None:
        text = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        text = text.replace("sensitivity: internal\n", "sensitivity: private\n"
                            "context_fields: question, next_step  # released as internal\n", 1)
        text = text.replace("- source_path: 01_knowledge/projects/alpha.md",
                            "- source_path: 01_knowledge/projects/alpha.md\n- note: PRIVATE_PORTFOLIO_NOTE\n\n"
                            "> [!judgment] j-p\n> 结论：PORTFOLIO_JUDGMENT_SECRET\n> 依据：alpha-project\n", 1)
        self.write("06_active_context/research-portfolio.md", text)
        out = self.context("commitment:alpha", "--service", "claude")
        self.assertIn("commitment:alpha", out["delivered"])
        self.assertIn("- question: Does method A transfer under occlusion?", out["pack"])
        self.assertIn("- next_step: Run the occlusion comparison", out["pack"])
        for secret in ("PRIVATE_PORTFOLIO_NOTE", "PORTFOLIO_JUDGMENT_SECRET", "Alpha Paper", "responsibility"):
            self.assertNotIn(secret, out["pack"], "未声明的字段、标题与判断块仍按 private")
        self.assertIn("note", out["withheld_fields"])
        self.assertNotIn("judgment:j-p", json.dumps(out["excluded"]))
        grant = next(row for row in out["context_receipt"]["sources"]
                     if row["ref_digest"] == hashlib.sha256(b"commitment:alpha").hexdigest())["authorization"]
        self.assertEqual(grant, {"state": "authorized", "evidence_ref": "source_declared_fields:question,next_step"})

    def test_a_field_declaration_opens_only_a_private_portfolio(self) -> None:
        base = (self.tmp / "06_active_context/research-portfolio.md").read_text(encoding="utf-8")
        for label, why in (("sensitive", "sensitivity:sensitive"), ("confidentail", "sensitivity:confidentail")):
            self.write("06_active_context/research-portfolio.md", base.replace(
                "sensitivity: internal\n", f"sensitivity: {label}\ncontext_fields: question, next_step\n", 1))
            out = self.context("commitment:alpha", "--service", "claude")
            self.assertNotIn("commitment:alpha", out["delivered"], f"{label} 不因声明而放行")
            self.assertTrue(next(r["reason"] for r in out["excluded"] if r["ref"] == "commitment:alpha").startswith(why))

    def test_a_source_without_a_sensitivity_label_is_not_delivered(self) -> None:
        # Soul §4 excludes unrecognized levels; a missing label is one, not a default of internal.
        self.context_fixture()
        self.labelled = False
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nUNLABELED_BODY\n")
        out = self.context("commitment:alpha")
        self.assertIn("sensitivity:unlabeled", [row["reason"] for row in out["excluded"]])
        self.assertNotIn("UNLABELED_BODY", out["pack"])
        self.assertIn("commitment:alpha", out["delivered"], "a labeled portfolio is still delivered")

    def test_cr2_ros_context_emits_context_receipt_with_egress_service(self) -> None:
        self.context_fixture()
        out = self.context("commitment:alpha", "--service", "claude")
        receipt = out["context_receipt"]
        self.assertEqual(receipt["schema_id"], "researchos-context-receipt-v1")
        self.assertEqual(normalize_context_receipt(receipt, trusted_producer=True)["receipt_id"], out["receipt_id"],
                         "回执经其 owner 归一化，id 可复算")
        self.assertEqual(self.axes(receipt, "01_knowledge/projects/alpha.md"),
                         {"authorization": "authorized", "delivery": "delivered", "exclusion": "not_excluded",
                          "egress": "unknown", "observation": "unknown", "citation": "unknown"},
                         "五维分立；没有测量不宣称已观测")
        self.assertEqual(self.axes(receipt, "01_knowledge/papers/secret.md")["egress"], "not_egressed")
        self.assertNotIn("Evidence v1", json.dumps(receipt), "回执只含摘要，不含正文")
        decision = self.receipt_of(out["receipt_id"])
        self.assertNotIn("context_receipt", decision, "账只引用回执 id，不另存回执")
        self.assertEqual((decision["purpose"], decision["service"]), ("commitment:alpha", "session_agent:claude"))

        self.edit_config(context=dict(self.config().get("context", {}), max_chars=200))
        small = self.context("commitment:alpha", "--service", "claude")
        budget = [row["ref"] for row in small["excluded"] if row["reason"].startswith("budget:")]
        self.assertTrue(budget, "超出预算的来源整条排除")
        for ref in budget:
            self.assertEqual(self.axes(small["context_receipt"], ref)["delivery"], "not_delivered")
        for ref in small["delivered"]:
            self.assertEqual(self.axes(small["context_receipt"], ref)["delivery"], "delivered")

    def test_the_receipt_capacity_drops_judgments_before_the_cards_they_rest_on(self) -> None:
        self.label_internal()
        blocks = "".join(f"> [!judgment] j-{i}\n> 结论：c{i}\n> 依据：alpha-project\n> 承诺：alpha\n\n" for i in range(25))
        self.write("01_knowledge/papers/many.md", "---\ntitle: Many\n---\n" + blocks)
        out = self.context("commitment:alpha", "--service", "claude")
        self.assertIn("01_knowledge/projects/alpha.md", out["delivered"], "承诺的来源卡不被上限挤掉")
        dropped = [row for row in out["excluded"] if row["reason"].startswith("capacity:")]
        self.assertTrue(dropped and all(row["ref"].startswith("judgment:") for row in dropped))

    # -- K5 (v1.8): one section of a card, and a card longer than the limit ----------------------------------
    LONG = "01_knowledge/projects/long.md"

    def sectioned(self, label: str = "internal", body: int = 300) -> None:
        self.write(self.LONG, f"---\ntitle: Long\nsensitivity: {label}\n---\n# Long\n\n## Agent Summary\n\nThe gist.\n\n"
                   "## Current State\n\n" + "state words " * body + "\n\n> [!judgment] j-long\n> 结论：keep\n"
                   "> 依据：01_knowledge/projects/alpha.md\n\n## Latest Receipt\n\nreceipt words\n\n## Twice\n\na\n\n## Twice\n\nb\n")

    def test_context_delivers_one_named_section_with_its_own_receipt_row(self) -> None:
        self.sectioned()
        out = self.context(f"{self.LONG}#Latest Receipt")
        self.assertEqual(out["delivered"], [f"{self.LONG}#LatestReceipt"], "交一节，不交空包")
        self.assertIn("receipt words", out["pack"])
        self.assertNotIn("state words", out["pack"])
        self.assertEqual(self.axes(out["context_receipt"], f"{self.LONG}#LatestReceipt")["delivery"], "delivered")

    def test_context_refuses_a_missing_or_duplicate_section_instead_of_an_empty_pack(self) -> None:
        self.sectioned()
        self.assertIn("Nowhere", self.refusal("context", f"{self.LONG}#Nowhere"))
        self.assertIn("不止一处", self.refusal("context", f"{self.LONG}#Twice", lang="zh-CN"))
        self.assertIn("more than one heading", self.refusal("context", f"{self.LONG}#Twice", lang="en"))

    def test_a_section_basis_of_a_commitment_judgment_enters_the_pack_once(self) -> None:
        self.label_internal("01_knowledge/projects/alpha.md", "06_active_context/research-portfolio.md")
        self.sectioned(body=4000)  # the card is over the limit; the section it is cited by is not
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\nsensitivity: internal\n---\n"
                   + "".join(f"> [!judgment] j-k{i}\n> 结论：y\n> 依据：{self.LONG}#LatestReceipt\n> 承诺：alpha\n\n" for i in range(2)))
        out = self.context("commitment:alpha")
        self.assertEqual(out["delivered"].count(f"{self.LONG}#LatestReceipt"), 1, "节依据不再被静默跳过，两条判断引用只交一次")
        self.assertIn("receipt words", out["pack"])

    def test_a_card_over_the_limit_is_delivered_as_its_summary_and_contents(self) -> None:
        self.sectioned(body=4000)
        out = self.context(self.LONG)
        self.assertEqual(out["delivered"], [f"outline:{self.LONG}"], "摘要与目录单占一行来源")
        self.assertEqual(out["excluded"], [{"ref": self.LONG, "reason": "budget:max_chars=40000"}], "整张卡另记一行未交付")
        self.assertIn("The gist.", out["pack"])
        lang = self.config().get("language", "zh-CN")
        self.assertRegex(out["pack"], r"\n- Current State ?[（(]\d+[）)]\n", "目录里有二级标题和它的字符数")
        self.assertNotIn("state words", out["pack"], "没有正文")
        self.assertIn(ros.t(lang, "context.outline.duplicate"), out["pack"].split("- Twice", 1)[1], "标题重名的节在目录里注明取不了")
        self.assertIn("- Twice (", self.run_ros("context", self.LONG, json_out=False, lang="en")[1], "英文输出用半角括号")
        text = self.run_ros("context", self.LONG, json_out=False, lang="en")[1]
        self.assertIn(f"ros context {self.LONG}#<heading>", text, "页脚给出取节命令")

    def test_section_text_leaves_out_its_judgment_blocks_and_says_so(self) -> None:
        self.sectioned()
        out = self.context(f"{self.LONG}#Current State")
        self.assertIn("state words", out["pack"])
        self.assertNotIn("j-long", out["pack"])
        self.assertIn("判断块", self.run_ros("context", f"{self.LONG}#Current State", json_out=False, lang="zh-CN")[1])

    def test_a_section_keeps_the_label_of_its_card(self) -> None:
        self.sectioned(label="sensitive")
        self.assertEqual(self.context(f"{self.LONG}#Latest Receipt")["delivered"], [], "敏感卡的节要她在终端确认")
        shown = json.loads(self.run_ros("context", f"{self.LONG}#Latest Receipt", answer="y")[1])
        self.assertEqual(shown["delivered"], [f"{self.LONG}#LatestReceipt"])
        self.sectioned(label="private")
        out = self.context(f"{self.LONG}#Latest Receipt")
        self.assertEqual((out["delivered"], out["pack"]), ([], ""), "私密卡的节不交付")

    def test_sections_stay_inside_the_limit(self) -> None:
        self.sectioned(body=4000)
        self.edit_config(context=dict(self.config().get("context", {}), max_chars=2000))
        out = self.context(f"{self.LONG}#Current State")
        self.assertEqual((out["delivered"], out["excluded"][0]["reason"]), ([], "budget:max_chars=2000"),
                         "一节本身超过上限时照旧排除")
        out = self.context(self.LONG)
        self.assertLessEqual(len(out["pack"]), 2000)

    def test_sections_count_against_the_twenty_source_receipt_limit(self) -> None:
        self.label_internal()
        self.sectioned()
        blocks = "".join(f"> [!judgment] j-{i}\n> 结论：c{i}\n> 依据：{self.LONG}#LatestReceipt\n> 承诺：alpha\n\n" for i in range(25))
        self.write("01_knowledge/papers/many.md", "---\ntitle: Many\n---\n" + blocks)
        out = self.context("commitment:alpha", "--service", "claude")
        self.assertIn(f"{self.LONG}#LatestReceipt", out["delivered"], "依据的节排在判断块前面，不被上限挤掉")
        dropped = [row for row in out["excluded"] if row["reason"].startswith("capacity:")]
        self.assertTrue(dropped and all(row["ref"].startswith("judgment:") for row in dropped))
        self.assertEqual(len(out["context_receipt"]["sources"]), 20)

    # -- K11 (v1.8): a waiting item honours its target_date ------------------------------------------------
    def beta_target(self, value: str) -> None:
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("target_date: continuous", f"target_date: {value}"))

    def beta_stale(self, today: date) -> bool:
        from researchos_kernel.triage import is_stale
        result = self.boundary(today=today)
        open_now = any(state["status"] == "open" for issue, state in result.states["issues"].items()
                       if result.requirements[issue].get("binding") == "commitment:beta"
                       and result.requirements[issue].get("rule_id") == "status_verify")
        self.assertEqual(open_now, is_stale(result.snapshot.commitments["beta"], today), "规则与今日视图同口径")
        return open_now

    def test_a_waiting_item_does_not_go_stale_before_its_target_date(self) -> None:
        self.beta_target("2026-09-25")  # verified 2026-08-01, 14 days: long past by the usual rule
        self.assertFalse(self.beta_stale(TODAY), "公开结果日之前不算过期")

    def test_from_its_target_date_a_waiting_item_follows_the_usual_rule(self) -> None:
        self.beta_target("2026-09-25")
        self.assertTrue(self.beta_stale(date(2026, 9, 25)), "到那天起按原规则")

    def test_a_target_date_that_is_not_a_full_date_changes_nothing(self) -> None:
        for value in ("2026-09", "2026-10-xx", "continuous"):
            self.beta_target(value)
            self.assertTrue(self.beta_stale(TODAY), value)

    def test_state_reports_q_e_j_b_n(self) -> None:
        self.label_internal("01_knowledge/projects/alpha.md")
        state = self.ros("state", "alpha")
        self.assertEqual(state["Q"], "Does method A transfer under occlusion?")
        self.assertIn("01_knowledge/projects/alpha.md", state["E"])
        self.assertEqual(state["N"], "Run the occlusion comparison")
        self.assertTrue(state["B"])

    def test_damaged_cursor_only_costs_a_rescan(self) -> None:
        self.boundary()
        ledger = self.ledger()
        registered = len(ledger.requirements())
        ledger.cache_path.write_text("{broken", encoding="utf-8")
        result = self.boundary()
        self.assertEqual(len(ledger.requirements()), registered)
        self.assertEqual(result.transitions, [])

    def test_a_cache_of_any_wrong_shape_only_costs_a_rescan(self) -> None:
        self.boundary()
        ledger = self.ledger()
        good = json.loads(ledger.cache_path.read_text(encoding="utf-8"))
        self.assertIn("versions", ledger.read_cursor())
        damaged = {"list": [], "null": None, "text": "x", "no versions": {"digest": good["digest"]},
                   "versions": dict(good, versions=[]), "other versions": dict(good, versions={"a": "b"}),
                   "cache": dict(good, cache=[]), "files": dict(good, cache=dict(good["cache"], files=[])),
                   "entry": dict(good, cache=dict(good["cache"], files={self.CARD: 1})),
                   "spec": dict(good, spec="x"), "spec day": dict(good, spec=dict(good["spec"], at=5)),
                   "spec members": dict(good, spec=dict(good["spec"], members=[{}]))}
        for name, raw in [("not UTF-8", b"\xff\xfe{}"), *((name, json.dumps(value).encode()) for name, value in damaged.items())]:
            with self.subTest(name):
                ledger.cache_path.write_bytes(raw)
                self.assertNotIn("versions", ledger.read_cursor())
                self.assertEqual(self.boundary().transitions, [])
                self.assertIn("versions", ledger.read_cursor(), "the rescan writes a good cache")
        entry = {"stat": good["cache"]["files"][self.CARD]["stat"]}
        ledger.cache_path.write_text(json.dumps(dict(good, cache=dict(good["cache"], files={self.CARD: entry}))), encoding="utf-8")
        self.assertEqual(self.boundary().transitions, [], "an entry without its fields is read again")

    def test_a_broken_cached_judgment_is_rebuilt_from_its_source(self) -> None:
        self.write_pair()
        self.boundary()
        path = self.ledger().cache_path
        cached = json.loads(path.read_text(encoding="utf-8"))
        cached["cache"]["files"]["01_knowledge/papers/j.md"]["judgments"] = [{}]
        path.write_text(json.dumps(cached), encoding="utf-8")
        self.assertIn("j-rec", self.boundary().snapshot.judgments)
        self.assertEqual(self.boundary().transitions, [])

    def test_half_a_ledger_stops_the_boundary_before_it_writes(self) -> None:
        def family() -> dict:
            return {path: path.read_bytes() for path in self.ledger().family() if path.is_file()}
        self.ros("today")
        ledger, whole = self.ledger(), family()
        for path, content in ((ledger.records_path, None), (ledger.records_path, b""), (ledger.records_path, b"\n"), (ledger.path, None)):
            with self.subTest(path.name, content=content):
                path.unlink() if content is None else path.write_bytes(content)
                before = family()
                for run in (self.boundary, lambda: ros.main(["--root", str(self.tmp), "--today", TODAY.isoformat(), "today"])):
                    with self.assertRaisesRegex(ValueError, re.escape(path.name) + " is missing or empty.*Restore"):
                        run()
                self.assertEqual(family(), before, "nothing was written")
                path.write_bytes(whole[path])
                self.boundary()

    def test_a_stream_shorter_than_the_ledger_recorded_stops_before_it_writes(self) -> None:
        landed = self.ros("admit", self.propose_beta())
        ledger, key = self.ledger(), "researchos_kernel_boundary"
        bound = ledger.read_ledger()["observation_cursors"][key]["records"]
        lines = ledger.records_path.read_bytes().splitlines(keepends=True)
        self.assertGreaterEqual(len(lines), bound)
        state = lambda: {path: path.read_bytes() for path in self.tmp.rglob("*") if path.is_file()}
        short = "coordination.jsonl.*Restore"
        for name, rows in (("one row short", lines[:bound - 1]), ("one row left", lines[:1]),
                           ("a torn row", [*lines[:bound - 1], lines[bound - 1][:-5]])):
            ledger.records_path.write_bytes(b"".join(rows))
            before = state()
            for argv in (("today",), ("admit", "--rollback", landed["transaction_id"]), ("collect", "none", "--abandon", "--reason", "x")):
                with self.subTest(name, argv=argv), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    with self.assertRaisesRegex(ValueError, short):
                        ros.main(["--root", str(self.tmp), "--today", TODAY.isoformat(), *argv])
                    self.assertEqual(state(), before, "nothing was written")
                for path, content in before.items():
                    path.write_bytes(content)
            with self.subTest(name, step="boundary"), self.assertRaisesRegex(ValueError, short):
                self.boundary()
            for path, content in before.items():
                path.write_bytes(content)
            with self.subTest(name, step="write_cursor"):
                cursor = dict(ledger.read_ledger()["observation_cursors"][key], digest="0" * 64)
                with self.assertRaisesRegex(ValueError, short):
                    self.ledger().write_cursor(cursor)  # it would record the lower count as the new bound
                self.assertEqual(state(), before, "nothing was written")
            for path, content in before.items():
                path.write_bytes(content)
        ledger.records_path.write_bytes(b"".join(lines) + b'{"torn": ')
        self.boundary()  # a torn tail after every recorded row is an interrupted append, not a loss
        saved = ledger.read_ledger()
        saved["observation_cursors"][key].pop("records_sha256")  # absent on legacy cursors
        saved["observation_cursors"][key].pop("records")
        ledger._write_ledger(saved)
        self.boundary()  # a cursor from before the count was kept has no bound to hold

    def test_mixed_recovery_rejects_a_different_stream_even_at_equal_count(self) -> None:
        self.ros("admit", self.propose_beta())
        ledger, key = self.ledger(), "researchos_kernel_boundary"
        raw = ledger.records_path.read_bytes()
        saved = ledger.read_ledger()
        cursor = saved["observation_cursors"][key]
        self.assertGreater(cursor["records"], 0)
        self.assertIn("records_sha256", cursor)
        other = raw.replace(b'"id": "', b'"id": "other-', 1)
        self.assertNotEqual(raw, other)
        for extra in (b"", b'{"collection":"observations","id":"later"}\n'):
            ledger.records_path.write_bytes(other + extra)
            before = {p: p.read_bytes() for p in ledger.family() if p.is_file()}
            with self.assertRaisesRegex(ValueError, "same snapshot"):
                self.boundary()
            self.assertEqual(before, {p: p.read_bytes() for p in ledger.family() if p.is_file()})
        ledger.records_path.write_bytes(raw)
        cursor.pop("records_sha256")
        ledger._write_ledger(saved)
        self.boundary()
        self.assertIn("records_sha256", ledger.read_ledger()["observation_cursors"][key])

    def test_recovery_never_reinitializes_a_malformed_ledger(self) -> None:
        self.boundary()
        ledger = self.ledger()
        for bad in (b"", b'{"events":'):
            ledger.path.write_bytes(bad)
            before = ledger.records_path.read_bytes()
            with self.assertRaisesRegex(ValueError, "invalid JSON.*Restore"):
                self.boundary()
            self.assertEqual(ledger.path.read_bytes(), bad)
            self.assertEqual(ledger.records_path.read_bytes(), before)

    def test_a_ledger_lost_after_boundaries_alone_is_known_by_a_comparison_with_an_earlier_one(self) -> None:
        self.boundary()
        self.write(self.CARD, "---\ntitle: Beta\n---\n# Beta\nchanged\n")
        self.boundary()
        self.ledger().path.unlink()
        with self.assertRaisesRegex(ValueError, "is missing or empty"):
            self.boundary()

    def test_a_new_an_older_and_an_interrupted_ledger_are_not_refused(self) -> None:
        from unittest import mock
        with mock.patch.object(Ledger, "write_cursor", side_effect=OSError("stopped")):
            for _ in range(2):
                with self.assertRaises(OSError):
                    self.boundary()  # a new store, then a replay that is interrupted again
        ledger = self.ledger()
        self.assertTrue(ledger.records())
        self.assertFalse(ledger.path.exists())
        self.boundary()
        ledger.cache_path.unlink()
        self.boundary()  # only the cache is gone
        for path in ledger.family():
            path.unlink(missing_ok=True)
        ledger.path.write_text(json.dumps({"schema_id": "researchos-context-impact-review-ledger-v1", "events": {"old": {}},
                                           "notifications": {}}), encoding="utf-8")
        self.boundary()  # a ledger from before the kernel: no cursor, no stream
        self.assertEqual(ledger.read_ledger()["events"], {"old": {}})

    def test_sections_are_found_the_same_way_everywhere_and_never_inside_code(self) -> None:
        from researchos_adapters.markdown_repo import card_sections, headings, section_text
        self.assertIs(context_pack.headings, headings)
        cases = {"backticks": ("```md\n## Fake\n```", True), "indented three": ("   ```\n## Fake\n   ```", True),
                 "tildes inside backticks": ("```\n~~~\n## Fake\n```", True), "backticks inside tildes": ("~~~\n```\n## Fake\n~~~", True),
                 "a shorter fence": ("````\n```\n## Fake\n````", True), "a longer close": ("```\n## Fake\n`````", True),
                 "a close with words": ("```\n``` python\n## Fake\n```", True), "a close indented four": ("```\n    ```\n## Fake\n```", True),
                 "never closed": ("```\n## Fake", False), "a fence in indented code": ("    ```\n    sample", True),
                 "inline code": ("```not a fence``` words", True)}
        for name, (code, after) in cases.items():
            with self.subTest(name):
                body = f"# T\n## One\nfirst\n{code}\n## Two\nsecond\n"
                self.write("01_knowledge/projects/code.md", "---\ntitle: T\n---\n" + body)
                self.assertEqual([row[3] for row in headings(body)], ["T", "One", "Two"] if after else ["T", "One"])
                self.assertIsNone(section_text(body, "Fake"))
                self.assertEqual(section_text(body, "One"), f"## One\nfirst\n{code}" + ("" if after else "\n## Two\nsecond"))
                self.assertEqual(section_text(body, "Two"), "## Two\nsecond" if after else None)
                self.assertEqual(card_sections(self.tmp, "01_knowledge/projects/code.md"), ["One", "Two"] if after else [])
        self.write("01_knowledge/projects/code.md", "# T\n## C#\n##\tTab\n ## Indented\n## Two ##\n")
        self.assertEqual(card_sections(self.tmp, "01_knowledge/projects/code.md"), ["C#", "Two ##"], "no more headings than before")

    def test_english_output_and_english_judgment_labels(self) -> None:
        draft = self.tmp / "draft.md"
        draft.write_text("> [!judgment] j-en\n> Conclusion: Occlusion first\n> Basis: alpha-project\n", encoding="utf-8")
        shown = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertIn("Today (from the research portfolio", shown)
        self.assertNotIn("今日", shown)
        self.run_ros("propose", "judgment", "--file", str(draft), "--target", "01_knowledge/projects/beta.md",
                 json_out=False, lang="en")
        self.run_ros("admit", next(iter(self.ledger().candidates())), json_out=False, lang="en")
        text = (self.tmp / "01_knowledge/projects/beta.md").read_text(encoding="utf-8")
        self.assertIn("> Conclusion: Occlusion first", text)
        self.assertIn("> Confirmed: relayed by an agent (2026-09-20), awaiting the researcher's confirmation", text)
        self.assertIn("## Judgments", text)

    def test_english_output_uses_ascii_punctuation(self) -> None:
        self.label_internal()
        """English headings, markers and proposal rows use ASCII punctuation; Chinese keeps full-width."""
        full_width = re.compile("[（）［］：]")
        shown = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertRegex(shown.split("Today (", 1)[1], r"■ [^\n]+  \[")  # a commitment's marker (its deadline)
        self.assertEqual(full_width.findall(shown), [], shown)
        pack = self.run_ros("context", "commitment:alpha", json_out=False, lang="en")[1]
        self.assertIn("# Alpha (01_knowledge/projects/alpha.md@", pack)
        self.assertEqual(full_width.findall(pack), [], pack)
        self.assertIn("# Alpha（01_knowledge/projects/alpha.md@",
                      self.run_ros("context", "commitment:alpha", json_out=False, lang="zh-CN")[1])
        self.assertRegex(self.run_ros("today", json_out=False, lang="zh-CN")[1], r"■ [^\n]+  ［")

    def test_root_without_config_is_refused_in_one_line(self) -> None:
        empty = self.tmp / "not-a-vault"
        empty.mkdir()
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = ros.main(["--root", str(empty), "today"])
        message = stderr.getvalue()
        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(len(message.strip().splitlines()), 1, message)
        self.assertIn("is not a ResearchOS scheduler root (config/ros.json is missing)", message)
        self.assertNotIn("Traceback", message)
        # The starter suggests starting from its fixture only where the fixture ships.
        self.assertEqual("ros_demo.py --init personal_vault" in message, (ROOT / "examples" / "scheduler-demo").is_dir())

    def test_unusable_commitment_fields_are_listed_instead_of_dropped(self) -> None:
        """A commitment the checks cannot read is named in today and rules --check, in both languages."""
        self.write("06_active_context/research-portfolio.md", PORTFOLIO + (
            "\n### Delta Draft\n\n- id: delta\n- responsibility: owner\n- state: active\n- last_verified: soon\n"
            "- stale_after_days: two weeks\n- source_path: 01_knowledge/projects/missing.md\n"))
        rows = self.ros("today")["portfolio_problems"]
        self.assertEqual([(row["id"], row["field"]) for row in rows],
                         [("delta", name) for name in
                          ("state", "responsibility", "last_verified", "stale_after_days", "source_path")],
                         "alpha, beta and gamma are well formed: nothing is flagged for them")
        self.assertEqual(rows[1]["valid"], ["lead", "support"])
        self.assertTrue({"closed", "paused", *self.config()["active_states"]} <= set(rows[0]["valid"]))
        text = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertIn("Commitment list problems (5; fix them in 06_active_context/research-portfolio.md)", text)
        self.assertIn('delta (line ', text)
        self.assertIn('state "active" is not a valid value (', text)
        zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
        self.assertIn("承诺清单问题（5 条", zh)
        self.assertIn("responsibility「owner」不是可用值（lead, support）", zh)
        checked = self.run_ros("rules", "--check", json_out=False, lang="en")[1]
        self.assertIn('responsibility "owner" is not a valid value (lead, support)', checked)
        self.assertIn("source_path 01_knowledge/projects/missing.md does not exist", checked)

        (self.tmp / "06_active_context" / "research-portfolio.md").unlink()
        text = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertEqual(text.count("06_active_context/research-portfolio.md named in config/ros.json does not exist"), 1)
        self.assertNotIn("Commitment list problems", text)

    def test_reconfirm_keeps_the_label_language_of_the_block(self) -> None:
        """Re-pinning rewrites only the basis and date: a Chinese block stays Chinese under English output,
        and an English block stays English under Chinese output."""
        pinned = self.add_alpha_judgment()  # Chinese labels
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n# K\n\n> [!judgment] j-alpha-en\n"
                   f"> Conclusion: Keep the benchmark\n> Basis: 01_knowledge/projects/alpha.md@{pinned}\n"
                   "> Commitment: alpha\n> Confirmed: 2026-09-19\n")
        for judgment_id in ("j-alpha-scope", "j-alpha-en"):
            self.ros("admit", "--confirm", judgment_id, answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.run_ros("admit", "--reconfirm", "j-alpha-scope", lang="en", answer="y")
        self.run_ros("admit", "--reconfirm", "j-alpha-en", lang="zh-CN", answer="y")
        chinese = (self.tmp / "01_knowledge/papers/j.md").read_text(encoding="utf-8")
        english = (self.tmp / "01_knowledge/papers/k.md").read_text(encoding="utf-8")
        self.assertIn("> 结论：Do not extend the benchmark\n> 依据：01_knowledge/projects/alpha.md@", chinese)
        self.assertIn(f"> 确认：{TODAY.isoformat()}", chinese)
        self.assertNotIn("Conclusion", chinese)
        self.assertIn("> Conclusion: Keep the benchmark\n> Basis: 01_knowledge/projects/alpha.md@", english)
        self.assertIn(f"> Confirmed: {TODAY.isoformat()}", english)
        self.assertNotIn("结论", english)
        self.assertNotIn(f"alpha.md@{pinned}\n", chinese + english, "both bases were re-pinned")

    def test_terminal_question_is_readable_in_both_languages(self) -> None:
        self.add_alpha_judgment()
        for lang, question, declined in (("en", "Confirm judgment j-alpha-scope after the fact? [y/N] ", "declined"),
                                         ("zh-CN", "事后确认判断 j-alpha-scope？ [y/N] ", "在终端拒绝了")):
            refusal, _, asked = self.run_ros("admit", "--confirm", "j-alpha-scope", lang=lang, answer="n",
                                             expect=SystemExit)
            self.assertIn(declined, refusal)
            self.assertEqual(asked, question)

    # wording that novice walk-throughs of the public starter could not read -----------------------
    def test_context_says_why_each_card_was_left_out_and_asks_in_the_vault_language(self) -> None:
        self.context_fixture()
        self.write("01_knowledge/papers/odd.md", "---\ntitle: Odd\nsensitivity: confidential\n---\n# Odd\n")
        self.write("01_knowledge/papers/k.md", "---\ntitle: K\n---\n> [!judgment] j-k\n> 结论：y\n"
                   "> 依据：01_knowledge/papers/odd.md\n> 承诺：alpha\n")
        footer = self.run_ros("context", "commitment:alpha", json_out=False, lang="en", answer="n")[1].split("\n[delivered ", 1)[1]
        self.assertIn("excluded 01_knowledge/papers/touchy.md: a sensitive card is shown only in the researcher's own "
                      "terminal. If the task needs it, run the same command in your own terminal and answer y when it "
                      "asks to show the card there", footer)
        self.assertIn("excluded 01_knowledge/papers/secret.md: a private card is never packed", footer)
        self.assertIn("excluded 01_knowledge/papers/odd.md: it has no recognised sensitivity label", footer)
        zh = self.run_ros("context", "commitment:alpha", json_out=False, lang="zh-CN", answer="n")[1]
        self.assertIn("已排除 01_knowledge/papers/touchy.md：敏感卡片只在研究者本人的终端里显示", zh)
        self.assertIn("已排除 01_knowledge/papers/secret.md：私密卡片从不打包", zh)
        for lang, gap in (("en", "3 more restricted source(s) not delivered and not named"), ("zh-CN", "另有 3 份受限来源没有交付，不列名称")):
            seen = self.run_ros("context", "commitment:alpha", json_out=False, lang=lang)[1]
            self.assertIn(gap, seen, "代理和管道只见份数")
            self.assertNotIn("touchy.md", seen)
        data = self.context("commitment:alpha")
        self.assertEqual(set(data), {"delivered", "excluded", "service", "service_claim", "receipt_id",
                                     "withheld_fields", "context_receipt", "commitments", "pack"}, "the JSON keeps its fields")
        self.assertTrue(all(set(row) == {"ref", "reason"} for row in data["excluded"]))
        # The researcher answers in her own terminal, and that is where the card prints: the question says so.
        for lang, question in (("en", "Show this sensitive card here (01_knowledge/papers/touchy.md, Touchy)? [y/N] "),
                               ("zh-CN", "在这里显示这张敏感卡片（01_knowledge/papers/touchy.md，Touchy）？[y/N] ")):
            self.assertEqual(self.run_ros("context", "commitment:alpha", lang=lang, answer="n")[2], question)

    def test_close_points_a_removed_block_to_the_researchers_own_backup(self) -> None:
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.ros("today")
        self.write("01_knowledge/papers/j.md", "---\ntitle: Notes\n---\n# Notes\n")
        text = self.run_ros("close", json_out=False, lang="en")[1]
        self.assertIn("removals need no confirmation; if unintended, restore it from your own backup "
                      "(personal_vault/ is not in Git)", text, "a personal vault is git-ignored")
        self.assertNotIn("Git or", text)
        self.assertIn("personal_vault/ 不在 Git 里", ros.t("zh-CN", "close.removed"))

    def test_today_counts_agree_with_the_items_listed_below_them(self) -> None:
        view, text = self.capture_ros("--lang", "en", "today")
        listed = {row["issue_id"] for group in view["today"] + view["decision"] for row in group["items"]}
        unfinished = view["completion"]["unfinished"]
        rest = sum(row["issue_id"] not in listed for row in unfinished)
        self.assertTrue(rest, "the fixture has work in a commitment that is not listed under To decide")
        line = next(row for row in text.splitlines() if row.startswith("This session: "))
        self.assertTrue(line.startswith(f"This session: {len(unfinished)} open item(s) to do ({rest} of them not shown "
                                        "today, in Beta Survey; ros today --all lists them), "), line)
        self.assertIn(f"To decide ({len(view['decision'])} group(s): ", text, "the heading counts groups")
        self.assertNotIn("not counted in this session", line, "a clause with nothing to report stays out")
        everything = self.run_ros("today", "--all", json_out=False, lang="en")[1]
        self.assertIn("; not counted in this session: 0 open outside it (in other commitments, or on cards added "
                      "after it started; judgments written in this session count in it), 0 whose place in the vault "
                      "is not defined", everything)
        self.assertIn("Not known yet (counted in open items): 0 that more evidence can settle, ", everything)
        zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
        self.assertIn(f"本次会话：待办 {len(unfinished)} 条（其中 {rest} 条今天没有展开，在Beta Survey里；ros today --all 会列出）", zh)
        self.assertIn(f"待判断（{len(view['decision'])} 组：", zh)

    def test_replacing_a_judgment_by_hand_names_its_field_confirmation_and_settles_the_candidate(self) -> None:
        """Option B after a source change, in the public starter: the judgments line edited by hand is a
        judgment-class change that close lists and records without asking; the candidate applied by hand and confirmed is not listed as undecided."""
        from researchos_kernel.rules import PURPOSE_VERSION
        self.edit_config(runtime_scope="public_starter")
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        path = self.tmp / "06_active_context/research-portfolio.md"
        old_block = f"> [!judgment] j-old\n> 结论：Compare first\n> 依据：01_knowledge/projects/alpha.md@{pin}\n"
        self.write("06_active_context/research-portfolio.md", path.read_text(encoding="utf-8").replace(
            "- source_path: 01_knowledge/projects/alpha.md\n",
            f"- source_path: 01_knowledge/projects/alpha.md\n- judgments: j-old\n\n{old_block}", 1))
        self.ros("admit", "--confirm", "j-old", answer="y")
        self.ros("today")
        self.write("draft.md", self.RUN_DRAFT.format(id="new", pin=pin))
        candidate = self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                             "--target", "commitment:alpha")["candidates"][0]
        field_id = digest(["field:alpha#judgments", PURPOSE_VERSION])[:10]
        shown = self.run_ros("admit", candidate, json_out=False, lang="en")[1]
        self.assertNotIn(field_id, shown)
        new_block = f"> [!judgment] j-new\n> 结论：Occlusion results do not transfer yet\n> 依据：01_knowledge/projects/alpha.md@{pin}\n"
        self.write("06_active_context/research-portfolio.md", path.read_text(encoding="utf-8").replace(
            "- judgments: j-old", "- judgments: j-new").replace(old_block, new_block))
        pasted, listed = self.capture_ros("--lang", "en", "today")
        self.assertEqual(pasted["completion"]["out_of_scope_open"], 0, "HJ-12: the block pasted in this session is in its scope")
        self.assertIn("judgment:j-new", self.bindings(pasted["completion"]["unfinished"]))
        self.assertNotIn("open outside it", listed)
        self.ros("admit", "--confirm", "j-new", answer="y")
        closed, text = self.capture_ros("--lang", "en", "close")
        self.assertEqual(closed["judgment_fields"],
                         [{"commitment_id": "alpha", "field": "judgments", "before": "j-old", "after": "j-new", "answered": "not_asked"}])
        self.assertNotIn(field_id, [row["short_id"] for row in closed["completion"]["unfinished"]])
        self.assertIn("commitment alpha judgments: j-old → j-new → recorded, no answer needed", text)
        self.assertEqual(closed["pending_candidates"], [], "applied by hand and confirmed: not undecided")
        self.assertEqual(closed["confirmed_candidates"], [{"candidate_id": candidate, "judgment_id": "j-new"}])
        self.assertIn(f"whose judgment you then confirmed at the terminal (not an admission; nothing more to do):\n"
                      f"  · candidate {candidate}: judgment j-new", text)

    def test_a_judgment_block_written_during_the_session_is_in_its_scope(self) -> None:
        """HJ-12: the scope is frozen at `today`, but a judgment block written afterwards is this session's own
        work, so `today` counts it in the session and `close` cannot be complete while it is unconfirmed."""
        self.cancel_unfinished(self.ros("today"))
        self.add_alpha_judgment()  # written mid-session, for commitment alpha
        view, text = self.capture_ros("--lang", "en", "today")
        self.assertEqual((view["completion"]["out_of_scope_open"], view["completion"]["unowned_open"]), (0, 0))
        self.assertEqual(self.bindings(view["completion"]["unfinished"]), ["judgment:j-alpha-scope"])
        self.assertNotIn("open outside it", text)
        closed, text = self.capture_ros("--lang", "en", "close")
        self.assertEqual(closed["outcome"], "human_stopped", "an unconfirmed block written in the session is not complete")
        self.assertEqual(self.bindings(closed["completion"]["unfinished"]), ["judgment:j-alpha-scope"])
        self.assertIn("Outcome: ended by you with work still open (human_stopped); 1 to do", text)
        # Confirmed within the next session, nothing is left: that session closes complete.
        self.ros("today")
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.assertEqual(self.ros("close")["outcome"], "complete")

    def test_a_block_written_for_another_commitment_stays_outside_a_narrowed_session(self) -> None:
        """HJ-12 keeps the D0 split: in a session narrowed to alpha, a block written meanwhile for alpha is the
        session's, one written for beta is open outside it and does not keep the session from complete."""
        self.cancel_unfinished(self.ros("today", "--for", "alpha"))
        outside = self.ros("today", "--for", "alpha")["completion"]["out_of_scope_open"]  # beta's own work
        self.add_alpha_judgment()
        self.write("01_knowledge/papers/jb.md", "---\ntitle: Beta notes\n---\n# Beta notes\n\n"
                   "> [!judgment] j-beta-plan\n> 结论：Ask the reviewers first\n> 依据：01_knowledge/projects/beta.md\n> 承诺：beta\n")
        report = self.ros("today", "--for", "alpha")["completion"]
        self.assertEqual(self.bindings(report["unfinished"]), ["judgment:j-alpha-scope"])
        self.assertEqual(report["out_of_scope_open"], outside + 2,
                         "the beta block's two items (its confirmation, its unpinned basis) are counted outside, not dropped")
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        closed = self.ros("close", "--for", "alpha")
        self.assertEqual(closed["outcome"], "complete")
        self.assertEqual(closed["completion"]["out_of_scope_open"], outside + 2)

    def test_close_names_its_outcome_in_words_and_keeps_the_enum(self) -> None:
        """The outcome reads as words in the vault's language, with the enum after it; --json keeps the enum."""
        from researchos_kernel.boundary import outcome
        values = {outcome({"done": True, "held": [], "waiting": []}, stopped_by_researcher=True),
                  outcome({"done": True, "held": [1], "waiting": []}, stopped_by_researcher=True),
                  outcome({"done": False}, stopped_by_researcher=True),
                  outcome({"done": False}, stopped_by_researcher=True, exhausted_components=["asks"])}
        self.assertEqual(values, {"complete", "complete_with_held", "human_stopped", "budget_stopped"})
        for lang in ("en", "zh-CN"):
            for value in values:
                self.assertIn(f"outcome.{value}", ros.MESSAGES[lang], f"{value} has a label in {lang}")
        self.ros("today")
        self.assertIn("结果：由你收尾，仍有未关闭的工作（human_stopped）；收尾时待办 ",
                      self.run_ros("close", json_out=False, lang="zh-CN")[1])
        self.cancel_unfinished(self.ros("today"))
        closed, text = self.capture_ros("--lang", "en", "close")
        self.assertEqual(closed["outcome"], "complete")
        self.assertIn("Outcome: done (complete); 0 to do and 0 waiting or deferred at close\n", text)
        self.assertNotIn("all listed below", text, "nothing is listed, so the outcome does not point below")
        self.cancel_unfinished(self.ros("today"))
        zh = self.run_ros("close", json_out=False, lang="zh-CN")[1]
        self.assertIn("结果：完成（complete）；收尾时待办 0，待答或延期 0\n", zh)
        self.assertNotIn("全部列在下面", zh)

    def park(self, cid: str) -> None:
        """Set a commitment aside the way the researcher does now: its state in the portfolio becomes paused."""
        path = self.tmp / "06_active_context/research-portfolio.md"
        text = path.read_text(encoding="utf-8")
        start = text.index(f"- id: {cid}\n")
        self.write("06_active_context/research-portfolio.md",
                   text[:start] + text[start:].replace("- state: mainline\n", "- state: paused\n", 1))

    def test_a_parked_commitment_whose_basis_changed_is_listed_under_to_decide(self) -> None:
        """Setting a commitment aside (state paused) hides its routine items, never a judgment whose basis
        changed: the commitment comes back under To decide, marked parked."""
        self.park("alpha")
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        view = self.ros("today")
        self.assertNotIn("alpha", {**self.today_ids(view), **self.decision_ids(view)}, "parked, with nothing about a judgment: it rests")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        view, text = self.capture_ros("--lang", "en", "today")
        self.assertEqual(self.decision_ids(view), {"alpha": "paused"})
        group = view["decision"][0]
        self.assertIn("basis_recheck", [row["rule_id"] for row in group["items"]])
        self.assertIn("To decide (1 group(s): a lead item in mainline with no next step or an overdue verification, "
                      "a judgment item waiting on you, or a written date that has come)\n  ■ Alpha Paper  [parked, due in 2 day(s), judgment waiting]\n", text)
        self.assertIn('The basis of judgment "Do not extend the benchmark" changed', text)
        zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
        self.assertIn("待判断（1 组：主责推进中但没有下一步或核实已过期，有判断事项等你处理，或写明的日子到了）\n"
                      "  ■ Alpha Paper  ［搁置、截止还有 2 天、判断待处理］\n", zh)
        rest = [row for row in view["completion"]["unfinished"] if row["issue_id"] not in {r["issue_id"] for r in group["items"]}]
        self.assertTrue(rest, "beta (waiting) still has items that today does not expand")
        self.assertIn(f"({len(rest)} of them not shown today, in Beta Survey; ros today --all lists them)", text,
                      "the hidden items are named where they are, not as 'other commitments'")
        self.assertIn(f"（其中 {len(rest)} 条今天没有展开，在Beta Survey里；ros today --all 会列出）", zh)

    def test_closing_an_ended_session_says_to_open_a_new_one_in_both_languages(self) -> None:
        session = self.ros("today")["session_id"]
        self.ros("close")
        for lang, bare, named in (
                ("en", "No session open today: run ros today to open a new one, then ros close",
                 f"Session {session} has already ended. To close again for later changes, run ros today to open a new "
                 "session, then ros close"),
                ("zh-CN", "今天没有开着的会话：先运行 ros today 开一个新会话，再运行 ros close",
                 f"会话 {session} 已经收尾了。之后的改动要再收尾一次：先运行 ros today 开一个新会话，再运行 ros close")):
            self.assertEqual(self.refusal("close", lang=lang), bare)
            self.assertEqual(self.refusal("close", "--session", session, lang=lang), named)
        self.assertEqual(self.refusal("close", "--for", "alpha", lang="en"),
                         "No session open today: run ros today --for alpha to open a new one, then ros close --for alpha")
        self.assertEqual(self.ros("today")["session_id"] != session, True)
        self.assertEqual(self.ros("close")["outcome"] in {"complete", "complete_with_held", "human_stopped"}, True,
                         "what the message says works: a new today, then close")

    def test_today_and_close_of_one_session_list_the_same_field_confirmation(self) -> None:
        """HJ-12: a judgment-class field written by hand mid-session is listed by the session's next
        `today` as well as by its `close`, under the same id."""
        from researchos_kernel.rules import PURPOSE_VERSION
        self.ros("today")
        path = self.tmp / "06_active_context/research-portfolio.md"
        self.write("06_active_context/research-portfolio.md", path.read_text(encoding="utf-8").replace("- priority: P0", "- priority: P1", 1))
        field_id = digest(["field:alpha#priority", PURPOSE_VERSION])[:10]
        view, text = self.capture_ros("--lang", "en", "today")
        self.assertIn(field_id, [row["short_id"] for row in view["completion"]["unfinished"]], "today lists it before close")
        self.assertIn(f"ros decide {field_id} confirm", text)
        again = self.ros("today")
        self.assertEqual(sum(row["short_id"] == field_id for row in again["completion"]["unfinished"]), 1, "one requirement, not one per today")
        closed = self.ros("close")
        self.assertEqual({row["issue_id"] for row in closed["completion"]["unfinished"]},
                         {row["issue_id"] for row in again["completion"]["unfinished"]}, "today and close list the same work")
        self.assertIn(field_id, [row["short_id"] for row in self.ros("today")["completion"]["unfinished"]], "and the next today")

    def test_close_lists_each_held_item_once_by_a_short_id(self) -> None:
        """The close header counts what is listed below it: a question waiting on the researcher is one line with
        its short id (not answer:<64 hex>), the scope line appears only with --all or when something in it is
        not zero, and --json keeps every field."""
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        path = self.tmp / "06_active_context/research-portfolio.md"
        block = f"> [!judgment] j-alpha-scope\n> 结论：Do not extend the benchmark\n> 依据：01_knowledge/projects/alpha.md@{pin}\n"
        portfolio = path.read_text(encoding="utf-8")
        self.write("06_active_context/research-portfolio.md", portfolio.replace(
            "- source_path: 01_knowledge/projects/alpha.md\n", f"- source_path: 01_knowledge/projects/alpha.md\n\n{block}", 1))
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")
        self.ros("today")
        renamed = block.replace("j-alpha-scope", "j-alpha-renamed").replace(pin, self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8])
        self.write("06_active_context/research-portfolio.md", portfolio.replace(  # renamed on the same basis: its recheck asks
            "- source_path: 01_knowledge/projects/alpha.md\n", f"- source_path: 01_knowledge/projects/alpha.md\n\n{renamed}", 1))
        question = next(q for q in self.ros("today")["questions"])
        closed, text = self.capture_ros("--lang", "en", "close", "--all")
        self.assertTrue(closed["held"][0]["trigger"].startswith("answer:") and len(closed["held"][0]["trigger"]) == 71, "JSON keeps the id")
        self.assertNotRegex(text, r"answer:[0-9a-f]{64}")
        self.assertIn(f"— waiting on your answer to question {question['short_id']}", text)
        self.assertEqual(sum(question["summary"] in line for line in text.splitlines()), 1, "the held question is listed once")
        header = next(line for line in text.splitlines() if line.startswith("Outcome: "))
        listed = [line for line in text.splitlines() if line.startswith(("  ⏸ ", "  ○ "))]
        self.assertIn(f"{len(closed['completion']['unfinished'])} to do and {len(closed['held'])} waiting or deferred at close, "
                      "all listed below", header)
        self.assertEqual(len(listed), len(closed["completion"]["unfinished"]) + len(closed["held"]))
        self.assertIn("scope / | ", text, "--all shows the scope line")
        self.assertIn("judgment j-alpha-scope (Deleted or no longer scanned) → removals need no confirmation", text)
        self.assertNotIn("snapshot", text)
        zh = ros.t("zh-CN", "change.removed")
        self.assertNotIn("（", zh, "no brackets nested inside the bracket it is shown in")
        # Without --all and with nothing in it that is not zero, the scope line stays in --json only.
        self.write("06_active_context/research-portfolio.md", portfolio.split("### Gamma Closed")[0])  # gamma has no place in the scope
        self.cancel_unfinished(self.ros("today"))
        for row in self.ros("today")["questions"]:
            self.ros("answer", row["short_id"], "cancel", "--reason", "gone", answer="y")
        closed, text = self.capture_ros("--lang", "en", "close")
        coverage = closed["coverage"]
        quiet = not (closed["scope"].get("cross_scope_keys") or coverage.get("coverage_unknown_in_scope") or coverage.get("coverage_unknown_unowned")
                     or coverage.get("evaluated_match_count") != coverage.get("in_scope_match_count")
                     or closed["completion"]["out_of_scope_open"] or closed["completion"]["unowned_open"])
        self.assertTrue(quiet, closed["coverage"])
        self.assertNotIn("scope / | ", text)
        self.assertIn("scope_node", closed["scope"])

    def test_a_recheck_whose_judgment_is_gone_offers_cancel_first(self) -> None:
        question = self.question_of(self.undecidable())
        text = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertIn(f"      A cancel → ros answer {question['short_id']} cancel --reason <reason>\n"
                      f"      B still does not hold (back to work) → ros answer {question['short_id']} unsatisfied\n", text)
        zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
        self.assertIn(f"      A 取消 → ros answer {question['short_id']} cancel --reason <原因>\n"
                      f"      B 仍不成立（回到待办） → ros answer {question['short_id']} unsatisfied\n", zh)
        self.assertEqual(question["options"], self.OPTIONS, "the stored options keep their order; only the listing changes")

    def test_the_sensitive_card_question_says_where_the_card_goes(self) -> None:
        """`ros context` prints the card in the terminal that answers; `ros run` puts it in a task packet."""
        from researchos_adapters.context_pack import terminal_confirms
        saved = sys.stdin, sys.stderr
        try:
            for destination, expected in (("", "Show this sensitive card here (c.md, C)? [y/N] "),
                                          ("copy_packet", "Put sensitive card c.md (C) in the task packet (copy_packet)? [y/N] ")):
                sys.stdin, sys.stderr = Terminal("n\n"), Terminal()
                self.assertFalse(terminal_confirms("c.md", "C", destination, "en"))
                self.assertEqual(sys.stderr.getvalue(), expected)
        finally:
            sys.stdin, sys.stderr = saved
        self.assertNotIn("context.session_agent", ros.MESSAGES["en"])

    def test_the_option_that_keeps_a_recheck_open_is_not_called_narrow(self) -> None:
        """Narrow means narrowing a judgment; this option only leaves the item waiting (enum unchanged)."""
        question = self.question_of(self.undecidable())
        text = self.run_ros("today", json_out=False, lang="en")[1]
        self.assertIn(f"C keep this item open until the next version (deferred) → ros answer {question['short_id']} narrow", text)
        zh = self.run_ros("today", json_out=False, lang="zh-CN")[1]
        self.assertIn(f"C 这条事项保持未关闭，留到下一个版本（延期） → ros answer {question['short_id']} narrow", zh)
        self.assertNotIn("narrow", ros.t("en", "answer.narrow"))
        self.assertNotIn("收窄", ros.t("zh-CN", "answer.narrow"))

    def test_rule_descriptors_are_valid(self) -> None:
        self.assertIn("basis_recheck", self.run_ros("rules", "--check", json_out=False)[1])

    def test_rules_validate_through_the_task_extension_v2_port(self) -> None:
        """CC-1: one meta-task per rule — 输入模式、保留部分、预期结果、应用条件、结果检查缺一不可，
        且内核与门禁读同一个 registry，不各validate各的。"""
        from researchos_kernel.rules import EVALUATORS, load_contract, load_registry

        contract, problems = load_contract(self.tmp)
        self.assertEqual(problems, [])
        meta_task = contract["x_researchos_meta_task"]
        parts = [meta_task[part] for part in
                 ("input_pattern", "preserved_part", "expected_result", "precondition", "check")]
        self.assertEqual(parts, ["trigger", "preserve", "expect", "pre", "check"])
        for part in parts:
            self.assertIn(part, contract["required"], f"{part} must be required, not optional")

        descriptors, problems = load_registry(self.tmp)
        self.assertEqual(problems, [])
        self.assertEqual({rule["trigger"]["when"] for rule in descriptors.values()}, set(EVALUATORS),
                         "every script evaluator has a descriptor, and every descriptor names an evaluator")

        directory = self.tmp / "config/extensions/rules"
        descriptor_path = next(path for path in directory.glob("*.json")
                               if json.loads(path.read_text(encoding="utf-8"))["id"] == "deadline_warning")
        original = descriptor_path.read_text(encoding="utf-8")
        for part in parts:
            data = json.loads(original)
            data.pop(part)
            descriptor_path.write_text(json.dumps(data), encoding="utf-8")
            admitted, problems = load_registry(self.tmp)
            self.assertNotIn("deadline_warning", admitted, f"a rule without {part} must not be admitted")
            self.assertTrue(any(f"missing {part}" in problem for problem in problems), problems)
        descriptor_path.write_text(original, encoding="utf-8")
        self.assertEqual(load_registry(self.tmp)[1], [])

    def test_the_rule_contract_is_the_only_admission_port(self) -> None:
        """没有合同就没有规则：契约文件不可读时，调度器不得退回到内建的字段常量继续排程。"""
        from researchos_kernel.rules import CONTRACT_RELATIVE, load_registry

        (self.tmp / CONTRACT_RELATIVE).write_text("{ broken", encoding="utf-8")
        descriptors, problems = load_registry(self.tmp)
        self.assertEqual(descriptors, {})
        self.assertTrue(any("unreadable" in problem for problem in problems), problems)

    # -- R10 repairs (12-18): a stale review card, one diff per pin, field confirmation at its current value,
    #    what an agent's relay may close ---------------------------------------------------------------------
    ALPHA = "01_knowledge/projects/alpha.md"
    NOTES = "01_knowledge/papers/j.md"
    PORTFOLIO_FILE = "06_active_context/research-portfolio.md"

    def during(self, action, *argv, expect=0) -> tuple:
        """Run ros at this terminal and answer y; ``action`` runs once the question is on screen, before the answer."""
        from unittest import mock
        seen, original = [], ros._decision_channel

        def hook(*args, **kwargs):
            if not seen:
                seen.append(True)
                action()
            return original(*args, **kwargs)
        with mock.patch.object(ros, "_decision_channel", hook):
            result = self.run_ros(*argv, answer="y", expect=expect)
        self.assertTrue(seen, "the question was never shown")
        return result

    def append_alpha(self, text: str = "Evidence reversed\n") -> None:
        self.write(self.ALPHA, (self.tmp / self.ALPHA).read_text(encoding="utf-8") + text)

    def test_an_old_review_card_cannot_repin_a_version_the_researcher_did_not_see(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha(" \n")
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        card.write_text(card.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
        self.assertIn("- [x]", card.read_text(encoding="utf-8"))
        self.append_alpha()  # the source moves on after the card was made
        before = (self.tmp / self.NOTES).read_bytes()
        done = self.ros("admit", "--card", str(card), answer="y")
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before, "没看过的新版本不能被钉成依据")
        self.assertEqual(done["done"], [])
        self.assertTrue(done["failed"] and done["failed"][0].startswith("j1") and "ros recheck --card" in done["failed"][0], done)
        self.assertIn("basis_recheck", self.open_rules(self.boundary()), "复核项仍开着")
        # the same card, run at once, after a fresh look: made again, it runs
        self.ros("recheck", "--card", str(card))
        card.write_text(card.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
        self.assertEqual(self.ros("admit", "--card", str(card), answer="y")["done"], ["j1"])

    def test_a_source_change_while_the_card_waits_for_the_answer_runs_nothing(self) -> None:
        # reviewer R11 Q1-02: the markers were checked before the question only, so j1 was re-pinned to the version
        # on the card and j2 to the newer one she never saw, and the receipt said both were done
        self.confirmed_judgment("j1", self.ALPHA)
        self.confirmed_judgment("j2", self.ALPHA)
        self.append_alpha(" \n")
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        self.assertEqual(card.read_text(encoding="utf-8").count("- [x]"), 2)
        before = (self.tmp / self.NOTES).read_bytes()
        code, out, _ = self.during(lambda: self.append_alpha("NEW unseen evidence\n"), "admit", "--card", str(card))
        done = json.loads(out)
        self.assertEqual(done["done"], [])
        self.assertEqual(sorted(row[:2] for row in done["failed"]), ["j1", "j2"])
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before, "等待回答期间的新版本不能被钉成依据")
        self.assertIn("basis_recheck", self.open_rules(self.boundary()))

    def test_a_card_step_that_exits_non_zero_is_a_failure_not_done(self) -> None:
        from unittest import mock
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha(" \n")
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        original = ros.cmd_admit

        def refusing(ctx, args):
            return 1 if getattr(args, "reconfirm", None) else original(ctx, args)
        with mock.patch.object(ros, "cmd_admit", refusing):
            done = self.ros("admit", "--card", str(card), answer="y")
        self.assertEqual(done["done"], [])
        self.assertTrue(done["failed"] and done["failed"][0].startswith("j1"), done)

    def test_an_indentation_change_is_shown_and_not_pre_ticked(self) -> None:
        # reviewer R11 Q1-03: split() made a moved line in a code block look like "only whitespace changed"
        self.write(self.ALPHA, (self.tmp / self.ALPHA).read_text(encoding="utf-8") + "```python\nif ok:\n    a()\n    b()\n```\n")
        self.confirmed_judgment("j1", self.ALPHA)
        text = (self.tmp / self.ALPHA).read_text(encoding="utf-8")
        self.write(self.ALPHA, text.replace("    b()", "b()"))
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        self.assertRegex(card.read_text(encoding="utf-8"), r"- \[ \] \S+ `j1`", "缩进改了意思，不算只差空白")

    def test_a_review_card_without_version_markers_can_be_read_but_not_run(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha(" \n")
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        text = re.sub(r" ?<!--ros [^>]*-->", "", card.read_text(encoding="utf-8")).replace("- [ ]", "- [x]")
        self.assertNotIn("<!--ros", text)
        card.write_text(text, encoding="utf-8")
        before = (self.tmp / self.NOTES).read_bytes()
        done = self.ros("admit", "--card", str(card), answer="y")
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before)
        self.assertEqual(done["done"], [])
        self.assertIn("j1", done["failed"][0])

    def test_a_card_does_not_confirm_and_reconfirm_a_block_the_researcher_never_saw(self) -> None:
        # reviewer R10 P23: the old code answered "never admitted or confirmed" with a silent confirm of whatever was there
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha(" \n")
        card = self.tmp / "card.md"
        self.run_ros("recheck", "--card", str(card), lang="zh-CN")
        self.assertIn("重新确认 `j1`", card.read_text(encoding="utf-8"))
        card.write_text(card.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
        notes = (self.tmp / self.NOTES).read_text(encoding="utf-8")
        self.write(self.NOTES, notes.replace("Keep j1", "Opposite of j1"))  # an edit after the card was made
        done = self.ros("admit", "--card", str(card), answer="y")
        self.assertEqual(done["done"], [])
        self.assertTrue(done["failed"])
        current = self.boundary().snapshot.judgments["j1"].block_hash
        self.assertNotIn(current, self.boundary().states.get("confirmed_judgments", {}).get("j1", set()),
                         "改过的块没有被偷偷确认成她的决定")

    def test_a_card_names_confirm_and_reconfirm_when_the_block_was_never_confirmed(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha(" \n")
        notes = (self.tmp / self.NOTES).read_text(encoding="utf-8")
        self.write(self.NOTES, notes.replace("Keep j1", "Opposite of j1"))
        for lang, label in (("en", "confirm and reconfirm"), ("zh-CN", "确认并重新确认")):
            card = self.tmp / f"card-{lang}.md"
            self.run_ros("recheck", "--card", str(card), lang=lang)
            self.assertIn(f"- [ ] {label} `j1`", card.read_text(encoding="utf-8"), "两个动作写在卡上，不自动补做；也不预先勾上")
        card.write_text(card.read_text(encoding="utf-8").replace("- [ ]", "- [x]"), encoding="utf-8")
        self.assertEqual(self.ros("admit", "--card", str(card), answer="y")["done"], ["j1"])
        block = self.boundary().snapshot.judgments["j1"].block_hash
        self.assertIn(block, self.boundary().states["confirmed_judgments"]["j1"])
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()))

    def test_one_source_shows_each_judgment_the_diff_since_its_own_pin(self) -> None:
        # reviewer R10 contract 11: two pins on one source used to share the first pin's old text
        original = (self.tmp / self.ALPHA).read_text(encoding="utf-8")
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha()
        self.confirmed_judgment("j2", self.ALPHA)
        self.write(self.ALPHA, original + "\n")  # j1's pin saw `original`; j2's pin saw `original` plus a line
        card = self.tmp / "card.md"
        self.ros("recheck", "--card", str(card))
        text = card.read_text(encoding="utf-8")
        self.assertIn("-Evidence reversed", text, "j2 的差异按它自己的 pin 算")
        self.assertRegex(text, r"- \[x\] \S+ `j1`")
        self.assertRegex(text, r"- \[ \] \S+ `j2`")
        group = self.ros("recheck")["groups"][0]
        self.assertEqual(len(group["subgroups"]), 2)
        self.assertEqual(sorted(sorted(sub["judgments"]) for sub in group["subgroups"]), [["j1"], ["j2"]])

    def test_decide_confirm_refuses_a_field_value_the_researcher_was_not_shown(self) -> None:
        P = self.PORTFOLIO_FILE
        self.ros("today")
        self.write(P, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        message = self.during(lambda: self.write(P, PORTFOLIO.replace("priority: P0", "priority: P2")),
                              "decide", row["short_id"], "confirm", expect=SystemExit)[0]
        self.assertIn("ros close", message, "说明值变了，请重新列出")
        self.assertIn(self.boundary().states["issues"][row["issue_id"]]["status"], {"open", "waiting"}, "没有把另一个值确认掉")
        confirmed = [r for r in self.ledger().records() if r.get("kind") == "decision"
                     and r["payload"].get("detail", {}).get("action") == "field_confirmed"]
        self.assertEqual(confirmed, [])

    def test_a_judgment_field_changed_between_sessions_opens_a_confirmation(self) -> None:
        P = self.PORTFOLIO_FILE
        self.ros("today")
        self.write(P, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "confirm", answer="y")
        self.write(P, PORTFOLIO.replace("priority: P0", "priority: P2"))  # between sessions: nobody is open
        self.ros("today")
        closed = self.ros("close")
        self.assertEqual([(r["commitment_id"], r["field"], r["after"]) for r in closed["judgment_fields"]],
                         [("alpha", "priority", "P2")], "已确认过的字段在会话外再改，close 照样列出")
        self.assertTrue(any(self.binding(r["issue_id"]) == "field:alpha#priority" for r in closed["completion"]["unfinished"]))

    def test_an_unchanged_confirmed_field_is_not_asked_again(self) -> None:
        P = self.PORTFOLIO_FILE
        self.ros("today")
        self.write(P, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "confirm", answer="y")
        self.ros("today")
        again = self.ros("close")
        self.assertEqual(again["judgment_fields"], [])
        self.assertFalse([r for r in again["completion"]["unfinished"] if self.binding(r["issue_id"]).startswith("field:")])

    # -- K1–K4 (v1.8): every judgment-class field with a value has a record pinning that value -----------------
    def field_state(self, cid: str, field: str) -> dict:
        return self.ledger().derive_states()["issues"].get(digest([f"field:{cid}#{field}", ros.PURPOSE_VERSION]), {})

    def listed_fields(self, view: dict) -> list:
        return sorted(self.binding(r["issue_id"]) for r in view["completion"]["unfinished"]
                      if self.binding(r["issue_id"]).startswith("field:"))

    def between_sessions(self, old: str, new: str, *, today: date = TODAY) -> None:
        """Close whatever is open, then edit the portfolio while no session is open."""
        self.ros("close", today=today)
        text = (self.tmp / self.PORTFOLIO_FILE).read_text(encoding="utf-8")
        self.write(self.PORTFOLIO_FILE, text.replace(old, new))

    def test_k4_a_first_value_is_pinned_without_asking_and_its_next_change_is_asked(self) -> None:
        self.ros("today")
        self.between_sessions("- next_step: Wait for reviews\n", "- next_step: Wait for reviews\n- question: Is the survey still needed?\n")
        self.assertEqual(self.listed_fields(self.ros("today")), [])
        state = self.field_state("beta", "question")
        self.assertEqual((state["status"], state["reason"], state["read_digest"]),
                         ("cancelled", "not_asked", ros._field_digest("beta", "question", "Is the survey still needed?")))
        self.between_sessions("Is the survey still needed?", "Which survey is needed?")
        view = self.ros("today")
        self.assertEqual(self.listed_fields(view), ["field:beta#question"], "会话外的改动仍会问")
        self.assertIn("beta", self.decision_ids(view))
        self.assertEqual([(r["commitment_id"], r["field"], r["after"]) for r in self.ros("close")["judgment_fields"]],
                         [("beta", "question", "Which survey is needed?")], "close 和 today 一致")

    def test_k4_only_changes_to_a_commitment_she_leads_are_asked(self) -> None:
        for case, old, new, asked in (
                ("support", "- responsibility: support\n- state: queued\n- priority: P2", "- responsibility: support\n- state: paused\n- priority: P0", []),
                ("closed lead", "- responsibility: lead\n- state: closed\n- priority: P2", "- responsibility: lead\n- state: closed\n- priority: P0", []),
                ("closing a lead", "- responsibility: lead\n- state: queued\n- priority: P2", "- responsibility: lead\n- state: closed\n- priority: P0", ["state"]),
                ("active lead", "- responsibility: lead\n- state: queued\n- priority: P2", "- responsibility: lead\n- state: waiting\n- priority: P0", ["priority", "state"]),
                ("taking over", "- responsibility: support\n- state: queued\n- priority: P2", "- responsibility: lead\n- state: queued\n- priority: P2", ["responsibility"]),
                ("handing over while closing", "- responsibility: lead\n- state: queued\n- priority: P2", "- responsibility: support\n- state: closed\n- priority: P2", ["responsibility", "state"])):
            with self.subTest(case=case):
                cid = "omega-" + case.replace(" ", "-")
                item = f"### {cid}\n\n- id: {cid}\n%s\n\n### Beta Survey"
                self.ros("today")
                self.between_sessions("### Beta Survey", item % old)
                self.assertEqual(self.listed_fields(self.ros("today")), [])
                text = (self.tmp / self.PORTFOLIO_FILE).read_text(encoding="utf-8")
                self.write(self.PORTFOLIO_FILE, text.replace(item % old, item % new))
                closed = self.ros("close")
                self.assertEqual([f for f in ("priority", "responsibility", "state") if self.field_state(cid, f)["status"] == "open"], asked)
                changed = {line.split(":")[0][2:] for line in set(new.splitlines()) - set(old.splitlines())}
                self.assertEqual({r["field"] for r in closed["judgment_fields"]}, changed, "改了什么照样列出")
                self.assertEqual({r["field"] for r in closed["judgment_fields"] if r.get("answered") == "not_asked"}, changed - set(asked))
                for field in asked:
                    self.ros("decide", digest([f"field:{cid}#{field}", ros.PURPOSE_VERSION])[:10], "confirm", answer="y")

    def test_k4_an_open_item_no_longer_asked_about_is_set_aside_unless_she_reopened_or_deferred_it(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        self.assertIn("field:alpha#priority", self.listed_fields(self.ros("today")))
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1").replace("- state: mainline", "- state: closed"))
        self.assertEqual(self.listed_fields(self.ros("today")), ["field:alpha#state"])
        aside, short = self.field_state("alpha", "priority"), digest(["field:alpha#priority", ros.PURPOSE_VERSION])[:10]
        self.assertEqual((aside["status"], aside["reason"]), ("cancelled", "not_asked"))
        self.ros("decide", short, "reopen", answer="y")
        self.ros("today")
        self.assertEqual(self.field_state("alpha", "priority")["status"], "open", "她重新打开的不收起")
        self.ros("decide", short, "defer", "--until", (TODAY + timedelta(days=5)).isoformat(), answer="y")
        self.ros("today")
        self.assertEqual(self.field_state("alpha", "priority")["status"], "deferred")

    def test_k4_a_recorded_value_is_marked_unconfirmed_in_context_until_she_confirms_it(self) -> None:
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("title: Portfolio", "title: Portfolio\nsensitivity: internal", 1))
        self.ros("today")
        self.between_sessions("- next_step: Wait for reviews\n", "- next_step: Wait for reviews\n- question: Is the survey still needed?\n")
        marked = lambda: [line for line in self.ros("context", "commitment:beta")["pack"].splitlines()
                          if "没有经研究者确认" in line or "not confirmed by the researcher" in line]
        self.ros("today")
        short = digest(["field:beta#question", ros.PURPOSE_VERSION])[:10]
        self.assertRegex(marked()[0], rf"[：:] ?question \[{short}\][）)]$")
        self.run_ros("decide", short, "confirm", expect=1)
        self.assertEqual(self.field_state("beta", "question")["status"], "cancelled", "代理转述的确认不算数")
        self.ros("decide", short, "confirm", answer="y")
        self.assertEqual(marked(), [])
        self.ros("today")
        self.assertEqual(self.field_state("beta", "question")["status"], "resolved")

    def test_k4_an_open_confirmation_changed_outside_a_session_is_refreshed_and_can_be_confirmed(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P2"))  # not confirmed, changed again
        self.ros("today")
        state = self.field_state("alpha", "priority")
        self.assertEqual((state["status"], state["read_digest"]), ("open", ros._field_digest("alpha", "priority", "P2")),
                         "开着的确认项刷新成新值，不卡在旧值上")
        self.assertEqual([r["after"] for r in self.ros("close")["judgment_fields"] if r["field"] == "priority"], ["P2"])
        self.ros("decide", row["short_id"], "confirm", answer="y")
        self.assertEqual(self.field_state("alpha", "priority")["status"], "resolved", "刷新之后能确认")
        self.ros("today")
        self.assertEqual(self.ros("close")["judgment_fields"], [])

    def test_k4_a_value_with_no_record_is_recorded_once(self) -> None:
        self.ros("today")
        self.between_sessions("### Beta Survey", "### Omega Draft\n\n- id: omega\n- responsibility: support\n"
                              "- state: queued\n- priority: P2\n\n### Beta Survey")
        self.ros("today")
        first = {f: self.field_state("omega", f) for f in ("responsibility", "state", "priority")}
        self.assertEqual({f: s.get("reason") for f, s in first.items()}, dict.fromkeys(first, "not_asked"), "没有记录的值补记")
        for day in (TODAY, TODAY + timedelta(days=1)):
            self.ros("today", today=day)
            self.ros("close", today=day)
        self.assertEqual({f: self.field_state("omega", f) for f in first}, first, "同值不重复记")

    def test_k4_a_commitment_in_an_unknown_state_with_a_field_to_confirm_is_still_shown(self) -> None:
        self.ros("today")
        self.between_sessions("### Beta Survey", "### Omega Draft\n\n- id: omega\n- responsibility: lead\n- state: queued\n\n### Beta Survey")
        self.ros("today")
        self.between_sessions("- state: queued", "- state: active")
        for lang in ("en", "zh-CN"):
            self.assertIn("  ■ Omega Draft  ", self.run_ros("today", "--all", json_out=False, lang=lang)[1], "不认识的状态照原文显示，不崩")

    def test_k4_a_closed_commitment_with_a_field_to_confirm_is_listed_elsewhere(self) -> None:
        self.ros("today")
        self.between_sessions("### Beta Survey", "### Omega Done\n\n- id: omega\n- responsibility: lead\n- state: queued\n\n### Beta Survey")
        self.ros("today")
        self.between_sessions("- state: queued", "- state: closed")
        view = self.ros("today", "--all")
        self.assertIn("omega", [group["commitment_id"] for group in view["needs_review"]], "关闭项的待确认字段列在别处，排序不崩")

    def test_k4_a_confirmed_unchanged_value_is_never_reopened(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "confirm", answer="y")
        before = self.field_state("alpha", "priority")
        for day in (TODAY, TODAY + timedelta(days=2)):
            self.ros("today", today=day)
            self.ros("context", "commitment:alpha", today=day)
            self.ros("state", "alpha", today=day)
            self.ros("close", today=day)
        self.assertEqual(self.field_state("alpha", "priority"), before, "任何边界都不重开（43 条那种）")

    def test_k4_a_cancelled_value_is_not_asked_again_until_it_changes(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "cancel", "--reason", "leave it", answer="y")
        self.ros("today")
        self.assertEqual(self.ros("close")["judgment_fields"], [], "她已经答过否：同值不再问")
        self.assertEqual(self.field_state("alpha", "priority")["status"], "cancelled")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P2"))
        self.ros("today")
        self.assertEqual(self.field_state("alpha", "priority")["status"], "open", "值变了才重开")

    def test_k4_a_deferred_confirmation_changed_outside_a_session_is_refreshed(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "defer", "--until", (TODAY + timedelta(days=5)).isoformat(), answer="y")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P2"))
        self.ros("today")
        state = self.field_state("alpha", "priority")
        self.assertEqual((state["status"], state["read_digest"]), ("open", ros._field_digest("alpha", "priority", "P2")),
                         "推迟的是旧值；新值要重新问")

    def test_k4_reads_between_the_change_and_the_next_today_do_not_hide_it(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("close")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "confirm", answer="y")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P2"))
        for _ in range(2):
            self.ros("context", "commitment:alpha")
            self.ros("state", "alpha")
        self.assertIn("field:alpha#priority", self.listed_fields(self.ros("today")))
        self.assertEqual([(r["field"], r["after"]) for r in self.ros("close")["judgment_fields"]], [("priority", "P2")])

    def test_k4_one_line_per_commitment_for_state_priority_and_responsibility(self) -> None:
        self.ros("today")
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("priority: P0", "priority: P1").replace(
            "- responsibility: lead\n- state: mainline", "- responsibility: support\n- state: waiting", 1).replace(
            "occlusion?", "night scenes?"))
        ids = {f: digest([f"field:alpha#{f}", ros.PURPOSE_VERSION])[:10] for f in ("priority", "responsibility", "state", "question")}
        trio = " ".join(ids[f] for f in ("priority", "responsibility", "state"))
        for command in ("close", "today"):
            data, text = self.capture_ros("--lang", "en", command)
            text = text.split("Judgment-class changes")[-1]
            closed = data if command == "close" else closed
            merged = [line for line in text.splitlines() if ids["priority"] in line and ids["state"] in line]
            self.assertTrue(merged and all(ids[f] in "\n".join(merged) for f in ("priority", "responsibility", "state")), text)
            self.assertIn(f"ros decide {trio} confirm", text, f"{command}：批确认命令里的 id 齐全")
            self.assertEqual(sum(ids["state"] in line for line in text.splitlines()), len(merged), "三个字段不再逐条各占一行")
            self.assertIn(f"ros decide {ids['question']} confirm", text, "question 照旧逐条")
        self.assertEqual(sorted((r["field"], r["after"]) for r in closed["judgment_fields"]),
                         [("priority", "P1"), ("question", "Does method A transfer under night scenes?"),
                          ("responsibility", "support"), ("state", "waiting")], "JSON 照旧逐条")
        self.assertEqual({tuple(sorted(r)) for r in closed["judgment_fields"]}, {("after", "before", "commitment_id", "field")})

    # -- K8 (v1.8): which clients came into a session -------------------------------------------------------
    def without_service_env(self):
        from unittest import mock
        patched = mock.patch.dict(os.environ)
        patched.start()
        self.addCleanup(patched.stop)
        for key in ("CLAUDECODE", "RESEARCHOS_SESSION_SERVICE"):
            os.environ.pop(key, None)

    def test_a_second_client_continuing_a_session_leaves_a_row_and_a_line(self) -> None:
        self.without_service_env()
        sid = self.ros("today", "--service", "claude")["session_id"]
        text = self.run_ros("today", "--service", "codex", json_out=False, lang="en")[1]
        self.assertIn("opened by session_agent:claude and session_agent:codex is continuing it", text.splitlines()[1])
        rows = [r for r in self.ledger().records("episodes") if r["episode_id"] == sid]
        self.assertEqual([(bool(r["start"]), bool(r["end"]), r["detail"].get("service")) for r in rows],
                         [(True, False, "session_agent:claude"), (False, False, "session_agent:codex")],
                         "续接只加一行不带 start、end 的记录")
        self.assertEqual(list(self.ledger().sessions()), [sid], "会话还是一个，没有拆开")
        self.assertFalse(self.ledger().sessions()[sid]["ended"])
        again = self.ros("today", "--service", "codex")
        self.assertEqual((again["joined"], len([r for r in self.ledger().records("episodes") if r["episode_id"] == sid])),
                         ("", 2), "同一个客户端再续不重复记")

    def test_close_records_the_client_that_closes_and_names_every_client(self) -> None:
        self.without_service_env()
        sid = self.ros("today", "--service", "claude")["session_id"]
        self.ros("today", "--service", "codex")
        text = self.run_ros("close", "--service", "codex", json_out=False, lang="en")[1]
        self.assertIn("More than one client worked in this session: session_agent:claude, session_agent:codex", text)
        end = next(r for r in self.ledger().records("episodes") if r["episode_id"] == sid and r["end"])
        self.assertEqual((end["detail"]["service"], end["detail"]["service_claim"]), ("session_agent:codex", "flag:--service"))

    def test_without_a_declared_client_nothing_about_clients_is_recorded_or_shown(self) -> None:
        self.without_service_env()
        view = self.ros("today")
        self.ros("today")
        self.assertEqual((view["services"], view["joined"]), ([], ""))
        self.assertFalse([r for r in self.ledger().records("episodes") if "service" in r["detail"]], "账上不记客户端")
        self.assertEqual(len(self.ledger().records("episodes")), 1)
        closed = self.ros("close")
        self.assertEqual(closed["services"], [])
        self.assertNotIn("client", self.run_ros("today", json_out=False, lang="en")[1])

    def test_closing_sessions_that_started_before_a_confirmation_does_not_reopen_it(self) -> None:
        """The 48 same-value reopenings in the real ledger (10-08, 12-02, 12-13): she confirmed a field inside a
        session, then that session's close, or the close of an older session opened before the change, listed
        the change again from its own start snapshot and refreshed the confirmation to open."""
        P = self.PORTFOLIO_FILE
        whole = self.ros("today")["session_id"]
        stale = self.ros("today", "--for", "beta")["session_id"]  # left open across days, like the stale ones
        self.write(P, PORTFOLIO.replace("priority: P0", "priority: P1"))
        row = next(r for r in self.ros("today")["completion"]["unfinished"] if self.binding(r["issue_id"]) == "field:alpha#priority")
        self.ros("decide", row["short_id"], "confirm", answer="y")
        closed = self.ros("close", "--session", whole)
        self.assertEqual(self.boundary().states["issues"][row["issue_id"]]["status"], "resolved", "同一会话收尾：不重开")
        self.assertFalse([r for r in closed["completion"]["unfinished"] if r["issue_id"] == row["issue_id"]])
        self.ros("close", "--session", stale, today=TODAY + timedelta(days=5))
        self.assertEqual(self.boundary().states["issues"][row["issue_id"]]["status"], "resolved", "隔几天收旧会话：不重开")

    def test_the_relayed_flag_of_an_admission_comes_from_its_own_channel(self) -> None:
        from unittest import mock
        from researchos_kernel.ledger import Ledger as L
        real = L.derive_states

        def without_relayed(self_, *args, **kwargs):
            return dict(real(self_, *args, **kwargs), relayed_judgments={})
        with mock.patch.object(L, "derive_states", without_relayed):
            self.assertTrue(self.ros("admit", self.propose_beta())["relayed"], "转述的准入照实说是转述，不从派生集合反推")
        self.tearDown(), self.setUp()
        with mock.patch.object(L, "derive_states", without_relayed):
            self.assertFalse(self.ros("admit", self.propose_beta(), answer="y")["relayed"])

    def settle_alpha_change(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha()

    def test_a_relayed_reconfirm_is_only_a_proposal(self) -> None:
        self.settle_alpha_change()
        before = (self.tmp / self.NOTES).read_bytes()
        code, out, _ = self.run_ros("admit", "--reconfirm", "j1", expect=1)
        self.assertFalse(json.loads(out)["applied"])
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before)
        self.assertIn("basis_recheck", self.open_rules(self.boundary()), "复核项仍开着")
        decision = self.ledger().trajectory()[-1]["payload"]
        self.assertEqual((decision["permission_state"], decision["detail"]["action"]), ("invoker_asserted", "confirm_not_applied"))
        code, out, _ = self.run_ros("admit", "--reconfirm-source", self.ALPHA, expect=1)
        self.assertEqual(json.loads(out)["reconfirmed"], [])
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before)
        self.ros("admit", "--reconfirm", "j1", answer="y")  # her own terminal still does it
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()))

    def test_a_relayed_answer_that_changes_a_requirement_is_only_a_proposal(self) -> None:
        question = self.question_of(self.undecidable())["short_id"]
        issue = next(iter(self.ledger().asks().values()))["issue_ids"][0]
        for option, extra in (("defer", ("--until", "2026-09-30")), ("narrow", ()), ("unsatisfied", ())):
            with self.subTest(option=option):
                code, out, _ = self.run_ros("answer", question, option, *extra, expect=1)
                self.assertFalse(json.loads(out)["applied"])
                self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting")
                self.assertTrue(any(k.startswith(question) and v["state"] == "asked" for k, v in self.ledger().asks().items()))
        self.ros("answer", question, "narrow", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["reopen_trigger"], "next_specification")

    def test_a_relayed_episode_close_is_only_a_proposal(self) -> None:
        self.labelled = False
        self.write(self.EPISODE, self.EPISODE_TEXT)
        candidate = self.ros("propose", "episode-close", "--target", self.EPISODE, "--reason", "done")["candidates"][0]
        code, out, _ = self.run_ros("admit", candidate, expect=1)
        self.assertEqual((self.tmp / self.EPISODE).read_text(encoding="utf-8"), self.EPISODE_TEXT)
        self.assertIn(self.EPISODE, self.boundary().scope.members)
        self.assertEqual(self.ledger().candidates()[candidate]["payload"]["admission_state"]["decision_state"], "proposed")
        self.assertTrue(self.ros("admit", candidate, answer="y")["closure_receipt"])

    def test_rollback_through_a_relay_undoes_only_what_a_relay_admitted(self) -> None:
        relayed = self.ros("admit", self.propose_beta())
        self.ros("admit", "--rollback", relayed["transaction_id"])
        self.assertNotIn("j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"))
        mine = self.ros("admit", self.propose_beta(), answer="y")
        code, out, _ = self.run_ros("admit", "--rollback", mine["transaction_id"], expect=1)
        self.assertFalse(json.loads(out)["applied"])
        self.assertIn("j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"), "她本人准入的，转述撤不掉")
        self.ros("admit", "--rollback", mine["transaction_id"], answer="y")
        self.assertNotIn("j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"))


class R10LosslessParsingTest(RosKernelTest):
    """R10 A4-A6: parsing drops nothing silently, old texts are stored only under their own digest,
    and ``ros context`` / ``ros state`` say which judgments await a recheck."""

    for _name in dir(RosKernelTest):  # borrow the fixtures and helpers only, do not re-run the parent's tests
        if _name.startswith("test_"):
            locals()[_name] = None

    def setUp(self) -> None:
        super().setUp()
        self.label_internal("01_knowledge/projects/alpha.md", "06_active_context/research-portfolio.md")

    def map_data(self, *argv: str, **kw) -> tuple:
        """`ros map` without a browser: (what it printed, the data inside the page it wrote)."""
        said = self.ros("map", *argv, "--no-open", **kw)
        page = Path(said["page"]).read_text(encoding="utf-8")
        line = next(row for row in page.splitlines() if row.startswith("const {nodes:"))
        return said, json.loads(line[line.index("}=") + 2:].rstrip(";"))

    def map_records(self) -> None:
        """A judgment resting on an internal card and on a sensitive one, both as they stand."""
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\nsensitivity: internal\nrelated:\n"
                   "  - 01_knowledge/papers/secret.md\n  - no such card\n---\n# Alpha\nEvidence v1 </script><!-- <script>\n")
        self.write("01_knowledge/papers/held.md", "---\ntitle: Held Title\nid: held-id\nsensitivity: sensitive\n---\n# Held\n")
        snapshot = build_snapshot(self.tmp, self.config())[0]
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta\nsensitivity: internal\nsource: alpha-project\n---\n# Beta\n"
                   "> [!judgment] j-map\n> 结论：Method A transfers\n> 依据：" + "；".join(
                       f"{ref}@{snapshot.resolve(ref)[1][:16]}" for ref in ("01_knowledge/projects/alpha.md", "01_knowledge/papers/held.md")) + "\n")

    @staticmethod
    def map_verdict(data: dict, ref: str = "judgment:j-map") -> bool:
        """Whether every basis is still the version the judgment pinned, as the page works it out from its steps."""
        pins = [step["p"] for step in data["steps"] if step["n"] == ref and step.get("p") is not None][-1]
        latest = {step["n"]: step["h"] for step in data["steps"] if step["k"] == "version"}
        return all(any(mark.startswith(pin) for mark in latest[basis]) for basis, pin in pins.items()) and not data["nodes"][ref].get("y")

    def test_the_map_draws_the_records_and_writes_nothing_else(self) -> None:
        self.map_records()
        self.ros("today")
        def files():
            return {str(path): path.read_bytes() for path in self.tmp.rglob("*") if path.is_file() and path.name != "map.html"}
        before = files()
        said, data = self.map_data()
        self.assertEqual(files(), before, "只读：台账、游标和卡片都不变")
        alpha, beta = "01_knowledge/projects/alpha.md", "01_knowledge/projects/beta.md"
        for edge in (["judgment:j-map", alpha, "basis"], ["judgment:j-map", beta, "in"], [beta, alpha, "source"]):
            self.assertIn(edge, [each[:3] for each in data["edges"]])
        self.assertEqual((data["hidden"], data["unmatched"]), ({"judgment:j-map": 1, alpha: 1}, 1), "没画的只报数")
        self.assertEqual((said["relations"], said["not_drawn"], said["sensitive_cards_not_shown"], said["withheld_cards"]),
                         (len(data["edges"]), 2, 1, 1))
        self.assertEqual(self.map_data("j-map")[1]["start"], "judgment:j-map")
        self.assertEqual(self.map_data(alpha)[1]["start"], alpha)
        self.assertIn("no-such-thing", self.refusal("map", "no-such-thing", "--no-open"))
        for lang in ("zh-CN", "en"):
            self.assertIn("map.html", self.run_ros("map", "--no-open", lang=lang, json_out=False)[1])

    def test_the_map_says_what_the_basis_recheck_says(self) -> None:
        self.map_records()
        self.assertTrue(self.map_verdict(self.map_data()[1]))
        held = self.tmp / "01_knowledge/papers/held.md"
        original = held.read_text(encoding="utf-8")
        self.write("01_knowledge/papers/held.md", original + "changed\n")
        self.assertFalse(self.map_verdict(self.map_data()[1]), "没画的依据变了，也要重看")
        self.write("01_knowledge/papers/held.md", original)
        self.write("01_knowledge/projects/alpha.md", (self.tmp / "01_knowledge/projects/alpha.md").read_text(encoding="utf-8") + "v2\n")
        self.assertFalse(self.map_verdict(self.map_data()[1]))

    def test_the_map_takes_todays_verdict_on_every_basis_from_the_recheck(self) -> None:
        """A changed premise and a basis without a version used to look unchanged on the page."""
        self.map_records()
        snapshot = build_snapshot(self.tmp, self.config())[0]
        rows = {"j-next": f"judgment:j-map@{snapshot.resolve('judgment:j-map')[1][:16]}", "j-bare": "01_knowledge/projects/alpha.md"}
        self.write("01_knowledge/projects/gamma.md", "---\ntitle: Gamma\nsensitivity: internal\n---\n# Gamma\n" + "\n".join(
            f"> [!judgment] {jid}\n> 结论：Conclusion {jid}\n> 依据：{basis}\n" for jid, basis in rows.items()))
        nodes = self.map_data()[1]["nodes"]
        self.assertNotIn("m", nodes["judgment:j-next"])
        self.assertEqual(nodes["judgment:j-bare"]["m"], {"01_knowledge/projects/alpha.md": "unpinned"})
        beta = self.tmp / "01_knowledge/projects/beta.md"
        beta.write_text(beta.read_text(encoding="utf-8").replace("transfers", "does not transfer"), encoding="utf-8")
        nodes = self.map_data()[1]["nodes"]
        self.assertEqual(nodes["judgment:j-next"]["m"], {"judgment:j-map": "changed"})
        drawn = {ref[9:] for ref, node in nodes.items() if node.get("m") or node.get("y")}
        self.assertEqual(drawn, {each["id"] for group in self.ros("recheck", "--all")["groups"] for each in group["judgments"]})

    def test_recheck_finds_an_old_version_in_git_and_lists_the_smallest_change_first(self) -> None:
        def git(*argv):
            subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True)
        git("init", "-q")
        git("config", "maintenance.auto", "false")  # 80 commits start a background repack, and a read during it can fail
        self.map_records()
        self.write("01_knowledge/projects/delta.md", "---\ntitle: Delta\n---\n# Delta\none\n")
        pin = build_snapshot(self.tmp, self.config())[0].resolve("01_knowledge/projects/delta.md")[1][:16]
        self.write("01_knowledge/projects/gamma.md", "---\ntitle: Gamma\n---\n# Gamma\n> [!judgment] j-long\n> 结论：Long ago\n"
                   f"> 依据：01_knowledge/projects/delta.md@{pin}\n")
        git("add", "-A")
        git("commit", "-qm", "base")
        for number in range(82):  # further back than the 80 versions the recheck once stopped at
            self.write("01_knowledge/projects/delta.md", f"---\ntitle: Delta\n---\n# Delta\n{number}\nand more\n")
            git("commit", "-qam", str(number))
        alpha = self.tmp / "01_knowledge/projects/alpha.md"
        alpha.write_text(alpha.read_text(encoding="utf-8") + "v2\n", encoding="utf-8")
        self.assertEqual([(group["source"], group["diff_from"], len(group["changed_lines"])) for group in self.ros("recheck", "--all")["groups"]],
                         [("01_knowledge/projects/alpha.md", "git", 1), ("01_knowledge/projects/delta.md", "git", 3)])

    def test_the_map_reads_the_past_from_git_and_follows_a_renamed_card(self) -> None:
        def commit(message):
            for argv in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message]):
                subprocess.run(["git", "-C", str(self.tmp), *argv], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.tmp), "init", "-q"], check=True)
        self.map_records()
        old = self.tmp / "01_knowledge/projects/old.md"
        body = "---\ntitle: Gamma\nsensitivity: internal\nsource: alpha-project\n---\n# Gamma\n" + "one line that stays\n" * 9
        self.write("01_knowledge/projects/old.md", body)
        commit("base")
        old.rename(old.with_name("new.md"))
        commit("rename")
        self.write("01_knowledge/projects/new.md", body + "## Result\nadded\n")
        steps = [step for step in self.map_data()[1]["steps"] if step["n"] == "01_knowledge/projects/new.md"]
        self.assertEqual([(step["w"], bool(step["rev"])) for step in steps], [("first", True), ("edit", False)])
        self.assertEqual(steps[1]["a"], {"plus": 2, "minus": 0, "in": ["Result"], "of": 1})
        self.assertEqual(steps[1]["s"], [["", "Result"], ["", "added"]])

    def test_an_edit_shows_the_changed_words_with_a_changed_title_first(self) -> None:
        from researchos_adapters.time_map import edit_words
        before = "---\ntitle: Old name\nupdated: 2026-12-01\n---\n# Card\nThe draft has 8 pages.\nkept\ngone\n"
        after = "---\ntitle: New name\nupdated: 2026-12-02\n---\n# Card\nThe draft has 9 pages.\nkept\n**[new](x.md)** line\n"
        self.assertEqual(edit_words(before, after), [["title: Old name", "title: New name"],
                         ["The draft has 8 pages.", "The draft has 9 pages."], ["gone", "new line"]])
        self.assertEqual(edit_words(before, before.replace("12-01", "12-09") + "\n"), [], "只动日期和空行，不算改了话")
        self.assertEqual(edit_words("Loss was 1.65 on 12-23.", "Loss was 2.43 on 12-24.")[0][1], "Loss was 2.43 on 12-24.")
        self.assertEqual(edit_words("稿子有八页。图五张。", "稿子有八页。图六张。"), [["图五张。", "图六张。"]], "只给改了的那句")
        long = edit_words("x" * 300 + "a" + "y" * 300, "x" * 300 + "b" + "y" * 300)[0]
        self.assertTrue(all(len(each) < 60 for each in long), long)

    def test_the_map_keeps_back_the_words_of_a_version_that_was_sensitive(self) -> None:
        def git(*argv):
            subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True)
        git("init", "-q")
        self.map_records()
        for label, body in (("sensitive", "a secret plan"), ("internal", "an open plan"), ("internal", "an open plan, revised")):
            self.write("01_knowledge/projects/new.md", f"---\ntitle: Gamma\nsensitivity: {label}\nsource: alpha-project\n---\n# Gamma\n{body}\n")
            git("add", "-A")
            git("commit", "-qm", body)
        said, data = self.map_data()
        steps = [step for step in data["steps"] if step["n"] == "01_knowledge/projects/new.md"]
        self.assertEqual(["s" in step for step in steps], [False, False, True])
        self.assertNotIn("a secret plan", Path(said["page"]).read_text(encoding="utf-8"))

    def test_map_excludes_old_restricted_heading_even_when_current_card_is_open(self):
        from unittest.mock import patch
        def git(*argv):
            subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True)
        git("init", "-q")
        self.map_records()
        for limit, body in (("exportable_to: [claude]", "## OLD_PRIVATE_HEADING\nold detail"),
                            ("", "open body"), ("", "open revision")):
            self.write("01_knowledge/projects/new.md", f"---\ntitle: Gamma\nsensitivity: internal\n{limit}\nsource: alpha-project\n---\n# Gamma\n{body}\n")
            git("add", "-A")
            git("commit", "-qm", "revision")
        with patch.dict(os.environ, {"CODEX_THREAD_ID":"local", "CLAUDECODE":""}):
            said, data = self.map_data()
        steps = [step for step in data["steps"] if step["n"] == "01_knowledge/projects/new.md"]
        self.assertEqual(["s" in step for step in steps], [False, False, True])
        self.assertNotIn("OLD_PRIVATE_HEADING", Path(said["page"]).read_text())

    def test_the_map_joins_a_talk_to_its_papers_and_shows_the_line_that_says_so(self) -> None:
        self.map_records()
        self.write("01_knowledge/papers/07_Paper.md", "---\ntitle: Paper Seven\nsensitivity: internal\n---\n# Seven\n")
        self.write("01_knowledge/papers/other.md", "---\ntitle: Other\nsensitivity: internal\n---\n# Other\n[seven](07_Paper.md)\n")
        self.write("01_knowledge/papers/cites.md", "---\ntitle: Citations\nsensitivity: internal\npaper_id: \"07\"\n---\n"
                   "# C\n[card](07_Paper.md) · [other](other.md)\n")
        self.write("01_knowledge/talks/talk.md", "---\ntitle: Talk\ntype: talk\nsensitivity: internal\nsource: ../projects/alpha.md\n---\n# Talk\n"
                   "The papers it draws on:\n- [07 Seven](../papers/07_Paper.md)\n- [held](../papers/held.md)\nThe case in **part two** is [Alpha](../projects/alpha.md).\n")
        data = self.map_data()[1]
        edges = {(source, target): (relation, said) for source, target, relation, said in data["edges"]}
        talk, paper = "01_knowledge/talks/talk.md", "01_knowledge/papers/07_Paper.md"
        self.assertEqual(edges[talk, paper], ("uses", "The papers it draws on:07 Seven"))
        self.assertEqual(edges[talk, "01_knowledge/projects/alpha.md"], ("source", "The case in part two is Alpha."))
        self.assertEqual(edges["01_knowledge/papers/cites.md", paper], ("cited", ""))
        self.assertNotIn(("01_knowledge/papers/other.md", paper), edges, "论文之间的正文链接不进图")
        self.assertEqual(data["hidden"][talk], 1, "敏感的那篇只报数")

    def test_a_draft_resting_on_a_whole_card_is_told_which_sections_it_could_name(self) -> None:
        self.write("01_knowledge/projects/parts.md", "---\ntitle: Parts\nsensitivity: internal\n---\n# Parts\n## Data\none\n```\n## not a heading\n```\n## Method\ntwo\n")
        for number, (ref, told) in enumerate((("01_knowledge/projects/parts.md", True), ("01_knowledge/projects/parts.md#Method", False))):
            self.write("draft.md", f"> [!judgment] j-whole-{number}\n> 结论：It holds\n> 依据：{ref}\n")
            text = self.run_ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.CARD, lang="zh-CN", json_out=False)[1]
            self.assertEqual("Data、Method" in text, told, text)

    def test_a_draft_that_may_predate_a_change_to_its_basis_is_told(self) -> None:
        def register(name: str, ref: str, expect=0) -> str:
            self.write("draft.md", f"> [!judgment] {name}\n> 结论：It holds\n> 依据：{ref}\n")
            return self.run_ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.ALPHA, lang="en", json_out=False, expect=expect)[0 if expect else 1]
        self.ros("today")
        old = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        self.assertNotIn("changed after this session opened", register("j-m1", self.ALPHA))
        self.ros("admit", self.propose_draft(self.DRAFT, target=self.ALPHA), answer="y")
        self.assertNotIn("changed after this session opened", register("j-m2", self.ALPHA), "写进卡里的判断不算来源改动")
        self.append_alpha("The result was corrected.\n")
        self.assertIn("changed after this session opened", register("j-m3", self.ALPHA))
        self.assertIn("basis version changed", register("j-m4", f"{self.ALPHA}@{old}", expect=SystemExit))
        now = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        self.assertNotIn("changed after this session opened", register("j-m5", f"{self.ALPHA}@{now}"), "写明了看的是哪一版")

    def test_a_taken_judgment_id_says_how_to_change_that_judgment(self) -> None:
        self.ros("admit", self.propose_draft(self.DRAFT), answer="y")
        for lang, line in (("en", "Changes: j-beta-next · all or part"), ("zh-CN", "改了：j-beta-next · 全部 或 一处")):
            message = self.run_ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.CARD, lang=lang, expect=SystemExit)[0]
            self.assertIn("judgment id already exists", message)
            self.assertIn(line, message)

    def test_the_map_shows_sensitive_cards_only_after_the_answer_and_then_deletes_the_page(self) -> None:
        from unittest import mock
        self.map_records()
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace(
            "title: Portfolio", "title: Portfolio\nsensitivity: private\ncontext_fields: next_step", 1))
        page = Path(self.map_data()[0]["page"])
        text = page.read_text(encoding="utf-8")
        for name in ("Held Title", "held-id", "held.md", "secret.md", "Does method A transfer", "Alpha Paper"):
            self.assertNotIn(name, text)
        self.assertIn("Run the occlusion comparison", text, "研究组合自己写明可以给出的栏目")
        self.refusal("map", "01_knowledge/papers/held.md", "--no-open")
        seen = []
        def look(address):
            seen.append(page.read_text(encoding="utf-8"))
            return True
        with mock.patch("webbrowser.open", side_effect=look):
            self.run_ros("map", answer="n")
            self.assertTrue(page.exists())
            self.assertNotIn("Held Title", seen[-1])
            self.run_ros("map", answer="y")
            self.assertIn("Held Title", seen[-1])
            self.assertNotIn("secret.md", seen[-1], "私密的从不画")
            self.assertFalse(page.exists(), "看完就删")
            with mock.patch.dict(os.environ, {next(iter(context_pack.AGENT_MARKERS)): "1"}):
                self.run_ros("map", answer="y")
            self.assertNotIn("Held Title", seen[-1], "代理的终端答 y 也不算")
        page.write_text("Held Title", encoding="utf-8")  # left by a closed terminal
        self.refusal("map", "no-such-thing", "--no-open")
        self.assertFalse(page.exists())

    def test_cards_list_only_what_they_say_and_the_commitment_they_belong_to(self) -> None:
        """The old catalogue guessed a level from keywords; the list shows written values and leaves the rest open."""
        from unittest import mock
        self.write("01_knowledge/papers/a.md", "---\ntitle: Paper A\nsensitivity: internal\nanalysis_state: M2_refined_read\n"
                   "version: v2\ncommitment: beta\n---\n# A\n- 重要性权重：A1\n")
        self.write("01_knowledge/papers/b.md", "---\ntitle: Paper B\nsensitivity: internal\n---\n# B\n跨项目 精读 core\n")
        self.write("01_knowledge/papers/c.md", "---\ntitle: Hidden C\nsensitivity: sensitive\nimportance: A0\n---\n# C\n")
        data = self.ros("state", "--cards", "paper")
        rows = {row["title"]: row for row in data["cards"]}
        self.assertEqual(set(rows), {"Paper A", "Paper B"})
        a = rows["Paper A"]
        self.assertEqual((a["level"], a["importance"], a["version"]), ("M2_refined_read", "A1", "v2"))
        self.assertEqual([c["id"] for c in a["commitments"]], ["beta"], "卡片自己写的 commitment")
        self.assertEqual({rows["Paper B"][key] for key in ("level", "importance", "version")}, {""}, "正文里的词不算写明")
        self.assertEqual(data["not_listed"], {"sensitive": 1, "withheld": 1})
        project = {row["title"]: row for row in self.ros("state", "--cards", "project")["cards"]}["Alpha"]
        self.assertEqual([c["id"] for c in project["commitments"]], ["alpha"], "承诺的 source_path 反查到卡片")
        self.assertEqual(self.ros("context", "alpha-project")["commitments"], ["alpha"])
        self.assertNotIn("Hidden C", self.run_ros("state", "--cards", "paper", answer="n")[1])
        with mock.patch.object(context_pack, "terminal_confirms", return_value=True):
            data = self.ros("state", "--cards", "paper")
        self.assertEqual(([row["title"] for row in data["cards"]][0], data["not_listed"]), ("Hidden C", {"sensitive": 0, "withheld": 1}))
        self.assertIn("one of the two", self.refusal("state"))

    def test_the_card_list_reads_lists_and_marks_and_says_it_in_both_languages(self) -> None:
        head = "---\ntitle: {0}\nsensitivity: internal\n{1}---\n# {0}\n{2}"
        for name, field, body in (("list", "commitment: [alpha, commitment:beta]\n", ""), ("block", "commitment:\n  - alpha\n  - gone  # old\n", ""),
                                  ("prose", "", "- Importance: high because reviewers asked\n```\n- Importance: A0\n```\n"),
                                  ("own", "importance: 高\n", ""), ("mark", "", "- Importance: B\n")):
            self.write(f"01_knowledge/papers/{name}.md", head.format(name, field, body))
        cards = self.ros("state", "--cards", "paper")["cards"]
        rows = {row["title"]: row for row in cards}
        self.assertEqual([c["id"] for c in rows["list"]["commitments"]], ["alpha", "beta"])
        self.assertEqual(([c["id"] for c in rows["block"]["commitments"]], rows["block"]["unmatched"]), (["alpha"], ["gone"]))
        self.assertEqual((rows["prose"]["importance"], rows["mark"]["importance"]), ("", "B"), "一句话和代码块不是记号")
        self.assertEqual([row["title"] for row in cards[:2]], ["mark", "own"], "写了重要性的排在没写的前面")
        zh, en = (self.run_ros("state", "--cards", "paper", lang=lang, json_out=False)[1] for lang in ("zh-CN", "en"))
        for text, parts in ((zh, ("重要性 高 · 未写明：等级、手上的版本", "承诺 beta（", "写着承诺 gone", "以下 1 张没有写明")),
                            (en, ("importance 高 · not written: level, version in hand", "commitment beta (", "names commitment gone", "commitment written (1):"))):
            for part in parts:
                self.assertIn(part, text)

    def test_a_card_names_its_commitments_only_when_it_was_delivered_and_the_portfolio_lets_ids_leave(self) -> None:
        portfolio = "06_active_context/research-portfolio.md"
        base = (self.tmp / portfolio).read_text(encoding="utf-8")
        self.label_internal("01_knowledge/projects/alpha.md", portfolio)
        self.assertIn("commitment:alpha]", self.ros("context", "01_knowledge/projects/alpha.md")["pack"].splitlines()[0])
        for label, released in (("private", False), ("sensitive", False), ("private\ncontext_fields: question", True)):
            self.relabel(portfolio, label)
            if released:
                self.assertEqual(self.ros("context", "01_knowledge/projects/alpha.md")["commitments"], [], "新开放的字段要她先确认")
                self.confirm_access("portfolio-fields")
            data = self.ros("context", "01_knowledge/projects/alpha.md")
            self.assertEqual((data["commitments"], "commitment:alpha]" in data["pack"]), (["alpha"], True) if released else ([], False), label)
        self.write("01_knowledge/projects/beta.md", "---\ntitle: Beta card\nsensitivity: private\ncommitment: alpha\n---\n# Beta\n")
        data = self.ros("context", "beta")  # a commitment id that is also the name of a private card
        self.assertEqual((data["commitments"], "commitment:alpha" in data["pack"]), ([], False))
        for label in ("private", "sensitive"):
            self.write("01_knowledge/projects/hid.md", f"---\ntitle: Hid\nsensitivity: {label}\ncommitment: alpha\n---\n# Hid\n")
            data = self.ros("context", "01_knowledge/projects/hid.md")
            self.assertEqual((data["commitments"], "commitment:alpha" in data["pack"]), ([], False), label)

    def test_a4_a_basis_fragment_that_matches_no_reference_is_a_problem(self) -> None:
        from researchos_kernel.judgments import parse_judgments
        text = "> [!judgment] j-x\n> 结论：c\n> 依据：01_knowledge/projects/alpha.md@3f2a91c0 · bad ref@@zz · beta\n"
        found, problems = parse_judgments(text, "n.md")
        self.assertEqual([b.ref for b in found[0].basis], ["01_knowledge/projects/alpha.md", "beta"])
        self.assertTrue(any("bad ref@@zz" in problem for problem in problems), problems)
        draft = self.tmp / "draft.md"
        draft.write_text(text, encoding="utf-8")
        refusal = self.refusal("propose", "judgment", "--file", str(draft), "--target", self.CARD)
        self.assertIn("bad ref@@zz", refusal)

    def test_a4_adjacent_blocks_never_merge_and_the_stripper_agrees(self) -> None:
        from researchos_kernel.judgments import parse_judgments, strip_judgments
        text = ("# T\n> [!judgment] j-one\n> 结论：first\n> 依据：alpha-project\n"
                "> [!judgment] j-two\n> 结论：second\n> 依据：beta\nafter\n")
        found, problems = parse_judgments(text, "n.md")
        self.assertEqual([(j.id, j.conclusion) for j in found], [("j-one", "first"), ("j-two", "second")])
        self.assertEqual(problems, ())
        self.assertEqual(strip_judgments(text).strip(), "# T\nafter")

    def test_a5_an_old_text_is_kept_only_under_its_own_digest(self) -> None:
        from researchos_adapters.change_view import keep_texts
        from researchos_adapters.markdown_repo import sha256_text
        self.add_alpha_judgment()
        snapshot = self.boundary().snapshot
        ledger = self.ledger()
        real = snapshot.text_of
        snapshot.text_of = lambda ref: real(ref) + "changed after the scan\n"  # the file moved on after the scan
        self.assertEqual(keep_texts(ledger, snapshot, snapshot.judgments.values()), 0)
        self.assertEqual(ledger.basis_texts(), {})
        snapshot.text_of = real
        self.assertEqual(keep_texts(ledger, snapshot, snapshot.judgments.values()), 1)
        (version, row), = ledger.basis_texts().items()
        self.assertEqual(sha256_text(row["text"]), version)

    def stale_alpha(self) -> None:
        self.add_alpha_judgment()
        self.label_internal("01_knowledge/papers/j.md")
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nsensitivity: internal\nid: alpha-project\n---\n# Alpha\nEvidence v2\n")

    def test_a6_context_marks_a_judgment_whose_basis_no_longer_resolves(self) -> None:
        """R11 Q1-04: the pack used to show such a block with no status line at all."""
        self.add_alpha_judgment()
        self.label_internal("01_knowledge/papers/j.md")
        (self.tmp / "01_knowledge/projects/alpha.md").unlink()
        en = json.loads(self.run_ros("context", "commitment:alpha", lang="en")[1])["pack"]
        self.assertRegex(en, r"\[a basis no longer resolves, a question for you\]\n> \[!judgment\] j-alpha-scope")

    def test_a6_context_puts_a_status_line_in_front_of_a_stale_judgment_block(self) -> None:
        self.stale_alpha()
        pack = json.loads(self.run_ros("context", "commitment:alpha", lang="zh-CN")[1])["pack"]
        self.assertRegex(pack, r"\[依据已变，待复核\]\n> \[!judgment\] j-alpha-scope")
        en = json.loads(self.run_ros("context", "commitment:alpha", lang="en")[1])["pack"]
        self.assertRegex(en, r"\[basis changed, awaiting recheck\]\n> \[!judgment\] j-alpha-scope")
        self.assertTrue(self.ros("state", "alpha")["J"][0]["stale"])

    def test_a6_a_current_judgment_has_no_status_line_and_a_historical_one_says_so(self) -> None:
        self.add_alpha_judgment()
        self.label_internal("01_knowledge/papers/j.md")
        pack = json.loads(self.run_ros("context", "commitment:alpha", lang="zh-CN")[1])["pack"]
        self.assertIn("j-alpha-scope", pack)
        self.assertNotIn("待复核", pack)
        self.assertEqual(self.ros("state", "alpha")["J"][0]["stale"], False)
        self.assertEqual(self.ros("state", "alpha")["J"][0]["historical"], False)
        path = self.tmp / "01_knowledge/papers/j.md"
        path.write_text(path.read_text(encoding="utf-8") + "> 状态：历史\n", encoding="utf-8")
        self.write("01_knowledge/papers/j.md", path.read_text(encoding="utf-8"))
        self.assertRegex(json.loads(self.run_ros("context", "commitment:alpha", lang="zh-CN")[1])["pack"], r"\[仅作历史\]\n> \[!judgment\] j-alpha-scope")
        self.assertTrue(self.ros("state", "alpha")["J"][0]["historical"])

    # -- a judgment is never handed out without its status; an answer holds only for the version it was given on (12-27) --
    BLOCKS = {"stale": "j-old", "": "j-now", "no_basis": "j-bare", "historical": "j-past"}

    def judged_card(self, tail: str = "") -> str:
        """One internal card whose four judgments are changed, current, without a basis and kept as history."""
        old = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        self.append_alpha("Evidence v2\n")
        now = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        rows = {"j-old": f"> 依据：{self.ALPHA}@{old}\n", "j-now": f"> 依据：{self.ALPHA}@{now}\n", "j-bare": "",
                "j-past": f"> 依据：{self.ALPHA}@{old}\n> 状态：历史\n"}
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n## Agent Summary\n\nShort.\n\n## Judgments\n\n"
                   + "\n".join(f"> [!judgment] {name}\n> 结论：Keep {name}\n{rest}> 承诺：alpha\n" for name, rest in rows.items()) + tail)
        self.ros("admit", "--confirm", "j-now", answer="y")  # current and confirmed: the one with nothing to say
        return self.NOTES

    def test_a_whole_card_carries_the_status_of_every_judgment_in_it(self) -> None:
        card = self.judged_card("\n```\n> [!judgment] j-example\n> 结论：only an example\n```\n")
        for lang in ("zh-CN", "en"):
            for target in (card, "commitment:alpha"):
                with self.subTest(lang=lang, target=target):
                    pack = json.loads(self.run_ros("context", target, lang=lang)[1])["pack"]
                    lines = pack.splitlines()
                    for status, name in self.BLOCKS.items():
                        above = lines[lines.index(f"> [!judgment] {name}") - 1]
                        self.assertEqual(above if status else above.startswith("["), ros.t(lang, f"context.{status}") if status else False)
                    if target == card:
                        self.assertFalse(lines[lines.index("> [!judgment] j-example") - 1].startswith("["), "代码块里的例子不是判断")
        self.assertNotIn("[依据", (self.tmp / card).read_text(encoding="utf-8"), "只标在交出去的文本上，不写进卡片")

    def test_a_source_card_delivered_for_a_commitment_marks_the_judgments_of_others(self) -> None:
        old = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        self.write(self.CARD, f"---\ntitle: Beta\nsensitivity: internal\n---\n# Beta\n\n> [!judgment] j-other\n> 结论：x\n> 依据：{self.ALPHA}@{old}\n")
        self.confirmed_judgment("j-mine", self.CARD)
        self.label_internal(self.NOTES)
        self.append_alpha()
        pack = json.loads(self.run_ros("context", "commitment:alpha", lang="zh-CN")[1])["pack"]
        self.assertIn("[依据已变，待复核]\n> [!judgment] j-other", pack)

    def test_a_card_over_the_limit_still_names_the_judgments_with_a_status(self) -> None:
        card = self.judged_card("\n## Notes\n\n" + "long text\n" * 400)
        self.edit_config(context={"max_chars": 2000})
        said = json.loads(self.run_ros("context", card, lang="en")[1])
        self.assertEqual(said["delivered"], [f"outline:{card}"])
        for status, name in self.BLOCKS.items():
            self.assertEqual(f"{ros.t('en', f'context.{status}')} {name}" in said["pack"] if status else name in said["pack"], bool(status))
        self.edit_config(context={"max_chars": 700})  # a trim keeps or drops a block together with its status
        pack = json.loads(self.run_ros("context", "commitment:alpha", lang="en")[1])["pack"]
        self.assertEqual("> [!judgment] j-old" in pack, "[basis changed, awaiting recheck]" in pack)

    # -- v1.9.x: what is on record about the text as it reads now, and who changed it later --
    def above(self, target: str, name: str, lang: str = "zh-CN") -> list:
        """The marks right above one judgment in what ros context delivers."""
        lines = json.loads(self.run_ros("context", target, lang=lang)[1])["pack"].splitlines()
        at = stop = lines.index(f"> [!judgment] {name}")
        while at and lines[at - 1].startswith("["):
            at -= 1
        return lines[at:stop]

    def marked_card(self) -> str:
        """One internal card: confirmed as it reads, confirmed and edited since, only relayed, and never on record."""
        pin = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        block = "\n> [!judgment] {0}\n> 结论：Keep {0}\n> 依据：" + f"{self.ALPHA}@{pin}\n> 承诺：alpha\n> 确认：2026-09-19\n"
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n"
                   + "".join(block.format(name) for name in ("j-own", "j-edited", "j-none")))
        for name in ("j-own", "j-edited"):
            self.ros("admit", "--confirm", name, answer="y")
        draft = f"> [!judgment] j-relayed\n> 结论：Keep j-relayed\n> 依据：{self.ALPHA}\n> 承诺：alpha\n"
        self.ros("admit", self.propose_draft(draft, target=self.NOTES))
        self.write(self.NOTES, (self.tmp / self.NOTES).read_text(encoding="utf-8").replace("Keep j-edited", "Keep most of j-edited"))
        return self.NOTES

    def test_a_judgment_says_what_is_on_record_about_the_text_as_it_reads_now(self) -> None:
        card, says = self.marked_card(), {"j-own": "own", "j-edited": "earlier", "j-relayed": "relayed", "j-none": "none"}
        for stale in (False, True):
            if stale:
                self.append_alpha()
            for lang, words in (("zh-CN", context_pack.MARKS["zh"]), ("en", context_pack.MARKS["en"])):
                for name, state in says.items():
                    wanted = ([] if state == "own" else [f"[{words[state]}]"]) + [ros.t(lang, "context.stale")] * stale
                    for target in (card, "commitment:alpha"):
                        self.assertEqual(self.above(target, name, lang), wanted, "确认状态和依据过期各说各的")
                    row = next(j for j in json.loads(self.run_ros("state", "alpha", lang=lang)[1])["J"] if j["id"] == name)
                    self.assertEqual((row["confirmation"], row["marks"]), (state, wanted), "ros state 说的一样")

    # -- R1 (12-28): the same card, commitment, state and chat pack never say more than the label and the ledger allow --
    CLOSED = {"改序": "sensitivity: private\nsensitivity: public", "重复": "sensitivity: public\nsensitivity: private",
              "未知": "sensitivity: confidential", "空": "sensitivity:", "缺失": "status: x", "嵌套更严": "sensitivity: public\nreview:\n  sensitivity: private",
              "续行": "sensitivity:\n  private", "折行": "sensitivity: public\n  private", "异写": "Sensitivity: private\nsensitivity: public",
              "注释里的放宽": "sensitivity: private  # sensitivity: public"}

    def test_a_label_written_in_a_way_that_reads_two_ways_never_opens_a_card(self) -> None:
        where = "01_knowledge/papers/label.md"
        body = "\n> [!judgment] j-label\n> 结论：Closed text\n> 承诺：alpha\n"
        for name, label in self.CLOSED.items():
            for newline in ("\n", "\r\n"):
                with self.subTest(name, newline=newline):
                    (self.tmp / where).write_bytes(f"---\ntitle: Closed card\n{label}\n---\n# Closed card\n{body}".replace("\n", newline).encode())
                    self.assertNotIn("Closed text", self.run_ros("context", where)[1])
                    for flags in ((), ("--json",)):
                        shown = self.run_ros("state", "alpha", json_out=bool(flags))[1]
                        self.assertNotIn("Closed", shown)
                        self.assertNotIn("j-label", shown)
        self.write(where, f"---\ntitle: Open card\nsensitivity: 'internal'  # reviewed\n# sensitivity: private\n---\n# Open card\n{body}")
        self.assertNotIn("j-label", [j["id"] for j in self.ros("state", "alpha")["J"]], "改松的标签在她确认之前不生效")
        self.confirm_access(where)
        self.assertIn("j-label", [j["id"] for j in self.ros("state", "alpha")["J"]], "合法的单一标签照常可见")

    def test_state_names_nothing_from_a_card_context_would_not_deliver(self) -> None:
        card = self.marked_card()
        self.label_internal(self.ALPHA)
        secret = "01_knowledge/papers/hidden-host.md"
        self.write(secret, "---\ntitle: Hidden host title\nid: hidden-host\nsensitivity: sensitive\n---\n# Hidden host title\n## HiddenSection\n\nold\n"
                   f"\n> [!judgment] j-hidden\n> 结论：Hidden conclusion\n> 依据：{self.ALPHA}@00000000\n> 改了：j-own · 全部 · x\n> 承诺：alpha\n")
        self.write("01_knowledge/papers/mixed.md", "---\ntitle: Mixed\nsensitivity: internal\n---\n# Mixed\n"
                   f"\n> [!judgment] j-mixed\n> 结论：Seen conclusion\n> 依据：{self.ALPHA}；{secret}#HiddenSection；judgment:j-hidden\n> 承诺：alpha\n")
        state = self.ros("state", "alpha")
        names = {j["id"] for j in state["J"]}
        self.assertEqual(names, {"j-own", "j-edited", "j-relayed", "j-none", "j-mixed"}, "可见的一条不少")
        self.assertIn(self.ALPHA, state["E"])
        self.assertTrue(any("Seen conclusion" in row["summary"] for row in state["B"]), "可见判断自己的待办留着")
        self.assertEqual((state["withheld"]["judgments"], state["withheld"]["evidence"]), (1, 2))
        self.assertGreaterEqual(state["withheld"]["open"], 1)
        for lang in ("zh-CN", "en"):
            for json_out in (True, False):
                shown = self.run_ros("state", "alpha", json_out=json_out, lang=lang)[1]
                for hidden in ("idden host", "hidden-host", "j-hidden", "idden conclusion", "HiddenSection", "iddensection"):
                    self.assertNotIn(hidden, shown)
        self.assertIn("判断 1 条、依据 2 项", self.run_ros("state", "alpha", json_out=False, lang="zh-CN")[1])
        self.assertFalse([m for m in self.above(card, "j-own") if "后来的判断" in m], "受限的后继不在旧判断旁留痕")
        (self.tmp / secret).unlink()
        left = self.run_ros("state", "alpha", json_out=False)[1]
        self.assertNotIn("idden conclusion", left, "受限卡删了，它留下的待办也不说出内容")

    def test_a_reminder_kept_from_a_restricted_card_does_not_quote_it_once_the_card_is_opened(self) -> None:
        self.label_internal(self.ALPHA)
        pin = self.boundary().snapshot.resolve(self.ALPHA)[1][:8]
        host = "---\ntitle: Host\nsensitivity: {}\n---\n# Host\n\n> [!judgment] j-m\n> 结论：{}\n{}> 承诺：alpha\n"
        self.write(self.NOTES, host.format("sensitive", "Restricted wording", f"> 依据：{self.ALPHA}@{pin}\n"))
        self.write(self.ALPHA, (self.tmp / self.ALPHA).read_text(encoding="utf-8") + "\nv2\n")
        self.ros("today")
        self.write(self.NOTES, host.format("internal", "Open wording", ""))
        self.assertNotIn("Open wording", self.run_ros("state", "alpha")[1], "放宽要她确认")
        self.confirm_access(self.NOTES)
        for lang in ("zh-CN", "en"):
            for json_out in (True, False):
                shown = self.run_ros("state", "alpha", json_out=json_out, lang=lang)[1]
                self.assertNotIn("Restricted wording", shown)
                self.assertIn("Open wording", shown)
        kept = [row for row in self.ros("state", "alpha")["B"] if row["summary"].startswith("judgment:j-m · ")]
        self.assertTrue(kept, "待办还在，只按现在的对象说")

    def test_context_leaves_out_a_card_with_an_unusual_stricter_label(self) -> None:
        text = (self.tmp / self.ALPHA).read_text(encoding="utf-8").replace("---\n", "---\nsensitivity: internal\n", 1) + "\nOnly in this card\n"
        self.write(self.ALPHA, text)
        self.assertIn("Only in this card", self.run_ros("context", self.ALPHA, json_out=False)[1])
        for extra in ("sensitivity：private", "review:\n  sensitivity: [private]", "meta: {\n  owner: x, sensitivity: private\n}"):
            with self.subTest(extra):
                self.write(self.ALPHA, text.replace("sensitivity: internal\n", f"sensitivity: internal\n{extra}\n", 1))
                self.assertNotIn("Only in this card", self.run_ros("context", self.ALPHA, json_out=False)[1])

    def test_a_confirmed_relation_to_a_restricted_card_is_counted_not_named(self) -> None:
        self.label_internal(self.ALPHA)
        shown = context_pack.visible_refs(self.boundary().snapshot, "internal")
        secret = "01_knowledge/papers/secret.md"
        self.assertTrue(shown(self.ALPHA) and shown("commitment:alpha") and shown(f"edge:{self.ALPHA}|supports|{self.ALPHA}#Alpha"))
        for ref in (secret, f"{secret}#x", f"edge:{self.ALPHA}|supports|{secret}", f"edge:{secret}|supports|{self.ALPHA}", "judgment:j-gone", "no-such-card", ""):
            self.assertFalse(shown(ref), ref)

    def history_state(self, name: str) -> tuple:
        self.ros("admit", "--history", name, answer="y")
        row = next(j for j in json.loads(self.run_ros("state", "alpha", lang="zh-CN")[1])["J"] if j["id"] == name)
        self.assertTrue(row["historical"])
        return row["confirmation"], row["marks"]

    def test_keeping_a_judgment_as_history_confirms_nothing(self) -> None:
        card, words = self.marked_card(), context_pack.MARKS["zh"]
        wanted = {"j-own": ("own", ""), "j-relayed": ("relayed", words["relayed"]), "j-none": ("history", words["history"]),
                  "j-edited": ("history", words["history"] + words["before"])}
        for name, (state, said) in wanted.items():
            with self.subTest(name):
                found, marks = self.history_state(name)
                self.assertEqual(found, state)
                self.assertEqual([m for m in marks if m.startswith("[现文") or m.startswith("[本人") or m.startswith("[本机")], [f"[{said}]"] * bool(said))
        states = self.boundary().states
        for name in ("j-none", "j-edited"):
            current = self.boundary().snapshot.judgments[name].block_hash
            self.assertNotIn(current, states["admitted_judgments"].get(name, set()) | states["confirmed_judgments"].get(name, set()))
        issues = self.boundary()
        self.assertFalse([r["binding"] for i, r in issues.requirements.items() if r["rule_id"] == "confirm_judgment_change"
                          and issues.states["issues"][i]["status"] == "open"], "归档后不再追问确认")
        self.ros("admit", "--confirm", "j-none", answer="y")
        self.assertEqual(next(j for j in self.ros("state", "alpha")["J"] if j["id"] == "j-none")["confirmation"], "own", "之后真确认仍算")

    def test_a_history_recorded_before_this_version_is_replayed_without_gaining_a_confirmation(self) -> None:
        """Older records call every history an admission or a confirmation and do not name the text it had before."""
        self.marked_card()
        self.write(self.NOTES, (self.tmp / self.NOTES).read_text(encoding="utf-8").replace(
            "> [!judgment] j-none", "> [!judgment] j-fine\n> 结论：Keep j-fine\n> 承诺：alpha\n\n> [!judgment] j-none"))
        self.ros("admit", "--confirm", "j-fine", answer="y")
        self.boundary()
        ledger = self.ledger()

        def old(name: str, how: str) -> str:
            text = (self.tmp / self.NOTES).read_text(encoding="utf-8")
            head, tail = text.split(f"> [!judgment] {name}\n", 1)
            self.write(self.NOTES, f"{head}> [!judgment] {name}\n> 状态：历史\n{tail}")
            block = build_snapshot(self.tmp, self.config())[0].judgments[name].block_hash
            change = "judgment_admitted" if how == "mark_history" else "direct_change_confirmed"
            ledger.effect("attempt-old", [{"object_id": name, "content_id": block, "change": change, "path": self.NOTES}],
                          detail={"how": how, "decision_id": "", "transaction_id": ""})
            return block
        blocks = {name: old(name, how) for name, how in (("j-relayed", "mark_history"), ("j-none", "mark_history_confirmed"),
                                                         ("j-edited", "mark_history_confirmed"), ("j-fine", "mark_history_confirmed"))}
        before = ledger.records_path.read_bytes()
        states = {j["id"]: j["confirmation"] for j in self.ros("state", "alpha")["J"]}
        self.assertEqual({name: states[name] for name in blocks},
                         {"j-relayed": "relayed", "j-none": "history", "j-edited": "history", "j-fine": "own"})
        self.assertTrue(ledger.records_path.read_bytes().startswith(before), "旧账一字不改")

        def now(name: str) -> str:
            return next(j["confirmation"] for j in self.ros("state", "alpha")["J"] if j["id"] == name)
        # a second history of the same judgment, after the first one closed its confirmation requirement
        for name, how, wanted in (("j-edited", "mark_history_confirmed", "history"), ("j-none", "mark_history_confirmed", "history"),
                                  ("j-none", "mark_history", "history"), ("j-fine", "mark_history_confirmed", "own"), ("j-relayed", "mark_history", "relayed")):
            with self.subTest(name, how=how):
                self.boundary()
                old(name, how)
                self.assertEqual(now(name), wanted, "再作一次历史，不多出确认")
        text = (self.tmp / self.NOTES).read_text(encoding="utf-8").replace("> 状态：历史\n", "")
        self.write(self.NOTES, text)
        self.assertEqual(now("j-none"), "earlier", "删掉状态行，记录还在，不说没有记录")

    def test_an_old_history_of_a_judgment_never_admitted_is_not_a_confirmation(self) -> None:
        self.marked_card()
        block = self.boundary().snapshot.judgments["j-none"].block_hash
        self.ledger().effect("attempt-old", [{"object_id": "j-none", "content_id": block, "change": "judgment_admitted", "path": self.NOTES}],
                             detail={"how": "mark_history", "decision_id": "", "transaction_id": ""})
        states = self.boundary().states
        self.assertEqual(context_pack.confirmation(self.boundary().snapshot.judgments["j-none"], states), "history")
        self.assertFalse(states["admitted_judgments"].get("j-none") or states["own_admitted_judgments"].get("j-none"))

    def test_a_relayed_version_after_a_confirmed_one_says_both(self) -> None:
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n")
        draft = "> [!judgment] j-two\n> 结论：{}\n> 依据：" + self.ALPHA + "\n> 承诺：alpha\n"
        self.ros("admit", self.propose_draft(draft.format("First text"), target=self.NOTES))
        for lang in ("zh-CN", "en"):
            words = context_pack.MARKS["en" if lang == "en" else "zh"]
            self.assertEqual(self.above(self.NOTES, "j-two", lang), [f"[{words['relayed']}]"], "没有旧确认，就不提")
        self.ros("admit", "--confirm", "j-two", answer="y")
        self.assertEqual(self.above(self.NOTES, "j-two"), [])
        text = (self.tmp / self.NOTES).read_text(encoding="utf-8").replace("First text", "Second text")
        self.write(self.NOTES, text)
        second = self.boundary().snapshot.judgments["j-two"].block_hash
        states = self.boundary().states
        for key in ("admitted_judgments", "relayed_judgments"):
            states[key].setdefault("j-two", set()).add(second)
        snapshot = self.boundary().snapshot
        for lang in ("zh", "en"):
            words = context_pack.MARKS[lang]
            marks = context_pack.judgment_marker(snapshot, states, lang, "internal")(snapshot.judgments["j-two"])[2]
            self.assertEqual(marks[0], f"[{words['relayed']}{words['before']}]")

    def test_a_renamed_section_repointed_by_hand_asks_to_be_checked_again(self) -> None:
        self.park_with_revisit("alpha")
        for old, new, status in (("Status", "Release", "Not released."), ("Release", "State", "Released on 12-20.")):
            with self.subTest(status):  # only the heading changed; then the text under it too
                data = "01_knowledge/projects/data.md"
                self.write(data, self.DATA.format(status=status, log="day one").replace("## Status", f"## {new}"))
                row = self.lost_detail()
                self.assertIn("找不到了", row["summary"])
                action, = (o["action"] for o in row["options"] if "保留 @ 后的版本" in o["action"])
                self.assertIn("版本也不同", action)
                self.assertIn("ros admit --reconfirm j-park", action)
                self.write(self.CARD, (self.tmp / self.CARD).read_text(encoding="utf-8").replace(f"data.md#{old}@", f"data.md#{new}@"))
                self.ros("admit", "--confirm", "j-park", answer="y")
                self.assertEqual(len(self.revisits()), 1, "只改了地址：不替本人核过新位置")
                self.assertIn("你记录它的地方变了", self.lost_detail()["details"][0])
                self.ros("admit", "--reconfirm", "j-park", answer="y")
                self.assertEqual(self.revisits(), [], "核对后重新确认才放下")

    def test_a_revisit_on_a_judgment_or_commitment_that_is_gone_is_reported(self) -> None:
        for name, ref in (("j-one", "judgment:j-gone"), ("j-two", "commitment:gone")):
            self.write(f"01_knowledge/papers/{name}.md", f"---\ntitle: {name}\n---\n# {name}\n\n> [!judgment] {name}\n> 结论：Hold {name}\n"
                       f"> 重看：it is back · {ref}@12345678\n> 承诺：alpha\n")
        self.assertEqual(len(self.revisits()), 2)

    def test_an_extent_that_does_not_read_is_said_to_be_unclear(self) -> None:
        card = self.marked_card()
        self.write("01_knowledge/papers/later.md", "---\ntitle: Later\nsensitivity: internal\n---\n# Later\n"
                   "\n> [!judgment] j-vague\n> 结论：Vague\n> 改了：j-own · 大概 · x\n> 承诺：alpha\n")
        self.assertIn("（范围未写清）：j-vague", self.above(card, "j-own")[0])
        self.ros("admit", "--history", "j-vague", answer="y")
        said, = [m for m in self.above(card, "j-own") if "j-vague" in m]
        self.assertIn(context_pack.MARKS["zh"]["history"] + " " + ros.t("zh-CN", "context.historical"), said, "后继已成历史，也要说")

    def test_a_missing_ledger_is_said_and_its_return_restores_every_mark(self) -> None:
        card = self.marked_card()
        want = {n: self.above(card, n) for n in ("j-own", "j-edited", "j-relayed", "j-none")}
        files = {p: p.read_bytes() for p in self.ledger().path.parent.glob(self.ledger().path.stem + "*")}
        self.assertTrue(files)
        for path in files:
            path.unlink()
        words = context_pack.MARKS["zh"]
        for name in want:
            self.assertEqual(self.above(card, name)[0], f"[{words['none']}]", "缺账不能读成已确认")
            self.assertEqual(self.above("commitment:alpha", name)[0], f"[{words['none']}]")
        for path in self.ledger().path.parent.glob(self.ledger().path.stem + "*"):
            path.unlink()
        for path, content in files.items():
            path.write_bytes(content)
        self.assertEqual({n: self.above(card, n) for n in want}, want)

    def test_one_pack_or_state_works_out_each_judgment_once(self) -> None:
        from unittest import mock
        card = self.marked_card()
        self.assertIn("本机未见", context_pack.MARKS["zh"]["earlier"])
        self.assertIn("this machine", context_pack.MARKS["en"]["earlier"], "only what this machine holds, never 'not confirmed'")
        result = self.boundary()
        blocks = [j for j in result.snapshot.judgments.values() if j.path == card]
        with mock.patch.object(context_pack, "judgment_status", wraps=context_pack.judgment_status) as status, \
                mock.patch.object(context_pack, "confirmation", wraps=context_pack.confirmation) as state:
            context_pack.with_status((self.tmp / card).read_text(encoding="utf-8"), card,
                                     context_pack.judgment_marker(result.snapshot, result.states, "en", "internal"))
            self.assertEqual((status.call_count, state.call_count), (len(blocks), len(blocks)))
            status.reset_mock(), state.reset_mock()
            rows = self.ros("state", "alpha")["J"]
            self.assertEqual((status.call_count, state.call_count), (len(rows), len(rows)))

    def test_every_visible_later_judgment_is_listed_with_its_extent_and_confirmation(self) -> None:
        self.labelled = False
        card, words = self.marked_card(), context_pack.MARKS["zh"]
        later = "\n> [!judgment] {}\n> 结论：{}\n> 改了：j-own · {} · new data\n> 承诺：alpha\n"
        self.write("01_knowledge/papers/later.md", "---\ntitle: Later\nsensitivity: internal\n---\n# Later\n"
                   + later.format("j-widen", "Holds everywhere", "一处") + later.format("j-drop", "Does not hold", "全部"))
        self.ros("admit", "--confirm", "j-drop", answer="y")
        for label in ("sensitive", "private", ""):
            name = label or "unlabelled"
            self.write(f"01_knowledge/papers/{name}-later.md", f"---\ntitle: Hidden\n{f'sensitivity: {label}' if label else 'status: x'}\n---\n"
                       + later.format(f"j-{name}", "Hidden conclusion", "全部"))
        pending = self.propose_draft(f"> [!judgment] j-pending\n> 结论：Pending text\n> 依据：{self.ALPHA}\n> 改了：j-own · 全部 · x\n", target=card)
        before = {path: path.read_bytes() for path in (self.tmp / "01_knowledge").rglob("*.md")}
        path = "01_knowledge/papers/later.md"
        wanted = [f"[后来的判断改了它（全部）：j-drop；{words['own']}；{path}]", f"[后来的判断改了它（一处）：j-widen；{words['none']}；{path}]"]
        for target in (card, "commitment:alpha"):
            self.assertEqual(self.above(target, "j-own"), wanted, "相反的两条都列，不选一条")
            pack = json.loads(self.run_ros("context", target, lang="zh-CN")[1])["pack"]
            for hidden in ("j-sensitive", "j-private", "j-unlabelled", "Hidden", "-later.md", "j-pending", "Pending text", pending):
                self.assertNotIn(hidden, pack, "看不到的后继和候选不留痕迹")
        self.assertEqual({path: path.read_bytes() for path in before}, before, "旧判断和旧依据一字不动")
        self.edit_config(context={"max_chars": 900})
        for target in (card, "commitment:alpha"):
            for row in json.loads(self.run_ros("context", target, lang="zh-CN")[1])["pack"].splitlines():
                if "后来的判断改了它" in row:
                    self.assertTrue(any(row.startswith(whole) or row.startswith("- ") and whole in row and row.endswith("j-own")
                                        for whole in wanted), "截断不拆开后继和它的状态")

    def test_a_later_judgment_in_the_same_sensitive_card_is_named_only_once_the_card_is_shown(self) -> None:
        self.marked_card()
        self.write(self.NOTES, (self.tmp / self.NOTES).read_text(encoding="utf-8").replace("sensitivity: internal", "sensitivity: sensitive")
                   + "\n> [!judgment] j-later\n> 结论：x\n> 改了：j-own · 全部 · y\n")
        self.assertNotIn("j-later", json.loads(self.run_ros("context", self.NOTES, lang="zh-CN")[1])["pack"])
        shown = json.loads(self.run_ros("context", self.NOTES, lang="zh-CN", answer="y")[1])["pack"]
        self.assertIn("[后来的判断改了它（全部）：j-later；", shown)
        self.assertNotIn("j-later", json.dumps(self.ros("state", "alpha")), "ros state 不替她放行")

    def test_reading_an_older_vault_changes_nothing_and_a_lost_ledger_is_said_not_guessed(self) -> None:
        card, ledger = self.marked_card(), self.ledger()
        self.park_with_revisit()
        self.ros("admit", "--history", "j-own", answer="y")
        kept = ("admitted_judgments", "confirmed_judgments", "relayed_judgments", "own_admitted_judgments")
        cards = lambda: {path: path.read_bytes() for root in ("01_knowledge", "06_active_context") for path in (self.tmp / root).rglob("*.md")}
        blocks = lambda: {j.id: (j.block_hash, j.basis, j.changes, j.historical) for j in self.boundary().snapshot.judgments.values()}
        marks = lambda: {j["id"]: (j["confirmation"], j["marks"]) for j in self.ros("state", "alpha")["J"]}
        before, states, shown = (cards(), blocks()), {key: ledger.derive_states()[key] for key in kept}, marks()
        self.assertEqual({row[0] for row in shown.values()}, {"own", "earlier", "relayed", "none"})
        for argv in (("today",), ("state", "alpha"), ("context", card), ("context", "commitment:alpha"), ("recheck",)):
            self.ros(*argv)
        self.assertEqual((cards(), blocks()), before, "只读命令不改卡、版本和修订关系")
        self.assertEqual({key: ledger.derive_states()[key] for key in kept}, states, "确认记录不变")
        backup = {path: path.read_bytes() for path in ledger.family() if path.is_file()}
        for path in backup:
            path.unlink()
        self.assertEqual({row[0] for row in marks().values()}, {"none"}, "台账不在：一律说无法核实")
        self.assertIn("无法核实", self.run_ros("state", "alpha", lang="zh-CN", json_out=False)[1])
        self.assertEqual(cards(), before[0])
        for path in ledger.family():
            path.unlink(missing_ok=True)
        for path, data in backup.items():
            path.write_bytes(data)
        self.assertEqual((marks(), blocks()), (shown, before[1]), "备份放回：照原状态读")

    def test_a_judgment_without_a_basis_is_saved_and_says_so(self) -> None:
        candidate = self.propose_draft("> [!judgment] j-bare\n> 结论：Keep it small\n> 承诺：alpha\n", target=self.CARD)
        self.label_internal(self.CARD)
        self.ros("admit", candidate, answer="y")
        row, = [j for j in self.ros("state", "alpha")["J"] if j["id"] == "j-bare"]
        self.assertEqual((row["no_basis"], row["stale"], row["admitted"]), (True, False, True))
        self.assertIn("j-bare: Keep it small  [no basis registered]", self.run_ros("state", "alpha", json_out=False, lang="en")[1])
        pack = json.loads(self.run_ros("context", "commitment:alpha", lang="zh-CN")[1])["pack"]
        self.assertIn("[依据未登记]\n> [!judgment] j-bare", pack)

    def test_a_basis_that_moves_while_the_admission_waits_admits_nothing(self) -> None:
        draft = f"> [!judgment] j-wait\n> 结论：Method A transfers\n> 依据：{self.ALPHA}\n"
        candidate = self.propose_draft(draft)
        before = (self.tmp / self.CARD).read_bytes()
        said = self.during(self.append_alpha, "--lang", "en", "admit", candidate, expect=SystemExit)[0]
        self.assertIn(self.ALPHA, said)
        self.assertIn("nothing was recorded", said)
        self.assertEqual((self.tmp / self.CARD).read_bytes(), before)
        self.assertEqual(self.boundary().states["admitted_judgments"].get("j-wait", set()), set())
        self.assertFalse([r for r in self.ledger().trajectory() if r["kind"] == "decision" and r["payload"].get("detail", {}).get("object_id") == "j-wait"
                          and r["payload"].get("permission_state") == "researcher_decision"])
        self.assertIn("basis version changed", self.refusal("admit", candidate, answer="y"), "旧候选不能再准入")
        again = self.propose_draft(draft)  # proposed again it names the new version, and is shown before it is asked
        now = build_snapshot(self.tmp, self.config())[0].resolve(self.ALPHA)[1][:8]
        self.assertIn(f"@{now}", self.run_ros("admit", again, answer="y")[2])
        self.assertIn("j-wait", (self.tmp / self.CARD).read_text(encoding="utf-8"))

    def test_an_edit_elsewhere_in_the_target_while_the_admission_waits_is_kept(self) -> None:
        candidate = self.propose_draft(f"> [!judgment] j-wait\n> 结论：Method A transfers\n> 依据：{self.ALPHA}\n")
        self.during(lambda: self.write(self.CARD, (self.tmp / self.CARD).read_text(encoding="utf-8") + "Another note\n"), "admit", candidate)
        text = (self.tmp / self.CARD).read_text(encoding="utf-8")
        self.assertIn("Another note", text)
        self.assertIn("j-wait", text)

    def test_a_basis_that_moves_while_a_confirmation_waits_confirms_nothing(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha()
        before = (self.tmp / self.NOTES).read_bytes()
        said = self.during(lambda: self.append_alpha("Evidence reversed again\n"), "admit", "--reconfirm", "j1", expect=SystemExit)[0]
        self.assertIn(self.ALPHA, said)
        self.assertEqual((self.tmp / self.NOTES).read_bytes(), before)
        self.assertIn("basis_recheck", self.open_rules(self.boundary()), "复核项仍开着")
        self.assertIn("Evidence reversed again", self.run_ros("recheck", json_out=False)[1], "重看时看得到这次的改动")
        self.ros("admit", "--reconfirm", "j1", answer="y")
        self.assertNotIn("basis_recheck", self.open_rules(self.boundary()))
        self.add_alpha_judgment()  # a hand-written block, confirmed after the fact
        for change in (self.append_alpha, lambda: self.write(self.NOTES, (self.tmp / self.NOTES).read_text(encoding="utf-8").replace("Do not extend", "Extend"))):
            self.add_alpha_judgment()
            self.during(change, "admit", "--confirm", "j-alpha-scope", expect=SystemExit)
            self.assertEqual(self.boundary().states.get("confirmed_judgments", {}).get("j-alpha-scope", set()), set())
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")

    def test_a_named_source_that_moves_between_two_answers_stops_the_rest(self) -> None:
        from unittest import mock
        self.confirmed_judgment("j1", self.ALPHA)
        self.confirmed_judgment("j2", self.ALPHA)
        self.append_alpha()
        original = ros.cmd_admit

        def then_edit(ctx, args):
            code = original(ctx, args)
            if getattr(args, "reconfirm", "") == "j1":
                self.append_alpha("Evidence reversed again\n")
                ctx.refresh()
            return code
        with mock.patch.object(ros, "cmd_admit", then_edit):
            done = self.ros("admit", "--reconfirm-source", self.ALPHA, answer="y\ny\n")
        self.assertEqual((done["reconfirmed"], done["skipped"]), (["j1"], ["j2"]))

    def test_a_section_basis_is_held_at_the_version_the_question_was_about(self) -> None:
        """A section is read from disk each time it is resolved, so the version asked about is taken before the question."""
        beta = lambda limits, other: self.write(self.CARD, f"---\ntitle: Beta\n---\n# Beta\n\n## Limits\n{limits}\n\n## Log\n{other}\n")
        section, by_source = f"{self.CARD}#Limits", ("--reconfirm-source", self.ALPHA)
        for argv, name in ((("--reconfirm", "one"), "one"), (by_source, "by-source"), (("--reconfirm-source", section), "section-named")):
            beta("Original", "a")
            self.write(self.ALPHA, "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence v1\n")
            (self.tmp / self.NOTES).unlink(missing_ok=True)
            self.confirmed_judgment(name, f"{self.ALPHA} · {section}")
            beta("Read once", "a") if "#" in argv[1] else self.append_alpha()
            before = (self.tmp / self.NOTES).read_bytes()
            with self.subTest(name, change="the same section"):
                self.during(lambda: beta("Reversed", "a"), "admit", *argv, expect=1 if "source" in argv[0] else SystemExit)
                self.assertEqual((self.tmp / self.NOTES).read_bytes(), before)
            beta("Read once" if "#" in argv[1] else "Original", "a")
            with self.subTest(name, change="another section"):
                self.during(lambda: beta("Read once" if "#" in argv[1] else "Original", "b"), "admit", *argv)
                self.assertNotEqual((self.tmp / self.NOTES).read_bytes(), before)
                self.assertEqual(self.recheck_ids(), {})
        for limits, refused in (("Reversed", True), ("Original", False)):
            beta("Original", "a")
            candidate = self.propose_draft(f"> [!judgment] j-{limits.lower()}\n> 结论：x\n> 依据：{section}\n", target="commitment:alpha")
            with self.subTest("admission", change=limits):
                said = self.during(lambda: beta(limits, "b"), "admit", candidate, expect=SystemExit if refused else 0)
                self.assertEqual("Limits" in str(said[0]) or "limits" in str(said[0]), refused)

    # -- six code errors found by the 12-23 audit ------------------------------------------------
    def propose_draft(self, text: str, target: str = "", name: str = "draft.md") -> str:
        draft = self.tmp / name
        draft.write_text(text, encoding="utf-8")
        return self.ros("propose", "judgment", "--file", str(draft), "--target", target or self.CARD)["candidates"][0]

    def pinned_judgment(self, judgment_id: str, basis: str) -> None:
        """A confirmed judgment whose basis carries exactly this pin."""
        self.write("01_knowledge/papers/pinned.md", f"---\ntitle: Notes\n---\n# Notes\n\n> [!judgment] {judgment_id}\n"
                   f"> 结论：Keep {judgment_id}\n> 依据：{basis}\n> 承诺：alpha\n> 确认：2026-09-19\n")
        self.ros("admit", "--confirm", judgment_id, answer="y")

    def test_a_unicode_line_separator_in_a_title_does_not_break_the_ledger(self) -> None:
        title = "Alpha\u2028Paper\u2029in\x85parts"
        self.write("06_active_context/research-portfolio.md", PORTFOLIO.replace("### Alpha Paper", f"### {title}")
                   .replace("- question: Does method A transfer under occlusion?\n", ""))
        self.ros("today")
        self.ros("today")
        self.assertTrue(any(title in json.dumps(row, ensure_ascii=False) for row in self.ledger().records()),
                        "the title reached the ledger")

    def test_only_an_unfinished_last_line_of_the_ledger_is_ignored(self) -> None:
        self.ros("today")
        ledger = self.ledger()
        whole, count = ledger.records_path.read_bytes(), len(ledger.records())
        ledger.records_path.write_bytes(whole + '{"summary": "依'.encode("utf-8")[:-1])  # cut inside a character
        self.assertEqual(len(ledger.records()), count)
        self.ros("today")  # and the next append does not bury the fragment
        ledger.records_path.write_bytes(whole + b'{"summary": "x\n')
        with self.assertRaisesRegex(ValueError, "corrupt record"):
            ledger.records()

    def test_a_damaged_ledger_file_stops_before_anything_is_appended(self) -> None:
        self.ros("today")
        ledger = self.ledger()
        ledger.path.write_text("{not json", encoding="utf-8")
        before = ledger.records_path.read_bytes()
        self.write(self.CARD, "---\ntitle: Beta\n---\n# Beta\nchanged\n")
        for _ in range(2):
            with self.assertRaises(ValueError):
                ros.main(["--root", str(self.tmp), "--today", TODAY.isoformat(), "today"])
        self.assertEqual(ledger.records_path.read_bytes(), before)

    def test_a_draft_that_would_not_be_written_as_it_reads_is_refused(self) -> None:
        bad = {"an unlabelled line": self.DRAFT + "> 第二行：但只在重遮挡时成立\n",
               "a wrapped line": self.DRAFT.replace("reviewers first\n", "reviewers first\n> and then the editors\n"),
               "a line without its mark": self.DRAFT + "但只在重遮挡时成立\n",
               "a field given twice": self.DRAFT + "> 结论：Something else\n",
               "its own confirmation": self.DRAFT + "> 确认：2020-01-01\n",
               "its own status": self.DRAFT + "> 状态：历史\n",
               "an English confirmation": self.DRAFT + "> Confirmed: 2020-01-01\n"}
        draft = self.tmp / "draft.md"
        for name, text in bad.items():
            with self.subTest(name):
                draft.write_text(text, encoding="utf-8")
                self.assertIn("j-beta-next", self.refusal("propose", "judgment", "--file", str(draft), "--target", self.CARD))
        self.assertEqual(self.ledger().candidates(), {})
        self.propose_draft("说明一句。\n\n" + self.DRAFT + ">\n\n后面的话。\n")  # text apart from the block is not part of it

    def test_the_terminal_shows_the_block_before_it_asks(self) -> None:
        candidate = self.propose_draft(self.DRAFT)
        _, _, err = self.run_ros("admit", candidate, answer="y", lang="zh-CN")
        written = next(j for j in parse_judgments((self.tmp / self.CARD).read_text(encoding="utf-8"), self.CARD)[0])
        self.assertIn(written.raw, err)
        self.assertLess(err.index(written.raw), err.index("准入 j-beta-next？"))
        self.assertIn(self.CARD, err)

    def test_a_block_with_a_line_no_field_carries_is_not_written_again(self) -> None:
        """Equation 3: what was accepted is not rewritten. A hand-written second line used to vanish on reconfirming."""
        self.add_alpha_judgment()
        card = self.tmp / "01_knowledge/papers/j.md"
        plain = card.read_text(encoding="utf-8")
        for extra in ("> but only while targets stay in view\n", "> 备注：only short clips\n", "> 结论：A second conclusion\n"):
            text = plain.replace("the benchmark\n", "the benchmark\n" + extra)
            self.write("01_knowledge/papers/j.md", text)
            self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
            for action in ("--reconfirm", "--history"):
                with self.subTest(extra=extra, action=action):
                    said = self.refusal("admit", action, "j-alpha-scope", answer="y")
                    self.assertIn(extra.strip(), said)
                    self.assertIn("j.md:9", said, "names the line")
                    self.assertEqual(card.read_text(encoding="utf-8"), text)
        self.write("01_knowledge/papers/j.md", plain)
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        self.ros("admit", "--reconfirm", "j-alpha-scope", answer="y")

    def test_a_judgment_whose_premise_is_not_settled_is_marked_where_an_assistant_reads_it(self) -> None:
        self.write_pair()
        self.ros("admit", "--confirm", "j-basis", answer="y")
        self.ros("admit", "--confirm", "j-rec", answer="y")
        self.label_internal(self.NOTES)
        marked = lambda: {j["id"]: j["premise"] for j in self.ros("state", "alpha")["J"]}
        self.assertEqual(marked(), {"j-basis": False, "j-rec": False})
        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nProtocol v2\n")
        self.assertEqual(marked(), {"j-basis": False, "j-rec": True})
        tag = "[a premise is not settled, so this does not hold yet]"
        self.assertIn("j-rec: Recommend A", self.run_ros("--lang", "en", "state", "alpha", json_out=False)[1])
        self.assertEqual(self.run_ros("--lang", "en", "state", "alpha", json_out=False)[1].count(tag), 1)
        self.edit_config(language="en")
        self.assertEqual(self.ros("context", "commitment:alpha")["pack"].count(tag), 1)
        said = self.run_ros("--lang", "en", "admit", "--reconfirm", "j-rec", answer="y")[2]
        self.assertIn("premise judgment j-basis is waiting to be re-checked", said)

    def test_close_does_not_ask_again_for_a_field_already_answered(self) -> None:
        self.ros("today")
        path = self.tmp / self.PORTFOLIO_FILE
        path.write_text(path.read_text(encoding="utf-8").replace("- priority: P0", "- priority: P2", 1), encoding="utf-8")
        self.ros("today")
        row = next(i for i, r in self.ledger().requirements().items() if r["binding"] == "field:alpha#priority")
        self.ros("decide", row[:10], "confirm", answer="y")
        out = self.run_ros("--lang", "en", "close", json_out=False)[1]
        self.assertNotIn(f"decide {row[:10]}", out)
        self.assertIn("P2 → confirmed by you", out)

    def test_a_relayed_deferral_hands_over_a_command_that_runs(self) -> None:
        question = self.question_of(self.undecidable())["short_id"]
        out = self.run_ros("--lang", "en", "answer", question, "defer", "--until", "2026-09-30", json_out=False, expect=1)[1]
        self.assertIn(f"ros answer {question} defer --until 2026-09-30 at the terminal", out)
        out = self.run_ros("--lang", "en", "answer", question, "cancel", "--reason", "not needed", json_out=False, expect=1)[1]
        self.assertIn(f'ros answer {question} cancel --reason "not needed" at the terminal', out)

    def test_a_rule_declaring_a_check_the_kernel_does_not_run_is_refused(self) -> None:
        """Equation 5: every declared check is met. The kernel runs one per rule, so another is not let in silently."""
        from researchos_kernel.rules import load_registry
        path = next(p for p in (self.tmp / "config/extensions/rules").glob("*.json")
                    if json.loads(p.read_text(encoding="utf-8"))["id"] == "basis_recheck")
        data = json.loads(path.read_text(encoding="utf-8"))
        for checks in (data["check"] + ["no_such_check"], ["no_such_check"]):
            path.write_text(json.dumps(dict(data, check=checks)), encoding="utf-8")
            admitted, problems = load_registry(self.tmp)
            self.assertNotIn("basis_recheck", admitted)
            self.assertTrue(any("no_such_check" in row and "basis_versions_current" in row for row in problems), problems)

    def test_a_premise_waiting_for_its_recheck_is_said_before_the_judgment_is_written(self) -> None:
        self.write_pair()
        self.ros("admit", "--confirm", "j-basis", answer="y")
        draft = "> [!judgment] j-later{n}\n> 结论：Run A first\n> 依据：judgment:j-basis\n"
        self.write("draft.md", draft.format(n=0))
        propose = ("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.CARD)
        self.assertEqual(self.ros(*propose)["premises"], {}, "前提成立：不提醒")

        self.write("01_knowledge/projects/alpha.md", "---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nProtocol v2\n")
        note = "前提判断 j-basis 正待复核"
        made = []
        for n in (1, 2, 3):
            self.write("draft.md", draft.format(n=n))
            said = json.loads(self.run_ros(*propose, lang="zh-CN")[1])
            made += said["candidates"]
            self.assertIn(note, said["premises"][made[-1]], "登记提议时就说")

        _, _, err = self.run_ros("admit", made[0], answer="y", lang="zh-CN")
        self.assertLess(err.index(note), err.index("准入 j-later1？"), "终端：先说前提，再问")
        self.assertIn("j-later1", self.boundary().snapshot.judgments, "只提醒，不拦")
        self.assertIn(note, self.run_ros("admit", made[1], lang="zh-CN")[2], "代理转述也说")
        self.assertIn("j-later2", self.boundary().snapshot.judgments)
        self.edit_config(runtime_scope="public_starter")
        self.assertIn(note, self.run_ros("admit", made[2], lang="zh-CN")[2], "只复制的公开版也说")

    def changing(self, line: str, judgment_id: str = "j-new") -> str:
        pin = self.boundary().snapshot.resolve("01_knowledge/projects/alpha.md")[1][:8]
        return (f"> [!judgment] {judgment_id}\n> 结论：Extend it after all\n> 依据：01_knowledge/projects/alpha.md@{pin}\n"
                f"> 改了：{line}\n")

    def test_a_changes_line_names_an_existing_judgment_and_how_much_of_it(self) -> None:
        self.add_alpha_judgment()
        for line, said in (("j-nowhere · 全部 · 新数据", "j-nowhere"), ("j-alpha-scope", "全部 或 一处"),
                           ("j-alpha-scope · 大概 · 新数据", "全部 或 一处"), ("j-alpha-scope · 全部 ·", "全部 或 一处"),
                           ("· 全部 · 新数据", "全部 或 一处"), ("j-new · 全部 · 自己改自己", "j-new")):
            with self.subTest(line):
                self.write("draft.md", self.changing(line))
                self.assertIn(said, self.refusal("propose", "judgment", "--file", str(self.tmp / "draft.md"),
                                                 "--target", self.CARD, lang="zh-CN"))
        self.assertEqual(self.ledger().candidates(), {})

    def test_a_judgment_replaced_whole_is_listed_until_the_researcher_makes_it_history(self) -> None:
        self.add_alpha_judgment()
        self.ros("admit", "--confirm", "j-alpha-scope", answer="y")
        candidate = self.propose_draft(self.changing("j-alpha-scope · 全部 · 新数据"))
        self.ros("admit", candidate)
        self.assertEqual(self.ros("today")["replaced_still_live"], [], "a relayed replacement replaces nothing yet")
        _, _, err = self.run_ros("admit", "--confirm", "j-new", answer="y", lang="zh-CN")
        self.assertIn("Do not extend the benchmark", err, "the earlier conclusion is shown before the question")
        self.assertIn("j-alpha-scope · 全部 · 新数据", (self.tmp / self.CARD).read_text(encoding="utf-8"))
        self.assertEqual(self.ros("today")["replaced_still_live"], [{"id": "j-alpha-scope", "by": "j-new"}])
        self.assertIn("ros admit --history j-alpha-scope", self.run_ros("today", json_out=False, lang="zh-CN")[1])
        self.assertFalse(self.boundary().snapshot.judgments["j-alpha-scope"].historical, "listed, never changed for her")
        self.ros("admit", "--history", "j-alpha-scope", answer="y")
        self.assertEqual(self.ros("today")["replaced_still_live"], [])

    def test_a_judgment_changed_in_part_stays_current(self) -> None:
        self.add_alpha_judgment()
        candidate = self.propose_draft(self.changing("j-alpha-scope · 一处 · 只改数据范围"))
        _, _, err = self.run_ros("admit", candidate, answer="y", lang="zh-CN")
        self.assertIn("Do not extend the benchmark", err)
        self.assertEqual(self.ros("today")["replaced_still_live"], [])

    def test_the_words_an_agent_relays_are_kept_and_shown_but_confirm_nothing(self) -> None:
        candidate = self.propose_draft(self.DRAFT)
        self.ros("admit", candidate, "--said", "先问审稿人")
        self.assertIn("j-beta-next", self.ros("today")["relayed_unconfirmed"], "words do not confirm")
        self.assertNotIn("先问审稿人", (self.tmp / self.CARD).read_text(encoding="utf-8"), "kept in the ledger only")
        self.assertIn("--said", self.refusal("admit", "--confirm", "j-beta-next", "--said", "x", answer="y"))
        _, _, err = self.run_ros("admit", "--confirm", "j-beta-next", answer="y", lang="zh-CN")
        self.assertLess(err.index("先问审稿人"), err.index("j-beta-next？") if "j-beta-next？" in err else len(err))
        self.assertIn("Survey the reviewers first", err)
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], [])

    def test_words_are_refused_where_they_would_not_be_kept(self) -> None:
        candidate = self.propose_draft(self.DRAFT)
        self.edit_config(runtime_scope="public_starter")
        self.assertIn("--said", self.refusal("admit", candidate, "--said", "x"))

    def test_a_source_that_comes_back_takes_its_questions_back(self) -> None:
        path = "06_active_context/research-portfolio.md"
        text = PORTFOLIO.replace("- question: Does method A transfer under occlusion?\n", "")
        self.write(path, text)
        self.boundary()
        before = {i: s["status"] for i, s in self.boundary().states["issues"].items()}
        self.assertTrue(before)
        (self.tmp / path).write_bytes(text.encode("utf-8") + b"\xff")
        gone = self.boundary().states["issues"]
        waiting = [i for i in before if gone[i]["status"] == "waiting"]
        self.assertTrue(waiting, "the unreadable source turned the items into questions")
        self.write(path, text)
        result = self.boundary()
        self.assertEqual({i: result.states["issues"][i]["status"] for i in before}, before)
        self.assertFalse([q for q in self.ledger().asks().values() if q.get("state") == "asked"])
        count = len(self.ledger().records())
        self.boundary()
        self.assertEqual(len(self.ledger().records()), count, "a second look adds nothing")

    def test_a_question_deferred_while_its_source_was_gone_wakes_on_its_date(self) -> None:
        path = "06_active_context/research-portfolio.md"
        text = PORTFOLIO.replace("- question: Does method A transfer under occlusion?\n", "")
        self.write(path, text)
        self.boundary()
        (self.tmp / path).write_bytes(text.encode("utf-8") + b"\xff")
        self.boundary()
        ask, issue = next((a, q["issue_ids"][0]) for a, q in self.ledger().asks().items() if q["state"] == "asked"
                          and self.ledger().requirements()[q["issue_ids"][0]]["rule_id"] == "missing_question")
        self.ros("answer", ask[:12], "defer", "--until", "2026-09-25", answer="y")
        self.write(path, text)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting", "her date holds")
        self.assertEqual(self.boundary(date(2026, 9, 25)).states["issues"][issue]["status"], "open")

    LAYOUTS = {"plain": "# T\nEvidence\n", "blank lines at the end": "# T\nEvidence\n\n\n", "no last newline": "# T\nEvidence",
               "heading at the end": "# T\nEvidence\n\n## Judgments\n",
               "heading in the middle": "# T\nEvidence\n\n## Judgments\n\n## Next\nMore\n",
               "heading with text": "# T\nEvidence\n\n## Judgments\n\nSee below.\n## Next\nMore\n",
               "crlf": "# T\r\nEvidence\r\n\r\n## Judgments\r\n\r\n## Next\r\nMore\r\n"}

    def test_admitting_a_judgment_does_not_make_others_on_that_card_look_outdated(self) -> None:
        from researchos_adapters.writeback import _insert_into_card
        for name, body in self.LAYOUTS.items():
            with self.subTest(name):
                card = "01_knowledge/projects/t.md"
                (self.tmp / card).write_bytes(("---\ntitle: T\n---\n" + body).encode("utf-8"))
                versions = [self.boundary().snapshot.resolve(ref)[1] for ref in (card, card + "#T")]
                for number in range(3):
                    text = (self.tmp / card).read_bytes().decode("utf-8")
                    text = _insert_into_card(text, f"> [!judgment] j-t{number}\n> 结论：c{number}\n> 依据：alpha-project")
                    (self.tmp / card).write_bytes(text.encode("utf-8"))
                    os.utime(self.tmp / card, ns=(number + 1, number + 1))
                    snapshot = self.boundary().snapshot
                    self.assertIn(f"j-t{number}", snapshot.judgments)
                    self.assertEqual([snapshot.resolve(ref)[1] for ref in (card, card + "#T")], versions)
                (self.tmp / card).write_bytes(text.replace("Evidence", "Evidence v2").encode("utf-8"))
                self.assertNotEqual(self.boundary().snapshot.resolve(card)[1], versions[0], "an edit still counts")

    def test_a_pin_written_under_the_earlier_card_rule_stays_current(self) -> None:
        from researchos_adapters.markdown_repo import sha256_text
        block = "> [!judgment] j-own\n> 结论：own\n> 依据：01_knowledge/projects/beta.md\n"
        text = f"---\ntitle: T\nsensitivity: internal\n---\n# T\nEvidence\n\n## Judgments\n\n{block}"
        card = "01_knowledge/projects/t.md"
        self.write(card, text)
        old = sha256_text(strip_judgments(text))
        self.assertNotEqual(self.boundary().snapshot.resolve(card)[1], old)
        self.pinned_judgment("j-old-pin", f"{card}@{old[:8]}")
        self.assertFalse(self.basis_finding("j-old-pin"))
        self.write(card, text.replace("Evidence", "Evidence v2"))
        self.assertTrue(self.basis_finding("j-old-pin"))

    def test_an_item_cancelled_under_the_earlier_card_rule_stays_cancelled(self) -> None:
        from unittest import mock
        from researchos_kernel import rules
        block = "> [!judgment] j-own\n> 结论：own\n> 依据：01_knowledge/projects/beta.md\n"
        card = "01_knowledge/projects/t.md"
        self.write(card, f"---\ntitle: T\n---\n# T\nEvidence\n\n## Judgments\n\n{block}")
        self.pinned_judgment("j-stale", f"{card}@{'0' * 8}")
        with mock.patch.object(rules.Finding, "read_digest", property(lambda self: digest(self.earlier_read_set or self.read_set))):
            issue = next(i for i in self.open_rules(self.boundary())["basis_recheck"]
                         if self.ledger().requirements()[i]["binding"] == "judgment:j-stale")
        self.ros("decide", issue[:10], "cancel", "--reason", "settled", answer="y")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "cancelled")

    def test_a_write_that_was_undone_is_recorded_as_failed_and_the_card_is_whole(self) -> None:
        from unittest import mock
        from researchos_adapters.filesystem_staging import ArtifactStaging
        candidate, before = self.propose_draft(self.DRAFT), (self.tmp / self.CARD).read_bytes()
        real = ArtifactStaging._write_receipt

        def fail_committed(staging, receipt):
            if receipt["status"] == "committed":
                raise OSError("disk full")
            return real(staging, receipt)
        with mock.patch.object(ArtifactStaging, "_write_receipt", fail_committed):
            message = self.refusal("admit", candidate, answer="y")
        self.assertIn("undone", message)
        self.assertEqual((self.tmp / self.CARD).read_bytes(), before)
        last = [row["payload"] for row in self.ledger().trajectory() if row["kind"] == "attempt"][-1]
        self.assertEqual(last["status"], "failed")
        self.ros("admit", candidate, answer="y")  # nothing in the way of a second try
        self.assertIn("j-beta-next", (self.tmp / self.CARD).read_text(encoding="utf-8"))

    def test_recheck_never_writes_over_a_file_that_is_not_its_own_card(self) -> None:
        self.confirmed_judgment("j1", "01_knowledge/projects/alpha.md")
        card = self.tmp / self.CARD
        before = card.read_bytes()
        self.assertIn("beta.md", self.refusal("recheck", "--card", str(card)))
        self.assertEqual(card.read_bytes(), before)
        own = self.tmp / "review.md"
        for lang in ("zh-CN", "en", "zh-CN"):
            self.run_ros("recheck", "--card", str(own), lang=lang)  # its own card is made again

    # -- 12-23, second batch: her deferral, rule files, an agent's terminal, one id twice, a repaired rule ----
    RULES = "config/extensions/rules/"

    def rule_item(self, name: str, today: date = TODAY) -> tuple:
        """(issue, status) of the confirmation a rule file written without admission leaves; empty when none."""
        result = self.boundary(today)
        return next(((issue, result.states["issues"][issue]["status"]) for issue, row in result.requirements.items()
                     if row["binding"] == f"rule:{name}"), ("", ""))

    def test_a_changed_source_does_not_end_the_researchers_deferral(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        self.append_alpha("Evidence v2\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25", answer="y")
        self.append_alpha("Evidence v3\n")
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "deferred", "her date holds")
        count = len(self.ledger().records())
        self.boundary()
        self.assertEqual(len(self.ledger().records()), count, "a second look adds nothing")
        due = self.boundary(date(2026, 9, 25)).states["issues"][issue]
        self.assertEqual((due["status"], due["generation"]), ("open", 2), "on its date it is raised on the newer source")

    def put_off_judgment(self) -> tuple:
        """A judgment on its own card, its basis changed, put off to 2026-09-25. Returns (issue, card, text of the card)."""
        card = "01_knowledge/projects/gamma.md"
        self.write(card, "---\ntitle: Gamma\nid: gamma\nsensitivity: internal\n---\n\n# Gamma\n")
        self.confirmed_judgment("j1", self.ALPHA, card)
        self.append_alpha("Evidence v2\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25", answer="y")
        self.boundary()
        return issue, card, (self.tmp / card).read_text(encoding="utf-8")

    def test_a_card_that_goes_missing_and_comes_back_keeps_the_deferral(self) -> None:
        """Losing a whole card for a while is not a change of mind: the same judgment, on the same basis and card,
        comes back put off to the same date, as the researcher's own decision, with or without the cache."""
        issue, card, text = self.put_off_judgment()
        for look, cached in enumerate((True, False)):
            if not cached:
                self.ledger().cache_path.unlink()
            (self.tmp / card).unlink()
            for _ in range(look + 1):
                self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved", "gone: nothing is left to do")
            self.write(card, text)
            state = self.boundary().states["issues"][issue]
            self.assertEqual((state["status"], state["deferred_until"], state["generation"]), ("deferred", "2026-09-25", 1))
            self.assertIn(issue, [row["issue_id"] for row in self.ros("today")["completion"]["waiting"]], "still her own deferral")
            count = len(self.ledger().trajectory())
            self.boundary()
            self.assertEqual(len(self.ledger().trajectory()), count, "a second look adds nothing")
        due = self.ros("today", today=date(2026, 9, 25))["completion"]["unfinished"]
        self.assertIn(issue, [row["issue_id"] for row in due], "due on its date")

    def test_replacing_a_judgment_without_an_intermediate_scan_does_not_keep_its_date(self) -> None:
        issue, card, text = self.put_off_judgment()
        line = next(row for row in text.splitlines() if row.startswith("> 结论"))
        self.write(card, text.replace(line, line + " not"))
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open")

    def test_a_different_host_id_does_not_inherit_a_date_even_with_the_same_block(self) -> None:
        issue, card, text = self.put_off_judgment()
        self.write(card, text.replace("id: gamma", "id: delta"))
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open")

    def test_what_comes_back_different_or_late_does_not_inherit_the_deferral(self) -> None:
        issue, card, text = self.put_off_judgment()
        alpha, elsewhere = (self.tmp / self.ALPHA).read_text(encoding="utf-8"), "01_knowledge/projects/delta.md"
        saved = Path(tempfile.mkdtemp()) / "vault"
        self.addCleanup(shutil.rmtree, saved.parent)
        (self.tmp / card).unlink()
        self.boundary()
        shutil.copytree(self.tmp, saved)
        line = next(row for row in text.splitlines() if row.startswith("> 结论"))
        for name, files, day in (("another judgment under the same id", {card: text.replace(line, line + " not")}, TODAY),
                                 ("a changed basis", {card: text, self.ALPHA: alpha + "Evidence v3\n"}, TODAY),
                                 ("another card", {elsewhere: text}, TODAY),
                                 ("another card at the same path", {card: text.replace("id: gamma", "id: other")}, TODAY),
                                 ("after the date", {card: text}, date(2026, 9, 25))):
            with self.subTest(name):
                shutil.rmtree(self.tmp)
                shutil.copytree(saved, self.tmp)
                for path, content in files.items():
                    self.write(path, content)
                state = self.boundary(day).states["issues"][issue]
                self.assertEqual((state["status"], state["generation"]), ("open", 2))

    def test_a_question_asked_while_the_card_was_missing_gives_way_to_the_deferral(self) -> None:
        """When another judgment rests on the same basis, the absence is asked about; the return withdraws the question."""
        issue, card, text = self.put_off_judgment()
        block = text[text.index("> [!judgment]"):]
        self.write("01_knowledge/projects/twin.md", "# Twin\n\n" + block.replace("j1", "j2", 1))
        self.boundary()
        (self.tmp / card).unlink()
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "waiting")
        self.write(card, text)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "deferred")
        self.assertEqual([a["state"] for a in self.asks_for(issue)], ["asked", "withdrawn"])

    def test_a_deferral_from_before_identities_were_kept_is_raised_again(self) -> None:
        """An older cursor does not say what the item was about, so a card missing at the upgrade is not guessed at."""
        issue, card, text = self.put_off_judgment()
        ledger = self.ledger().read_ledger()
        ledger["observation_cursors"][CURSOR_KEY].pop("seen")
        self.ledger()._write_ledger(ledger)
        (self.tmp / card).unlink()
        self.boundary()
        self.write(card, text)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "open")

    def test_a_deferred_item_still_closes_when_its_check_holds(self) -> None:
        self.confirmed_judgment("j1", self.ALPHA)
        before = (self.tmp / self.ALPHA).read_text(encoding="utf-8")
        self.append_alpha("Evidence v2\n")
        issue = self.open_rules(self.boundary())["basis_recheck"][0]
        self.ros("decide", issue[:10], "defer", "--until", "2026-09-25", answer="y")
        self.write(self.ALPHA, before)
        self.assertEqual(self.boundary().states["issues"][issue]["status"], "resolved")

    def test_a_rule_file_changed_by_hand_waits_for_the_researcher(self) -> None:
        name, path = "status-verify.json", self.tmp / self.RULES / "status-verify.json"
        self.ros("today")
        self.assertEqual(self.rule_item(name), ("", ""), "the files found first are the starting point")
        original = path.read_text(encoding="utf-8")
        off = json.dumps(dict(json.loads(original), enabled=False))
        self.write(self.RULES + name, off)
        issue, status = self.rule_item(name)
        self.assertEqual(status, "open", "switching a rule off by hand is not silent")
        self.assertIn(issue, [row["issue_id"] for row in self.ros("today")["completion"]["unfinished"]])
        count = len(self.ledger().records())
        self.boundary()
        self.assertEqual(len(self.ledger().records()), count, "one item, not one per run")
        self.run_ros("decide", issue[:10], "confirm", expect=1)
        self.assertEqual(self.rule_item(name)[1], "open", "a relay does not confirm it")
        self.write(self.RULES + name, original)
        self.assertEqual(self.rule_item(name)[1], "resolved", "put back: nothing left to confirm")
        self.write(self.RULES + name, off)
        self.assertEqual(self.rule_item(name)[1], "open", "the same change again is asked again")
        self.ros("decide", issue[:10], "confirm", answer="y")
        self.assertEqual(self.rule_item(name)[1], "resolved")
        self.write(self.RULES + name, original)
        self.assertEqual(self.rule_item(name)[1], "open", "now the version she confirmed is the one that counts")

    def test_a_rule_file_added_or_removed_by_hand_is_seen_even_without_the_cache(self) -> None:
        self.ros("today")
        self.ledger().cache_path.unlink()
        self.write(self.RULES + "verify-strict.json", json.dumps(dict(self.status_descriptor(), id="verify_strict")))
        (self.tmp / self.RULES / "deadline-warning.json").unlink()
        self.assertEqual(self.rule_item("verify-strict.json")[1], "open")
        self.assertEqual(self.rule_item("deadline-warning.json")[1], "open")

    def test_a_confirmed_rule_file_is_the_one_she_was_shown(self) -> None:
        self.ros("today")
        self.write(self.RULES + "status-verify.json", json.dumps(dict(self.status_descriptor(), enabled=False)))
        issue, _ = self.rule_item("status-verify.json")
        self.during(lambda: self.write(self.RULES + "status-verify.json", json.dumps(dict(self.status_descriptor(), summary_en="other"))),
                    "decide", issue[:10], "confirm", expect=SystemExit)
        self.assertEqual(self.rule_item("status-verify.json")[1], "open")

    def test_an_admitted_or_rolled_back_rule_revision_asks_nothing_more(self) -> None:
        session = self.ros("today")["session_id"]
        candidate = self.ros("propose", "rule", "--file", self.revision_file(
            dict(self.status_descriptor(), version="1.1.0"), session))["candidates"][0]
        done = self.ros("admit", candidate, answer="y")
        self.assertEqual(self.rule_item("status-verify.json"), ("", ""))
        self.ros("admit", "--rollback", done["transaction_id"], answer="y")
        self.assertEqual(self.status_descriptor()["version"], "1.0.0")
        self.assertEqual(self.rule_item("status-verify.json"), ("", ""))

    def test_a_terminal_an_agent_opened_is_not_the_researchers(self) -> None:
        from unittest import mock
        candidate = self.propose_draft(self.DRAFT)
        issue = self.open_rules(self.boundary())["missing_question"][0]
        for marker, client in (("CLAUDECODE", "claude_code"), ("CODEX_THREAD_ID", "codex"), ("GEMINI_CLI", "gemini_cli")):
            with self.subTest(marker), mock.patch.dict(os.environ, {marker: "1"}):
                _, out, err = self.run_ros("decide", issue[:10], "cancel", "--reason", "x", answer="y", expect=1)
                self.assertFalse(json.loads(out)["applied"])
                self.assertIn(marker, err, "it says why this terminal does not count")
                decision = [r["payload"] for r in self.ledger().trajectory() if r.get("kind") == "decision"][-1]
                self.assertEqual((decision["permission_state"], decision["detail"]["decision_evidence"]),
                                 ("invoker_asserted", f"channel:tty,{client}"))
                saved = sys.stdin, sys.stderr
                sys.stdin, sys.stderr = Terminal("y\n"), Terminal()
                try:
                    self.assertFalse(context_pack.terminal_confirms("x.md", "sensitive", "", "en"))
                finally:
                    sys.stdin, sys.stderr = saved
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            self.assertTrue(self.ros("admit", candidate, answer="y")["relayed"])

    def test_two_admissions_answered_at_once_cannot_write_one_id_twice(self) -> None:
        first = self.propose_draft(self.DRAFT)
        second = self.propose_draft(self.DRAFT, target=self.ALPHA)
        message = self.during(lambda: self.ros("admit", first, answer="y"), "admit", second, expect=SystemExit)[0]
        self.assertIn("already exists", message)
        self.assertNotIn("j-beta-next", (self.tmp / self.ALPHA).read_text(encoding="utf-8"))
        self.assertFalse([p for p in self.boundary().problems if "duplicate judgment id" in p])

    def test_a_repaired_rule_file_closes_its_coverage_item(self) -> None:
        path = self.tmp / self.RULES / "deadline-warning.json"
        original = path.read_text(encoding="utf-8")

        def status() -> str:
            result = self.boundary()
            return next(result.states["issues"][i]["status"] for i, row in result.requirements.items()
                        if row["binding"] == "coverage:descriptor:deadline-warning.json")
        self.boundary()
        self.write(self.RULES + path.name, "{ broken")
        self.assertEqual(status(), "open")
        from researchos_kernel.rules import CONTRACT_RELATIVE
        contract = (self.tmp / CONTRACT_RELATIVE).read_text(encoding="utf-8")
        self.write(CONTRACT_RELATIVE, "{ broken")
        self.assertEqual(status(), "open", "without the contract no rule file has been read")
        self.write(CONTRACT_RELATIVE, contract)
        self.write(self.RULES + path.name, original)
        self.assertEqual(status(), "resolved")
        self.write(self.RULES + path.name, "{ broken")
        self.assertEqual(status(), "open", "broken again the same way, it is raised again")

    # -- a premise counts only once the researcher accepted it (12-30) -----------------------------
    def chain(self) -> None:
        """j-one is only relayed; j-two rests on it and j-three on j-two, both accepted at her terminal."""
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n")
        for jid, basis, hers in (("j-one", self.ALPHA, {}), ("j-two", "judgment:j-one", {"answer": "y"}), ("j-three", "judgment:j-two", {"answer": "y"})):
            candidate = self.propose_draft(f"> [!judgment] {jid}\n> 结论：Say {jid}\n> 依据：{basis}\n> 承诺：alpha\n", target=self.NOTES)
            self.ros("admit", candidate, **hers)

    def premise_marks(self) -> dict:
        return {j["id"]: j["premise"] for j in self.ros("state", "alpha")["J"]}

    def test_a_relayed_premise_is_not_hers_directly_or_through_another_judgment(self) -> None:
        from researchos_kernel import rules as rule_table
        self.label_internal(self.ALPHA)
        self.chain()
        result = self.boundary()
        rule = rule_table.load_rules(self.tmp, "private", ROOT)[0]["basis_recheck"]
        check = lambda jid: rule_table.check(result.snapshot, self.config(), rule, f"judgment:{jid}", result.states, TODAY)[0]
        self.assertEqual({jid: check(jid) for jid in ("j-one", "j-two", "j-three")}, {"j-one": "met", "j-two": "unknown", "j-three": "unknown"})
        self.assertEqual(self.premise_marks(), {"j-one": False, "j-two": True, "j-three": True}, "直接、间接都不算成立")
        tag = ros.t("zh-CN", "context.premise")
        for target in (self.NOTES, "commitment:alpha"):
            self.assertEqual([tag in self.above(target, jid) for jid in ("j-one", "j-two", "j-three")], [False, True, True], target)
        self.assertEqual(self.open_rules(self.boundary()).get("basis_recheck", []), [], "today 已有一行提醒确认前提，下游不另开待办")
        self.assertEqual(self.ros("today")["relayed_unconfirmed"], ["j-one"])
        draft = "> [!judgment] j-four\n> 结论：Next\n> 依据：judgment:j-one\n> 承诺：alpha\n"
        self.write("draft.md", draft)
        said = json.loads(self.run_ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.NOTES, lang="zh-CN")[1])["premises"]
        self.assertIn("j-one 由代理转述", next(iter(said.values())), "写入之前就说清是哪一种未定")

    def test_her_confirmation_of_a_relayed_premise_still_leaves_the_version_to_check(self) -> None:
        self.label_internal(self.ALPHA)
        self.chain()
        self.ros("admit", "--confirm", "j-one", answer="y")
        row = {j["id"]: j for j in self.ros("state", "alpha")["J"]}
        self.assertTrue(row["j-two"]["stale"], "确认改写了前提那一块：下游所记的版本要她重新核")
        self.assertTrue(row["j-three"]["premise"])
        for jid in ("j-two", "j-three"):
            self.ros("admit", "--reconfirm", jid, answer="y")
        self.assertEqual(self.premise_marks(), {"j-one": False, "j-two": False, "j-three": False})
        self.assertFalse(self.open_rules(self.boundary()).get("basis_recheck"))
        self.append_alpha()
        self.assertEqual(self.premise_marks(), {"j-one": False, "j-two": True, "j-three": True}, "确认过的前提，依据变了照样待核")

    def test_a_relayed_premise_does_not_hide_another_reason_a_judgment_is_open(self) -> None:
        self.label_internal(self.ALPHA)
        self.chain()
        pin = lambda jid: self.boundary().snapshot.judgments[jid].block_hash[:8]
        self.write("01_knowledge/papers/other.md", "---\ntitle: Other\nsensitivity: internal\n---\n# Other\n\n> [!judgment] j-never\n> 结论：Never accepted\n"
                   f"> 依据：{self.ALPHA}\n> 承诺：alpha\n")
        text = (self.tmp / "01_knowledge/papers/other.md").read_text(encoding="utf-8")
        self.write("01_knowledge/papers/other.md", text + f"\n> [!judgment] j-both\n> 结论：Rests on both\n> 依据：judgment:j-one@{pin('j-one')} · judgment:j-never@{pin('j-never')}\n> 承诺：alpha\n")
        self.ros("admit", "--confirm", "j-both", answer="y")
        found = [f for f in self.boundary().findings.values() if f.binding_key == "judgment:j-both" and f.rule_id == "basis_recheck"]
        self.assertTrue(found and any("j-never" in d for d in found[0].details), "从未接受的前提照旧提出")

    def test_a_mechanical_repin_keeps_her_own_admission_hers(self) -> None:
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n")
        draft = f"> [!judgment] j-hers\n> 结论：Hers\n> 依据：{self.ALPHA}\n> 承诺：alpha\n"
        self.ros("admit", self.propose_draft(draft, target=self.NOTES), answer="y")
        old = self.boundary().snapshot.judgments["j-hers"].block_hash
        self.ledger().effect("attempt-pin", [{"object_id": "j-hers", "content_id": "f" * 64, "from_content_id": old,
                                              "change": "judgment_repinned", "path": self.NOTES}], detail={"how": "repin", "transaction_id": ""})
        self.assertIn("f" * 64, self.boundary().states["own_admitted_judgments"]["j-hers"])

    # -- ros state keeps the conditions a judgment holds under (12-30) ------------------------------
    def test_state_gives_the_conditions_of_each_judgment_in_text_and_json(self) -> None:
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n> [!judgment] j-when\n> 结论：Use split A\n"
                   "> 适用条件：only below 30% occlusion\n> 承诺：alpha\n\n> [!judgment] j-bare\n> 结论：No condition written\n> 承诺：alpha\n")
        self.assertEqual({j["id"]: j["conditions"] for j in self.ros("state", "alpha")["J"]}, {"j-when": "only below 30% occlusion", "j-bare": ""})
        for lang, label in (("zh-CN", "适用条件：only below"), ("en", "Conditions: only below")):
            text = self.run_ros("state", "alpha", json_out=False, lang=lang)[1]
            self.assertEqual(text.count(label), 1, "没写条件的不补一行")
            self.assertLess(text.index("Use split A"), text.index(label))
            self.assertLess(text.index(label), text.index("No condition written"))

    def test_the_conditions_in_state_follow_the_same_permissions(self) -> None:
        secret = "01_knowledge/papers/hidden-host.md"
        self.write(secret, "---\ntitle: Hidden host title\nsensitivity: private\n---\n# Hidden host title\n\n> [!judgment] j-hidden\n> 结论：Hidden conclusion\n"
                   "> 适用条件：HIDDEN_CONDITION\n> 承诺：alpha\n")
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n> [!judgment] j-when\n> 结论：Follows j-hidden for now\n"
                   f"> 适用条件：while j-hidden in {secret} stands\n> 承诺：alpha\n")
        for lang in ("zh-CN", "en"):
            for json_out in (True, False):
                shown = self.run_ros("state", "alpha", json_out=json_out, lang=lang)[1]
                for word in ("HIDDEN_CONDITION", "j-hidden", "hidden-host", "Hidden"):
                    self.assertNotIn(word, shown)
                self.assertIn(" stands", shown, "可见的条件留着，只去掉受限的名字")

    # -- a whole card points to its commitment's other judgments (12-30) ----------------------------
    def composite(self, label: str = "internal") -> None:
        """alpha's card, and judgments that belong to the commitment but are written elsewhere: three in the portfolio
        (confirmed, never confirmed, history), one on a private card, one on alpha's card itself."""
        self.label_internal(self.ALPHA)
        block = "\n> [!judgment] {}\n> 结论：{}\n{}> 承诺：alpha\n"
        text = (self.tmp / self.ALPHA).read_text(encoding="utf-8")
        self.write(self.ALPHA, text + "\n## Split\nSplit text\n" + block.format("j-here", "On this card", ""))
        self.write(self.PORTFOLIO_FILE, PORTFOLIO.replace("title: Portfolio\n", f"title: Portfolio\nsensitivity: {label}\ncontext_fields: title, question\n") + block.format("j-comp", "COMPOSITE_ONE", "")
                   + block.format("j-wait", "COMPOSITE_TWO", "") + block.format("j-past", "COMPOSITE_THREE", ""))
        self.write("01_knowledge/papers/secret.md", "---\ntitle: Secret\nsensitivity: private\n---\n# Secret\n" + block.format("j-secret", "SECRET_CONCLUSION", ""))
        self.ros("admit", "--confirm", "j-comp", answer="y")
        self.ros("admit", "--history", "j-past", answer="y")

    def pointer(self, target: str, lang: str = "zh-CN") -> list:
        pack = json.loads(self.run_ros("context", target, lang=lang)[1])["pack"]
        return [line for line in pack.splitlines() if "ros context commitment:" in line]

    def test_a_whole_card_points_to_the_other_judgments_of_its_commitment(self) -> None:
        self.composite()
        self.assertEqual(self.pointer(self.ALPHA), [ros.t("zh-CN", "context.elsewhere", id="alpha", n=3, own=1, waiting=1, history=1).strip()])
        self.assertIn("confirmed 1, awaiting confirmation 1, history only 1", self.pointer(self.ALPHA, "en")[0])
        data = self.ros("context", self.ALPHA)
        for word in ("COMPOSITE", "SECRET", "j-comp", "j-wait", "j-past", "j-secret"):
            self.assertNotIn(word, data["pack"], "只指路，不带出内容，也不提受限的那条")
        self.assertEqual(data["delivered"], [self.ALPHA], "回执里的来源不增加")
        self.assertEqual(data["pack"].count("[!judgment] j-here"), 1)
        pack = self.ros("context", "commitment:alpha")["pack"]
        for name in ("j-comp", "j-wait", "j-past"):
            self.assertEqual(pack.count(f"[!judgment] {name}"), 1, "指到的地方真的取得到")
        self.assertIn(ros.t("zh-CN", "context.historical"), self.above("commitment:alpha", "j-past"))
        self.assertEqual(self.above("commitment:alpha", "j-wait")[0], f"[{context_pack.MARKS['zh']['none']}]")
        self.assertFalse(self.pointer("commitment:alpha"), "承诺自己已带全，不再指回自己")

    def test_a_judgment_is_printed_once_and_still_counts_as_delivered(self) -> None:
        """Its card is in the pack already: the block is not repeated, its status stays above it, and an answer may
        still rest on it. One whose card is not in the pack is printed by itself."""
        self.composite()
        self.append_alpha("Evidence v2\n")
        data = self.ros("context", "commitment:alpha")
        self.assertEqual({name: data["pack"].count(f"[!judgment] {name}") for name in ("j-here", "j-comp", "j-wait")}, {"j-here": 1, "j-comp": 1, "j-wait": 1})
        self.assertEqual(self.above("commitment:alpha", "j-here"), self.above(self.ALPHA, "j-here"))
        self.assertTrue(self.above("commitment:alpha", "j-here")[0].startswith("["), "the status is not lost with the copy")
        self.assertIn("judgment:j-here", data["delivered"])
        self.write("answer.md", "> [!judgment] j-objection\n> 结论：不成立\n> 依据：judgment:j-here\n> 改了：j-here · 一处 · 小文：只有一个样本\n")
        self.ros("today")
        for yes in ("n", "y"):
            run = json.loads(self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", answer=yes)[1])
            packet = Path(run["packet"]).read_text(encoding="utf-8")
            self.assertEqual(packet.count("[!judgment] j-here"), int(yes == "y"))
            card = (self.tmp / self.ALPHA).read_bytes()
            result = json.loads(self.run_ros("collect", run["run_id"], "--file", str(self.tmp / "answer.md"), expect=int(yes == "n"))[1])
            self.assertEqual(len(result["candidates"]), int(yes == "y"), "what was not sent cannot be a basis")
            self.assertEqual((self.tmp / self.ALPHA).read_bytes(), card)
        stored = self.ledger().candidates()[result["candidates"][0]]["payload"]["judgment"]
        self.assertIn("小文", stored["fields"]["changes"], "who objects is kept")

    def test_a_sensitive_card_is_asked_about_once_with_its_judgments(self) -> None:
        self.composite()
        self.relabel(self.ALPHA, "sensitive")
        self.assertNotIn("j-here", self.ros("context", "commitment:alpha")["pack"])
        _, out, asked = self.run_ros("context", "commitment:alpha", answer="y")
        self.assertEqual(json.loads(out)["pack"].count("[!judgment] j-here"), 1)
        self.assertEqual(asked.count("[y/N]"), 1)

    def test_close_says_what_an_undecided_candidate_is_unless_a_source_is_restricted(self) -> None:
        self.composite()
        self.ros("today")
        private = "01_knowledge/papers/secret.md"
        for name, basis in (("j-open", self.ALPHA), ("j-hidden", private)):
            self.write("draft.md", f"> [!judgment] {name}\n> 结论：CLAIM_{name[2:].upper()} {'x' * 200}\n> 依据：{basis}\n")
            self.ros("propose", "judgment", "--file", str(self.tmp / "draft.md"), "--target", self.ALPHA, answer="y")
        saved = Path(tempfile.mkdtemp()) / "vault"
        self.addCleanup(shutil.rmtree, saved.parent)
        shutil.copytree(self.tmp, saved)
        for wide in (True, False):
            shutil.rmtree(self.tmp)
            shutil.copytree(saved, self.tmp)
            text = self.run_ros("close", json_out=False, answer="y" if wide else None)[1]
            self.assertIn("j-open", text)
            self.assertIn("CLAIM_OPEN", text)
            self.assertNotIn("x" * 130, text, "one line, not the whole draft")
            for word in ("j-hidden", "CLAIM_HIDDEN"):
                (self.assertIn if wide else self.assertNotIn)(word, text)
            self.assertEqual(len(re.findall(r"· \S+ c-[0-9a-f]{8}", text)), 2, "the hidden one is still counted and can be decided by its id")

    def test_a_section_brings_no_pointer_and_an_outline_does(self) -> None:
        self.composite()
        self.assertEqual(self.pointer(self.ALPHA + "#Split"), [])
        self.edit_config(context={"max_chars": 300})
        self.write(self.ALPHA, (self.tmp / self.ALPHA).read_text(encoding="utf-8") + "\n## Long\n" + "x" * 400 + "\n")
        self.assertEqual(len(self.pointer(self.ALPHA)), 1, "太长的卡只给提纲，仍指路")

    def test_a_card_says_nothing_of_judgments_this_reader_may_not_have(self) -> None:
        self.composite("private")
        data = self.ros("context", self.ALPHA)
        self.assertNotIn("ros context commitment:", data["pack"])
        for lang in ("zh-CN", "en"):
            for target in (self.ALPHA, "commitment:alpha"):
                out = self.run_ros("context", target, lang=lang)[1]
                for word in ("COMPOSITE", "SECRET", "j-comp", "j-wait", "j-past", "j-secret"):
                    self.assertNotIn(word, out)

    def test_a_copy_packet_counts_only_what_it_may_take_along(self) -> None:
        self.composite()
        self.relabel(self.ALPHA, "public")
        self.confirm_access(self.ALPHA)
        ctx = ros.Context(self.tmp, TODAY, "zh-CN")
        make = lambda: context_pack.build_context_pack(ctx.boundary(), ctx.ledger, ctx.root, ctx.config, ctx.runtime_scope, self.ALPHA, service="",
                                                       service_source="none", surface="test", delivery="test", destination="copy_packet")["pack"]
        self.assertNotIn("ros context commitment:", make(), "没人答应带 internal 出去，就不数 internal 的判断")


class InterruptedRollbackTest(RosKernelTest):
    """R2: the process ends between a restored file, its receipt and the ledger rows; the same command finishes it."""

    for _name in dir(RosKernelTest):  # borrow the fixtures and helpers only
        if _name.startswith("test_"):
            locals()[_name] = None

    RULE = "config/extensions/rules/status-verify.json"

    def rows(self, transaction: str) -> tuple:
        """(rollback effects, checks of them) recorded for ``transaction``."""
        rows = self.ledger().trajectory()
        ids = {r["id"] for r in rows if r["kind"] == "effect" and r["payload"]["detail"].get("transaction_id") == transaction
               and any(c["change"] == "writeback_rolled_back" for c in r["payload"]["changes"])}
        return len(ids), sum(1 for r in rows if r["kind"] == "check" and ids & set(r["payload"]["supports_effect_ids"]))

    def receipt_status(self, transaction: str) -> str:
        path = self.tmp / "06_active_context/work_state/.artifact-rollbacks" / transaction / "receipt.json"
        return json.loads(path.read_text(encoding="utf-8"))["status"]

    def stopped(self, transaction: str, where: str, answer: str | None = None) -> None:
        """Run the rollback and end the process at ``where``."""
        from unittest import mock
        from researchos_adapters import filesystem_staging as owner
        real_json, real_attempt = owner.atomic_write_json, Ledger.attempt

        def receipt(path, value, **kwargs):
            if value.get("status") == "rolled_back":
                raise KeyboardInterrupt
            return real_json(path, value, **kwargs)

        def attempt(ledger, decision_id, status, *args, **kwargs):
            if status == "applied":
                raise KeyboardInterrupt
            return real_attempt(ledger, decision_id, status, *args, **kwargs)
        patches = {"before the receipt": mock.patch.object(owner, "atomic_write_json", receipt),
                   "before the ledger": mock.patch.object(Ledger, "attempt", attempt),
                   "before the effect": mock.patch.object(Ledger, "effect", side_effect=KeyboardInterrupt),
                   "before the rule": mock.patch.object(Ledger, "accept_rule_file", side_effect=KeyboardInterrupt),
                   "before the check": mock.patch.object(Ledger, "check", side_effect=KeyboardInterrupt)}
        with patches[where], self.assertRaises(KeyboardInterrupt):
            self.ros("admit", "--rollback", transaction, answer=answer)

    def admit_into(self, name: str) -> tuple:
        """(candidate, transaction, the card before) of a relayed admission into a new card."""
        self.CARD = f"01_knowledge/projects/{name}.md"
        self.write(self.CARD, "---\ntitle: Beta\n---\n# Beta\n")
        self.DRAFT = RosKernelTest.DRAFT.replace("j-beta-next", f"j-{name}")
        before, candidate = (self.tmp / self.CARD).read_bytes(), self.propose_beta()
        return candidate, self.ros("admit", candidate)["transaction_id"], before

    def test_a_stopped_rollback_is_finished_once_by_the_same_command(self) -> None:
        for number, where in enumerate(("before the receipt", "before the ledger", "before the effect", "before the check")):
            with self.subTest(where):
                candidate, done, before = self.admit_into(f"stopped-{number}")
                self.stopped(done, where)
                self.assertEqual((self.tmp / self.CARD).read_bytes(), before)
                self.assertEqual(self.receipt_status(done), "committed" if where == "before the receipt" else "rolled_back")
                self.boundary()  # other work goes on in between
                self.ros("admit", "--rollback", done)
                self.assertEqual((self.rows(done), (self.tmp / self.CARD).read_bytes()), ((1, 1), before))
                self.assertEqual(self.ledger().candidates()[candidate]["payload"]["admission_state"]["mutation_state"], "rolled_back")
                self.assertNotIn(f"j-stopped-{number}", self.ledger().derive_states()["admitted_judgments"])
                self.assertIn("rollback refused: filesystem_rollback_invalid", self.refusal("admit", "--rollback", done), "done is done")
                self.assertEqual(self.rows(done), (1, 1))

    def test_a_later_edit_or_a_hand_restored_file_is_never_booked_as_the_rollback(self) -> None:
        for number, where in enumerate(("before the receipt", "before the ledger", "")):
            with self.subTest(where or "restored by hand"):
                _, done, before = self.admit_into(f"later-{number}")
                if where:
                    self.stopped(done, where)
                now = before + b"later words\n" * bool(where)
                (self.tmp / self.CARD).write_bytes(now)
                self.assertIn("filesystem_rollback_conflict", self.refusal("admit", "--rollback", done))
                self.assertEqual(((self.tmp / self.CARD).read_bytes(), self.rows(done)), (now, (0, 0)))

    def test_a_receipt_of_another_transaction_is_never_rolled_back_or_booked(self) -> None:
        folder = self.tmp / "06_active_context/work_state/.artifact-rollbacks"
        for number, where in enumerate(("", "before the ledger")):  # A as admitted, and A restored but not booked yet
            with self.subTest(where or "committed"):
                first, a, _ = self.admit_into(f"copied-a-{number}")
                card_a = self.tmp / self.CARD
                second, b, before_b = self.admit_into(f"copied-b-{number}")
                card_b, stored = self.tmp / self.CARD, folder / b / "receipt.json"
                if where:
                    self.stopped(a, where)
                own, foreign = stored.read_bytes(), (folder / a / "receipt.json").read_bytes()
                stored.write_bytes(foreign)
                now = card_a.read_bytes(), card_b.read_bytes()
                self.assertIn("rollback refused: filesystem_rollback_invalid", self.refusal("admit", "--rollback", b, answer="y"))
                self.assertEqual((card_a.read_bytes(), card_b.read_bytes()), now)
                self.assertEqual(((folder / a / "receipt.json").read_bytes(), stored.read_bytes()), (foreign, foreign))
                self.assertEqual((self.rows(a), self.rows(b)), ((0, 0), (0, 0)))
                candidates = self.ledger().candidates()
                self.assertEqual({candidates[c]["payload"]["admission_state"]["mutation_state"] for c in (first, second)}, {"applied"})
                stored.write_bytes(own)  # with its own receipt back, B is undone as usual
                self.ros("admit", "--rollback", b, answer="y")
                self.assertEqual((card_b.read_bytes(), self.rows(b), self.rows(a)), (before_b, (1, 1), (0, 0)))

    def revised(self) -> tuple:
        """(transaction, digest of the rule file before) of a revision she admitted."""
        session, before = self.ros("today")["session_id"], hashlib.sha256((self.tmp / self.RULE).read_bytes()).hexdigest()
        revision = self.revision_file(dict(self.status_descriptor(), version="1.1.0"), session)
        candidate = self.ros("propose", "rule", "--file", revision)["candidates"][0]
        return self.ros("admit", candidate, answer="y")["transaction_id"], before

    def accepted_rule(self) -> str:
        return self.ledger().read_cursor()["rule_files"]["status-verify.json"]

    def rule_status(self) -> str:
        self.boundary()
        issue = next((i for i, r in self.ledger().requirements().items() if r["binding"] == "rule:status-verify.json"), "")
        return self.ledger().derive_states()["issues"].get(issue, {}).get("status", "")

    def edit_rule(self) -> None:
        self.write(self.RULE, json.dumps(dict(self.status_descriptor(), summary_en="edited by hand")))

    def test_a_stopped_rule_rollback_gives_back_the_accepted_version_and_closes_its_question(self) -> None:
        for where in ("before the receipt", "before the ledger", "before the rule", "before the check"):
            with self.subTest(where):
                done, before = self.revised()
                self.stopped(done, where, answer="y")
                if where != "before the check":
                    self.assertEqual(self.rule_status(), "open", "the restored file is not the accepted version yet")
                self.ros("admit", "--rollback", done, answer="y")
                self.assertEqual((self.accepted_rule(), self.rows(done)), (before, (1, 1)))
                self.assertIn(self.rule_status(), ("", "resolved"))

    def test_a_rule_edited_while_the_rollback_was_not_booked_is_not_accepted_with_it(self) -> None:
        done, _ = self.revised()
        self.stopped(done, "before the ledger", answer="y")
        self.edit_rule()
        accepted, text = self.accepted_rule(), (self.tmp / self.RULE).read_text(encoding="utf-8")
        self.assertIn("filesystem_rollback_conflict", self.refusal("admit", "--rollback", done, answer="y"))
        self.assertEqual((self.accepted_rule(), (self.tmp / self.RULE).read_text(encoding="utf-8")), (accepted, text))
        self.assertEqual(self.rule_status(), "open")

    def test_a_rule_edited_right_after_the_restore_still_needs_her_confirmation(self) -> None:
        from unittest import mock
        done, before = self.revised()
        real = ros.rollback_artifact_mutation

        def edited(**kwargs):
            result = real(**kwargs)
            self.edit_rule()
            return result
        with mock.patch.object(ros, "rollback_artifact_mutation", edited):
            self.ros("admit", "--rollback", done, answer="y")
        self.assertEqual((self.accepted_rule(), self.rule_status()), (before, "open"))

    def test_an_undo_whose_receipt_could_not_be_written_is_journaled_and_finished_later(self) -> None:
        from unittest import mock
        from researchos_adapters import filesystem_staging as owner
        real, before = owner.atomic_write_json, (self.tmp / self.CARD).read_bytes()

        def failing(path, value, **kwargs):
            if value.get("status") == "rolled_back":
                raise OSError("disk full")
            return real(path, value, **kwargs)
        candidate = self.propose_beta()
        with mock.patch.object(owner, "atomic_write_json", failing), mock.patch.object(Ledger, "effect", side_effect=OSError("disk full")):
            said = self.refusal("admit", candidate)
        transaction = re.search(r"--rollback (\S+)", said).group(1)
        self.ros("admit", "--rollback", transaction, answer="y")
        self.assertEqual((self.rows(transaction), (self.tmp / self.CARD).read_bytes()), ((1, 1), before))


class ReaderBoundaryTest(RosKernelTest):
    """R1.5 A-C (12-28): what an agent or a pipe is shown, where material may go, and access opened by hand.
    Everything here is made up. ``answer`` is the researcher's own terminal; without it the reader is a pipe or an agent."""

    for _name in dir(RosKernelTest):  # borrow the fixtures and helpers only
        if _name.startswith("test_"):
            locals()[_name] = None

    CARD, NOTES = "01_knowledge/papers/quiet-orchard.md", "01_knowledge/papers/notes.md"
    ALPHA, PORT = "01_knowledge/projects/alpha.md", "06_active_context/research-portfolio.md"
    SECRETS = ("Quiet Orchard", "quiet-orchard", "j-orchard", "ORCHARD_CONCLUSION", "ORCHARD_BODY", "ORCHARD_LATER")

    def orchard(self, label: str = "private", body: str = "ORCHARD_BODY", extra: str = "", path: str = "") -> None:
        self.write(path or self.CARD, f"---\ntitle: Quiet Orchard\nsensitivity: {label}\n{extra}---\n# Quiet Orchard\n{body}\n\n"
                   f"> [!judgment] j-orchard\n> 结论：ORCHARD_CONCLUSION\n> 依据：{self.ALPHA}@{self.pin(self.ALPHA)}\n> 承诺：alpha\n")

    def pin(self, ref: str) -> str:
        return build_snapshot(self.tmp, self.config())[0].resolve(ref)[1][:8]

    def on_orchard(self, jid: str = "j-visible") -> None:
        """A visible judgment that rests on the restricted card, confirmed by the researcher."""
        self.write(self.NOTES, f"---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n> [!judgment] {jid}\n> 结论：Visible conclusion\n"
                               f"> 依据：{self.CARD}@{self.pin(self.CARD)}\n> 承诺：alpha\n")
        self.ros("admit", "--confirm", jid, answer="y")

    def hidden(self, *argv: str, secrets=None, **kw) -> str:
        """Run once per language and form, each from the same records; none of the secrets may come out. Returns the last text."""
        records = [self.tmp / self.config()["runtime_dir"], (self.tmp / self.config()["requirement_ledger"]).parent]
        before = {path: path.read_bytes() for folder in records for path in folder.rglob("*") if path.is_file()}
        for lang in ("zh-CN", "en"):
            for json_out in (True, False):
                _, out, err = self.run_ros(*argv, lang=lang, json_out=json_out, **kw)
                for folder in records:
                    for path in folder.rglob("*"):
                        if path.is_file() and path not in before:
                            path.unlink()
                for path, raw in before.items():
                    path.write_bytes(raw)
                for secret in secrets or self.SECRETS:
                    self.assertNotIn(secret, out + err, (argv, lang, json_out))
        return out

    # A: the work views -----------------------------------------------------------------------
    def test_no_work_view_shows_a_restricted_card_and_none_loses_the_item(self) -> None:
        for label in ("private", "sensitive"):
            with self.subTest(label):
                self.orchard(label)
                self.on_orchard()
                self.write(self.ALPHA, f"---\ntitle: Alpha\nid: alpha-project\n---\n# Alpha\nEvidence for {label}\n")
                self.orchard(label, "ORCHARD_LATER")
                seen = {name: self.hidden(*argv) for name, argv in {
                    "today": ("today",), "for": ("today", "--for", "alpha"), "state": ("state", "alpha"), "cards": ("state", "--cards", "paper"),
                    "context": ("context", "commitment:alpha"), "notes": ("context", self.NOTES), "recheck": ("recheck", "--all")}.items()}
                self.ros("today")
                self.orchard(label, "ORCHARD_LATER again")
                self.hidden("close", "--all")
                self.assertIn("j-visible", seen["today"] + seen["recheck"], "看得见的那条判断还在")
                self.assertIn("[restricted]", seen["recheck"])
                hers = self.run_ros("recheck", "--all", json_out=False, answer="")[1]
                self.assertIn("ORCHARD_LATER", hers, "她自己的终端照旧看全")

    def test_the_number_of_open_items_is_the_same_for_an_agent_and_for_her(self) -> None:
        self.orchard()
        self.on_orchard()
        self.orchard("private", "ORCHARD_LATER")
        count = lambda view: (view["completion"]["unfinished"] and sorted(r["issue_id"] for r in view["completion"]["unfinished"]),
                              sorted(i["issue_id"] for g in view["today"] + view["decision"] for i in g["items"]))
        self.assertEqual(count(self.ros("today")), count(self.ros("today", answer="")))

    def test_a_recheck_card_written_by_an_agent_holds_no_restricted_words(self) -> None:
        self.orchard()
        self.on_orchard()
        self.orchard("private", "ORCHARD_LATER")
        card = self.tmp / "out.md"
        self.run_ros("recheck", "--card", str(card))
        text = card.read_text(encoding="utf-8")
        self.assertIn("j-visible", text)
        for secret in self.SECRETS:
            self.assertNotIn(secret, text)

    def test_words_from_when_a_card_was_restricted_stay_back_after_it_is_opened(self) -> None:
        self.orchard("private", "ORCHARD_BODY")
        self.on_orchard()
        self.ros("today")
        self.write(self.CARD, "---\ntitle: Open title\nsensitivity: internal\n---\n# Open title\nopen words\n")
        self.ros("today")
        self.confirm_access(self.CARD)
        self.ros("today")
        for argv in (("recheck", "--all"), ("today",), ("close", "--all")):
            self.hidden(*argv, secrets=("Quiet Orchard", "j-orchard", "ORCHARD_CONCLUSION", "ORCHARD_BODY"))
        self.assertIn("ORCHARD_BODY", self.run_ros("recheck", "--all", json_out=False, answer="")[1])

    def test_a_version_that_git_has_as_private_stays_back(self) -> None:
        """The ledger only ever saw the card open; the text the pin saw comes from a commit that was private."""
        def git(*argv):
            subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", *argv], check=True, capture_output=True)
        git("init", "-q")
        for label, body in (("private", "ORCHARD_BODY"), ("internal", "open words")):
            self.write(self.CARD, f"---\ntitle: Card\nsensitivity: {label}\n---\n# Card\n{body}\n")
            pin = self.pin(self.CARD) if label == "private" else pin
            git("add", "-A")
            git("commit", "-qm", "x")
        self.write(self.NOTES, f"---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n> [!judgment] j-visible\n> 结论：Visible\n> 依据：{self.CARD}@{pin}\n> 承诺：alpha\n")
        self.assertIn("j-visible", self.hidden("recheck", "--all", secrets=("ORCHARD_BODY",)))
        self.assertIn("ORCHARD_BODY", self.run_ros("recheck", "--all", json_out=False, answer="")[1])

    def test_a_comparison_sheet_in_a_restricted_card_is_not_read_out(self) -> None:
        self.orchard(body="## Sheet\n| What alone changes | `lr` |\n\nSides: A `a.json`; B `b.json`")
        self.write("a.json", '{"lr": 1}')
        self.write("b.json", '{"lr": 2, "ORCHARD_BODY": 1}')
        self.assertNotIn("ORCHARD_BODY", self.refusal("recheck", f"{self.CARD}#Sheet"))
        self.assertIn("ORCHARD_BODY", self.run_ros("recheck", f"{self.CARD}#Sheet", answer="")[1])

    def test_a_terminal_that_sends_its_output_through_a_pipe_is_not_the_whole_view(self) -> None:
        from unittest import mock
        from researchos_adapters import reader_view
        for typed, printed, whole in ((True, True, True), (True, False, False), (False, True, False)):
            with mock.patch.object(reader_view, "terminal_channel", return_value=(typed, "", "")), mock.patch.object(sys.stdout, "isatty", return_value=printed, create=True):
                self.assertEqual(reader_view.whole_view(), whole)

    def test_a_removed_restricted_card_is_not_named(self) -> None:
        self.orchard()
        self.ros("today")
        (self.tmp / self.CARD).unlink()
        self.hidden("close", "--all")
        self.hidden("today")

    def test_an_undeclared_portfolio_field_is_not_shown_and_a_declared_one_is(self) -> None:
        text = (self.tmp / self.PORT).read_text(encoding="utf-8")
        self.write(self.PORT, text.replace("sensitivity: internal\n", "sensitivity: private\ncontext_fields: question, next_step, current_stage\n", 1)
                   .replace("### Alpha Paper", "### ORCHARD_TITLE").replace("- priority: P0", "- priority: P0\n- note: ORCHARD_NOTE", 1))
        secrets = ("ORCHARD_TITLE", "ORCHARD_NOTE", "2026-09-22")
        self.assertIn("Does method A transfer under occlusion?", self.hidden("context", "commitment:alpha", secrets=secrets))
        for argv in (("today",), ("today", "--for", "alpha"), ("state", "alpha")):
            self.hidden(*argv, secrets=secrets)
        self.ros("today")
        state = self.ros("state", "alpha")
        self.assertEqual((state["commitment_id"], state["Q"], state["N"]), ("alpha", "Does method A transfer under occlusion?", "Run the occlusion comparison"))
        self.write(self.PORT, (self.tmp / self.PORT).read_text(encoding="utf-8").replace("- priority: P0", "- priority: ORCHARD_P", 1))
        self.hidden("close", "--all", secrets=(*secrets, "ORCHARD_P"))
        self.assertIn("alpha", self.hidden("today", secrets=(*secrets, "ORCHARD_P")))
        self.assertIn("ORCHARD_P", self.run_ros("today", json_out=False, answer="")[1])

    def test_a_card_delivered_whole_does_not_carry_the_path_of_a_restricted_one(self) -> None:
        self.orchard()
        self.write(self.NOTES, f"---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\nSee {self.CARD} and j-orchard; the rest is open.\n")
        text = self.hidden("context", self.NOTES)
        self.assertIn("the rest is open", text)
        self.assertIn("keep what the file itself has there", text)

    # B: where it may go ----------------------------------------------------------------------
    def limited(self, to: str) -> None:
        self.write(self.NOTES, f"---\ntitle: Notes\n{to if 'sensitivity' in to else 'sensitivity: internal' + chr(10) + to}\n---\n# Notes\nLIMITED_BODY {self.NOTES}\n")

    def delivered(self, *argv: str, **env) -> bool:
        from unittest import mock
        with mock.patch.dict(os.environ, env):
            return "LIMITED_BODY" in self.run_ros("context", self.NOTES, *argv)[1]

    def test_a_written_limit_holds_for_every_assistant_and_a_typed_name_never_widens_it(self) -> None:
        claude, codex = {"CLAUDECODE": "1"}, {"CODEX_THREAD_ID": "x"}
        for number, (to, by_claude, by_codex) in enumerate((
                ("exportable_to: [codex]", False, True), ("exportable_to: [claude, codex]", True, True), ("exportable_to:\n  - claude", True, False),
                ("exportable_to: [collaborator]", False, False), ("exportable_to: [Someone Named]", False, False), ("exportable_to: []", False, False),
                ("exportable_to:", False, False), ("export_policy: no_export", False, False), ("export_policy: no-export\nexportable_to: [claude, codex]", False, False),
                ("exportable_to: [claudette, codex-mirror]", False, False), ("exportable_to: [public_template]", False, False), ("sensitivity: public\nexportable_to: [public_template]", True, True),
                ("exportable_to: [codex]\nexportable_to: [claude]", False, False), ("exportable_to: [claude, codex]\nexportable_to: [codex]", False, True), ("status: active", True, True))):
            with self.subTest(to):
                self.NOTES = f"01_knowledge/papers/limited-{number}.md"
                self.limited(to)
                self.assertEqual((self.delivered(**claude), self.delivered(**codex)), (by_claude, by_codex))
                free = by_claude and by_codex and "claude" not in to
                self.assertEqual(self.delivered(), free, "认不出是谁时，写了去向的卡不交")
                public = free and "public" in to
                for name in ("claude", "codex"):
                    self.assertEqual(self.delivered("--service", name), free, "没有宿主记号，自报名字不放宽")
                for name in ("claude_code_x", "helper", "collaborator"):
                    self.assertEqual((self.delivered("--service", name), self.delivered("--service", name, **claude)), (public, public), "点名的第三方只拿公开材料")
                self.assertEqual(self.delivered("--service", "codex", **claude), by_claude and by_codex, "与宿主不符时两边都要允许")
                self.assertEqual(self.delivered("--service", "claudette", **claude), public, "像而不是，不算")

    def test_a_limited_card_says_why_and_the_other_views_keep_it_back(self) -> None:
        self.limited("exportable_to: [codex]")
        self.write(self.NOTES, (self.tmp / self.NOTES).read_text(encoding="utf-8") + "\n> [!judgment] j-limited\n> 结论：LIMITED_WORDS\n> 承诺：alpha\n")
        from unittest import mock
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            self.assertIn("exportable_to", self.run_ros("context", self.NOTES, json_out=False, lang="en")[1])
            self.ros("today")
            for argv in (("today",), ("state", "alpha"), ("close", "--all")):
                self.hidden(*argv, secrets=("LIMITED_WORDS", "j-limited"))
        with mock.patch.dict(os.environ, {"CODEX_THREAD_ID": "x"}):
            self.assertIn("LIMITED_WORDS", self.run_ros("state", "alpha")[1])

    def test_a_packet_for_an_unknown_place_holds_internal_material_only_after_one_answer(self) -> None:
        session = self.ros("today")["session_id"]
        packet = lambda **kw: Path(self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", "--session", session, **kw)["packet"]).read_text(encoding="utf-8")
        self.assertNotIn("Evidence v1", packet(), "代理不能替她决定内部材料进手工包")
        self.assertNotIn("Evidence v1", packet(answer="n"))
        self.assertIn("Evidence v1", packet(answer="y"))
        asked = self.run_ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", "--session", session, answer="y", lang="en")[2]
        self.assertEqual(asked.count("[y/N]"), 1, "只问一次")

    def test_a_claimed_service_is_recorded_as_a_claim_and_not_as_an_egress(self) -> None:
        out = self.ros("context", "commitment:alpha", "--service", "claude")
        self.assertEqual((out["service"], out["service_claim"]), ("session_agent:claude", "flag:--service"))
        self.assertEqual({row["egress"]["state"] for row in out["context_receipt"]["sources"] if row["delivery"]["state"] == "delivered"}, {"unknown"})

    # C: opened by hand -----------------------------------------------------------------------
    def access_items(self) -> list:
        self.ros("today")
        states = self.ledger().derive_states()["issues"]
        return sorted(row["binding"][7:] for issue, row in self.ledger().requirements().items()
                      if row["binding"].startswith("access:") and states[issue]["status"] in ("open", "waiting"))

    def test_a_label_relaxed_by_hand_opens_nothing_until_she_confirms_it(self) -> None:
        for before, after in (("private", "internal"), ("sensitive", "public"), ("private", "sensitive")):
            with self.subTest(before=before, after=after):
                self.CARD = f"01_knowledge/papers/{before}-{after}.md"
                self.orchard(before)
                self.ros("today")
                self.relabel(self.CARD, after)
                self.hidden("context", self.CARD, secrets=("ORCHARD_BODY",))
                self.assertIn(self.CARD, self.access_items())
                issue = next(i for i, r in self.ledger().requirements().items() if r["binding"] == f"access:{self.CARD}")
                self.run_ros("decide", issue[:10], "confirm", expect=1)
                self.hidden("context", self.CARD, secrets=("ORCHARD_BODY",))
                self.confirm_access(self.CARD)
                self.assertNotIn(self.CARD, self.access_items())
                self.assertEqual("ORCHARD_BODY" in self.run_ros("context", self.CARD)[1], after != "sensitive")
                self.write(self.CARD, "---\ntitle: gone\nsensitivity: private\n---\n")

    def test_tightening_asks_nothing_and_putting_a_label_back_closes_the_item(self) -> None:
        self.orchard("internal")
        self.assertEqual(self.access_items(), [])
        self.relabel(self.CARD, "sensitive")
        self.assertEqual(self.access_items(), [], "收紧不打扰")
        self.relabel(self.CARD, "internal")
        self.assertEqual(self.access_items(), [self.CARD], "收紧过就是新的起点")
        self.relabel(self.CARD, "sensitive")
        self.assertEqual(self.access_items(), [], "改回去自己关闭")

    def test_an_older_strict_label_relaxed_by_hand_waits_for_her_too(self) -> None:
        for number, before in enumerate(("local_only", "local-only", "not_exportable", "no-export", "no_export")):
            with self.subTest(before):
                self.CARD = f"01_knowledge/papers/older-{number}.md"
                self.write(self.CARD, "---\ntitle: Older\nsensitivity: internal\n---\n# Older\nORCHARD_BODY\n")
                self.assertEqual(self.access_items(), [])
                self.assertIn("ORCHARD_BODY", self.run_ros("context", self.CARD)[1])
                self.relabel(self.CARD, before)
                self.hidden("context", self.CARD, secrets=("ORCHARD_BODY",))
                self.assertEqual(self.access_items(), [], "tightening holds at once and asks nothing")
                self.assertEqual(self.ledger().accepted_access()["cards"][self.CARD]["level"], before)
                self.hidden("context", self.CARD, secrets=("ORCHARD_BODY",))
                self.relabel(self.CARD, "public")
                self.hidden("context", self.CARD, secrets=("ORCHARD_BODY",))
                self.assertEqual(self.access_items(), [self.CARD])
                self.confirm_access(self.CARD)
                self.assertIn("ORCHARD_BODY", self.run_ros("context", self.CARD)[1])

    def test_an_older_strict_portfolio_label_does_not_open_its_declared_fields_as_private(self) -> None:
        text = (self.tmp / self.PORT).read_text(encoding="utf-8")
        label = lambda name: self.write(self.PORT, text.replace("sensitivity: internal\n", f"sensitivity: {name}\ncontext_fields: question\n", 1))
        label("local_only")
        self.ros("today")
        self.assertNotIn("Does method A transfer", self.run_ros("context", "commitment:alpha")[1])
        label("private")  # private hands over the declared fields; the older label handed over nothing
        self.assertNotIn("Does method A transfer", self.run_ros("context", "commitment:alpha")[1])
        self.assertEqual(self.access_items(), [self.PORT])

    def test_exact_copies_hold_back_text_but_two_empty_cards_are_independent(self):
        for name, body in (("blank", ""), ("copy", "COPY_CHECK")):
            source, target = (f"01_knowledge/papers/{name}-{i}.md" for i in (1, 2))
            self.write(source, f"---\ntitle: First {name}\nsensitivity: private\n---\n{body}")
            self.ros("today")
            self.write(target, f"---\ntitle: Second {name}\nsensitivity: internal\n---\n{body}")
            self.ros("today")
            self.assertEqual(target in self.access_items(), bool(body))
            if body:
                self.hidden("context", target, secrets=(body,))
                self.confirm_access(target)
                self.assertIn(body, self.run_ros("context", target)[1])

    def test_a_rename_or_a_moved_judgment_does_not_carry_the_words_out(self) -> None:
        self.orchard()
        self.ros("today")
        text = (self.tmp / self.CARD).read_text(encoding="utf-8")
        (self.tmp / self.CARD).unlink()
        moved = "01_knowledge/papers/other-name.md"
        self.write(moved, text.replace("sensitivity: private", "sensitivity: internal"))
        self.hidden("context", moved, secrets=("ORCHARD_BODY",))
        self.assertEqual(self.access_items(), [moved])
        plain = "01_knowledge/papers/plain.md"  # without a judgment to follow, the title and the text still tell
        self.write(plain, "---\ntitle: Plain title\nsensitivity: private\n---\n# Plain\nORCHARD_PLAIN\n")
        self.ros("today")
        (self.tmp / plain).unlink()
        self.write("01_knowledge/papers/renamed.md", "---\ntitle: Plain title\nsensitivity: internal\n---\n# Plain\nORCHARD_PLAIN\n")
        self.hidden("context", "01_knowledge/papers/renamed.md", secrets=("ORCHARD_PLAIN",))
        (self.tmp / "01_knowledge/papers/renamed.md").unlink()
        (self.tmp / moved).unlink()
        self.write(self.CARD, text)
        self.assertEqual(self.access_items(), [])
        block = text[text.index("> [!judgment]"):]
        self.write(self.CARD, text.replace(block, ""))
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n" + block)
        self.hidden("context", self.NOTES, secrets=("ORCHARD_CONCLUSION",))
        self.assertEqual(self.access_items(), [self.NOTES])

    def test_a_wider_recipient_field_scope_or_provider_waits_for_her(self) -> None:
        self.limited("exportable_to: [codex]")
        text = (self.tmp / self.PORT).read_text(encoding="utf-8")
        self.write(self.PORT, text.replace("sensitivity: internal\n", "sensitivity: private\ncontext_fields: question\n", 1))
        self.edit_config(runtime_scope="public_starter")
        self.ros("today")
        self.limited("exportable_to: [claude, codex]")
        self.write(self.PORT, (self.tmp / self.PORT).read_text(encoding="utf-8").replace("context_fields: question", "context_fields: question, next_step"))
        self.edit_config(runtime_scope="private", providers={"codex": {"dispatchable": True}})
        self.assertEqual(self.access_items(), [self.NOTES, "portfolio-fields", "providers", "runtime-scope"])
        self.assertFalse(self.delivered(CLAUDECODE="1"))
        self.assertTrue(self.delivered(CODEX_THREAD_ID="x"), "原来允许的照旧")
        self.assertNotIn("Run the occlusion comparison", self.run_ros("context", "commitment:alpha")[1])
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertEqual((ctx.runtime_scope, dispatchable(ctx, "codex")), ("public_starter", None))
        for name in self.access_items():
            self.confirm_access(name)
        self.assertEqual(self.access_items(), [])
        self.assertTrue(self.delivered(CLAUDECODE="1"))
        self.assertIn("Run the occlusion comparison", self.run_ros("context", "commitment:alpha")[1])
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertEqual(ctx.runtime_scope, "private")
        self.assertIsNotNone(dispatchable(ctx, "codex"))

    def test_a_recipient_taken_away_goes_at_once_and_one_added_waits(self) -> None:
        def reads() -> tuple:  # the one that was named before asks first, when nothing has been recorded about the change
            codex = self.delivered(CODEX_THREAD_ID="x")
            return self.delivered(CLAUDECODE="1"), codex, self.delivered(GEMINI_CLI="1")

        questions = lambda: [r["payload"]["to"] for r in self.ledger().trajectory() if r["payload"].get("to") == "open"
                             and str(self.ledger().requirements().get(r["payload"].get("issue_id"), {}).get("binding", "")).startswith("access:")]
        steps = (  # (written before, written now, who reads until it is confirmed, who reads after): claude, codex, gemini
            ("[codex]", "[claude]", (False, False, False), (True, False, False)),
            ("[codex, claude]", "[claude, gemini]", (True, False, False), (True, False, True)),
            ("[claude, codex, gemini]", "[codex]", (False, True, False), (False, True, False)),
            ("[codex]", "", (False, True, False), (True, True, True)),
            ("", "[codex]", (False, True, False), (False, True, False)),
            ("[collaborator]", "[codex]", (False, False, False), (False, True, False)),
        )
        for number, (before, now, waiting, after) in enumerate(steps):
            with self.subTest(before=before, now=now):
                self.NOTES = f"01_knowledge/papers/replaced-{number}.md"
                self.limited(f"exportable_to: {before}" if before else "status: active")
                self.ros("today")
                reads()
                asked = len(questions())
                self.limited(f"exportable_to: {now}" if now else "status: active")
                self.assertEqual(reads(), waiting, "第一次读就只剩交集")
                self.ros("today")
                self.ros("recheck")
                self.assertEqual(reads(), waiting, "之后几次也一样")
                wider = waiting != after
                self.assertEqual((self.access_items(), len(questions()) - asked), ([self.NOTES] * wider, int(wider)), "只问一次，后面不重复")
                if wider:
                    self.confirm_access(self.NOTES)
                self.assertEqual(reads(), after, "确认后只剩新写的去向")
                self.assertEqual((self.access_items(), len(questions()) - asked), ([], int(wider)))
        self.limited("exportable_to: [claude]")  # replaced and put back before any confirmation: the old name was taken away
        self.assertEqual(reads(), (False, False, False))
        self.limited("exportable_to: [codex]")
        self.assertEqual(reads(), (False, False, False))
        self.assertEqual(self.access_items(), [self.NOTES])
        self.confirm_access(self.NOTES)
        self.assertEqual(reads(), (False, True, False))

    def test_declared_fields_and_providers_that_are_swapped_keep_only_what_both_have(self) -> None:
        text = (self.tmp / self.PORT).read_text(encoding="utf-8")
        fields = lambda names: self.write(self.PORT, text.replace("sensitivity: internal\n", f"sensitivity: private\ncontext_fields: {names}\n", 1))
        fields("question, state")
        self.edit_config(providers={"codex": {"dispatchable": True}})
        self.ros("today")
        fields("next_step, state")
        self.edit_config(providers={"claude_code": {"dispatchable": True}})
        for _ in range(3):
            pack = self.run_ros("context", "commitment:alpha")[1]
            self.assertNotIn("Does method A transfer under occlusion?", pack)
            self.assertNotIn("Run the occlusion comparison", pack)
            self.assertEqual(self.access_items(), ["portfolio-fields", "providers"])
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertEqual((dispatchable(ctx, "codex"), dispatchable(ctx, "claude_code")), (None, None))
        for name in ("portfolio-fields", "providers"):
            self.confirm_access(name)
        self.assertEqual(self.access_items(), [])
        pack = self.run_ros("context", "commitment:alpha")[1]
        self.assertIn("Run the occlusion comparison", pack)
        self.assertNotIn("Does method A transfer under occlusion?", pack)
        ctx = ros.Context(self.tmp, TODAY, "")
        self.assertIsNone(dispatchable(ctx, "codex"))
        self.assertIsNotNone(dispatchable(ctx, "claude_code"))

    def test_a_ledger_from_before_this_check_starts_from_what_it_finds(self) -> None:
        self.orchard("internal")
        self.on_orchard()
        kept = self.ledger().trajectory()
        ledger = self.ledger().read_ledger()
        for cursor in ledger["observation_cursors"].values():
            cursor.pop("access")
        self.ledger()._write_ledger(ledger)
        self.assertEqual(self.access_items(), [], "旧记录不重签、不新增确认")
        self.assertEqual(self.ledger().trajectory()[:len(kept)], kept)
        self.assertIn("ORCHARD_BODY", self.run_ros("context", self.CARD)[1])
        self.relabel(self.CARD, "sensitive")
        self.ros("today")
        self.relabel(self.CARD, "internal")
        self.assertEqual(self.access_items(), [self.CARD], "从此刻起再放宽就要问")

    def test_a_disabled_rule_is_reported(self) -> None:
        self.ros("today")
        path = "config/extensions/rules/basis-recheck.json"
        self.write(path, json.dumps(dict(json.loads((self.tmp / path).read_text(encoding="utf-8")), enabled=False)))
        self.assertIn("basis-recheck.json", self.run_ros("today", json_out=False)[1])
        self.assertIn("basis-recheck.json", self.run_ros("close", "--all", json_out=False)[1])

    # C: switching a protecting rule off ----------------------------------------------------------
    RULE = "config/extensions/rules/basis-recheck.json"

    def switch(self, **changes) -> None:
        self.write(self.RULE, json.dumps(dict(json.loads((self.tmp / self.RULE).read_text(encoding="utf-8")), **changes)))

    def rule_question(self) -> tuple:
        """(issue id, status, wording) of the confirmation of ``RULE``."""
        self.boundary()
        issue = next((i for i, r in self.ledger().requirements().items() if r["binding"] == "rule:basis-recheck.json"), "")
        state = self.ledger().derive_states()["issues"].get(issue, {})
        return issue, state.get("status", ""), state.get("summary", "")

    def rechecks(self) -> list:
        return sorted(self.open_rules(self.boundary()).get("basis_recheck", []))

    def ready(self, **changes) -> None:
        """A confirmed judgment on ALPHA, and a first boundary that found the rule as ``changes`` leave it."""
        if changes:
            self.switch(**changes)
        self.add_alpha_judgment()
        self.ros("today")
        self.assertEqual(self.rechecks(), [])

    def move_basis(self) -> None:
        with (self.tmp / self.ALPHA).open("a", encoding="utf-8") as card:
            card.write("\nEvidence moved\n")

    def test_a_later_correction_is_advice_on_the_dependent_not_a_change_of_status(self) -> None:
        self.write_pair("Equal sizes and identical protocols")
        path = "01_knowledge/papers/j.md"
        self.label_internal(path)
        for key in ("j-basis", "j-rec"):
            self.ros("admit", "--confirm", key, answer="y")
        def downstream():
            return next(j for j in self.ros("state", "alpha")["J"] if j["id"] == "j-rec")
        before = downstream()
        update = "01_knowledge/papers/update.md"
        self.write(update, "---\ntitle: Update\nsensitivity: internal\n---\n# Update\n\n"
                   "> [!judgment] j-update\n> 结论：Sizes differ\n> 改了：j-basis · 一处 · sizes only\n> 承诺：alpha\n")
        self.assertEqual(downstream(), before)
        self.ros("admit", "--confirm", "j-update", answer="y")
        after = downstream()
        self.assertNotEqual(before["marks"], after["marks"])
        self.assertEqual(dict(after, marks=before["marks"]), before)
        self.assertEqual(self.ros("recheck")["judgments"], 0)
        self.assertEqual(downstream(), after)
        self.assertIn(after["marks"][0], self.ros("context", path)["pack"])
        self.ros("admit", "--history", "j-update", answer="y")
        self.assertEqual(downstream(), before)

    def test_rule_alert_tracks_actual_execution_and_recovers(self) -> None:
        self.edit_config(language="en")
        self.ready()
        path = self.tmp / self.RULE
        original = path.read_bytes()
        self.move_basis()
        for mode in ("excluded", "off_and_excluded", "removed"):
            if mode == "removed":
                path.unlink()
            else:
                self.switch(enabled=mode == "excluded", available_in=["public_starter"])
            self.assertNotIn("basis_recheck", self.boundary().rule_versions)
            issue, status, message = self.rule_question()
            self.assertEqual(status, "open")
            self.assertIn("not running", message)
            self.assertEqual(self.rule_question(), (issue, status, message))
            path.write_bytes(original)
            self.assertEqual(len(self.rechecks()), 1)
            self.assertEqual(self.rule_question()[1], "resolved")

    def test_a_rule_switched_off_by_hand_keeps_checking_until_she_confirms_it(self) -> None:
        for declared in ({}, {"enabled": True}):  # on because nothing says otherwise, and on in words
            with self.subTest(declared=declared):
                self.tearDown()
                self.setUp()
                self.ready(**declared)
                self.switch(enabled=False)
                self.move_basis()
                self.assertEqual(len(self.rechecks()), 1, "没有确认的停用不生效")
                issue, status, said = self.rule_question()
                self.assertEqual((status, "照常运行" in said or "keeps running" in said), ("open", True))
                self.assertIn("basis_recheck", self.ros("rules")["rules"])
                self.ledger().cache_path.unlink()  # what was on is in the ledger, not in the cache
                count = len(self.ledger().records())
                self.assertEqual(len(self.rechecks()), 1)
                self.boundary()
                self.assertLessEqual(len(self.ledger().records()) - count, 2, "同一次停用不反复登记")
                self.assertEqual([r["binding"] for r in self.ledger().requirements().values()].count("rule:basis-recheck.json"), 1)
                self.run_ros("decide", issue[:10], "confirm", expect=1)
                self.assertEqual((len(self.rechecks()), self.rule_question()[1]), (1, "open"), "转述的确认不算")
                self.ros("decide", issue[:10], "confirm", answer="y")
                self.move_basis()
                self.assertNotIn("basis_recheck", self.boundary().rule_versions)
                self.assertNotIn("basis_recheck", self.ros("rules")["rules"])
                self.assertEqual(self.rule_question()[1], "resolved", "确认过就不再问")

    def test_a_rule_switched_off_that_she_declines_or_puts_back_keeps_checking(self) -> None:
        self.ready()
        before = (self.tmp / self.RULE).read_text(encoding="utf-8")
        self.switch(enabled=False)
        issue = self.rule_question()[0]
        for lang, said in (("zh-CN", "除了上面写明等确认的停用"), ("en", "except a switch-off said above to be waiting")):
            self.assertIn(said, self.run_ros("today", json_out=False, lang=lang)[1])
        self.run_ros("decide", issue[:10], "cancel", "--reason", "keep it on", answer="y")
        self.move_basis()
        self.assertEqual(len(self.rechecks()), 1, "她没有同意，就还在检查")
        self.write(self.RULE, before)
        self.assertEqual(len(self.rechecks()), 1)

    def test_a_rule_switched_off_with_other_changes_stays_on_as_changed_and_says_so(self) -> None:
        self.edit_config(language="zh-CN")
        self.ready()
        self.switch(enabled=False, version="1.0.1")
        self.move_basis()
        self.assertEqual(len(self.rechecks()), 1)
        self.assertEqual(self.boundary().rule_versions["basis_recheck"], "1.0.1")
        for step, (language, said) in enumerate((("zh-CN", "原来的检查没有保住"), ("en", "the earlier check is not preserved"))):
            self.edit_config(language=language)
            self.switch(version=f"1.1.{step}")
            self.assertIn(said, self.rule_question()[2])

    def test_a_rule_that_was_off_or_whose_past_is_unknown_is_not_switched_on(self) -> None:
        self.ready(enabled=False)
        self.move_basis()
        self.assertEqual((self.rechecks(), self.rule_question()[1]), ([], ""), "一开始就关着：不启动、不问")
        self.switch(enabled=True)  # by hand, never confirmed: switching it off again takes nothing she had accepted
        self.assertEqual(len(self.rechecks()), 1)
        self.switch(enabled=False, summary_en="other")
        self.assertNotIn("basis_recheck", self.boundary().rule_versions)
        self.switch(summary_en=json.loads((ROOT / self.RULE).read_text(encoding="utf-8"))["summary_en"])
        for differs in (False, True):  # a ledger from before this check: closed and accepted, or closed and never answered
            with self.subTest(differs=differs):
                ledger = self.ledger().read_ledger()
                cursor = next(row for row in ledger["observation_cursors"].values() if "rule_files" in row)
                cursor.pop("rules_on")
                cursor["rule_files"].update({"basis-recheck.json": "0" * 64} if differs else {})
                self.ledger()._write_ledger(ledger)
                self.assertNotIn("basis_recheck", self.boundary().rule_versions)
                self.assertEqual(self.rule_question()[1], "open" if differs else "resolved")

    def test_a_confirmation_of_an_earlier_change_does_not_cover_a_wider_one(self) -> None:
        self.orchard()
        self.ros("today")
        self.relabel(self.CARD, "internal\nexportable_to: [codex]")
        self.ros("today")
        issue = next(i for i, r in self.ledger().requirements().items() if r["binding"] == f"access:{self.CARD}")
        shown = self.ledger().derive_states()["issues"][issue]["read_digest"]
        self.relabel(self.CARD, "public")
        self.ros("today")
        self.assertNotEqual(self.ledger().derive_states()["issues"][issue]["read_digest"], shown, "换了内容就是新的一问")

    # D3 (12-28): the version pin of a restricted basis says as much as its path -----------------
    def test_the_version_of_a_restricted_basis_is_masked_with_its_path_everywhere(self) -> None:
        from unittest import mock
        self.orchard()
        card, alpha = self.pin(self.CARD), f"{self.ALPHA}@{self.pin(self.ALPHA)}"
        self.write(self.NOTES, "---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n"
                               f"正文引过 {self.CARD}#甲、乙（丙）@{card}；{alpha}, and `{self.CARD}`@{card}\n\n"
                               f"> [!judgment] j-visible\n> 结论：Visible conclusion\n> 依据：{self.CARD}@{card} · {alpha}\n> 承诺：alpha\n\n"
                               f"> [!judgment] j-mixed\n> Conclusion: Mixed conclusion\n> Basis: {alpha}, judgment:j-orchard@{card}; {self.CARD}@{card}\n> Commitment: alpha\n")
        self.ros("today", "--for", "alpha", answer="")
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            for argv in (("context", self.NOTES), ("context", "commitment:alpha"), ("state", "alpha"), ("recheck",), ("today", "--for", "alpha"), ("close", "--for", "alpha")):
                self.hidden(*argv, secrets=(*self.SECRETS, card), answer="")
            shown = self.ros("context", self.NOTES, answer="")["pack"]
        self.assertEqual(shown.count(alpha), 3, "可以看的依据连同版本都留着")
        packet = Path(self.ros("run", "judgment", "--target", "commitment:alpha", "--executor", "copy_packet", answer="y")["packet"]).read_text(encoding="utf-8")
        self.assertNotIn(card, packet)
        self.assertIn(alpha, packet)

    def test_a_review_card_names_no_restricted_version_and_an_older_card_still_runs(self) -> None:
        from researchos_adapters.change_view import card_markers
        self.orchard()
        self.on_orchard()
        old = self.pin(self.CARD)
        self.orchard(extra="stage: two\n", body="ORCHARD_LATER")
        path, new = self.tmp / "card.md", self.pin(self.CARD)
        self.run_ros("recheck", "--card", str(path), lang="en")
        text = path.read_text(encoding="utf-8")
        for secret in (*self.SECRETS, old, new):
            self.assertNotIn(secret, text)
        now, before = card_markers(self.boundary().snapshot, self.boundary().snapshot.judgments["j-visible"])
        self.assertIn(now, text)
        self.assertIn(new, before)
        for marker, done in ((before.replace(new, old), []), (before, ["j-visible"])):  # a card made before 12-28 listed the versions
            path.write_text(text.replace("- [ ]", "- [x]").replace(now, marker), encoding="utf-8")
            self.assertEqual(self.ros("admit", "--card", str(path), answer="y")["done"], done)

    def test_masking_a_version_stops_at_the_next_reference(self) -> None:
        from researchos_adapters.reader_view import scrub
        hidden, pin, kept = (("b/closed.md", "j-closed-one"), ()), "@0a1b2c3d", "b/open.md@11112222"
        for text, expected in (
                (f"依据：b/closed.md{pin} · {kept}", f"依据：~ · {kept}"), (f"b/closed.md#A, b、c{pin}, {kept}", f"~, {kept}"),
                (f"{kept}；judgment:j-closed-one{pin.upper()}；b/closed.md{pin}", f"{kept}；judgment:~；~"),
                (f"`b/closed.md`{pin} {kept}", f"`~` {kept}"), (f"（b/closed.md{pin}）、{kept}", f"（~）、{kept}"),
                (f"b/closed.md#甲，{kept}", f"~，{kept}"), (f"b/closed.md#s; judgment:j-open@33334444", "~; judgment:j-open@33334444"),
                (f"b/closed.md#s，j-open@33334444", "~，j-open@33334444"), (f"b/closed.md\n{kept}", f"~\n{kept}")):
            self.assertEqual(scrub(text, hidden, "~"), expected)

    # efficiency: ordinary work ---------------------------------------------------------------
    def test_ordinary_work_asks_nothing_and_every_named_assistant_reads_the_same(self) -> None:
        from unittest import mock
        text = (self.tmp / self.PORT).read_text(encoding="utf-8")
        self.write(self.PORT, text.replace("sensitivity: internal\n", "sensitivity: private\ncontext_fields: question, next_step, current_stage\n", 1))
        self.write(self.NOTES, f"---\ntitle: Notes\nsensitivity: internal\n---\n# Notes\n\n> [!judgment] j-work\n> 结论：Work\n> 依据：{self.ALPHA}\n> 承诺：alpha\n")
        seen = {}
        for marker in ("CLAUDECODE", "CODEX_THREAD_ID"):
            with mock.patch.dict(os.environ, {marker: "1"}):
                packs = []
                for argv in (("today", "--for", "alpha"), ("context", "commitment:alpha"), ("state", "alpha"), ("recheck",), ("close", "--for", "alpha")):
                    _, out, err = self.run_ros(*argv, answer="")
                    self.assertNotIn("[y/N]", err, "日常命令不提问")
                    packs.append(json.loads(out))
                seen[marker] = (packs[1]["pack"], packs[1]["delivered"], packs[2])
                self.assertIn("Run the occlusion comparison", packs[1]["pack"])
                self.assertIn("j-work", packs[1]["pack"])
        self.assertEqual(*seen.values())
        self.assertEqual(self.access_items(), [])


if __name__ == "__main__":
    unittest.main()
