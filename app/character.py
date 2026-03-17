"""
Character widget — displays the steve.png image.

Features:
* Hide animation: rotates +45° out to the right (pivot at bottom-right of image)
* Vertical drag: click and drag to move the window up/down
* Expressions: idle, blink, think, mad
"""

import os
import sys

from PyQt6.QtCore import Qt, QTimer, QPoint, pyqtSignal
from PyQt6.QtGui import QPainter, QPixmap, QPen
from PyQt6.QtWidgets import QWidget


def _asset_dir() -> str:
    """Return the directory containing image assets (handles PyInstaller bundle)."""
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, "app")
    return os.path.dirname(__file__)


class CharacterWidget(QWidget):
    """Displays the Steve PNG image with hide-rotation and drag."""

    clicked = pyqtSignal()  # emitted on simple click (no drag)

    WIDTH = 290
    HEIGHT = 450
    IMG_X = 10   # image offset inside the widget
    IMG_Y = 50
    IMG_W = 180  # target scale width
    IMG_H = 310  # target scale height

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        # Load expression images
        base = _asset_dir()
        self._pixmaps: dict[str, QPixmap] = {}
        for name in ("steve", "steve-blink", "steve-think", "steve-think-2", "steve-mad"):
            path = os.path.join(base, f"{name}.png")
            px = QPixmap(path)
            if px.isNull():
                raise FileNotFoundError(f"Image not found: {path}")
            self._pixmaps[name] = px

        self._current_expression = "steve"
        self._scale_factor: float = 1.0
        self._scaled_cache: dict[str, QPixmap] = {}
        self._rescale()
        self._debug_hitboxes: bool = False

        # ── hide rotation animation ──────────────────────────────────────
        self._hide_angle: float = 0.0
        self._target_hide_angle: float = 0.0
        self._hide_anim_timer = QTimer(self)
        self._hide_anim_timer.timeout.connect(self._tick_hide)
        self._hide_anim_timer.setInterval(16)  # ~60 fps

        # ── blink timer (every ~10s, show blink for 100ms) ───────────────
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._do_blink)
        self._blink_timer.setInterval(10000)
        self._blink_timer.start()

        self._blink_revert_timer = QTimer(self)
        self._blink_revert_timer.setSingleShot(True)
        self._blink_revert_timer.timeout.connect(self._end_blink)

        # ── think animation (alternates think/think-2 every 500ms) ───────
        self._thinking = False
        self._think_toggle = False
        self._think_timer = QTimer(self)
        self._think_timer.timeout.connect(self._tick_think)
        self._think_timer.setInterval(500)

        # ── drag state ───────────────────────────────────────────────────
        self._drag_origin: QPoint | None = None
        self._drag_window_y: int = 0

    # ── expressions ─────────────────────────────────────────────────────

    def set_expression(self, name: str) -> None:
        """Switch to a named expression: 'steve', 'steve-think', 'steve-mad'."""
        if name == "steve-think":
            self._thinking = True
            self._think_toggle = False
            self._current_expression = "steve-think"
            self._think_timer.start()
            self.update()
        else:
            self._thinking = False
            self._think_timer.stop()
            if name in self._pixmaps:
                self._current_expression = name
                self.update()

    def _tick_think(self) -> None:
        self._think_toggle = not self._think_toggle
        self._current_expression = "steve-think-2" if self._think_toggle else "steve-think"
        self.update()

    def _do_blink(self) -> None:
        """Briefly show the blink image if in idle (normal) expression."""
        if self._current_expression == "steve":
            self._current_expression = "steve-blink"
            self.update()
            self._blink_revert_timer.start(100)

    def _end_blink(self) -> None:
        if self._current_expression == "steve-blink":
            self._current_expression = "steve"
            self.update()

    # ── public API ───────────────────────────────────────────────────────

    def set_scale(self, factor: float) -> None:
        """Set the display scale (0.5 – 2.0). Rescales the image."""
        self._scale_factor = max(0.5, min(2.0, factor))
        self._rescale()
        self.update()

    @property
    def scale_factor(self) -> float:
        return self._scale_factor

    def _rescale(self) -> None:
        """Rebuild scaled pixmaps for all expressions."""
        w = int(self.IMG_W * self._scale_factor)
        h = int(self.IMG_H * self._scale_factor)
        self._scaled_cache.clear()
        for name, px in self._pixmaps.items():
            self._scaled_cache[name] = px.scaled(
                w, h,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

    @property
    def _scaled(self) -> QPixmap:
        return self._scaled_cache.get(self._current_expression,
                                       self._scaled_cache["steve"])

    def animate_hide(self, angle: float = 30.0) -> None:
        """Rotate CW by *angle* degrees so the top swings right."""
        self._target_hide_angle = angle
        if not self._hide_anim_timer.isActive():
            self._hide_anim_timer.start()

    def animate_show(self) -> None:
        """Rotate back to 0°."""
        self._target_hide_angle = 0.0
        if not self._hide_anim_timer.isActive():
            self._hide_anim_timer.start()

    @property
    def is_hidden_away(self) -> bool:
        return self._hide_angle > 25.0

    # ── animation tick ───────────────────────────────────────────────────

    def _tick_hide(self) -> None:
        diff = self._target_hide_angle - self._hide_angle
        if abs(diff) < 0.4:
            self._hide_angle = self._target_hide_angle
            self._hide_anim_timer.stop()
        else:
            self._hide_angle += diff * 0.12
        self.update()

    # ── paint ────────────────────────────────────────────────────────────

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # Hide rotation — pivot at BOTTOM-RIGHT of the image area
        # Negative angle swings the top of Steve to the right (off-screen)
        if self._hide_angle != 0:
            pivot_x = self.IMG_X + self._scaled.width()
            pivot_y = self.IMG_Y + self._scaled.height()
            p.translate(pivot_x, pivot_y)
            p.rotate(self._hide_angle)
            p.translate(-pivot_x, -pivot_y)

        x = self.IMG_X + (self.IMG_W - self._scaled.width()) // 2
        y = self.IMG_Y
        p.drawPixmap(x, y, self._scaled)

        if self._debug_hitboxes:
            p.setPen(QPen(Qt.GlobalColor.red, 1.2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(0, 0, self.width() - 1, self.height() - 1)
            p.setPen(QPen(Qt.GlobalColor.green, 1.2, Qt.PenStyle.DashLine))
            p.drawRect(x, y, self._scaled.width() - 1, self._scaled.height() - 1)

        p.end()

    # ── drag (vertical only) ────────────────────────────────────────────

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._drag_origin = event.globalPosition().toPoint()
            self._drag_window_y = self.window().y()
            self._was_dragged = False
            self.grabMouse()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None:
            dy = event.globalPosition().toPoint().y() - self._drag_origin.y()
            if abs(dy) > 4:
                self._was_dragged = True
            win = self.window()
            win.move(win.x(), self._drag_window_y + dy)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if not self._was_dragged:
                self.clicked.emit()
            self._drag_origin = None
            self._was_dragged = False
            self.releaseMouse()

    def set_debug_hitboxes(self, enabled: bool) -> None:
        """Enable or disable debug hitbox overlays."""
        self._debug_hitboxes = enabled
        self.update()
