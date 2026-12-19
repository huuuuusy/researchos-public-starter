#!/usr/bin/env python3
"""Validate the public controlled-evolution contract and privacy boundary."""

from __future__ import annotations

import json
from pathlib import Path

from researchos_data.maintenance_pipeline import (
    FULL_REVIEW_MARKDOWN_RATIO,
    MAX_CHANGED_PATHS,
    MAX_VISIBLE_PATHS,
    RESEARCHOS_MAINTENANCE_STEPS,
    maintenance_plan,
)


ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "09_templates/data_contracts/researchos-evolution-control-v1.json"
DOC_EN = ROOT / "docs/self-evolution-control-plane.en.md"
DOC_ZH = ROOT / "docs/self-evolution-control-plane.zh.md"
PLANNER_PATH = ROOT / "scripts/researchos_server/evolution_planner.py"
RUNNER_PATH = ROOT / "scripts/researchos_server/auto_update_runner.py"
CLI_PATH = ROOT / "scripts/plan_evolution.py"
PLUGIN_MANIFEST_PATH = ROOT / "config/plugins/system-stewardship.json"
EXECUTION_POLICIES = {"observe", "safe_refresh", "manual_heavy", "network_manual"}
COSTS = {"small", "medium", "large"}


def relative_write_allowed(path: str, allowed_prefixes: tuple[str, ...]) -> bool:
    normalized = str(path or "").replace("\\", "/")
    return bool(normalized) and not normalized.startswith("/") and ".." not in Path(normalized).parts and normalized.startswith(allowed_prefixes)


