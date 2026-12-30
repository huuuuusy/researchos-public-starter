#!/usr/bin/env python3
"""Keep the public version, date, release notes, citation, and visible license aligned."""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
from pathlib import Path
import re
import subprocess
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.9.1"
CANDIDATE_VERSION = f"{VERSION}-rc.2"
RELEASE_ARTIFACTS = (
    "08_exports/public_starter/generated-public-starter-data.json",
    "docs/technical-report.en.pdf",
    "docs/technical-report.zh.pdf",
    "docs/report-v25.sha256",
)
FULL_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


def read(root: Path, relative: str) -> str:
    path = root / relative
    return path.read_text(encoding="utf-8") if path.exists() else ""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def declared_artifact_hashes(release_notes: str) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for relative in RELEASE_ARTIFACTS:
        match = re.search(rf"`{re.escape(relative)}`[:：]\s*`([0-9a-f]{{64}})`", release_notes)
        if match:
            hashes[relative] = match.group(1)
    return hashes


def citation_values(citation: str, key: str) -> list[str]:
    pattern = re.compile(rf'^\s*{re.escape(key)}\s*:\s*["\']?([^"\'\n]+?)["\']?\s*$', re.MULTILINE)
    return [match.strip() for match in pattern.findall(citation)]


def valid_iso_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def detect_release_stage(root: Path = ROOT) -> tuple[str | None, list[str]]:
    """Return the final release date, or None for a valid release candidate."""
    failures: list[str] = []
    citation = read(root, "CITATION.cff")
    versions = citation_values(citation, "version")
    dates = citation_values(citation, "date-released")
    if len(versions) != 1:
        return None, [f"CITATION.cff must declare exactly one version field; found {len(versions)}"]
    if versions[0] == CANDIDATE_VERSION:
        if dates:
            failures.append("release-candidate CITATION.cff must not declare date-released")
        return None, failures
    if versions[0] != VERSION:
        return None, [f"unsupported CITATION.cff release version: {versions[0]!r}"]
    if len(dates) != 1:
        return None, [f"final CITATION.cff must declare exactly one date-released field; found {len(dates)}"]
    if not valid_iso_date(dates[0]):
        return None, [f"final CITATION.cff date-released must be a real ISO date: {dates[0]!r}"]
    return dates[0], failures


def git_release_failures(root: Path, *, expected_commit: str | None, require_clean: bool) -> list[str]:
    failures: list[str] = []
    if expected_commit:
        if not FULL_COMMIT_RE.fullmatch(expected_commit):
            failures.append("expected release commit must be a full lowercase 40-character Git SHA")
            expected_commit = None
    if expected_commit:
        actual = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False
        )
        if actual.returncode or actual.stdout.strip() != expected_commit:
            failures.append(
                f"release commit mismatch: expected {expected_commit!r}, got {actual.stdout.strip() or 'unavailable'!r}"
            )
    if require_clean:
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=False
        )
        if status.returncode or status.stdout.strip():
            failures.append("release worktree must be clean for ref-bound validation")
    return failures


def invocation_failures(*, release_date: str | None, expected_commit: str | None, require_clean: bool) -> list[str]:
    failures: list[str] = []
    if release_date:
        if not expected_commit:
            failures.append("final release validation requires --expected-commit <full-sha>")
        if not require_clean:
            failures.append("final release validation requires --require-clean")
    return failures


