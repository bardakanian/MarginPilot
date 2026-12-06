"""The activity log: every status line the app shows, with the time and version.

Lines are written by a background thread, so a slow or missing disk never holds up
the window. If the file can't be written the line is dropped and the app carries on.
Never pass secrets or file contents here: names of files are fine.
"""

from __future__ import annotations

import atexit
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path

from marginpilot import __version__

APP_NAME = "MarginPilot"
LIMIT = 5 * 1024 * 1024
# Email addresses (Google Drive folders carry one in their path) never reach the log.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def default_path() -> Path:
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Logs" / f"{APP_NAME}.log"
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or home)
        return base / APP_NAME / "Logs" / f"{APP_NAME}.log"
    base = Path(os.environ.get("XDG_STATE_HOME") or home / ".local" / "state")
    return base / APP_NAME / f"{APP_NAME}.log"


class ActivityLog:
    def __init__(self, path: Path, version: str) -> None:
        self.path = path
        self.version = version
        self.lines: queue.Queue[tuple[Path, str]] = queue.Queue()
        self.thread: threading.Thread | None = None
        self.lock = threading.Lock()
        self.file_lock = threading.Lock()

    def format(self, text: str) -> str:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = EMAIL.sub("<email>", str(text)).splitlines() or [""]
        return "".join(f"{stamp} {self.version}: {line}\n" for line in lines)

    def write(self, text: str) -> None:
        """Queue text for the log; returns at once."""

        self.lines.put((self.path, self.format(text)))
        with self.lock:
            if self.thread is None:
                self.thread = threading.Thread(target=self._run, name="activity log", daemon=True)
                self.thread.start()

    def flush(self, timeout: float = 2.0) -> None:
        """Wait (briefly) until the queued lines are written."""

        end = time.monotonic() + timeout
        while self.lines.unfinished_tasks and time.monotonic() < end:
            time.sleep(0.01)

    def _run(self) -> None:
        while True:
            path, text = self.lines.get()
            try:
                self._append(path, text)
            except Exception:
                pass
            finally:
                self.lines.task_done()

    def _append(self, path: Path, text: str) -> None:
        with self.file_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                if path.stat().st_size > LIMIT:
                    os.replace(path, path.with_name(f"{path.stem}.old{path.suffix}"))
            except OSError:
                pass
            with path.open("a", encoding="utf-8") as file:
                file.write(text)


LOG = ActivityLog(default_path(), __version__)
atexit.register(LOG.flush, 1.0)
