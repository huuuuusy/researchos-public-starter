"""One reading of the sensitivity label for every reader: order, repeats, nesting, comments, line ends and odd
spellings can only make a card stricter (R1-01, 2026-12-28)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_public_starter_data as public_builder  # noqa: E402
from researchos_adapters.sensitivity import CONFLICT, LEVELS, declared_sensitivity, may_reach, recipients  # noqa: E402
from researchos_data import task_extensions  # noqa: E402
from researchos_data.metadata_profiles import (  # noqa: E402
    parse_frontmatter_raw, prepare_metadata_migration, read_export_frontmatter, read_metadata_profile,
)

DELIVERABLE = {"public", "internal", "public_safe"}


def card(header: str) -> str:
    return f"---\ntitle: T\n{header}\n---\n# T\nsensitivity: public\n"


class SensitivityTest(unittest.TestCase):
    def test_repeats_take_the_strictest_in_any_order(self) -> None:
        for pair in permutations(LEVELS, 2):
            strictest = max(pair, key=LEVELS.index)
            for template in ("sensitivity: {}\nsensitivity: {}", "sensitivity: {}\nowner: x\nreview:\n  sensitivity: {}",
                             "review:\n  deep:\n    sensitivity: {}\nsensitivity: {}", "sensitivity: {}\nreview: {{sensitivity: {}}}",
                             "sensitivity: {}\nitems:\n  - sensitivity: {}", "metadata:\n  sensitivity: {}\nsensitivity: {}"):
                with self.subTest(template, pair=pair):
                    self.assertEqual(declared_sensitivity(card(template.format(*pair))), strictest)

    def test_what_does_not_read_is_never_deliverable(self) -> None:
        for header in ("sensitivity: confidential", "sensitivity:", "sensitivity: public\nsensitivity: secret",
                       "sensitivity: secret\nsensitivity: public", "sensitivity:\n  private", "sensitivity: public\n  private",
                       "Sensitivity: private", "Sensitivity: public", "Sensitivity: private\nsensitivity: public", "sensitivity : private\nsensitivity: public",
                       "'sensitivity': private\nsensitivity: public", "sensitivity: >\n  public", "sensitivity: [public, private]",
                       "sensitivity: # public", "metadata:\n  sensitivity: private", "owner:\n  sensitivity: sensitive", "status: x"):
            for skill in (False, True):
                with self.subTest(header, skill=skill):
                    self.assertNotIn(declared_sensitivity(card(header), skill), DELIVERABLE)
        for text in ("---\nsensitivity: public\n", "---\nsensitivity: public\n----\n", "--- \t\nsensitivity: private\n---\n", "--- x\nsensitivity: public\n---\n"):
            with self.subTest(text):
                self.assertNotIn(declared_sensitivity(text), DELIVERABLE)

    STRICTER = ("metadata: {\n  sensitivity: private,\n  owner: x }", "metadata: {\n  owner: x, sensitivity: private\n}",
                "metadata: {sensitivity:\n  private}", "items: [{sensitivity: private}]", "items: [x, {a: b, 'sensitivity': private}]",
                "review:\n  sensitivity: [public, private]", "review:\n  sensitivity:\n    private", "review:\n  sensitivity:\n  - private",
                "review:\n  sensitivity: private (Fictional)", "review:\n  sensitivity: >-\n    private", "review:\n  sensitivity: !!str private",
                "review:\n  sensitivity: *other", "sensitivity\uff1aprivate", "review:\n  sensitivity\uff1aprivate", "sensitivity=private",
                "sensitivity private", "\u200bsensitivity: private", "\u3000sensitivity: private", "? sensitivity\n: private",
                "meta: !!map {sensitivity: private}", "x:\n  - - sensitivity: private")

    def test_an_unusual_way_to_write_a_stricter_label_never_leaves_the_card_open(self) -> None:
        for header in self.STRICTER:
            for text in (card(f"sensitivity: public\n{header}"), card(f"{header}\nsensitivity: public")):
                with self.subTest(text):
                    self.assertNotIn(declared_sensitivity(text), DELIVERABLE)
                    self.assertNotIn(read_export_frontmatter(text).get("sensitivity"), DELIVERABLE)
                    self.assertNotEqual(public_builder.public_label(text), "public")

    def test_the_word_in_the_research_itself_does_not_lock_a_card(self) -> None:
        for header in ("note: contrast sensitivity: private debate", "focus:\n  sensitivity: contrast", "focus:\n  sensitivity: to private signals",
                       "focus:\n  sensitivity:\n    faces: public trust", "sensitivity_note: private", "tags: [sensitivity, private-data]"):
            with self.subTest(header):
                self.assertEqual(declared_sensitivity(card(f"sensitivity: public  # \u5185\u90e8\uff1a\u5907\u6ce8\n{header}")), "public")

    def test_a_label_outside_a_readable_header_is_not_a_public_page(self) -> None:
        for text in ("\n" * 12 + "---\nsensitivity: private\n---\n# T\n", '+++\nsensitivity = "private"\n+++\n# T\n',
                     '{\n  "sensitivity": "private"\n}\n# T\n', "<!--\n" + "x\n" * 12 + "-->\n---\nsensitivity: private\n---\n"):
            with self.subTest(text):
                self.assertIn("sensitivity must be public", " ".join(public_builder.validate_public_file(ROOT / "page.md", text, {})))
        self.assertEqual(public_builder.public_label("# T\n\nThe `sensitivity: private` label is explained here.\n"), "public")

    def test_a_legal_single_label_keeps_its_meaning(self) -> None:
        for level in LEVELS:
            for written in (level, level.upper(), f'"{level}"', f"'{level}'", f"{level}  # note: private", f"{level}   "):
                for text in (card(f"sensitivity: {written}"), "\ufeff" + card(f"# sensitivity: private\nsensitivity: {written}"),
                             card(f"sensitivity: {written}").replace("\n", "\r\n"),
                             card(f"sensitivity: {written}\nnote: the sensitivity: private debate\nfocus:\n  sensitivity: contrast")):
                    with self.subTest(text):
                        self.assertEqual(declared_sensitivity(text), level)
        self.assertEqual(declared_sensitivity("# T\nsensitivity: public\n"), "")
        self.assertEqual(declared_sensitivity(card("sensitivity: public_safe")), "public_safe")

    def test_skill_metadata_counts_only_for_export_and_only_directly_under_metadata(self) -> None:
        text = card('metadata:\n  version: "1"\n  sensitivity: "public"')
        self.assertEqual((declared_sensitivity(text), declared_sensitivity(text, skill_metadata=True)), ("", "public"))
        deep = card("metadata:\n  owner:\n    sensitivity: public")
        self.assertEqual(declared_sensitivity(deep, skill_metadata=True), "")
        both = card("metadata:\n  sensitivity: public\n  owner:\n    sensitivity: private")
        self.assertEqual(declared_sensitivity(both, skill_metadata=True), "private")

    def test_every_reader_gives_the_same_answer(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path = Path(folder) / "card.md"
            for first, second in permutations(LEVELS, 2):
                text = card(f"sensitivity: {first}\nsensitivity: {second}")
                path.write_text(text, encoding="utf-8")
                wanted = declared_sensitivity(text)
                self.assertEqual(read_export_frontmatter(text)["sensitivity"], wanted)
                self.assertEqual(task_extensions._frontmatter_sensitivity(path), wanted)
                failures = public_builder.validate_public_file(path, text, public_builder.parse_frontmatter(text))
                self.assertIn("sensitivity must be public", " ".join(failures), "two labels are never all public")
            unlabelled = card("status: x")
            self.assertIn("sensitivity must be public", " ".join(public_builder.validate_public_file(path, unlabelled, {})))
            self.assertEqual(public_builder.validate_public_file(path, "# plain page\n", {}), [])

    def test_a_migration_never_relaxes_a_label(self) -> None:
        for legacy in ("", "confidential", CONFLICT):
            profile = read_metadata_profile({"type": "template", "title": "T", "owner": "O", **({"sensitivity": legacy} if legacy else {})})["profile"]
            self.assertEqual((profile["sensitivity"], profile["export_policy"]), ("private", "no_export"), legacy)
        text = "---\ntype: template\ntitle: T\nstatus: active\nsensitivity: private\nsensitivity: internal\n---\n# T\n"
        after = prepare_metadata_migration(text, profile_hint="template_schema", owner="Fictional owner").after_text
        self.assertEqual(parse_frontmatter_raw(after)["sensitivity"], "private")

    def test_who_a_card_may_go_to_is_read_as_written_and_matched_by_whole_name(self) -> None:
        cases = {"status: active": None, "sensitivity: public\nexportable_to: [public_template]": None, "sensitivity: internal\nexportable_to: [public_template]": ["public_template"],
                 "exportable_to: [public_template]": ["public_template"], "sensitivity: internal\nexportable_to: [codex, claude, public_template]": ["claude", "codex", "public_template"],
                 "exportable_to: [codex]\nexportable_to: [claude]": [], "exportable_to: [codex, claude]\nexportable_to:\n  - claude": ["claude"],
                 "sensitivity: public\nexportable_to: [public_template]\nexportable_to: [codex]": [], "exportable_to: [codex]\nstatus: x\nexportable_to: []": [],
                 "Exportable_To: [codex]": [], "exportable_to : [codex]": [], "metadata:\n  exportable_to: [codex]": [], "exportable_to\uff1a[codex]": [], "# exportable_to: [codex]": None,
                 "summary: about exportable_to in general": None, "exportable_to: [codex, claude]  # both": ["claude", "codex"], "exportable_to: []": [], "exportable_to:": [],
                 "exportable_to: [codex]": ["codex"], "exportable_to:\n  - codex\n  - claude": ["claude", "codex"], "exportable_to: [collaborator]": ["collaborator"],
                 "exportable_to: [codex]\nexport_policy: no_export": [], "export_policy: local_only": [], "export_policy: internal_only\nexportable_to: [claude]": []}
        for header, wanted in cases.items():
            with self.subTest(header):
                found = recipients(card(header))
                self.assertEqual(sorted(found) if found is not None else None, wanted)
        for service, name in (("session_agent:claude_code", "claude"), ("provider:codex", "codex"), ("chatgpt", "chatgpt")):
            self.assertTrue(may_reach([name], service))
        self.assertEqual(read_export_frontmatter(card("exportable_to:\n  - codex\nexportable_to:\n  - claude"))["exportable_to"], [])
        self.assertEqual(read_export_frontmatter(card("exportable_to:\n  - codex\n  - claude\nexportable_to:\n  - codex"))["exportable_to"], ["codex"])
        for service in ("", "claudette", "session_agent:codex-mirror", "provider:codex2", "helper", "collaborator"):
            self.assertFalse(may_reach(["claude", "codex"], service) or may_reach([], service), service)
        for service in ("", "session_agent:codex", "claude", "session_agent:gemini_cli", "provider:claude_code"):
            self.assertTrue(may_reach(None, service, "internal"), service)
        for service in ("helper", "session_agent:collaborator", "session_agent:claudette"):
            self.assertEqual((may_reach(None, service, "internal"), may_reach(None, service, "public")), (False, True), service)


class RevisionAccessTest(unittest.TestCase):
    def test_copy_with_new_name_keeps_private_body_even_from_old_ledger(self):
        from researchos_kernel import access as a
        def state(cards):
            return {"cards": cards, a.FIELDS: [], a.PROVIDERS: [], a.SCOPE: "private"}
        old = a.card_row("private", None, "one", "old", "unique body", [])
        old.pop("body")
        same = a.card_row("internal", None, "two", "new", "unique body", [])
        other = a.card_row("internal", None, "three", "old", "different", [])
        now = state({"old":old, "copy":same, "other":other})
        held, accepted = a.settle(state({"old":old}), now)
        self.assertEqual(set(held), {"copy"})
        self.assertEqual(accepted["cards"]["copy"]["level"], "private")
        self.assertIn("copy", a.settle(accepted, now)[0])
        self.assertFalse(a.settle(a.accept(accepted, now, "copy", held["copy"]), now)[0])
        self.assertFalse(a.settle(None, now)[0])
        self.assertIn("copy", a.settle(state({"old":old,"copy":other}), now)[0])

    def test_old_recipient_limit_applies_before_showing_a_difference(self):
        from researchos_adapters import time_map as m
        from unittest.mock import patch
        old = "---\nsensitivity: internal\nexportable_to: [claude]\n---\n# Test\nOLDTOKEN"
        new = "---\nsensitivity: internal\n---\n# Test\nNEWTOKEN"
        with patch.object(m, "whole_view", return_value=False), patch.object(m, "terminal_channel", return_value=(False,"","CODEX_THREAD_ID")):
            steps = m._card_steps("x.md", [(1,"a",old),(2,"b",new),(3,"c",new+" more")], DELIVERABLE)
            self.assertNotIn("s", steps[1])
            self.assertNotIn("a", steps[1])
            self.assertTrue(steps[2]["s"])


if __name__ == "__main__":
    unittest.main()
