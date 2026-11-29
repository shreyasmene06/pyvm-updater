"""Read a deliberately small requirements format from a Git snapshot."""

from __future__ import annotations

import re
import shutil
import tarfile
from pathlib import Path, PurePosixPath

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version


class MigrationError(Exception):
    """A migration could not be run or interpreted."""


def extract_snapshot(archive: Path, folder: Path) -> None:
    """Extract only regular files and directories into an empty directory."""
    folder.mkdir()
    with tarfile.open(archive, "r:") as source:
        for entry in source:
            path = PurePosixPath(entry.name)
            if path.is_absolute() or any(part in {"..", ".git"} for part in path.parts):
                raise MigrationError(f"Unsafe path in Git archive: {entry.name!r}")
            destination = folder.joinpath(*path.parts)
            if entry.isdir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            # Git archives may contain symlinks. Reject them so snapshot files
            # and resolver inputs cannot refer outside their run directory.
            if not entry.isfile():
                raise MigrationError(f"Unsupported non-regular file in Git archive: {entry.name!r}")
            content = source.extractfile(entry)
            if content is None:
                raise MigrationError(f"Cannot read Git archive entry: {entry.name!r}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            with content, destination.open("xb") as output:
                shutil.copyfileobj(content, output)
            if entry.mode & 0o111:
                destination.chmod(0o700)


def manifest_path(snapshot: Path, name: str) -> Path:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise MigrationError("Requirements and lock paths must be relative to the repository root.")
    manifest = snapshot.joinpath(*path.parts)
    if not manifest.is_file():
        raise MigrationError(f"{name!r} is missing from the committed snapshot.")
    return manifest


def read_requirements(path: Path) -> list[Requirement]:
    requirements: list[Requirement] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = re.split(r"(?:^|\s)#", line, maxsplit=1)[0].strip()
        if not line:
            continue
        try:
            requirement = Requirement(line)
        except InvalidRequirement as exc:
            raise MigrationError(f"{path.name}:{number}: expected one package requirement per line.") from exc
        if requirement.url is not None:
            raise MigrationError(f"{path.name}:{number}: direct URLs and paths are unsupported.")
        requirements.append(requirement)
    return requirements


def read_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for requirement in read_requirements(path):
        name = canonicalize_name(requirement.name)
        specifiers = list(requirement.specifier)
        if requirement.marker or requirement.extras or len(specifiers) != 1 or specifiers[0].operator != "==":
            raise MigrationError(f"{path.name}: {name} needs one exact, unconditional version pin.")
        try:
            version = str(Version(specifiers[0].version))
        except InvalidVersion as exc:
            raise MigrationError(f"{path.name}: {name} needs an exact version, without wildcards.") from exc
        if name in pins:
            raise MigrationError(f"{path.name}: duplicate pin for {name}.")
        pins[name] = version
    return pins


def write_pins(pins: dict[str, str]) -> str:
    return "".join(f"{name}=={version}\n" for name, version in sorted(pins.items()))
