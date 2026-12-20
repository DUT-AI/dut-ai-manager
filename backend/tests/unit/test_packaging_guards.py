"""Packaging guards for the backend container image.

The Alembic migrations directory lives at ``backend/alembic`` and is copied to
``/app/alembic`` in the image, while ``/app`` is on ``PYTHONPATH``. If that
directory ever contains an ``__init__.py``, Python treats it as a regular
package and it shadows the installed ``alembic`` library, producing
``ModuleNotFoundError: No module named 'alembic.config'`` on container start.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def test_alembic_migrations_directory_is_not_a_python_package() -> None:
    migrations_dir = BACKEND_ROOT / "alembic"

    assert migrations_dir.is_dir()
    assert not (migrations_dir / "__init__.py").exists(), (
        "backend/alembic/__init__.py turns the migrations folder into a package "
        "that shadows the installed alembic package in the container"
    )


def test_alembic_config_import_is_not_shadowed_from_backend_root() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND_ROOT)

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import alembic, alembic.config; print(alembic.__file__)",
        ],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    imported_from = Path(result.stdout.strip()).resolve()
    assert migrations_dir_not_parent(imported_from), (
        f"alembic was imported from the migrations directory: {imported_from}"
    )


def migrations_dir_not_parent(path: Path) -> bool:
    return (BACKEND_ROOT / "alembic").resolve() not in path.parents


__all__ = [
    "migrations_dir_not_parent",
    "test_alembic_config_import_is_not_shadowed_from_backend_root",
    "test_alembic_migrations_directory_is_not_a_python_package",
]
