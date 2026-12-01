"""Regression coverage for the rehearsal workspace and runtime navigation."""

import asyncio
from types import SimpleNamespace

from textual.widgets import Checkbox, Collapsible, Input, Static

from pyvm_updater import rehearsal_tui, tui
from pyvm_updater.migration.runner import Report


def test_rehearsal_input_and_report_survive_a_trip_to_runtimes(monkeypatch):
    monkeypatch.setattr(tui, "get_config", lambda: SimpleNamespace(tui_theme="dark"))
    monkeypatch.setattr(tui, "check_python_version", lambda *_: ("3.12", "3.13", True))
    monkeypatch.setattr(tui, "get_installed_python_versions", list)
    monkeypatch.setattr(tui, "get_active_python_releases", list)
    requests = []

    def compare(request, *, cancel, on_stage):
        requests.append(request)
        on_stage("Check uv")
        return Report(status="ready", exit_code=0, reason="Both runtimes passed.")

    monkeypatch.setattr(rehearsal_tui, "migrate", compare)

    async def exercise():
        app = tui.PyvmTUI()
        async with app.run_test(size=(60, 24)) as pilot:
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, rehearsal_tui.RehearsalScreen)
            screen.query_one("#baseline", Input).value = "3.12"
            screen.query_one("#target", Input).value = "3.13"
            screen.query_one("#test-command", Input).value = 'python smoke.py "two words"'
            screen.query_one("#resolve-candidate", Checkbox).value = True
            await pilot.press("ctrl+r")
            options = screen.query_one("#rehearsal-options", Collapsible)
            assert not options.collapsed
            assert not requests

            screen.query_one("#requirements", Input).value = "requirements.in"
            await pilot.press("ctrl+r")
            await asyncio.wait_for(app.workers.wait_for_complete(), timeout=5)
            await pilot.pause()
            assert requests[0].test == ("python", "smoke.py", "two words")
            assert requests[0].rehearse
            summary = screen.query_one("#report-summary", Static)
            assert "Both runtimes passed." in str(summary.render())

            await pilot.press("f2")
            assert isinstance(app.screen, tui.MainScreen)
            await pilot.press("escape")
            assert app.screen is screen
            assert "Both runtimes passed." in str(summary.render())
            assert screen.query_one("#target", Input).value == "3.13"

    asyncio.run(exercise())