def validate(root: Path = ROOT, version: str = VERSION, release_date: str | None = None) -> list[str]:
    failures: list[str] = []
    citation = read(root, "CITATION.cff")
    changelog = read(root, "CHANGELOG.md")
    readme = read(root, "README.md")
    readme_zh = read(root, "README.zh.md")
    release_notes = read(root, f"docs/releases/v{version}.md")
    release_notes_zh = read(root, f"docs/releases/v{version}.zh.md")
    license_text = read(root, "LICENSE.md")
    version_values = citation_values(citation, "version")
    release_date_values = citation_values(citation, "date-released")
    if len(version_values) != 1:
        failures.append(f"CITATION.cff must declare exactly one version field; found {len(version_values)}")
    if release_date and not valid_iso_date(release_date):
        failures.append(f"release date must be a real ISO date: {release_date!r}")
    if release_date and len(release_date_values) != 1:
        failures.append(
            f"final CITATION.cff must declare exactly one date-released field; found {len(release_date_values)}"
        )
    if not release_date and release_date_values:
        failures.append("release-candidate CITATION.cff must not declare date-released")

    expected = {
        "English README release": (readme, f"V{version.removesuffix('.0')}"),
        "Chinese README release": (readme_zh, f"V{version.removesuffix('.0')}"),
        "English release notes": (release_notes, f"V{version.removesuffix('.0')}"),
        "Chinese release notes": (release_notes_zh, f"V{version.removesuffix('.0')}"),
        "English validation snapshot": (release_notes, "Pre-Commit Validation Snapshot"),
        "Chinese validation snapshot": (release_notes_zh, "提交前验证快照"),
        "custom license identity": (license_text, "custom ReSearchOS license"),
    }
    if release_date:
        expected.update(
            {
                "CITATION.cff version": (citation, f'version: "{version}"'),
                "CITATION.cff release date": (citation, f'date-released: "{release_date}"'),
                "CHANGELOG release heading": (changelog, f"## [{version}] - {release_date}"),
            }
        )
    else:
        expected.update(
            {
                "CITATION.cff candidate version": (citation, f'version: "{CANDIDATE_VERSION}"'),
                "CHANGELOG candidate heading": (changelog, "## [Unreleased]"),
            }
        )
        if re.search(rf"^## \[{re.escape(version)}\] - ", changelog, re.MULTILINE):
            failures.append("release-candidate CHANGELOG must not declare the final version date")
    for label, (text, marker) in expected.items():
        if marker not in text:
            failures.append(f"{label} is missing or inconsistent: expected {marker!r}")
    # Bind both texts, their individual figures and the replay script to the release notes.
    expected = {f"docs/figures/capture_{case}.py" for case in ("learning", "network", "interaction")}
    for lang in ("en", "zh"):
        name = f"docs/technical-report.{lang}.md"
        expected.update((name, f"docs/technical-report-supplement.{lang}.md"))
        figures = re.findall(r"^!\[.*?\]\(([^)]+)\)", read(root, name), re.MULTILINE)
        labels = [f"{i:02}" for i in range(1, 14)] + ["A1", "A2"]
        if figures != [f"figures/architecture/v25-{lang}-{n}.png" for n in labels]:
            failures.append(f"V25 figure sequence mismatch: {name}")
        expected.update(f"docs/figures/architecture/v25-{lang}-{n}.png" for n in labels)
    lines = read(root, "docs/report-v25.sha256").splitlines()
    if any(not (root / path).is_file() for path in expected) or lines != [
        f"{sha256(root / path)}  {path}" for path in sorted(expected)
    ]:
        failures.append("V25 files missing or changed against the report manifest")
    english_hashes = declared_artifact_hashes(release_notes)
    chinese_hashes = declared_artifact_hashes(release_notes_zh)
    for relative in RELEASE_ARTIFACTS:
        artifact = root / relative
        if not artifact.is_file():
            failures.append(f"release artifact is missing: {relative}")
            continue
        actual_hash = sha256(artifact)
        for language, hashes in (("English", english_hashes), ("Chinese", chinese_hashes)):
            if hashes.get(relative) != actual_hash:
                failures.append(
                    f"{language} release artifact hash is missing or stale for {relative}: expected {actual_hash}"
                )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release-date",
        help="Validate final release metadata for this YYYY-MM-DD date; omit for release-candidate validation.",
    )
    parser.add_argument("--expected-commit", help="Require HEAD to equal this full commit hash.")
    parser.add_argument("--require-clean", action="store_true", help="Require a clean ref-bound worktree.")
    args = parser.parse_args()
    detected_date, stage_failures = detect_release_stage()
    release_date = args.release_date if args.release_date is not None else detected_date
    failures = list(stage_failures)
    if args.release_date is not None and detected_date != args.release_date:
        failures.append(
            f"explicit release date does not match CITATION.cff stage: expected {detected_date!r}, got {args.release_date!r}"
        )
    failures.extend(validate(release_date=release_date))
    failures.extend(
        invocation_failures(
            release_date=release_date,
            expected_commit=args.expected_commit,
            require_clean=args.require_clean,
        )
    )
    failures.extend(git_release_failures(ROOT, expected_commit=args.expected_commit, require_clean=args.require_clean))
    if failures:
        print("Release metadata validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    if release_date:
        print(f"OK: final release metadata is aligned for v{VERSION} ({release_date})")
    else:
        print(f"OK: release-candidate metadata is aligned for {CANDIDATE_VERSION} (no release date)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
