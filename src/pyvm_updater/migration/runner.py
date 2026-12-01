"""Run the same tests with the original and proposed Python environments."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import signal
import subprocess  # nosec B404
import tarfile
import tempfile
import time
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from threading import Event
from typing import BinaryIO, Callable

from packaging.version import Version

from .inputs import MigrationError, extract_snapshot, manifest_path, read_pins, read_requirements, write_pins

_UV_FLAGS = ("--no-config", "--no-cache", "--no-python-downloads", "--no-progress", "--color", "never")
_VERSION = re.compile(r"3\.\d+(?:\.\d+)?")
_PROBE = (
    "import json, platform, sys, sysconfig; "
    "print(json.dumps([platform.python_version(), sys.executable, sys.implementation.name, "
    "bool(sysconfig.get_config_var('Py_GIL_DISABLED'))]))"
)
_OUTPUT_LIMIT = 16 * 1024


@dataclass(frozen=True)
class MigrationRequest:
    repository: Path
    baseline: str
    target: str
    lock: str
    requirements: str | None
    test: tuple[str, ...]
    rehearse: bool = False
    ref: str = "HEAD"
    baseline_python: Path | None = None
    target_python: Path | None = None
    wheelhouse: Path | None = None
    timeout: int = 300


@dataclass
class Stage:
    name: str
    command: tuple[str, ...]
    status: str
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""


@dataclass
class Run:
    name: str
    python: str
    stages: list[Stage] = field(default_factory=list)


@dataclass
class Report:
    schema_version: int = 1
    status: str = "inconclusive"
    exit_code: int = 2
    reason: str = ""
    commit: str | None = None
    platform: str = field(default_factory=platform.platform)
    uv_version: str | None = None
    runs: list[Run] = field(default_factory=list)
    resolution: Stage | None = None
    candidate_status: str = "skipped"
    candidate_lock: str | None = None
    dependency_changes: list[dict[str, str | None]] = field(default_factory=list)


def _tail(file: BinaryIO) -> str:
    size = file.seek(0, os.SEEK_END)
    file.seek(max(0, size - _OUTPUT_LIMIT))
    prefix = "[earlier output omitted]\n" if size > _OUTPUT_LIMIT else ""
    return prefix + file.read().decode("utf-8", errors="replace")


class _Cancelled(Exception):
    pass


StageRunner = Callable[[str, tuple[str, ...], Path, dict[str, str], int], Stage]


def _wait(process: subprocess.Popen, timeout: int, cancel: Event | None) -> int:
    if cancel is None:
        return process.wait(timeout=timeout)

    deadline = time.monotonic() + timeout
    while not cancel.is_set():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(process.args, timeout)
        try:
            return process.wait(timeout=min(remaining, 0.2))
        except subprocess.TimeoutExpired:
            continue
    raise _Cancelled


def _run(
    name: str,
    command: tuple[str, ...],
    cwd: Path,
    env: dict[str, str],
    timeout: int,
    *,
    cancel: Event | None = None,
    on_stage: Callable[[str], None] | None = None,
) -> Stage:
    if cancel is not None and cancel.is_set():
        raise _Cancelled
    if on_stage is not None:
        on_stage(name)
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        try:
            # The test command is an argument vector, and timeout cleanup is
            # scoped to this process group, including ordinary child processes.
            with subprocess.Popen(  # nosec B603
                command,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
            ) as process:
                status = "passed"
                try:
                    if _wait(process, timeout, cancel) != 0:
                        status = "failed"
                except (subprocess.TimeoutExpired, KeyboardInterrupt, _Cancelled) as exc:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                    if not isinstance(exc, subprocess.TimeoutExpired):
                        raise
                    status = "timeout"
                return Stage(name, command, status, process.returncode, _tail(stdout), _tail(stderr))
        except OSError as exc:
            return Stage(name, command, "error", stderr=str(exc))


def _checked(stage: Stage) -> str:
    if stage.status != "passed":
        detail = stage.stderr.strip() or stage.stdout.strip() or stage.status
        raise MigrationError(f"{stage.name}: {detail}")
    return stage.stdout.strip()


def _environment(home: Path) -> dict[str, str]:
    return {"HOME": str(home), "PATH": os.defpath, "LC_ALL": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1"}


def _interpreter(
    expected: str, selected: Path | None, uv: tuple[str, ...], work: Path, timeout: int, run_stage: StageRunner
) -> tuple[str, str]:
    env = _environment(work)
    if selected is None:
        # Discovery needs the normal interpreter locations. Keep these
        # settings out of the dependency and project test subprocesses.
        discovery = _environment(Path.home())
        discovery["PATH"] = os.pathsep.join(
            item for item in os.environ.get("PATH", os.defpath).split(os.pathsep) if os.path.isabs(item)
        )
        request = uv + ("python", "find", "--no-project", "--system", expected)
        selected = Path(_checked(run_stage(f"Find Python {expected}", request, work, discovery, timeout)))

    command = (str(selected.absolute()), "-I", "-S", "-c", _PROBE)
    result = _checked(run_stage(f"Verify Python {expected}", command, work, env, timeout))
    try:
        version, executable, implementation, free_threaded = json.loads(result)
    except ValueError as exc:
        raise MigrationError(f"Could not identify Python at {selected}.") from exc
    if (
        implementation != "cpython"
        or free_threaded
        or not _VERSION.fullmatch(version)
        or version.split(".")[: len(expected.split("."))] != expected.split(".")
    ):
        raise MigrationError(f"Expected standard CPython {expected}, found {implementation} {version} at {selected}.")
    return version, executable


def _run_tests(
    name: str,
    interpreter: tuple[str, str],
    work: Path,
    snapshot: Path,
    lock: Path,
    uv: tuple[str, ...],
    install_flags: tuple[str, ...],
    request: MigrationRequest,
    run_stage: StageRunner,
) -> Run:
    version, executable = interpreter
    run = Run(name, version)
    folder = work / name
    folder.mkdir()
    checkout = folder / "project"
    shutil.copytree(snapshot, checkout)
    home = folder / "home"
    home.mkdir()
    env = _environment(home)
    venv = folder / "venv"
    scripts = venv / "bin"
    python = str(scripts / "python")
    stages = (
        ("environment", uv + ("venv", "--python", executable, str(venv))),
        (
            "install",
            uv + ("pip", "sync", "--python", python, "--allow-empty-requirements") + install_flags + (str(lock),),
        ),
        ("dependencies", uv + ("pip", "check", "--python", python)),
    )
    for stage_name, command in stages:
        stage = run_stage(f"{name.capitalize()} · {stage_name}", command, folder, env, request.timeout)
        stage.name = stage_name
        run.stages.append(stage)
        if stage.status != "passed":
            return run

    env["PATH"] = str(scripts) + os.pathsep + env["PATH"]
    env["VIRTUAL_ENV"] = str(venv)
    command = (str(scripts / request.test[0]), *request.test[1:])
    tests = run_stage(f"{name.capitalize()} · tests", command, checkout, env, request.timeout)
    tests.name = "tests"
    run.stages.append(tests)
    return run


def _validate(request: MigrationRequest) -> None:
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise MigrationError("Migration rehearsal currently requires Linux x86-64.")
    for version in (request.baseline, request.target):
        if not _VERSION.fullmatch(version):
            raise MigrationError("Specify a Python version such as 3.12 or 3.13.9.")
    if Version(request.target) <= Version(request.baseline):
        raise MigrationError("The target Python must be newer than the baseline.")
    if not request.test or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+-]*", request.test[0]):
        raise MigrationError("Supply a virtualenv command after --, for example: -- python -m pytest -q")
    if request.rehearse and request.requirements is None:
        raise MigrationError("--rehearse requires --requirements.")


def migrate(
    request: MigrationRequest,
    *,
    cancel: Event | None = None,
    on_stage: Callable[[str], None] | None = None,
) -> Report:
    report = Report()
    try:
        run_stage = partial(_run, cancel=cancel, on_stage=on_stage)
        _validate(request)
        git_path, uv_path = shutil.which("git"), shutil.which("uv")
        if not git_path or not uv_path:
            raise MigrationError("Git and uv must be installed and available on PATH.")
        git = (str(Path(git_path).absolute()),)
        uv = (str(Path(uv_path).absolute()),) + _UV_FLAGS
        with tempfile.TemporaryDirectory(prefix="pyrehearse-migrate-") as temporary:
            _migrate(request, report, Path(temporary), git, uv, run_stage)
    except _Cancelled:
        report.status, report.exit_code = "cancelled", 2
        report.reason = "Comparison cancelled."
        if report.candidate_status == "resolving":
            report.candidate_status = "unverified"
    except (MigrationError, OSError, UnicodeError, tarfile.TarError) as exc:
        if report.exit_code != 1:
            report.status = "inconclusive"
            report.exit_code = 2
        if report.candidate_status == "resolving":
            report.candidate_status = "unverified"
        report.reason = str(exc)
    return report


def _migrate(
    request: MigrationRequest,
    report: Report,
    work: Path,
    git: tuple[str, ...],
    uv: tuple[str, ...],
    run_stage: StageRunner,
) -> None:
    env = _environment(work)
    repo = request.repository.absolute()
    report.uv_version = _checked(run_stage("Check uv", uv + ("--version",), work, env, request.timeout))
    ref = request.ref + "^{commit}"
    commit = _checked(
        run_stage(
            "Resolve Git commit", git + ("rev-parse", "--verify", "--end-of-options", ref), repo, env, request.timeout
        )
    )
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit):
        raise MigrationError("Git did not return a valid commit ID.")
    report.commit = commit
    archive = work / "project.tar"
    command = git + ("archive", "--format=tar", "--output", str(archive), commit)
    _checked(run_stage("Archive Git commit", command, repo, env, request.timeout))
    inputs = work / "inputs"
    extract_snapshot(archive, inputs)
    original = read_pins(manifest_path(inputs, request.lock))
    lock = work / "original.txt"
    lock.write_text(write_pins(original), encoding="utf-8")
    requirements = work / "requirements.in"
    if request.requirements is not None:
        direct = read_requirements(manifest_path(inputs, request.requirements))
        requirements.write_text("".join(f"{item}\n" for item in direct), encoding="utf-8")

    baseline = _interpreter(request.baseline, request.baseline_python, uv, work, min(request.timeout, 10), run_stage)
    target = _interpreter(request.target, request.target_python, uv, work, min(request.timeout, 10), run_stage)
    if Version(target[0]) <= Version(baseline[0]):
        raise MigrationError("The resolved target interpreter must be newer than the resolved baseline.")

    flags: tuple[str, ...] = ("--only-binary", ":all:")
    if request.wheelhouse is not None:
        flags += ("--offline", "--no-index", "--find-links", str(request.wheelhouse.resolve()))
    else:
        flags += ("--default-index", "https://pypi.org/simple")

    baseline_run = _run_tests("baseline", baseline, work, inputs, lock, uv, flags, request, run_stage)
    report.runs.append(baseline_run)
    last = baseline_run.stages[-1]
    if last.status != "passed":
        report.reason = f"Baseline did not pass the {last.name} stage. The upgrade cannot be compared."
        return

    target_run = _run_tests("upgrade", target, work, inputs, lock, uv, flags, request, run_stage)
    report.runs.append(target_run)
    last = target_run.stages[-1]
    if last.status == "passed":
        report.status, report.exit_code = "ready", 0
        report.reason = "Original pins install and the supplied tests pass on the target."
        return
    if last.name == "environment" or last.status != "failed" or (last.name == "install" and last.exit_code != 1):
        report.reason = f"Could not complete the target {last.name} stage."
        return

    report.status, report.exit_code = "upgrade_failed", 1
    report.reason = f"The target failed the {last.name} stage with the original pins."
    if request.rehearse and last.name in {"install", "dependencies"}:
        _rehearse(request, report, work, inputs, requirements, original, target, uv, flags, env, run_stage)


def _rehearse(
    request: MigrationRequest,
    report: Report,
    work: Path,
    snapshot: Path,
    requirements: Path,
    original: dict[str, str],
    target: tuple[str, str],
    uv: tuple[str, ...],
    flags: tuple[str, ...],
    env: dict[str, str],
    run_stage: StageRunner,
) -> None:
    report.candidate_status = "resolving"
    candidate = work / "candidate.txt"
    candidate.write_text(write_pins(original), encoding="utf-8")
    command = uv + ("pip", "compile", "--python", target[1], "--no-sources") + flags
    command += ("-o", str(candidate), str(requirements))
    report.resolution = run_stage("resolve", command, work, env, request.timeout)
    if report.resolution.status != "passed":
        report.candidate_status = "resolution_failed"
        return

    proposed = read_pins(candidate)
    if original == proposed:
        report.candidate_status = "unchanged"
        return
    report.candidate_lock = write_pins(proposed)
    report.dependency_changes = [
        {"package": name, "before": original.get(name), "after": proposed.get(name)}
        for name in sorted(original.keys() | proposed.keys())
        if original.get(name) != proposed.get(name)
    ]
    candidate.write_text(report.candidate_lock, encoding="utf-8")
    run = _run_tests("rehearsal", target, work, snapshot, candidate, uv, flags, request, run_stage)
    report.runs.append(run)
    report.candidate_status = "verified" if run.stages[-1].status == "passed" else "unverified"
