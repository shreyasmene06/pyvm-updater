"""Interactive setup and report viewing for Python upgrade rehearsals."""

from __future__ import annotations

import shlex
from pathlib import Path
from threading import Event

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.message import Message
from textual.screen import Screen
from textual.widgets import Button, Checkbox, Collapsible, Footer, Input, Label, Static, TabbedContent, TabPane

from .migration.command import _terminal_safe
from .migration.runner import MigrationRequest, Report, migrate

_STATUS = {
    "ready": ("Ready to upgrade", "bright_green"),
    "upgrade_failed": ("Original pins failed on target", "bright_red"),
    "inconclusive": ("Inconclusive", "bright_yellow"),
    "cancelled": ("Cancelled", "bright_yellow"),
}
_CANDIDATE = {
    "verified": "Verified on target with the supplied tests.",
    "unverified": "Candidate could not be verified.",
    "unchanged": "The resolver proposed no dependency changes.",
    "resolution_failed": "The resolver could not produce a candidate.",
    "skipped": "Candidate resolution did not run.",
}
_RUN_NAMES = {"baseline": "Baseline", "upgrade": "Target", "rehearsal": "Candidate"}
_STAGE_COLORS = {"passed": "bright_green", "failed": "bright_red", "error": "bright_red", "timeout": "bright_yellow"}


def _field(label: str, key: str, value: str = "", placeholder: str = "") -> Vertical:
    return Vertical(
        Label(label, classes="field-label"),
        Input(value, placeholder=placeholder, id=key, name=label),
        classes="field",
    )


def _summary(report: Report) -> Text:
    title, color = _STATUS[report.status]
    result = Text.assemble((title, f"bold {color}"))
    result.append(f"  ·  Exit {report.exit_code}\n", style="dim")
    if report.commit:
        result.append(f"{report.commit[:12]}  ·  {report.uv_version}\n", style="dim")
    result.append("\n" + _terminal_safe(report.reason) + "\n")
    if report.candidate_status != "skipped":
        result.append(_CANDIDATE[report.candidate_status] + "\n", style="bold")
    for run in report.runs:
        result.append(f"\n{_RUN_NAMES[run.name]}  ", style="bold")
        result.append(f"Python {run.python}\n", style="dim")
        for stage in run.stages:
            result.append(f"  {stage.name:<14}")
            result.append(f"{stage.status}\n", style=_STAGE_COLORS.get(stage.status, ""))
    return result


def _output(report: Report) -> Text:
    result = Text()
    stages = [(f"{_RUN_NAMES[run.name]} / {stage.name}", stage) for run in report.runs for stage in run.stages]
    if report.resolution is not None:
        index = sum(len(run.stages) for run in report.runs if run.name != "rehearsal")
        stages.insert(index, ("Candidate / resolve", report.resolution))

    for label, stage in stages:
        if result:
            result.append("\n")
        result.append(label, style="bold")
        result.append(f"  {stage.status}\n", style=_STAGE_COLORS.get(stage.status, ""))
        for stream, content in (("stdout", stage.stdout), ("stderr", stage.stderr)):
            if content.strip():
                result.append(stream + "\n", style="dim")
                result.append(_terminal_safe(content.rstrip()) + "\n")
    return result or Text("No stage output was captured. See Summary for the result.", style="dim")


def _changes(report: Report) -> Text:
    result = Text(_CANDIDATE[report.candidate_status], style="bold")
    for change in report.dependency_changes:
        before = change["before"] or "—"
        after = change["after"] or "—"
        result.append(f"\n{change['package']}  ")
        result.append(before, style="bright_red")
        result.append(" → ")
        result.append(after, style="bright_green")
    if report.candidate_lock:
        result.append("\n\nCandidate lock\n", style="bold")
        result.append(report.candidate_lock.rstrip())
    return result