def failures() -> list[str]:
    issues: list[str] = []
    required_paths = (CONTRACT_PATH, DOC_EN, DOC_ZH, PLANNER_PATH, RUNNER_PATH, CLI_PATH, PLUGIN_MANIFEST_PATH)
    for path in required_paths:
        if not path.exists():
            issues.append(f"missing public evolution control file: {path.relative_to(ROOT)}")
    if issues:
        return issues
    try:
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return [f"invalid evolution contract JSON: {error}"]
    if contract.get("schema_id") != "researchos-evolution-control-v1":
        issues.append("evolution contract schema id drifted")
    if contract.get("version") != "1.1.0":
        issues.append("public evolution contract version must include derived-write rollback")
    if not any("retains snapshots for reconciliation" in item for item in contract.get("invariants", [])):
        issues.append("public evolution contract must preserve changed targets and recovery evidence without write attribution")
    if not any("unresolved manual candidate remains visible" in item and "defer retains" in item for item in contract.get("invariants", [])):
        issues.append("public evolution contract must preserve deferred manual candidates until exact rejection")
    if not any("declares its actual repository relative write owners" in item for item in contract.get("invariants", [])):
        issues.append("public evolution contract must require truthful declared write owners")
    limits = contract.get("limits", {})
    if limits.get("max_changed_paths") != MAX_CHANGED_PATHS or limits.get("max_visible_paths") != MAX_VISIBLE_PATHS:
        issues.append("evolution contract path limits drifted")
    if limits.get("full_review_tracked_markdown_ratio") != FULL_REVIEW_MARKDOWN_RATIO:
        issues.append("evolution contract Markdown ratio drifted")
    required_fields = set(contract.get("step_required_fields", []))
    ids = [str(step.get("id", "")) for step in RESEARCHOS_MAINTENANCE_STEPS]
    if len(ids) != len(set(ids)) or any(not step_id for step_id in ids):
        issues.append("public maintenance step ids must be unique and non-empty")
    safe_prefixes = tuple(contract.get("derived_prefixes", [])) + tuple(contract.get("runtime_prefixes", []))
    seen: set[str] = set()
    for step in RESEARCHOS_MAINTENANCE_STEPS:
        step_id = str(step.get("id", "unknown"))
        missing = sorted(required_fields - set(step))
        if missing:
            issues.append(f"public maintenance step {step_id} missing fields: {', '.join(missing)}")
        if step.get("execution_policy") not in EXECUTION_POLICIES or step.get("cost") not in COSTS:
            issues.append(f"public maintenance step {step_id} has invalid policy or cost")
        if not step.get("triggers"):
            issues.append(f"public maintenance step {step_id} must declare triggers")
        for dependency in step.get("depends_on", ()):
            if dependency not in seen:
                issues.append(f"public maintenance step {step_id} dependency must exist earlier: {dependency}")
        if step.get("execution_policy") == "observe" and step.get("writes"):
            issues.append(f"observe step {step_id} must not write files")
        if step.get("execution_policy") == "safe_refresh":
            for write in step.get("writes", ()):
                if not relative_write_allowed(str(write), safe_prefixes):
                    issues.append(f"safe public refresh {step_id} writes outside derived/runtime owners: {write}")
        seen.add(step_id)
    no_change = maintenance_plan([], runtime_mode="public_starter")
    if no_change.get("status") != "up_to_date" or no_change.get("selected_step_ids"):
        issues.append("empty public change set must produce no work")
    public_plan = maintenance_plan(["docs/self-evolution-control-plane.en.md"], runtime_mode="public_starter")
    personal_plan = maintenance_plan(["docs/self-evolution-control-plane.en.md"], runtime_mode="personal_vault")
    if "build_public_starter_data" not in public_plan.get("selected_step_ids", []) or "build_personal_vault_data" in public_plan.get("selected_step_ids", []):
        issues.append("public-starter plan must select only the public projection owner")
    if public_plan.get("risk_tier") != "E1":
        issues.append("public generated projection refresh must remain E1")
    if "build_personal_vault_data" not in personal_plan.get("selected_step_ids", []) or "build_public_starter_data" in personal_plan.get("selected_step_ids", []):
        issues.append("personal-vault plan must select only the local projection owner")
    code_plan = maintenance_plan(["scripts/start_researchos.py"], runtime_mode="public_starter")
    if "validate_agent_architecture" not in code_plan.get("selected_step_ids", []):
        issues.append("public code changes must select Agent architecture validation")
    if code_plan.get("risk_tier") != "E0":
        issues.append("read-only validation of public code changes must remain E0")
    traversal_plan = maintenance_plan(["../outside.md", "/absolute/path.md"], runtime_mode="public_starter")
    if traversal_plan.get("changed_path_count"):
        issues.append("public evolution planning must reject absolute and traversal paths")
    plugin = json.loads(PLUGIN_MANIFEST_PATH.read_text(encoding="utf-8"))
    authority = plugin.get("authority", {})
    if plugin.get("public_safe") is not True or "public_starter" not in plugin.get("available_in", []):
        issues.append("public system stewardship plugin must be explicitly public-safe")
    if authority.get("requires_human_confirmation") is not True or authority.get("writeback_route") != "review":
        issues.append("public system stewardship plugin must remain candidate-before-confirmation")
    task_ids = [item.get("id") for item in plugin.get("contributions", {}).get("tasks", [])]
    if task_ids != ["system_evolution_review"]:
        issues.append("public system evolution task must have one native system_stewardship manifest owner")
    if "06_active_context/work_state/evolution/" not in (ROOT / ".gitignore").read_text(encoding="utf-8"):
        issues.append("public evolution checkpoint must remain Git-ignored")
    runner_source = RUNNER_PATH.read_text(encoding="utf-8")
    if "WriteSnapshot.capture" not in runner_source or '"rollback": rollback' not in runner_source:
        issues.append("public maintenance runner must capture declared writes and report recovery after failed safe refresh")
    planner_source = PLANNER_PATH.read_text(encoding="utf-8")
    if "merge_pending_manual" not in planner_source or "ctime_ns" not in planner_source:
        issues.append("public evolution planner must preserve pending candidates and fingerprint metadata changes")
    cli_source = CLI_PATH.read_text(encoding="utf-8")
    if 'choices=("public_starter", "personal_vault")' not in cli_source or 'default="public_starter"' not in cli_source:
        issues.append("public evolution CLI must not expose private runtime mode")
    return issues


def main() -> int:
    issues = failures()
    if issues:
        print("Public evolution control validation failed:")
        for issue in issues:
            print(f"- {issue}")
        return 1
    print(f"OK: public controlled evolution validated ({len(RESEARCHOS_MAINTENANCE_STEPS)} fixed maintenance steps)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
