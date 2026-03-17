"""
Thread-safe debug log for recording request activity.
"""

from __future__ import annotations

import threading
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal


class DebugLog(QObject):
    """In-memory log with signals for UI updates."""

    entry_added = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._entries: list[str] = []

    def add(self, message: str) -> None:
        """Add a timestamped log entry."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        with self._lock:
            self._entries.append(entry)
        self.entry_added.emit(entry)

    def entries(self) -> list[str]:
        """Return a copy of all log entries."""
        with self._lock:
            return list(self._entries)

    def clear(self) -> None:
        """Clear all log entries."""
        with self._lock:
            self._entries.clear()


debug_log = DebugLog()
