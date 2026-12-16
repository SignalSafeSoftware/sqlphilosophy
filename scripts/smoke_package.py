#!/usr/bin/env python3
"""Build wheel/sdist, twine check, install wheel in a clean venv, verify imports."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

IMPORT_MODULES = [
    "sqlphilosophy.sorting",
    "sqlphilosophy.sync.repository",
    "sqlphilosophy.sync.query",
    "sqlphilosophy.sql",
    "sqlphilosophy.query_selection",
    "sqlphilosophy.sync.read_repository",
    "sqlphilosophy.audit.model",
]

NAMED_IMPORTS: list[tuple[str, list[str]]] = [
    ("sqlphilosophy.sorting", ["ListQuery"]),
    ("sqlphilosophy.sync.repository", ["BaseRepository"]),
    ("sqlphilosophy.query_selection", ["QuerySelection", "QueryJoin", "QueryLock"]),
    ("sqlphilosophy.sync.read_repository", ["ReadModel", "ReadRepository"]),
    ("sqlphilosophy.audit.model", ["TimestampModel"]),
]

TYPED_PACKAGE = "sqlphilosophy"


def run(cmd: list[str], *, cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=cwd or ROOT, check=True)


def main() -> None:
    dist_dir = ROOT / "dist"
    if dist_dir.exists():
        shutil.rmtree(dist_dir)

    run([sys.executable, "-m", "build", "--no-isolation"])
    wheels = sorted(dist_dir.glob("*.whl"))
    if not wheels:
        raise SystemExit("smoke_package: no wheel produced")
    wheel = wheels[0]

    run([sys.executable, "-m", "twine", "check", "dist/*"])

    verify_sdist_contents(dist_dir)

    venv_dir = Path(tempfile.mkdtemp(prefix="smoke-venv-"))
    try:
        run([sys.executable, "-m", "venv", str(venv_dir)])
        pip = venv_dir / "bin" / "pip"
        run([str(pip), "install", "--only-binary", ":all:", str(wheel)])

        run(
            [
                str(venv_dir / "bin" / "python"),
                "-I",
                "-c",
                """
import importlib
import json
import sys

for module in json.loads(sys.argv[1]):
    loaded = importlib.import_module(module)
    print(f"Installed import verified: {loaded.__file__}")
for module, names in json.loads(sys.argv[2]):
    loaded = importlib.import_module(module)
    for name in names:
        if not hasattr(loaded, name):
            raise SystemExit(f"smoke_package: missing {module}.{name}")
""",
                json.dumps(IMPORT_MODULES),
                json.dumps(NAMED_IMPORTS),
            ],
            cwd=venv_dir,
        )

        verify_py_typed(wheel)

        print(f"smoke_package: OK ({wheel.name})")
    finally:
        shutil.rmtree(venv_dir, ignore_errors=True)
        shutil.rmtree(dist_dir, ignore_errors=True)


def verify_sdist_contents(dist_dir: Path) -> None:
    sdists = sorted(dist_dir.glob("*.tar.gz"))
    if not sdists:
        raise SystemExit("smoke_package: no sdist produced")

    with tarfile.open(sdists[0], "r:*") as archive:
        listing = archive.getnames()

    required_suffixes = ("README.md", "LICENSE", "py.typed", "VERSION")
    missing = [suffix for suffix in required_suffixes if not any(path.endswith(suffix) for path in listing)]
    if missing:
        raise SystemExit(f"smoke_package: sdist is missing required files: {missing}")

    test_paths = [entry for entry in listing if "/tests/" in entry or entry.endswith("/tests/")]
    if test_paths:
        raise SystemExit(
            f"smoke_package: sdist contains tests ({len(test_paths)} path(s), e.g. {test_paths[0]})",
        )

    print(f"sdist contents audit OK ({len(listing)} paths)")


def verify_py_typed(wheel: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        typed_entries = [name for name in archive.namelist() if name.endswith("/py.typed")]
        if not typed_entries:
            raise SystemExit(f"smoke_package: missing py.typed in {wheel.name}")
        expected_prefix = TYPED_PACKAGE.replace(".", "/") + "/"
        if not any(entry.startswith(expected_prefix) for entry in typed_entries):
            raise SystemExit(
                f"smoke_package: py.typed not found under {TYPED_PACKAGE} in {wheel.name}",
            )


if __name__ == "__main__":
    main()
