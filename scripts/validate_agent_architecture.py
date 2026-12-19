#!/usr/bin/env python3
# ResearchOS maintenance header.
# English: Validates Agent-facing code routes, runtime reachability, and owner budgets.
"""Fail closed when the public code map drifts away from the executable package."""

from __future__ import annotations

import ast
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENT_MAPS = ("docs/system-reference.en.md", "docs/system-reference.zh.md")
REMOVED_PYTHON_PATHS = (
    "scripts/researchos_server/model_provider.py",
    "scripts/researchos_venue_index.py",
)
LEGACY_CASE_GLOBS = ("fake-*.md", "walkthrough*.md", "example-original-developer-*.md")
OWNER_LINE_BUDGETS = {
    "scripts/build_public_starter_data.py": 1060,
    "scripts/ros.py": 2200,  # v1.6 review fixes and relay tiers added about 60 lines; splitting is planned for v1.6.1
}
PYTHON_PACKAGE_BUDGETS = {"researchos_kernel": 750, "researchos_adapters": 600, "researchos_server": 1200}
REQUIRED_MAP_TOKENS = (
    "scripts/start_researchos.py",
    "scripts/build_public_starter_data.py",
    "scripts/research_agenda_projection.py",
    "scripts/plan_context.py",
    "scripts/validate_agent_architecture.py",
    "scripts/plan_evolution.py",
    "scripts/researchos_server/evolution_planner.py",
    "scripts/researchos_kernel/result_contract.py",
    "scripts/researchos_adapters/policy_gateway.py",
    "scripts/researchos_adapters/provider_adapter.py",
    "scripts/researchos_adapters/filesystem_staging.py",
    "scripts/researchos_adapters/run_state.py",
    "scripts/researchos_kernel/task_envelope.py",
    "scripts/validate_evolution_control.py",
)


