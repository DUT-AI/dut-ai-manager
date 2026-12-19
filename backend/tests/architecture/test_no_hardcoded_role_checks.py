"""Architecture guard: forbid hard-coded role-name permission checks."""

from __future__ import annotations

import re
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
APP_ROOT = BACKEND_ROOT / "app"

FORBIDDEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bhas_any_role\b"),
    re.compile(r"\.is_manager\b"),
    re.compile(r"\b_is_admin\b"),
    re.compile(r"\broles_lower\b", re.IGNORECASE),
    re.compile(
        r"role_names[^\n]*(?:admin|superadmin|\bhr\b|\bleader\b|\bmanager\b)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:admin|superadmin|\bhr\b|\bleader\b|\bmanager\b)[^\n]*role_names",
        re.IGNORECASE,
    ),
)


def _python_files() -> list[Path]:
    return sorted(path for path in APP_ROOT.rglob("*.py") if "__pycache__" not in path.parts)


def test_no_hardcoded_role_permission_checks_in_app() -> None:
    violations: list[str] = []
    for python_file in _python_files():
        source_lines = python_file.read_text(encoding="utf-8").splitlines()
        for line_number, line in enumerate(source_lines, start=1):
            for pattern in FORBIDDEN_PATTERNS:
                if pattern.search(line):
                    violations.append(
                        f"{python_file.relative_to(BACKEND_ROOT)}:{line_number}: "
                        f"{line.strip()}"
                    )
                    break

    assert not violations, (
        "Hard-coded role-name permission checks are forbidden:\n"
        + "\n".join(violations)
    )
