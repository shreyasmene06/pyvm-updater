"""Exercise the migration command with real interpreters and an offline wheelhouse."""

from __future__ import annotations

import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from pyvm_updater.cli import cli
from pyvm_updater.migration.inputs import MigrationError, extract_snapshot, read_pins
from pyvm_updater.migration.runner import _run


def _git(repo: Path, *args: str) -> str:
    command = ("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args)
    return subprocess.check_output(command, cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()


def _wheel(folder: Path, version: str, tag: str, requires: str = "") -> None:
    package = "fixture_dep"
    info = f"{package}-{version}.dist-info"
    files = {
        f"{package}.py": f"VERSION = {version!r}\n",
        f"{info}/METADATA": f"Metadata-Version: 2.1\nName: fixture-dep\nVersion: {version}\n{requires}\n",
        f"{info}/WHEEL": f"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: {tag}\n",
    }
    with zipfile.ZipFile(folder / f"{package}-{version}-{tag}.whl", "w") as archive:
        for name, contents in files.items():
            archive.writestr(name, contents)
        archive.writestr(f"{info}/RECORD", "".join(f"{name},,\n" for name in (*files, f"{info}/RECORD")))


@pytest.fixture(scope="module")
def runtimes(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, str]:
    if (
        platform.system() != "Linux"
        or platform.machine() != "x86_64"
        or not shutil.which("uv")
        or not shutil.which("git")
    ):
        pytest.skip("Requires Linux x86-64, Git, and uv")
    test_runtimes = []
    for version in ("3.12", "3.13"):
        explicit = os.environ.get(f"PYVM_TEST_PYTHON_{version.replace('.', '')}")
        if explicit:
            test_runtimes.append(explicit)
            continue
        command = (
            "uv",
            "--no-cache",
            "--no-config",
            "--no-python-downloads",
            "python",
            "find",
            "--no-project",
            version,
        )
        found = subprocess.run(command, cwd=tmp_path_factory.getbasetemp(), capture_output=True, text=True, check=False)
        if found.returncode:
            pytest.skip(f"Requires CPython {version}")
        test_runtimes.append(found.stdout.strip())
    return test_runtimes[0], test_runtimes[1]


@pytest.fixture
def project(tmp_path: Path, runtimes: tuple[str, str]) -> tuple[Path, Path, tuple[str, str]]:
    repo = tmp_path / "example source"
    repo.mkdir()
    wheels = tmp_path / "wheel house"
    wheels.mkdir()
    _wheel(wheels, "1.0", "cp312-cp312-linux_x86_64")
    _wheel(wheels, "2.0", "py3-none-any", "Requires-Python: >=3.13\n")
    _git(repo, "init")
    (repo / "requirements.in").write_text("fixture-dep>=1\n", encoding="utf-8")
    (repo / "requirements.lock.txt").write_text("fixture-dep==1.0\n", encoding="utf-8")
    (repo / "smoke.py").write_text(
        "import os, sys\n"
        "from pathlib import Path\n"
        "import fixture_dep\n"
        "assert 'PYVM_TEST_SECRET' not in os.environ\n"
        "assert 'PYTHONPATH' not in os.environ\n"
        "assert not Path('.git').exists()\n"
        "assert not Path('run-marker').exists()\n"
        "assert sys.argv[1:] == ['--literal', 'two words']\n"
        "Path('run-marker').touch()\n"
        "print(sys.version_info[:2], fixture_dep.VERSION)\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Fixture")
    return repo, wheels, runtimes


def _invoke(
    project: tuple[Path, Path, tuple[str, str]],
    *extra: str,
    test: tuple[str, ...] = ("python", "smoke.py", "--literal", "two words"),
    json_output: bool = True,
):
    repo, wheels, (baseline, target) = project
    args = [
        "migrate",
        "--from",
        "3.12",
        "--to",
        "3.13",
        "--lock",
        "requirements.lock.txt",
        "--requirements",
        "requirements.in",
        "--repo",
        str(repo),
        "--wheelhouse",
        str(wheels),
        "--from-python",
        baseline,
        "--to-python",
        target,
        *extra,
    ]
    if json_output:
        args.append("--json")
    return CliRunner().invoke(cli, [*args, "--", *test])


def test_rehearsal_verifies_changed_wheel_and_leaves_checkout_alone(project, monkeypatch):
    repo, _, _ = project
    monkeypatch.setenv("PYVM_TEST_SECRET", "private-value")
    monkeypatch.setenv("PYTHONPATH", "/unrelated")
    monkeypatch.setenv("UV_DEFAULT_INDEX", "https://unused.invalid/simple")
    (repo / "smoke.py").write_text("raise RuntimeError('uncommitted edit')\n", encoding="utf-8")
    (repo / "requirements.lock.txt").write_text("fixture-dep==9\n", encoding="utf-8")
    original_status = _git(repo, "status", "--porcelain")

    result = _invoke(project, "--rehearse")
    assert result.exit_code == 1, result.output
    report = json.loads(result.output)
    assert report["status"] == "upgrade_failed"
    assert report["commit"] == _git(repo, "rev-parse", "HEAD")
    assert report["candidate_status"] == "verified"
    assert report["candidate_lock"] == "fixture-dep==2.0\n"
    assert report["dependency_changes"] == [{"package": "fixture-dep", "before": "1.0", "after": "2.0"}]
    baseline, upgrade, rehearsal = report["runs"]
    assert baseline["stages"][-1]["stdout"].strip() == "(3, 12) 1.0"
    assert upgrade["stages"][-1]["name"] == "install"
    assert "fixture-dep" in upgrade["stages"][-1]["stderr"]
    assert rehearsal["stages"][-1]["stdout"].strip() == "(3, 13) 2.0"
    assert not Path(rehearsal["stages"][-1]["command"][0]).exists()
    assert _git(repo, "status", "--porcelain") == original_status
    assert "fixture-dep==9" in (repo / "requirements.lock.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("failure", ["baseline", "target", "candidate"])
def test_distinguishes_failures_at_each_test_stage(project, failure):
    repo, wheels, _ = project
    if failure == "target":
        _wheel(wheels, "1.0", "py3-none-any")
    minor = 12 if failure == "baseline" else 13
    (repo / "smoke.py").write_text(
        f"import sys\nif sys.version_info.minor == {minor}:\n    raise RuntimeError('rehearsal fixture failure')\n",
        encoding="utf-8",
    )
    _git(repo, "commit", "-am", "Fail test on selected version")
    result = _invoke(project, "--rehearse")
    assert result.exit_code == (2 if failure == "baseline" else 1), result.output
    report = json.loads(result.output)
    assert [run["name"] for run in report["runs"]] == {
        "baseline": ["baseline"],
        "target": ["baseline", "upgrade"],
        "candidate": ["baseline", "upgrade", "rehearsal"],
    }[failure]
    assert report["runs"][-1]["stages"][-1]["name"] == "tests"
    assert "rehearsal fixture failure" in report["runs"][-1]["stages"][-1]["stderr"]
    assert report["candidate_status"] == ("unverified" if failure == "candidate" else "skipped")


def test_reports_ready_with_current_pins_and_committed_ref(project):
    repo, wheels, _ = project
    commit = _git(repo, "rev-parse", "HEAD")
    _wheel(wheels, "1.0", "py3-none-any")
    (repo / "smoke.py").write_text("raise RuntimeError('new commit')\n", encoding="utf-8")
    _git(repo, "commit", "-am", "Change tests")
    result = _invoke(project, "--ref", commit)
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["status"] == "ready"


def test_reports_no_resolvable_candidate(project):
    repo, _, _ = project
    (repo / "requirements.in").write_text("fixture-dep==1.0\n", encoding="utf-8")
    _git(repo, "commit", "-am", "Disallow upgrading fixture dependency")
    result = _invoke(project, "--rehearse")
    assert result.exit_code == 1, result.output
    report = json.loads(result.output)
    assert report["candidate_status"] == "resolution_failed"
    assert report["candidate_lock"] is None
    assert len(report["runs"]) == 2


def test_rejects_wrong_python_without_running_tests(project):
    _, _, (baseline, _) = project
    result = _invoke(project, "--to-python", baseline)
    assert result.exit_code == 2, result.output
    report = json.loads(result.output)
    assert "Expected standard CPython 3.13" in report["reason"]
    assert report["runs"] == []


@pytest.mark.parametrize("lock", ["../outside.txt", "untracked.txt"])
def test_reads_only_committed_manifests_within_the_repository(project, lock):
    repo, _, _ = project
    (repo.parent / "outside.txt").write_text("fixture-dep==1.0\n", encoding="utf-8")
    (repo / "untracked.txt").write_text("fixture-dep==1.0\n", encoding="utf-8")
    result = _invoke(project, "--lock", lock)
    assert result.exit_code == 2, result.output
    report = json.loads(result.output)
    assert report["runs"] == []
    expected = "relative to the repository root" if lock.startswith("..") else "missing from the committed snapshot"
    assert expected in report["reason"]


def test_dependency_check_catches_incomplete_lock(project):
    _, wheels, _ = project
    _wheel(wheels, "1.0", "py3-none-any", "Requires-Dist: missing-dependency\n")
    (wheels / "fixture_dep-1.0-cp312-cp312-linux_x86_64.whl").unlink()
    result = _invoke(project)
    assert result.exit_code == 2, result.output
    stage = json.loads(result.output)["runs"][0]["stages"][-1]
    assert stage["name"] == "dependencies"
    assert "missing-dependency" in stage["stderr"]


def test_failure_output_cannot_send_terminal_control_sequences(project):
    result = _invoke(project, test=("python", "-c", "raise SystemExit('\x1b[2Jbad')"), json_output=False)
    assert result.exit_code == 2, result.output
    assert "bad" in result.output
    assert "\x1b" not in result.output


@pytest.mark.parametrize(
    "line",
    [
        "--extra-index-url https://invalid",
        "-r other.txt",
        "package @ https://invalid/a.whl",
        "./src",
        "foo==1.*",
        "foo>=1",
        "foo==1; python_version < '3.13'",
        "foo[tls]==1",
        "foo-bar==1\nfoo_bar==2",
    ],
)
def test_rejects_non_pin_or_ambiguous_lock_input(tmp_path, line):
    lock = tmp_path / "lock.txt"
    lock.write_text(line, encoding="utf-8")
    with pytest.raises(MigrationError):
        read_pins(lock)


@pytest.mark.parametrize(
    "name, kind",
    [
        ("../outside", tarfile.REGTYPE),
        ("/absolute", tarfile.REGTYPE),
        ("link", tarfile.SYMTYPE),
        ("hardlink", tarfile.LNKTYPE),
    ],
)
def test_archive_does_not_follow_links_or_escape(tmp_path, name, kind):
    archive = tmp_path / "project.tar"
    with tarfile.open(archive, "w") as handle:
        item = tarfile.TarInfo(name)
        item.type = kind
        item.linkname = str(tmp_path / "outside")
        handle.addfile(item, io.BytesIO())
    with pytest.raises(MigrationError):
        extract_snapshot(archive, tmp_path / "checkout")
    assert not (tmp_path / "outside").exists()


@pytest.mark.skipif(platform.system() != "Linux", reason="Uses Linux process groups")
def test_timeout_terminates_a_child_process(tmp_path):
    child = "import time; from pathlib import Path; time.sleep(2); Path('lingering').touch()"
    parent = f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}]); print('started', flush=True); __import__('time').sleep(10)"
    stage = _run("tests", (sys.executable, "-c", parent), tmp_path, {}, 1)
    assert stage.status == "timeout"
    assert stage.stdout.strip() == "started"
    time.sleep(1.3)
    assert not (tmp_path / "lingering").exists()
