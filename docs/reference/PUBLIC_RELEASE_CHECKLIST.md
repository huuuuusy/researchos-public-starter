<p align="right">
  <strong>English</strong> | <a href="PUBLIC_RELEASE_CHECKLIST.zh.md">中文</a>
</p>

# Public Release Checklist

- [ ] Run `python3 scripts/build_public_starter_data.py --check` after the approved rebuild; do not accept hashes alone as source-freshness evidence.
- [ ] Confirm that the public repository is a separate git project.
- [ ] Confirm the root license is the custom `ReSearchOS Source-Available Research License`, not a PolyForm license.
- [ ] Confirm `docs/reference/COMMERCIAL_USE.md` names an intentional public contact route for written permission.
- [ ] Confirm that `corpus/` is empty or contains only public-safe notes.
- [ ] Confirm that all demo materials are fictional, sanitized, or explicitly approved for public release.
- [ ] Confirm that key Markdown documents have separate English and Chinese versions.
- [ ] Confirm that English documents do not contain Chinese prose.
- [ ] Confirm that Chinese documents are written primarily in Chinese, except for code names, paths, commands, product names, and necessary technical identifiers.
- [ ] Run `python3 scripts/build_public_starter_data.py --write`, then run every step of `.github/workflows/validate.yml`, which is the CI for this repository: projection builds, the boundary and contract validators, and the Python regression suite. Locally, run its `validate_release_metadata.py` step with `--expected-commit "$(git rev-parse HEAD)" --require-clean` on a committed, clean working tree.
- [ ] From the `validate_task_extensions.py` and `validate_agent_architecture.py` results, confirm disabled examples stay inactive, no public extension bypasses authority or sensitivity rules, removed compatibility/demo routes were not reintroduced, and owner budgets pass.
- [ ] Run `python3 scripts/plan_context.py --list --lang en` and the selected-language counterpart to confirm core and enabled extension routes are reachable without loading frozen-language task copy.
- [ ] Confirm the safety scan covers code as well as docs and catches local paths, secrets, sensitive real people, and blocked private semantics.
- [ ] Confirm there is no sibling private-repository name or path, federation/catalog metadata, operator identifier, request receipt, or shared runtime state.
- [ ] Confirm public task extensions remain local declarative descriptors and do not discover or call private systems.
- [ ] Run `python3 scripts/ros_demo.py` and `python3 scripts/ros_demo.py --lang zh-CN` and check that what they print matches the README and the first-run guide.
- [ ] Separately verify the existing Agent/CLI task/result boundary, explicit writeback candidate, continuity receipt and human confirmation. Check the applicable human-interaction acceptance and accessibility requirements and keep incomplete items open. Never present an old browser task as current project truth.
- [ ] Confirm this repository's default runtime is `copy_only`, performs no local Codex probe, rejects every runner submission to the `codex` or `claude_code` provider without starting a thread or command, and emits copy-ready handoff; separately verify that personal-vault mode dispatches nothing either and that its `--check` only reports whether a CLI is usable.
- [ ] Start from a clean copied folder and verify both the one-command demo route and a small personal-vault fixture: in a vault made with `--init`, `ros admit` writes on `y`, writes nothing on `n`, and `--rollback` undoes the write; the demo vaults stay unchanged.

Before tagging a release:

- [ ] Refresh the validation snapshot in `docs/releases/v<version>.md` and its Chinese counterpart against the final commit; do not reuse worktree counts or digests after a release-sensitive change.
- [ ] On the final clean commit, run `python3 scripts/validate_release_metadata.py --release-date YYYY-MM-DD --expected-commit "$(git rev-parse HEAD)" --require-clean`; this binds final metadata, checked artifact digests, and release evidence to the exact ref without embedding a self-referential commit hash in generated files.
- [ ] Confirm the GitHub description no longer names an obsolete version and add public-safe topics.
- [ ] Record explicit maintainer decisions for the public project name, attribution, contact route, repository description/topics, and exact tag/Release.
- [ ] After approval, enable private vulnerability reporting, create the signed-off release tag/Release, and verify the public page while signed out.

For the Chinese version, read `docs/reference/PUBLIC_RELEASE_CHECKLIST.zh.md`.
