"""
Debug log window for viewing request activity.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QPlainTextEdit,
)

from app.debug_log import debug_log
from app.i18n import tr


class DebugLogDialog(QDialog):
    """Modal window showing debug log entries."""

    visibility_changed = pyqtSignal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("debug.title"))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.resize(680, 420)

        root = QVBoxLayout(self)
        self._text = QPlainTextEdit(self)
        self._text.setReadOnly(True)
        self._text.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._text.setPlainText("\n".join(debug_log.entries()))
        root.addWidget(self._text)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        clear_btn = QPushButton(tr("debug.clear"))
        clear_btn.setFixedWidth(100)
        clear_btn.clicked.connect(self._on_clear)
        btn_row.addWidget(clear_btn)

        close_btn = QPushButton(tr("debug.close"))
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)

        root.addLayout(btn_row)

        debug_log.entry_added.connect(self._append_entry)

    def showEvent(self, event) -> None:  # noqa: N802
        self.visibility_changed.emit(True)
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self.visibility_changed.emit(False)
        super().hideEvent(event)

    def _append_entry(self, entry: str) -> None:
        self._text.appendPlainText(entry)
        sb = self._text.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_clear(self) -> None:
        debug_log.clear()
        self._text.clear()
