"""Architecture fitness functions for Phase 1 boundaries.

Verifies the 16-module, 10-tier DAG declared in ``backend/tach.toml`` and the
purity/immutability of every public ``contracts.py`` interface:

* 0 dependency cycles (topological sort).
* Callers only import ``app.<callee>.contracts`` when the edge is declared.
* No ``fastapi`` / ``starlette`` / ``sqlalchemy`` / ``.infrastructure`` /
  ``.application`` imports in strict Phase-1 files.
* Every DTO/Event is a frozen Pydantic model and every Port is a
  :class:`typing.Protocol` exposing only ``async def`` methods.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import tomllib
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.shared.domain.events import DomainEvent

BACKEND_ROOT = Path(__file__).resolve().parents[2]
TACH_PATH = BACKEND_ROOT / "tach.toml"

EXPECTED_MODULES: tuple[str, ...] = (
    "user",
    "rbac",
    "team",
    "auth",
    "meeting",
    "homework",
    "duty",
    "permission_request",
    "violation",
    "bonus_point",
    "zalo",
    "billing",
    "expense",
    "reminder",
    "report",
    "chatbot",
)

EXPECTED_TIERS: dict[str, int] = {
    "user": 1,
    "rbac": 2,
    "team": 2,
    "auth": 3,
    "meeting": 4,
    "homework": 4,
    "duty": 5,
    "permission_request": 6,
    "violation": 7,
    "bonus_point": 7,
    "zalo": 8,
    "billing": 8,
    "expense": 8,
    "reminder": 9,
    "report": 9,
    "chatbot": 10,
}

EXPECTED_DEPENDENCIES: dict[str, set[str]] = {
    "user": set(),
    "rbac": {"user"},
    "team": {"user"},
    "auth": {"user", "rbac"},
    "meeting": {"user", "team"},
    "homework": {"user", "team"},
    "duty": {"user", "team", "meeting"},
    "permission_request": {"user", "meeting", "homework"},
    "violation": {"user", "meeting", "homework", "duty", "permission_request"},
    "bonus_point": {"user", "meeting", "homework", "duty"},
    "zalo": {"user"},
    "billing": {"user", "team", "violation"},
    "expense": {"user", "team"},
    "reminder": {
        "user",
        "team",
        "meeting",
        "homework",
        "duty",
        "permission_request",
        "violation",
        "bonus_point",
        "billing",
        "zalo",
    },
    "report": {
        "user",
        "team",
        "meeting",
        "homework",
        "permission_request",
        "violation",
        "bonus_point",
        "billing",
        "expense",
    },
    "chatbot": {
        "user",
        "meeting",
        "homework",
        "duty",
        "permission_request",
        "violation",
        "bonus_point",
        "billing",
        "report",
    },
}

FORBIDDEN_IMPORT_ROOTS = frozenset({"fastapi", "starlette", "sqlalchemy"})
FORBIDDEN_IMPORT_FRAGMENTS = (".infrastructure", ".application")
# Shared-kernel packages that any layer may import.
SHARED_IMPORT_PREFIXES = ("app.core.", "app.shared.")

FORBIDDEN_LEGACY_FILES: tuple[str, ...] = (
    "app/core/context.py",
    "app/core/database.py",
    "app/core/events.py",
    "app/core/scheduler.py",
    "app/middleware/auth.py",
    "app/shared/domain/event_bus.py",
    "app/shared/infrastructure/database.py",
    "app/shared/infrastructure/base_repository.py",
    "app/shared/infrastructure/request_context.py",
)


def _load_tach_config() -> dict:
    with TACH_PATH.open("rb") as file:
        return tomllib.load(file)


def _module_map() -> dict[str, dict]:
    config = _load_tach_config()
    modules: dict[str, dict] = {}
    for module in config.get("modules", []):
        path = module["path"]
        assert path.startswith("app."), f"Unexpected module path: {path}"
        modules[path.removeprefix("app.")] = module
    return modules


def _imports_from_file(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def _assert_no_framework_leak(module_name: str, path: Path) -> None:
    for imported in _imports_from_file(path):
        root = imported.split(".", 1)[0]
        assert root not in FORBIDDEN_IMPORT_ROOTS, (
            f"{path} imports forbidden framework package '{imported}'"
        )
        assert not any(fragment in imported for fragment in FORBIDDEN_IMPORT_FRAGMENTS), (
            f"{path} imports forbidden layer '{imported}'"
        )


def test_tach_declares_exactly_the_16_modules() -> None:
    modules = _module_map()

    assert set(modules) == set(EXPECTED_MODULES)
    assert len(modules) == 16
    for name, module in modules.items():
        assert module.get("interfaces") == ["contracts.py"], (
            f"Module '{name}' must expose exactly one interface: contracts.py"
        )


def test_tach_dependencies_match_phase1_contract() -> None:
    modules = _module_map()

    for name, module in modules.items():
        declared = {
            dependency.removeprefix("app.")
            for dependency in module.get("depends_on", [])
        }
        assert declared == EXPECTED_DEPENDENCIES[name], (
            f"Unexpected depends_on for '{name}': {sorted(declared)}"
        )


def test_dag_has_zero_cycles() -> None:
    modules = _module_map()
    dependencies = {
        name: {dependency.removeprefix("app.") for dependency in module["depends_on"]}
        for name, module in modules.items()
    }

    for name, deps in dependencies.items():
        assert deps <= set(modules), f"'{name}' depends on unknown module(s): {deps}"

    indegree = {name: len(deps) for name, deps in dependencies.items()}
    ready = sorted(name for name, degree in indegree.items() if degree == 0)
    visited: list[str] = []

    while ready:
        current = ready.pop(0)
        visited.append(current)
        for name, deps in dependencies.items():
            if current in deps:
                indegree[name] -= 1
                if indegree[name] == 0:
                    ready.append(name)

    assert len(visited) == len(modules), (
        f"Dependency cycle detected among: {sorted(set(modules) - set(visited))}"
    )


def test_every_module_respects_its_dag_tier() -> None:
    modules = _module_map()

    assert set(EXPECTED_TIERS) == set(EXPECTED_MODULES)
    for name, module in modules.items():
        for dependency in module.get("depends_on", []):
            dependency_name = dependency.removeprefix("app.")
            assert EXPECTED_TIERS[dependency_name] < EXPECTED_TIERS[name], (
                f"Tier violation: '{name}' (tier {EXPECTED_TIERS[name]}) depends on "
                f"'{dependency_name}' (tier {EXPECTED_TIERS[dependency_name]})"
            )


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_contracts_file_exists(module_name: str) -> None:
    path = BACKEND_ROOT / "app" / module_name / "contracts.py"
    assert path.is_file(), f"Missing public interface: {path}"


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_contracts_only_import_declared_lower_tier_contracts(
    module_name: str,
) -> None:
    path = BACKEND_ROOT / "app" / module_name / "contracts.py"
    allowed = EXPECTED_DEPENDENCIES[module_name]

    for imported in _imports_from_file(path):
        if imported.startswith(SHARED_IMPORT_PREFIXES):
            continue
        if not imported.startswith("app."):
            continue

        target = imported.removeprefix("app.").split(".", 1)[0]
        assert target != module_name, (
            f"{path} must not import from its own module namespace: '{imported}'"
        )
        assert imported == f"app.{target}.contracts", (
            f"{path} must only import 'app.<module>.contracts', found '{imported}'"
        )
        assert target in allowed, (
            f"{path} imports '{imported}' but '{target}' is not in depends_on"
        )


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_contracts_have_no_framework_or_layer_leaks(module_name: str) -> None:
    _assert_no_framework_leak(
        module_name, BACKEND_ROOT / "app" / module_name / "contracts.py"
    )


STRICT_MODULE_PATHS: tuple[str, ...] = (
    "app/user",
    "app/rbac",
    "app/team",
    "app/auth",
    "app/meeting",
    "app/homework",
    "app/duty",
    "app/permission_request",
    "app/violation",
    "app/bonus_point",
    "app/zalo",
    "app/billing",
    "app/expense",
    "app/reminder",
    "app/report",
    "app/chatbot",
)
SHARED_UTILITY_IMPORT_PREFIXES = ("app.core.", "app.shared.", "app.utils.")


def _strict_python_files(relative_path: str) -> list[Path]:
    path = BACKEND_ROOT / relative_path
    if path.is_dir():
        return sorted(path.rglob("*.py"))
    return [path]


def test_strict_enforced_paths_are_framework_free() -> None:
    config = _load_tach_config()
    strict_paths = config["project"]["strict_enforced_paths"]

    assert strict_paths, "strict_enforced_paths must not be empty"
    for relative_path in strict_paths:
        path = BACKEND_ROOT / relative_path
        assert path.exists(), f"Strict-enforced path is missing: {path}"
        if path.is_dir():
            assert _strict_python_files(relative_path), (
                f"Strict module directory has no Python files: {path}"
            )
        else:
            _assert_no_framework_leak(relative_path, path)


def test_strict_enforced_paths_include_phase3_module_directories() -> None:
    config = _load_tach_config()
    strict_paths = set(config["project"]["strict_enforced_paths"])

    for module_path in STRICT_MODULE_PATHS:
        assert module_path in strict_paths, (
            f"Missing strict-enforced module directory: {module_path}"
        )


def test_strict_module_domain_and_application_are_framework_free() -> None:
    for relative_path in STRICT_MODULE_PATHS:
        module_name = relative_path.removeprefix("app/")
        for layer in ("domain", "application"):
            layer_dir = BACKEND_ROOT / relative_path / layer
            if not layer_dir.is_dir():
                continue
            for python_file in sorted(layer_dir.rglob("*.py")):
                for imported in _imports_from_file(python_file):
                    root = imported.split(".", 1)[0]
                    assert root not in FORBIDDEN_IMPORT_ROOTS, (
                        f"{python_file} imports forbidden framework "
                        f"package '{imported}' in {module_name}.{layer}"
                    )


def test_strict_module_files_only_use_contracts_of_declared_dependencies() -> None:
    config = _load_tach_config()
    strict_paths = set(config["project"]["strict_enforced_paths"])
    modules = _module_map()

    for relative_path in STRICT_MODULE_PATHS:
        assert relative_path in strict_paths
        module_name = relative_path.removeprefix("app/")
        allowed_dependencies = EXPECTED_DEPENDENCIES[module_name]
        assert module_name in modules

        for python_file in _strict_python_files(relative_path):
            for imported in _imports_from_file(python_file):
                if imported.startswith(SHARED_UTILITY_IMPORT_PREFIXES):
                    continue
                if not imported.startswith("app."):
                    continue

                target = imported.removeprefix("app.").split(".", 1)[0]
                if target == module_name:
                    continue
                assert imported == f"app.{target}.contracts", (
                    f"{python_file} must only import 'app.<module>.contracts' "
                    f"across module boundaries, found '{imported}'"
                )
                assert target in allowed_dependencies, (
                    f"{python_file} imports '{imported}' but '{target}' is not "
                    f"in {module_name}.depends_on"
                )


def test_auth_module_never_imports_zalo_implementation() -> None:
    for python_file in _strict_python_files("app/auth"):
        for imported in _imports_from_file(python_file):
            assert not (
                imported == "app.zalo" or imported.startswith("app.zalo.")
            ), f"{python_file} must not import Zalo internals: '{imported}'"


def test_forbidden_legacy_files_never_reappear() -> None:
    config = _load_tach_config()
    declared = tuple(config["project"]["forbidden_legacy_files"])

    assert set(declared) == set(FORBIDDEN_LEGACY_FILES)
    for relative_path in declared:
        path = BACKEND_ROOT / relative_path
        assert not path.exists(), f"Forbidden legacy file reappeared: {path}"


def test_shared_domain_is_completely_framework_free() -> None:
    domain_dir = BACKEND_ROOT / "app" / "shared" / "domain"

    python_files = sorted(domain_dir.glob("*.py"))
    assert python_files, "app/shared/domain must contain domain modules"

    for path in python_files:
        _assert_no_framework_leak(path.name, path)


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_contracts_runtime_invariants(module_name: str) -> None:
    module = importlib.import_module(f"app.{module_name}.contracts")

    for name, member in vars(module).items():
        if name.startswith("_") or not inspect.isclass(member):
            continue
        if member.__module__ != module.__name__:
            continue

        if name.endswith("Port"):
            assert getattr(member, "_is_protocol", False) is True, (
                f"{module.__name__}.{name} must be a typing.Protocol"
            )
            for method_name, method in vars(member).items():
                if method_name.startswith("_"):
                    continue
                if inspect.isfunction(method):
                    assert inspect.iscoroutinefunction(method), (
                        f"{module.__name__}.{name}.{method_name} must be 'async def'"
                    )
            continue

        assert issubclass(member, BaseModel), (
            f"{module.__name__}.{name} must be a Pydantic BaseModel"
        )
        assert member.model_config.get("frozen") is True, (
            f"{module.__name__}.{name} must declare ConfigDict(frozen=True)"
        )
        if name.endswith("Event"):
            assert issubclass(member, DomainEvent), (
                f"{module.__name__}.{name} must inherit DomainEvent"
            )
