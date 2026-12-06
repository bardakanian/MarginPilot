"""The activity log gets every status line, with the time and version."""

from __future__ import annotations

from pathlib import Path

import pytest

from marginpilot import __version__
from marginpilot.services import activity_log


def read(path: Path) -> str:
    activity_log.LOG.flush()
    return path.read_text(encoding="utf-8")


def test_status_line_reaches_the_window_and_the_log(window, activity_log_file: Path) -> None:
    window.reset_application()

    message = "Reset complete • Default manual baseline restored"
    assert window.statusBar().currentMessage() == message
    line = read(activity_log_file).splitlines()[-1]
    assert line.endswith(f" {__version__}: {message}")
    assert line[4] == "-" and line[13] == ":"


def test_log_rolls_over_past_the_limit(
    activity_log_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(activity_log, "LIMIT", 10)
    activity_log.LOG.write("first line, long enough")
    activity_log.LOG.write("second")

    assert "first" not in read(activity_log_file)
    assert "first" in activity_log_file.with_name("MarginPilot.old.log").read_text()


def test_unwritable_log_is_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("")
    monkeypatch.setattr(activity_log.LOG, "path", blocker / "MarginPilot.log")

    activity_log.LOG.write("dropped")
    activity_log.LOG.flush()
    activity_log.LOG.write("still running")
    activity_log.LOG.flush()
    assert activity_log.LOG.lines.unfinished_tasks == 0