class RehearsalScreen(Screen):
    """Configure and compare a baseline and target from the same commit."""

    BINDINGS = [
        Binding("ctrl+r", "run_comparison", "Run", key_display="^R"),
        Binding("f8", "cancel_comparison", "Cancel run"),
        Binding("f2", "runtimes", "Runtimes"),
        Binding("f6", "switch_pane", "Switch pane"),
    ]

    CSS = """
    RehearsalScreen {
        background: $background;
    }
    #rehearsal-top {
        height: 3;
        padding: 0 2;
        background: $panel;
        border-bottom: solid $primary;
    }
    #brand {
        width: 1fr;
        height: 1;
        margin-top: 1;
    }
    #rehearsal-top Button {
        min-width: 11;
        width: auto;
        height: 1;
        margin-top: 1;
        border: none;
        background: $boost;
    }
    #rehearsal-workspace {
        height: 1fr;
        padding: 1 2;
    }
    .rehearsal-pane {
        height: 1fr;
        border: solid $primary-darken-2;
        background: $surface;
    }
    .rehearsal-pane:focus-within {
        border: solid $primary;
    }
    #rehearsal-setup {
        width: 40;
        margin-right: 1;
    }
    #rehearsal-report {
        width: 1fr;
    }
    #toggle-pane {
        display: none;
        margin-right: 1;
    }
    #rehearsal-workspace.short {
        padding: 0 2;
    }
    #rehearsal-workspace.compact {
        padding: 0 1;
    }
    #rehearsal-workspace.compact > #rehearsal-setup {
        width: 1fr;
        margin-right: 0;
    }
    #rehearsal-workspace.compact > .hidden-pane {
        display: none;
    }
    .workspace-heading {
        height: 1;
        background: $panel;
        color: $text;
        text-style: bold;
        padding: 0 1;
    }
    #setup-fields, .report-page {
        height: 1fr;
        padding: 0 1;
        scrollbar-size-vertical: 1;
    }
    .report-page > Static {
        height: auto;
        padding: 1 0;
    }
    .field, #python-versions {
        height: auto;
    }
    .field-label {
        height: 1;
        color: $text-muted;
        margin-top: 1;
    }
    #python-versions > .field {
        width: 1fr;
    }
    #python-versions > .field.baseline-field {
        margin-right: 1;
    }
    RehearsalScreen Input {
        height: 1;
        border: none;
        padding: 0 1;
        background: $boost;
    }
    RehearsalScreen Input:focus {
        background: $primary 24%;
        border: none;
    }
    #resolve-candidate {
        height: 1;
        border: none;
        padding: 0;
        margin-top: 1;
        margin-bottom: 1;
    }
    #rehearsal-actions {
        height: 3;
        padding: 0 1;
        margin-top: 1;
    }
    .short #rehearsal-actions {
        margin-top: 0;
    }
    #rehearsal-actions Button {
        width: 1fr;
        min-width: 8;
    }
    #report-tabs, #report-tabs ContentSwitcher, #report-tabs TabPane {
        height: 1fr;
    }
    #rehearsal-status {
        height: auto;
        max-height: 3;
        padding: 0 2;
        background: $panel;
        color: $text;
    }
    """

    class OpenRuntimes(Message):
        """Open the Python runtime manager."""

    def __init__(self) -> None:
        super().__init__()
        self.cancel: Event | None = None
        self.compact = False
        self.show_report = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="rehearsal-top"):
            yield Static(Text.assemble((" PyRehearse", "bold"), ("   /   Upgrade rehearsal", "dim")), id="brand")
            yield Button("Report", id="toggle-pane")
            yield Button("Runtimes", id="open-runtimes")
        with Horizontal(id="rehearsal-workspace"):
            with Vertical(id="rehearsal-setup", classes="rehearsal-pane"):
                yield Static("Setup", classes="workspace-heading")
                with VerticalScroll(id="setup-fields"):
                    yield _field("Git repository", "repository", ".")
                    with Horizontal(id="python-versions"):
                        yield _field("Baseline Python", "baseline", placeholder="3.12").add_class("baseline-field")
                        yield _field("Target Python", "target", placeholder="3.13")
                    yield _field("Committed lockfile", "lockfile", "requirements.lock.txt")
                    yield _field("Test command", "test-command", "python -m pytest -q")
                    yield Checkbox("Try candidate pins", id="resolve-candidate")
                    yield Collapsible(
                        _field("Direct requirements", "requirements", placeholder="requirements.in"),
                        _field("Git revision", "revision", "HEAD"),
                        _field("Baseline executable", "baseline-executable"),
                        _field("Target executable", "target-executable"),
                        _field("Offline wheelhouse", "wheelhouse"),
                        _field("Timeout per stage (seconds)", "timeout", "300"),
                        title="Options",
                        id="rehearsal-options",
                    )
                with Horizontal(id="rehearsal-actions"):
                    yield Button("Run comparison", id="run-comparison", variant="primary")
                    yield Button("Cancel", id="cancel-comparison", disabled=True)
            with Vertical(id="rehearsal-report", classes="rehearsal-pane"):
                yield Static("Report", classes="workspace-heading")
                with TabbedContent(id="report-tabs"):
                    with TabPane("Summary", id="summary-tab"):
                        with VerticalScroll(classes="report-page", id="summary-page"):
                            yield Static(
                                Text.assemble(
                                    ("Compare two Python runtimes\n\n", "bold"),
                                    "Run the same tests against the same commit and dependency pins. "
                                    "Enable candidate pins to try resolving and testing a new lock after a "
                                    "target dependency failure.\n\n",
                                    ("Requires Linux x86-64, Git, uv, and both CPython runtimes.", "dim"),
                                ),
                                id="report-summary",
                            )
                    with TabPane("Output", id="output-tab"):
                        with VerticalScroll(classes="report-page"):
                            yield Static(Text("Stage logs appear here after the run.", style="dim"), id="report-output")
                    with TabPane("Pins", id="pins-tab"):
                        with VerticalScroll(classes="report-page"):
                            yield Static(
                                Text("Candidate changes appear here if resolved.", style="dim"), id="report-pins"
                            )
        yield Static(Text("Ready · Run tests only from repositories you trust.", style="dim"), id="rehearsal-status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#baseline", Input).focus()

    def on_resize(self, event: Resize) -> None:
        self.compact = event.size.width < 72
        workspace = self.query_one("#rehearsal-workspace")
        workspace.set_class(self.compact, "compact")
        workspace.set_class(event.size.height < 28, "short")
        if self.focused is not None:
            self.show_report = self.focused in self.query_one("#rehearsal-report").walk_children()
        self._update_panes()

    def _update_panes(self) -> None:
        self.query_one("#rehearsal-setup").set_class(self.show_report, "hidden-pane")
        self.query_one("#rehearsal-report").set_class(not self.show_report, "hidden-pane")
        toggle = self.query_one("#toggle-pane", Button)
        toggle.display = self.compact
        toggle.label = "Setup" if self.show_report else "Report"

    def _set_status(self, message: str, style: str = "") -> None:
        self.query_one("#rehearsal-status", Static).update(Text(_terminal_safe(message), style=style))

    def _value(self, key: str) -> str:
        return self.query_one(f"#{key}", Input).value.strip()

    def _optional_path(self, key: str) -> Path | None:
        value = self._value(key)
        return Path(value).expanduser() if value else None

    def _focus_setup(self, field: Input) -> None:
        self.show_report = False
        self._update_panes()
        field.focus()

    def _request(self) -> MigrationRequest:
        for key in ("repository", "baseline", "target", "lockfile", "test-command"):
            if not self._value(key):
                field = self.query_one(f"#{key}", Input)
                self._focus_setup(field)
                raise ValueError(f"Enter a value for {field.name.lower()}.")
        try:
            test = tuple(shlex.split(self._value("test-command")))
        except ValueError as exc:
            self._focus_setup(self.query_one("#test-command", Input))
            raise ValueError(f"Check the test command quoting. {exc}") from exc
        try:
            timeout = int(self._value("timeout"))
            if timeout < 1:
                raise ValueError
        except ValueError as exc:
            self._focus_setup(self.query_one("#timeout", Input))
            raise ValueError("Enter a positive whole number for the timeout.") from exc
        rehearse = self.query_one("#resolve-candidate", Checkbox).value
        requirements = self._value("requirements") or None
        if rehearse and requirements is None:
            self.query_one("#rehearsal-options", Collapsible).collapsed = False
            self._focus_setup(self.query_one("#requirements", Input))
            raise ValueError("Enter the committed direct requirements file to try candidate pins.")
        return MigrationRequest(
            repository=Path(self._value("repository")).expanduser(),
            baseline=self._value("baseline"),
            target=self._value("target"),
            lock=self._value("lockfile"),
            requirements=requirements,
            test=test,
            rehearse=rehearse,
            ref=self._value("revision") or "HEAD",
            baseline_python=self._optional_path("baseline-executable"),
            target_python=self._optional_path("target-executable"),
            wheelhouse=self._optional_path("wheelhouse"),
            timeout=timeout,
        )

    def action_run_comparison(self) -> None:
        if self.cancel is not None:
            return
        try:
            request = self._request()
        except (ValueError, RuntimeError) as exc:
            self._set_status(str(exc), "yellow")
            return
        self.cancel = Event()
        self.query_one("#run-comparison", Button).disabled = True
        self.query_one("#cancel-comparison", Button).disabled = False
        self.query_one("#setup-fields", VerticalScroll).disabled = True
        self.query_one("#report-tabs", TabbedContent).active = "summary-tab"
        self.query_one("#report-summary", Static).update(
            Text(
                f"Python {request.baseline} → {request.target}\n\nRunning comparison. The current stage is shown below."
            )
        )
        for selector in ("#report-pins", "#report-output"):
            self.query_one(selector, Static).update(Text("Waiting for the comparison to finish.", style="dim"))
        self._set_status("Starting comparison…")
        self._focus_report()
        self.run_comparison(request, self.cancel)

    @work(thread=True, exit_on_error=False)
    def run_comparison(self, request: MigrationRequest, cancel: Event) -> None:
        try:
            report = migrate(
                request, cancel=cancel, on_stage=lambda stage: self.app.call_from_thread(self._progress, stage)
            )
        except Exception as exc:
            report = Report(reason=str(exc))
        self.app.call_from_thread(self._finish, report)

    def _progress(self, stage: str) -> None:
        if self.cancel is not None and not self.cancel.is_set():
            self._set_status(f"Running · {stage}")

    def _finish(self, report: Report) -> None:
        self.cancel = None
        self.query_one("#setup-fields", VerticalScroll).disabled = False
        self.query_one("#run-comparison", Button).disabled = False
        self.query_one("#cancel-comparison", Button).disabled = True
        for pane, content in (("summary", _summary(report)), ("output", _output(report)), ("pins", _changes(report))):
            self.query_one(f"#report-{pane}", Static).update(content)
        for page in self.query(".report-page").results(VerticalScroll):
            page.scroll_home(animate=False)
        title, color = _STATUS[report.status]
        self._set_status(title, color)

    def action_cancel_comparison(self) -> None:
        if self.cancel is not None:
            self.cancel.set()
            self.query_one("#cancel-comparison", Button).disabled = True
            self._set_status("Cancelling comparison…")

    def action_runtimes(self) -> None:
        if self.cancel is not None:
            self._set_status("Finish or cancel the comparison before opening runtime tools.", "yellow")
            return
        self.post_message(self.OpenRuntimes())

    def action_switch_pane(self) -> None:
        tabs = self.query_one("#report-tabs", TabbedContent)
        if (self.compact and self.show_report) or (self.focused and self.focused in tabs.walk_children()):
            self.show_report = False
            self._update_panes()
            selector = "#cancel-comparison" if self.cancel is not None else "#baseline"
            self.query_one(selector).focus()
        else:
            self._focus_report()

    def _focus_report(self) -> None:
        self.show_report = True
        self._update_panes()
        tabs = self.query_one("#report-tabs", TabbedContent)
        tabs.query_one(f"#{tabs.active} .report-page", VerticalScroll).focus()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "resolve-candidate" and event.value:
            self.query_one("#rehearsal-options", Collapsible).collapsed = False

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "run-comparison":
            self.action_run_comparison()
        elif event.button.id == "cancel-comparison":
            self.action_cancel_comparison()
        elif event.button.id == "toggle-pane":
            self.action_switch_pane()
        elif event.button.id == "open-runtimes":
            self.action_runtimes()
