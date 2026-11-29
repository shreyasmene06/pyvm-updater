"""Rebuild historical pyvm-updater sources as explicitly labeled PyRehearse releases."""

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess  # nosec B404
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

VERSIONS = ("1.0.2", "1.1.0", "1.2.0", "1.2.1", "1.2.2", "1.2.3", "2.0.0", "2.0.1", "2.1.0", "2.2.0")
PATCHED = {"1.1.0", "1.2.0"}


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)


def remove_python_default_operations(path, version):
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    definitions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    obsolete = ["prompt_set_as_default", "_set_python_default_linux", "_show_access_instructions"]
    if version == "1.2.0":
        obsolete.append("set_default")

    removal = []
    for name in obsolete:
        function = definitions[name]
        first = min([function.lineno, *(node.lineno for node in function.decorator_list)])
        removal.append((first, function.end_lineno))
    update = definitions["update"]
    if version == "1.1.0":
        old_calls = [
            node
            for node in ast.walk(update)
            if isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == "prompt_set_as_default"
        ]
        (call,) = old_calls
        removal.append((call.lineno - 1, call.end_lineno))
    else:
        (option,) = [d for d in update.decorator_list if "--set-default" in (ast.get_source_segment(text, d) or "")]
        (branch,) = [
            node
            for node in ast.walk(update)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.BoolOp)
            and any(isinstance(part, ast.Name) and part.id == "set_default" for part in node.test.values)
        ]
        removal.append((option.lineno, option.end_lineno))
        removal.append((branch.lineno - 1, branch.end_lineno))

    lines = text.splitlines(keepends=True)
    for first, last in sorted(removal, reverse=True):
        del lines[first - 1 : last]
    result = "".join(lines)
    if version == "1.2.0":
        result = once(result, "def update(auto, set_default):", "def update(auto):")
    ast.parse(result)
    assert not any(
        token in result for token in ("update-alternatives", "/usr/bin/python3", "set-default", "set_as_default")
    )
    assert "success = update_python_linux(latest_ver)" in result
    path.write_text(result, encoding="utf-8")


def prepare(work, version):
    origin = work / "sources" / f"pyvm_updater-{version}"
    destination = work / "rebuilt" / f"pyrehearse-{version}"
    shutil.copytree(origin, destination, ignore=shutil.ignore_patterns("*.egg-info", "PKG-INFO"))
    build_config = destination / "pyproject.toml"
    if build_config.exists():
        text = build_config.read_text(encoding="utf-8")
        text = once(text, 'name = "pyvm-updater"', 'name = "pyrehearse"')
        (entry,) = re.findall(r'^pyvm = "([^"]+)"$', text, re.MULTILINE)
        text = once(text, f'pyvm = "{entry}"', f'pyvm = "{entry}"\npyrehearse = "{entry}"')
        if 'license = "MIT"' in text:
            text = once(text, "setuptools>=61.0", "setuptools>=77")
        text = once(
            text, "[project.urls]\n", f'[project.urls]\nOriginal = "https://pypi.org/project/pyvm-updater/{version}/"\n'
        )
    else:
        build_config = destination / "setup.py"
        text = build_config.read_text(encoding="utf-8")
        text = once(text, 'name="pyvm-updater"', 'name="pyrehearse"')
        text = once(
            text,
            '"pyvm=python_version:main",',
            '"pyvm=python_version:main",\n            "pyrehearse=python_version:main",',
        )
    text = text.replace("github.com/shreyasmene06/pyvm-updater", "github.com/shreyasmene06/pyrehearse")
    text = re.sub(
        r'(?m)^(\s*description\s*=\s*)"[^"\n]*"', r'\1"Historical PyRehearse release rebuilt from pyvm-updater"', text
    )
    build_config.write_text(text, encoding="utf-8")
    if version in PATCHED:
        remove_python_default_operations(destination / "python_version.py", version)

    notice = ""
    if version in PATCHED:
        notice = (
            "\nThis rebuild removes the old option and code for changing the default "
            "system Python on Linux. See the [original security fix]"
            "(https://github.com/shreyasmene06/pyrehearse/blob/main/docs/SECURITY_FIX_v1.2.1.md).\n"
        )
    (destination / "README.md").write_text(
        f"# PyRehearse {version} (historical rebuild)\n\n"
        f"This is a rebuild of [pyvm-updater {version}](https://pypi.org/project/pyvm-updater/{version}/) "
        "for the PyRehearse release history. The original PyPI release retains its original artifacts and upload date. "
        "This rebuild uses the new distribution name and adds the `pyrehearse` command alongside `pyvm`.\n"
        f"{notice}\n"
        "For current features and compatibility, install the [latest PyRehearse](https://pypi.org/project/pyrehearse/).\n",
        encoding="utf-8",
    )
    print(f"{version}: {'system-Python switch removed' if version in PATCHED else 'application source preserved'}")


def download_sources(work):
    manifest = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    if set(manifest) != set(VERSIONS):
        raise ValueError("Manifest does not match the approved release inventory.")
    for version in VERSIONS:
        source = manifest[version]
        url = urlparse(source["url"])
        if url.scheme != "https" or url.hostname != "files.pythonhosted.org":
            raise ValueError(f"Expected a PyPI artifact URL for {version}.")
        with urlopen(source["url"], timeout=30) as response:  # nosec B310
            data = response.read(4 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != source["sha256"]:
            raise ValueError(f"Original sdist digest mismatch for {version}.")
        archive_path = work / f"pyvm_updater-{version}.tar.gz"
        archive_path.write_bytes(data)
        expected = f"pyvm_updater-{version}"
        with tarfile.open(archive_path, "r:gz") as archive:
            members = archive.getmembers()
            if any(
                member.name.split("/")[0] != expected or not (member.isfile() or member.isdir()) for member in members
            ):
                raise ValueError(f"Unexpected archive entry for {version}.")
            archive.extractall(work / "sources", members, filter="data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"The artifacts directory must be empty: {out}")

    with tempfile.TemporaryDirectory(prefix="pyrehearse-history-") as workspace:
        work = Path(workspace)
        download_sources(work)
        for version in VERSIONS:
            prepare(work, version)
            subprocess.run(  # nosec B603
                [
                    "uv",
                    "--no-config",
                    "build",
                    "--no-build-isolation",
                    "--no-create-gitignore",
                    "--python",
                    sys.executable,
                    "--out-dir",
                    str(out),
                    str(work / "rebuilt" / f"pyrehearse-{version}"),
                ],
                check=True,
            )

    expected = {f"pyrehearse-{version}{suffix}" for version in VERSIONS for suffix in ("-py3-none-any.whl", ".tar.gz")}
    if {path.name for path in out.iterdir()} != expected:
        raise ValueError("Unexpected artifact set. Do not publish it.")


if __name__ == "__main__":
    main()
