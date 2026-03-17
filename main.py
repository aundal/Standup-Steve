"""
Standup Steve — A transparent desktop overlay with a cartoon character
who hangs from the side of your screen and generates agile nonsense.

Usage:
    python main.py
"""

import os
import sys

from PyQt6.QtCore import QSettings, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu

from app.debug_window import DebugLogDialog
from app.overlay import OverlayWindow
from app.i18n import tr, set_language


def _asset_path(filename: str) -> str:
    """Return path to an asset file (handles PyInstaller bundle)."""
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, "app", filename)
    return os.path.join(os.path.dirname(__file__), "app", filename)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Standup Steve")
    app.setOrganizationName("StandupSteve")

    show_debug_on_start = "--debug-log" in sys.argv

    settings = QSettings("StandupSteve", "StandupSteve")
    set_language(settings.value("ui/language", "en"))

    # Don't quit when the last window is hidden (tray keeps app alive)
    app.setQuitOnLastWindowClosed(False)

    window = OverlayWindow()
    window.show()

    # ── system tray icon ─────────────────────────────────────────────
    ico_path = _asset_path("steve.ico")
    png_path = _asset_path("steve.png")
    icon_path = ico_path if os.path.exists(ico_path) else png_path
    tray_icon = QSystemTrayIcon(QIcon(icon_path), app)
    tray_icon.setToolTip(tr("app.tooltip"))

    tray_menu = QMenu()
    tray_menu.setStyleSheet(
        "QMenu { background: white; border: 1px solid #ccc; border-radius: 6px; padding: 4px 0; }"
        "QMenu::item { padding: 6px 28px 6px 14px; font-size: 12px; }"
        "QMenu::item:selected { background: #E3F2FD; }"
    )

    toggle_action = tray_menu.addAction(tr("tray.hide"))

    def toggle_visibility():
        if window.isVisible():
            window.hide()
        else:
            window.show()
        update_tray_texts()

    toggle_action.triggered.connect(toggle_visibility)

    settings_action = tray_menu.addAction(tr("tray.settings"))
    settings_action.triggered.connect(window._open_settings)

    debug_action = tray_menu.addAction(tr("tray.debug"))
    debug_dialog: DebugLogDialog | None = None

    def show_debug():
        nonlocal debug_dialog
        if debug_dialog is None:
            debug_dialog = DebugLogDialog()
            debug_dialog.visibility_changed.connect(window.set_debug_hitboxes)
        debug_dialog.show()
        debug_dialog.raise_()
        debug_dialog.activateWindow()

    debug_action.triggered.connect(show_debug)

    tray_menu.addSeparator()

    quit_action = tray_menu.addAction(tr("tray.quit"))
    quit_action.triggered.connect(app.quit)

    tray_icon.setContextMenu(tray_menu)
    tray_icon.activated.connect(
        lambda reason: toggle_visibility()
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None
    )
    tray_icon.show()

    if show_debug_on_start:
        QTimer.singleShot(200, show_debug)

    def update_tray_texts() -> None:
        tray_icon.setToolTip(tr("app.tooltip"))
        if window.isVisible():
            toggle_action.setText(tr("tray.hide"))
        else:
            toggle_action.setText(tr("tray.show"))
        settings_action.setText(tr("tray.settings"))
        debug_action.setText(tr("tray.debug"))
        quit_action.setText(tr("tray.quit"))

    window.language_changed.connect(update_tray_texts)
    update_tray_texts()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