def parse_imports(path: Path) -> list[tuple[int, str, tuple[str, ...]]]:
    """Return (relative level, module, imported names) without importing code."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[tuple[int, str, tuple[str, ...]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((0, alias.name, ()) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append((node.level, node.module or "", tuple(alias.name for alias in node.names)))
    return imports


# v1.7: the Dashboard server was the only top-level caller of the runner; the runner and what it imports stay as a kept boundary.
RUNNER_BOUNDARY_ROOTS = {("researchos_server", "codex_runner")}
REACHABILITY_PACKAGES = ("researchos_kernel", "researchos_adapters", "researchos_server")


def package_dependencies(path: Path, package: str) -> set[str]:
    """Modules of ``package`` that ``path`` imports, absolute or (inside the package) relative."""
    dependencies: set[str] = set()
    for level, module, names in parse_imports(path):
        if module.startswith(f"{package}."):
            dependencies.add(module.split(".", 1)[1].split(".", 1)[0])
        elif module == package:
            dependencies.update(name.split(".", 1)[0] for name in names)
        elif level == 1 and path.parent.name == package:
            if module:
                dependencies.add(module.split(".", 1)[0])
            else:
                dependencies.update(name.split(".", 1)[0] for name in names)
    return dependencies


def validate_dependency_direction(root: Path) -> list[str]:
    """Dependencies point inward: the kernel imports nothing outside itself, the adapters nothing from the server."""
    scripts = root / "scripts"
    local = {path.stem for path in scripts.glob("*.py")} | {
        path.name for path in scripts.iterdir() if (path / "__init__.py").is_file()
    }
    failures: list[str] = []
    for package, forbidden in (
        ("researchos_kernel", local - {"researchos_kernel"}),
        ("researchos_adapters", {"researchos_server"}),
    ):
        for path in sorted((scripts / package).glob("*.py")):
            for level, module, _ in parse_imports(path):
                top = module.split(".", 1)[0]
                if level == 0 and top in forbidden:
                    failures.append(f"{path.relative_to(root)}: imports {module}; {package} must not depend on {top}")
    return failures


def validate_python_routes(root: Path) -> tuple[list[str], dict[str, int], int]:
    failures: list[str] = []
    scripts = root / "scripts"
    # The supported data helpers are the modules in scripts/researchos_data/; each must be named in both code
    # maps, so a helper cannot be added (or reintroduced) without being documented.
    supported_data = {path.name for path in (scripts / "researchos_data").glob("*.py") if path.name != "__init__.py"}
    maps = {relative: (root / relative).read_text(encoding="utf-8") for relative in AGENT_MAPS if (root / relative).exists()}
    unsupported_data = [name for name in sorted(supported_data) if any(name not in text for text in maps.values())]
    for name in unsupported_data:
        failures.append(f"scripts/researchos_data/{name}: data helper is not named in the code maps {', '.join(AGENT_MAPS)}")
    removed_python = [root / relative for relative in REMOVED_PYTHON_PATHS if (root / relative).exists()]
    for path in removed_python:
        failures.append(f"{path.relative_to(root)}: removed compatibility module was reintroduced")

    public_python = [
        path
        for path in scripts.rglob("*.py")
        if "__pycache__" not in path.parts
        and path.parent.name != "researchos_data"
    ]
    maintenance_import_seen = False
    for path in public_python:
        try:
            imports = parse_imports(path)
        except SyntaxError as error:
            failures.append(f"{path.relative_to(root)}: cannot parse Python: {error}")
            continue
        for level, module, names in imports:
            if module == "researchos_data":
                failures.append(f"{path.relative_to(root)}: broad researchos_data import bypasses the supported-module boundary")
            elif module.startswith("researchos_data."):
                imported = f"{module.split('.', 1)[1].split('.', 1)[0]}.py"
                if imported not in supported_data:
                    failures.append(f"{path.relative_to(root)}: imports removed/unsupported module {module}")
                else:
                    maintenance_import_seen = True
            if module == "researchos_venue_index" or module.startswith("researchos_venue_index."):
                failures.append(f"{path.relative_to(root)}: imports removed module {module}")
            if module == "researchos_server.model_provider" or module.startswith("researchos_server.model_provider."):
                failures.append(f"{path.relative_to(root)}: imports removed module {module}")
            if level == 1 and path.parent.name == "researchos_server" and module == "model_provider":
                failures.append(f"{path.relative_to(root)}: imports removed module .model_provider")
            if level == 1 and path.parent.name == "researchos_server" and not module and "model_provider" in names:
                failures.append(f"{path.relative_to(root)}: imports removed module .model_provider")
    if not maintenance_import_seen:
        failures.append("supported maintenance_pipeline.py is not imported by a public runtime module")

    # Reachability runs over every module of the three packages: a kernel or adapter module is reached
    # through a script, a server module or another package's module, never only through a test.
    modules = {
        (package, path.stem): path
        for package in (*REACHABILITY_PACKAGES, "researchos_data")
        for path in (scripts / package).glob("*.py")
        if path.name != "__init__.py"
    }
    graph = {
        key: {(package, name) for package in REACHABILITY_PACKAGES
              for name in package_dependencies(path, package) if (package, name) in modules}
        for key, path in modules.items()
    }
    roots = {
        (package, name)
        for path in scripts.glob("*.py")
        for package in REACHABILITY_PACKAGES
        for name in package_dependencies(path, package)
        if (package, name) in modules
    }
    roots |= {key for key in modules if key[0] == "researchos_data"}  # each one is documented in the code maps
    roots |= RUNNER_BOUNDARY_ROOTS
    reachable: set[tuple[str, str]] = set()
    queue = deque(sorted(roots))
    while queue:
        key = queue.popleft()
        if key in reachable:
            continue
        reachable.add(key)
        queue.extend(sorted(graph.get(key, set()) - reachable))
    for package, name in sorted(set(modules) - reachable):
        if package != "researchos_data":
            failures.append(f"scripts/{package}/{name}.py: no supported top-level runtime or validator can reach this module")
    reached = {package: sum(1 for key in reachable if key[0] == package) for package in REACHABILITY_PACKAGES}

    return failures, reached, len(unsupported_data) + len(removed_python)


def validate_module_docstrings(root: Path) -> list[str]:
    """Every Python module under scripts/ opens with a docstring saying what it owns."""
    failures: list[str] = []
    for path in sorted((root / "scripts").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            documented = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) is not None
        except SyntaxError:
            continue  # reported by the reachability check
        if not documented:
            failures.append(f"{path.relative_to(root)}: missing module docstring")
    return failures


def validate_agent_docs_and_budgets(root: Path) -> list[str]:
    failures: list[str] = []
    for relative in AGENT_MAPS:
        path = root / relative
        if not path.exists():
            failures.append(f"missing Agent code map: {relative}")
            continue
        text = path.read_text(encoding="utf-8")
        for token in REQUIRED_MAP_TOKENS:
            if token not in text:
                failures.append(f"{relative}: missing owner token {token}")
    for relative, budget in OWNER_LINE_BUDGETS.items():
        path = root / relative
        if not path.exists():
            failures.append(f"missing owner file: {relative}")
            continue
        count = len(path.read_text(encoding="utf-8").splitlines())
        if count > budget:
            failures.append(f"{relative}: {count} lines exceeds Agent owner budget {budget}; extract behavior before adding more")
    for package, budget in PYTHON_PACKAGE_BUDGETS.items():
        for path in sorted((root / "scripts" / package).glob("*.py")):
            if path.name == "__init__.py":
                continue
            count = len(path.read_text(encoding="utf-8").splitlines())
            if count > budget:
                failures.append(f"{path.relative_to(root)}: {count} lines exceeds Python owner budget {budget}")
    return failures


def validate_removed_cases(root: Path) -> tuple[list[str], int]:
    failures: list[str] = []
    starter = root / "08_exports" / "public_starter"
    legacy = sorted({path for pattern in LEGACY_CASE_GLOBS for path in starter.glob(pattern)})
    for path in legacy:
        failures.append(f"{path.relative_to(root)}: legacy case was reintroduced after the hard-delete checkpoint")
    generated = root / "08_exports" / "public_starter" / "generated-public-starter-data.json"
    generated_text = generated.read_text(encoding="utf-8") if generated.exists() else ""
    for marker in ("/fake-", "example-original-developer-", "/walkthrough.md", "/walkthrough.zh.md"):
        if marker in generated_text:
            failures.append(f"generated data contains removed legacy marker: {marker}")
    return failures, len(legacy)


def validate_conversation_material_boundaries(root: Path) -> list[str]:
    failures: list[str] = []
    planner = (root / "scripts" / "plan_context.py").read_text(encoding="utf-8")
    if "with_conversation_contract" not in planner:
        failures.append("scripts/plan_context.py: missing shared conversation authority contract")
    if "researchos_data.public_conversation_catalog" not in planner:
        failures.append("scripts/plan_context.py: built-in public conversation catalog is not explicit")
    if "build_public_starter_data" in planner:
        failures.append("scripts/plan_context.py: conversation entrypoint must not depend on the projection builder")
    return failures


def validate(root: Path = ROOT) -> tuple[list[str], dict[str, int]]:
    failures, reached, removed_python_count = validate_python_routes(root)
    failures.extend(validate_dependency_direction(root))
    failures.extend(validate_module_docstrings(root))
    removed_case_failures, removed_case_count = validate_removed_cases(root)
    failures.extend(validate_agent_docs_and_budgets(root))
    failures.extend(validate_conversation_material_boundaries(root))
    failures.extend(removed_case_failures)
    return failures, {
        "reachable_kernel_modules": reached["researchos_kernel"],
        "reachable_adapter_modules": reached["researchos_adapters"],
        "reachable_server_modules": reached["researchos_server"],
        "removed_python_reintroduced": removed_python_count,
        "legacy_cases_reintroduced": removed_case_count,
    }


def main() -> int:
    failures, counts = validate()
    if failures:
        print("Agent architecture validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(
        "OK: Agent architecture validated ("
        f"{counts['reachable_kernel_modules']} kernel, {counts['reachable_adapter_modules']} adapter and "
        f"{counts['reachable_server_modules']} server modules reachable; "
        f"{counts['removed_python_reintroduced']} removed Python files reintroduced; "
        f"{counts['legacy_cases_reintroduced']} legacy cases reintroduced)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
