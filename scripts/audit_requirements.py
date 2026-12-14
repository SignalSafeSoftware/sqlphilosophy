"""Export every locked registry package with its recorded distribution hashes."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import TypedDict


class Distribution(TypedDict):
    hash: str


class PackageSource(TypedDict, total=False):
    registry: str


class LockedPackage(TypedDict):
    name: str
    version: str
    source: PackageSource
    sdist: Distribution
    wheels: list[Distribution]


def locked_requirements(packages: list[LockedPackage]) -> str:
    lines = []
    for package in packages:
        if "registry" not in package["source"]:
            continue
        distributions = [package.get("sdist"), *package.get("wheels", [])]
        hashes = sorted({item["hash"] for item in distributions if item})
        if not hashes:
            raise ValueError(f"Missing locked hashes for {package['name']}")
        lines.append(f"{package['name']}=={package['version']}" + "".join(f" --hash={value}" for value in hashes))
    return "\n".join(lines) + "\n"


def main() -> None:
    lock = tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))
    requirements = Path(os.environ["RUNNER_TEMP"]) / "sqlphilosophy-audit.txt"
    requirements.write_text(locked_requirements(lock["package"]), encoding="utf-8")


if __name__ == "__main__":
    main()
