"""Click entry point and migration report rendering."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import asdict
from pathlib import Path

import click

from .runner import MigrationRequest, Report, migrate


def _terminal_safe(value: str) -> str:
    return "".join(char for char in value if char in "\n\t" or not unicodedata.category(char).startswith("C"))


def _show_report(report: Report) -> None:
    if report.commit:
        click.echo(f"Commit {report.commit[:12]} · {report.platform}")
    for run in report.runs:
        stages = ", ".join(f"{stage.name} {stage.status}" for stage in run.stages)
        click.echo(f"{run.name.capitalize()} (Python {run.python}): {stages}")
        for stage in run.stages:
            if stage.status != "passed":
                for output in (stage.stdout, stage.stderr):
                    if output.strip():
                        click.echo(_terminal_safe(output.rstrip()))
    if report.resolution and report.resolution.status != "passed":
        detail = report.resolution.stderr or report.resolution.stdout
        if detail:
            click.echo(_terminal_safe(detail.rstrip()))
    for change in report.dependency_changes:
        before, after = change["before"] or "—", change["after"] or "—"
        click.echo(f"  {change['package']}: {before} → {after}")
    candidate_messages = {
        "verified": "Candidate verified on target with the supplied tests.",
        "unverified": "The candidate was not verified.",
        "unchanged": "The resolver did not propose any dependency changes.",
        "resolution_failed": "The resolver could not produce a candidate.",
    }
    if report.candidate_status in candidate_messages:
        click.echo(candidate_messages[report.candidate_status])
    click.echo(_terminal_safe(report.reason))


@click.command(name="migrate")
@click.option("--from", "baseline", required=True, help="Baseline CPython version, e.g. 3.12.")
@click.option("--to", "target", required=True, help="Newer CPython version, e.g. 3.13.")
@click.option("--lock", required=True, help="Committed requirements file with exact pins.")
@click.option("--requirements", help="Committed direct requirements used to resolve a candidate.")
@click.option("--rehearse", is_flag=True, help="Resolve and test a candidate after a dependency failure.")
@click.option("--ref", default="HEAD", show_default=True, help="Git revision to test.")
@click.option("--repo", type=click.Path(exists=True, file_okay=False, path_type=Path), default=Path("."))
@click.option("--from-python", "baseline_python", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--to-python", "target_python", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--wheelhouse", type=click.Path(exists=True, file_okay=False, path_type=Path), help="Use local wheels offline."
)
@click.option("--timeout", type=click.IntRange(min=1), default=300, show_default=True, help="Seconds per subprocess.")
@click.option("--json", "output_json", is_flag=True, help="Print one JSON report for CI.")
@click.argument("test", nargs=-1, type=click.UNPROCESSED)
@click.pass_context
def migrate_command(
    ctx: click.Context,
    baseline: str,
    target: str,
    lock: str,
    requirements: str | None,
    rehearse: bool,
    ref: str,
    repo: Path,
    baseline_python: Path | None,
    target_python: Path | None,
    wheelhouse: Path | None,
    timeout: int,
    output_json: bool,
    test: tuple[str, ...],
) -> None:
    """Rehearse a Python upgrade against a committed project and test command."""
    request = MigrationRequest(
        repository=repo,
        baseline=baseline,
        target=target,
        lock=lock,
        requirements=requirements,
        test=test,
        rehearse=rehearse,
        ref=ref,
        baseline_python=baseline_python,
        target_python=target_python,
        wheelhouse=wheelhouse,
        timeout=timeout,
    )
    report = migrate(request)
    if output_json:
        click.echo(json.dumps(asdict(report), indent=2))
    else:
        _show_report(report)
    ctx.exit(report.exit_code)
