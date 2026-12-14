"""The full-lock audit must retain all registry versions and their real hashes."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest
from scripts.audit_requirements import locked_requirements


def test_locked_requirements_include_all_registry_versions_and_unique_hashes() -> None:
    packages = [
        {"name": "local", "version": "1", "source": {"editable": "."}},
        {
            "name": "library",
            "version": "2",
            "source": {"registry": "https://pypi.org/simple"},
            "sdist": {"hash": "sha256:b"},
            "wheels": [{"hash": "sha256:a"}, {"hash": "sha256:b"}],
        },
        {
            "name": "library",
            "version": "3",
            "source": {"registry": "https://pypi.org/simple"},
            "wheels": [{"hash": "sha256:c"}],
        },
    ]
    assert locked_requirements(packages) == ("library==2 --hash=sha256:a --hash=sha256:b\nlibrary==3 --hash=sha256:c\n")


def test_hashless_registry_package_fails_before_audit() -> None:
    with pytest.raises(ValueError, match="Missing locked hashes for missing"):
        locked_requirements([{"name": "missing", "version": "1", "source": {"registry": "https://pypi.org/simple"}}])


def test_command_exports_the_actual_lock_into_runner_temporary_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "audit_requirements.py"), run_name="__main__")
    lines = (tmp_path / "sqlphilosophy-audit.txt").read_text(encoding="utf-8").splitlines()
    assert any(line.startswith("sqlalchemy==2.1.10 --hash=sha256:") for line in lines)
    assert any(line.startswith("servicephilosophy==0.1.3 --hash=sha256:") for line in lines)
    assert all(" --hash=sha256:" in line for line in lines)
    assert not any(line.startswith("sqlphilosophy==") for line in lines)
