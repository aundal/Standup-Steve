"""
Speech-bubble widgets used by Standup Steve.

* ``OptionBubble``   – one of the three clickable action choices.
* ``InputBubble``    – speech-bubble-shaped input field for keywords.
* ``ResponseBubble`` – the large response bubble with char-by-char typing
                       animation and mouse-wheel scrolling.
"""

import random

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter,
    QColor,
    QBrush,
    QPen,
    QFont,
    QPainterPath,
    QPolygonF,
    QLinearGradient,
)
from PyQt6.QtWidgets import QWidget, QTextEdit, QVBoxLayout, QLineEdit, QLabel, QToolButton

from app.i18n import tr

# ---------------------------------------------------------------------------
# Colour constants
# ---------------------------------------------------------------------------

_BG = QColor(255, 255, 255, 245)
_BG_HOVER = QColor(235, 245, 255, 250)
_BORDER = QColor(180, 200, 220)
_BORDER_HOVER = QColor(66, 165, 245)
_SHADOW = QColor(0, 0, 0, 30)
_TEXT = QColor(40, 40, 40)
_TAIL_SIZE = 16


# ═══════════════════════════════════════════════════════════════════════════
#  OptionBubble
# ═══════════════════════════════════════════════════════════════════════════

class OptionBubble(QWidget):
    """A small clickable speech bubble showing one action choice."""

    clicked = pyqtSignal(str)  # emits the mode string

    def __init__(self, icon: str, label: str, mode: str, parent=None, rotation: float = 0.0):
        super().__init__(parent)
        self._icon = icon
        self._label = label
        self._mode = mode
        self._hovered = False
        self._rotation = rotation  # degrees to tilt the bubble

        # Widget is oversized to accommodate any rotation without clipping.
        # The actual bubble body is always the same size, drawn centred.
        self.setFixedSize(310, 148)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def set_label(self, label: str) -> None:
        """Update the displayed label and repaint."""
        self._label = label
        self.update()

    # -- hit testing ------------------------------------------------------

    def _body_rect(self) -> QRectF:
        """Return the bubble body rect (centred in widget)."""
        body_w, body_h = 200, 44
        bx = (self.width() - body_w - _TAIL_SIZE) / 2
        by = (self.height() - body_h) / 2
        return QRectF(bx, by, body_w + _TAIL_SIZE, body_h)

    def _hit_test(self, pos) -> bool:
        """Check if a point falls inside the (rotated) bubble body."""
        import math
        body = self._body_rect()
        # Inverse-rotate the point around widget centre
        cx, cy = self.width() / 2, self.height() / 2
        dx, dy = pos.x() - cx, pos.y() - cy
        angle = math.radians(-self._rotation)
        rx = dx * math.cos(angle) - dy * math.sin(angle) + cx
        ry = dx * math.sin(angle) + dy * math.cos(angle) + cy
        return body.contains(QPointF(rx, ry))

    # -- events -----------------------------------------------------------

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._hit_test(event.pos()):
            self.clicked.emit(self._mode)

    # -- paint ------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Apply rotation around the widget centre
        if self._rotation != 0.0:
            cx = self.width() / 2
            cy = self.height() / 2
            p.translate(cx, cy)
            p.rotate(self._rotation)
            p.translate(-cx, -cy)

        bg = _BG_HOVER if self._hovered else _BG
        border = _BORDER_HOVER if self._hovered else _BORDER

        # Fixed bubble body size, centred within the (possibly oversized) widget
        body_w, body_h = 200, 44
        bx = (self.width() - body_w - _TAIL_SIZE) / 2
        by = (self.height() - body_h) / 2
        body = QRectF(bx, by, body_w, body_h)
        radius = 12.0

        # Shadow
        shadow_rect = body.translated(2, 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_SHADOW))
        p.drawRoundedRect(shadow_rect, radius, radius)

        # Body
        p.setPen(QPen(border, 1.5))
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(body, radius, radius)

        # Tail (triangle pointing right)
        tail_x = body.right()
        tail_cy = body.center().y()
        tail = QPolygonF([
            QPointF(tail_x, tail_cy - 8),
            QPointF(tail_x + _TAIL_SIZE - 2, tail_cy),
            QPointF(tail_x, tail_cy + 8),
        ])
        p.setPen(QPen(border, 1.5))
        p.setBrush(QBrush(bg))
        p.drawPolygon(tail)
        # Hide inner border where tail meets body
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(tail_x - 1, tail_cy - 7, 3, 14))

        # Text
        p.setPen(QPen(_TEXT))
        font = QFont("Segoe UI", 11)
        font.setBold(self._hovered)
        p.setFont(font)
        text_rect = body.adjusted(12, 0, -8, 0)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter, f"{self._icon}  {self._label}")

        p.end()


# ═══════════════════════════════════════════════════════════════════════════
#  InputBubble
# ═══════════════════════════════════════════════════════════════════════════

class InputBubble(QWidget):
    """Speech-bubble-shaped input field for entering keywords."""

    submitted = pyqtSignal(str)  # emits the text when Enter is pressed
    focus_lost = pyqtSignal()    # emitted when the input loses focus
    text_changed = pyqtSignal(str)

    BODY_W = 220
    BODY_H = 48

    def __init__(self, parent=None, rotation: float = 0.0):
        super().__init__(parent)
        self._rotation = rotation
        # Oversized widget to prevent rotation clipping (same logic as OptionBubble)
        self.setFixedSize(310, 148)
        self._debug_hitboxes: bool = False

        # QLineEdit centred inside the bubble body
        self._input = QLineEdit(self)
        self._input.setPlaceholderText(tr("bubbles.placeholder_default"))
        self._input.setFont(QFont("Segoe UI", 10))
        self._input.setStyleSheet(
            "QLineEdit {"
            "  background: transparent;"
            "  border: none;"
            "  color: #282828;"
            "  padding: 6px 14px;"
            "}"
        )
        # Position input inside the bubble body (centred in the oversized widget)
        ix = int((self.width() - self.BODY_W - _TAIL_SIZE) / 2) + 2
        iy = int((self.height() - self.BODY_H) / 2) - 2
        self._input.setGeometry(ix, iy, self.BODY_W - 4, self.BODY_H + 4)
        self._input.returnPressed.connect(self._on_submit)
        self._input.textChanged.connect(self.text_changed.emit)
        self._input.installEventFilter(self)

    def set_debug_hitboxes(self, enabled: bool) -> None:
        """Enable or disable debug hitbox overlays."""
        self._debug_hitboxes = enabled
        self.update()

    def eventFilter(self, obj, event):
        """Detect when the QLineEdit loses focus."""
        if obj is self._input and event.type() == event.Type.FocusOut:
            # Small delay so click-on-Steve can fire first
            QTimer.singleShot(150, self._check_focus_lost)
        return super().eventFilter(obj, event)

    def _check_focus_lost(self):
        if self.isVisible() and not self._input.hasFocus():
            self.focus_lost.emit()

    def input_widget(self) -> QLineEdit:
        """Expose the internal input field for event filtering."""
        return self._input

    def body_rect(self) -> QRectF:
        """Return the bubble body rect (centred in widget)."""
        body_w, body_h = 200, 44
        bx = (self.width() - body_w - _TAIL_SIZE) / 2
        by = (self.height() - body_h) / 2
        return QRectF(bx, by, body_w + _TAIL_SIZE, body_h)

    def hit_test(self, pos: QPointF) -> bool:
        """Check if a point falls inside the (rotated) bubble body."""
        import math

        body = self.body_rect()
        # Inverse-rotate the point around widget centre
        cx, cy = self.width() / 2, self.height() / 2
        dx, dy = pos.x() - cx, pos.y() - cy
        angle = math.radians(-self._rotation)
        rx = dx * math.cos(angle) - dy * math.sin(angle) + cx
        ry = dx * math.sin(angle) + dy * math.cos(angle) + cy
        return body.contains(QPointF(rx, ry))

    def focus_input(self, placeholder: str | None = None, clear: bool = True) -> None:
        if not placeholder:
            placeholder = tr("bubbles.placeholder_default")
        self._input.setPlaceholderText(placeholder)
        if clear:
            self._input.clear()
        self._input.setFocus()

    def set_placeholder(self, placeholder: str) -> None:
        """Update placeholder text without clearing the input."""
        self._input.setPlaceholderText(placeholder)

    def text(self) -> str:
        return self._input.text()

    def clear_text(self) -> None:
        self._input.clear()

    def _on_submit(self) -> None:
        self.submitted.emit(self._input.text().strip())

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self._rotation != 0.0:
            cx = self.width() / 2
            cy = self.height() / 2
            p.translate(cx, cy)
            p.rotate(self._rotation)
            p.translate(-cx, -cy)

        # Same body size as OptionBubble for visual consistency
        body_w, body_h = 200, 44
        bx = (self.width() - body_w - _TAIL_SIZE) / 2
        by = (self.height() - body_h) / 2
        body = QRectF(bx, by, body_w, body_h)
        radius = 12.0

        # Shadow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_SHADOW))
        p.drawRoundedRect(body.translated(2, 2), radius, radius)

        # Body (white like other speech bubbles)
        p.setPen(QPen(_BORDER, 1.5))
        p.setBrush(QBrush(_BG))
        p.drawRoundedRect(body, radius, radius)

        # Tail
        tail_x = body.right()
        tail_cy = body.center().y()
        tail = QPolygonF([
            QPointF(tail_x, tail_cy - 8),
            QPointF(tail_x + _TAIL_SIZE - 2, tail_cy),
            QPointF(tail_x, tail_cy + 8),
        ])
        p.setPen(QPen(_BORDER, 1.5))
        p.setBrush(QBrush(_BG))
        p.drawPolygon(tail)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(tail_x - 1, tail_cy - 7, 3, 14))

        if self._debug_hitboxes:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(200, 200, 200, 180), 1, Qt.PenStyle.DashLine))
            body = self.body_rect()
            p.drawRect(body)
            p.setPen(QPen(QColor(255, 193, 7, 200), 1.2, Qt.PenStyle.DashLine))
            p.drawRect(body)
            p.setPen(QPen(QColor(33, 150, 243, 200), 1.2, Qt.PenStyle.DashLine))
            p.drawRect(self._input.geometry())

        p.end()


# ═══════════════════════════════════════════════════════════════════════════
#  ResponseBubble
# ═══════════════════════════════════════════════════════════════════════════

class ResponseBubble(QWidget):
    """Large speech bubble that displays the LLM / generator response.

    Text is appended character-by-character via ``append_char()``.  When the
    bubble is full the oldest text scrolls up and out of view (the user can
    scroll back with the mouse wheel).
    """

    followup_submitted = pyqtSignal(str)

    BUBBLE_WIDTH = 280
    BUBBLE_HEIGHT = 280
    TAIL = 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.BUBBLE_WIDTH + self.TAIL + 4, self.BUBBLE_HEIGHT + 6)
        self._debug_hitboxes: bool = False

        # Internal text area
        self._text_edit = QTextEdit(self)
        self._text_edit.setReadOnly(True)
        self._text_edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._text_edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._text_edit.setFrameShape(QTextEdit.Shape.NoFrame)
        self._text_edit.setFont(QFont("Segoe UI", 10))
        self._text_edit.setAcceptRichText(True)
        self._text_edit.setStyleSheet(
            "QTextEdit {"
            "  background: transparent;"
            "  color: #282828;"
            "  selection-background-color: #90CAF9;"
            "  padding: 4px;"
            "}"
        )

        # Follow-up input (inside the response bubble)
        self._followup_input = QLineEdit(self)
        self._followup_input.setFont(QFont("Segoe UI", 9))
        self._followup_input.setPlaceholderText(tr("bubbles.placeholder_followup"))
        self._followup_input.setStyleSheet(
            "QLineEdit {"
            "  background: rgba(255, 255, 255, 235);"
            "  border: 1px solid #C6D8EA;"
            "  border-radius: 8px;"
            "  padding: 4px 8px;"
            "  color: #2A2A2A;"
            "}"
            "QLineEdit:disabled {"
            "  background: rgba(245, 245, 245, 230);"
            "  color: #777;"
            "}"
        )
        self._followup_input.returnPressed.connect(self._on_followup_submit)
        self._followup_input.hide()

        # History navigation controls
        self._history: list[tuple[str, str]] = []
        self._history_index: int = -1
        self._question_prefix = ""
        self._question_prefix_pending = False
        self._nav_enabled = True
        self._nav_visible = False

        nav_style = (
            "QToolButton {"
            "  background: rgba(255, 255, 255, 220);"
            "  border: 1px solid #C6D8EA;"
            "  border-radius: 6px;"
            "  padding: 1px 6px;"
            "  color: #2A2A2A;"
            "}"
            "QToolButton:disabled {"
            "  color: #9E9E9E;"
            "  border-color: #D6E2EF;"
            "}"
        )

        self._nav_prev = QToolButton(self)
        self._nav_prev.setText("<")
        self._nav_prev.setStyleSheet(nav_style)
        self._nav_prev.clicked.connect(self._show_prev_entry)
        self._nav_prev.setEnabled(False)
        self._nav_prev.hide()

        self._nav_next = QToolButton(self)
        self._nav_next.setText(">")
        self._nav_next.setStyleSheet(nav_style)
        self._nav_next.clicked.connect(self._show_next_entry)
        self._nav_next.setEnabled(False)
        self._nav_next.hide()

        self._nav_counter = QLabel("0/0", self)
        self._nav_counter.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._nav_counter.setFont(QFont("Segoe UI", 8))
        self._nav_counter.setStyleSheet("QLabel { color: #555; }")
        self._nav_counter.hide()

        # Position the text edit / follow-up input inside the bubble body
        self._layout_text()

        # Char queue and typing timer
        self._char_queue: list[str] = []
        self._raw_text = ""
        self._chars_per_sec = 5  # default typing speed
        self._generation_done = False
        self._type_timer = QTimer(self)
        self._type_timer.timeout.connect(self._flush_chars)
        self._update_type_interval()

        # Loading dots animation
        self._loading = False
        self._dot_count = 0
        self._thinking_quotes = self.THINKING_QUOTES
        self._loading_timer = QTimer(self)
        self._loading_timer.timeout.connect(self._animate_loading)
        self._loading_timer.setInterval(400)

        # Track whether user is manually scrolling
        self._user_scrolling = False
        self._suppress_scroll_event = False
        self._text_edit.verticalScrollBar().valueChanged.connect(self._on_scroll)

    # -- public API -------------------------------------------------------

    def set_debug_hitboxes(self, enabled: bool) -> None:
        """Enable or disable debug hitbox overlays."""
        self._debug_hitboxes = enabled
        self.update()

    def body_rect(self) -> QRectF:
        """Return the bubble body rect (excluding the tail)."""
        return QRectF(2, 2, self.BUBBLE_WIDTH - 2, self.BUBBLE_HEIGHT - 2)

    def clear_text(self) -> None:
        """Reset the bubble for a new response."""
        self._char_queue.clear()
        self._raw_text = ""
        self._text_edit.clear()
        self._user_scrolling = False
        self._generation_done = False
        self._question_prefix = ""
        self._question_prefix_pending = False
        self._stop_loading()

    def show_followup_input(self, placeholder: str | None = None, enabled: bool = True) -> None:
        """Show the follow-up input inside the response bubble."""
        if placeholder:
            self._followup_input.setPlaceholderText(placeholder)
        self._followup_input.setEnabled(enabled)
        self._followup_input.show()
        self._layout_text()

    def hide_followup_input(self, clear: bool = True) -> None:
        """Hide the follow-up input inside the response bubble."""
        if clear:
            self._followup_input.clear()
        self._followup_input.hide()
        self._layout_text()

    def set_followup_enabled(self, enabled: bool, focus: bool = False) -> None:
        """Enable/disable follow-up input and optionally focus it."""
        self._followup_input.setEnabled(enabled)
        if focus:
            self._followup_input.setFocus()

    def followup_text(self) -> str:
        return self._followup_input.text()

    def clear_followup_text(self) -> None:
        self._followup_input.clear()

    def set_current_question(self, question: str) -> None:
        """Set the question prefix that should appear above the next answer."""
        cleaned = question.strip()
        if cleaned:
            self._question_prefix = f"**{cleaned}**\n\n"
            self._question_prefix_pending = True
        else:
            self._question_prefix = ""
            self._question_prefix_pending = False

    def add_history_entry(self, question: str, answer: str) -> None:
        """Append a question/answer pair to the history."""
        self._history.append((question.strip(), answer.strip()))
        self._history_index = len(self._history) - 1
        self._update_nav()
        if not self._type_timer.isActive() and not self._loading:
            self._show_history_index(self._history_index)

    def clear_history(self) -> None:
        """Clear all stored history entries and hide navigation controls."""
        self._history.clear()
        self._history_index = -1
        self._update_nav()

    def set_navigation_enabled(self, enabled: bool) -> None:
        """Enable or disable history navigation controls."""
        self._nav_enabled = enabled
        self._update_nav()

    # Thinking quotes shown while waiting for response
    THINKING_QUOTES = [
        "That's a hard question...",
        "Let me think...",
        "Hmmm.. I think I would.. hmm..",
        "Hold on, processing...",
        "Consulting my inner developer...",
        "Let me check Stack Overflow...",
        "Reticulating splines...",
        "Compiling thoughts...",
        "Running brain.exe...",
        "Asking the rubber duck...",
        "Googling furiously...",
        "Let me sleep on— wait, no time.",
        "This reminds me of a bug I once saw...",
        "Interesting... very interesting...",
        "I've seen worse questions. Not many, but some.",
        "Calculating... carry the one...",
        "My gut says 'it depends'...",
        "Searching my knowledge base...",
        "One sec, context switching...",
        "Allocating brain memory...",
        "Spawning thought process...",
        "Initializing wisdom module...",
        "Defragmenting opinions...",
        "Running diagnostics on your question...",
        "Parsing intent... almost there...",
        "Warming up the neural pathways...",
        "Buffering genius...",
        "Steve.think() called...",
        "sudo generate_answer...",
        "This requires at least 3 coffees to answer...",
    ]

    def show_loading(self) -> None:
        """Show rotating thinking quotes with animated dots."""
        self._loading = True
        self._raw_text = ""
        quotes = tr("bubbles.thinking_quotes")
        if isinstance(quotes, list) and quotes:
            self._thinking_quotes = quotes
        else:
            self._thinking_quotes = self.THINKING_QUOTES
        self._quote_index = random.randint(0, len(self._thinking_quotes) - 1)
        self._dot_count = 0
        self._dot_timer_count = 0  # counts dot ticks to know when to change quote
        self._show_current_quote()
        self._loading_timer.setInterval(500)
        self._loading_timer.start()

    def _layout_text(self) -> None:
        margin = 14
        width = self.BUBBLE_WIDTH - 2 * margin
        available = self.BUBBLE_HEIGHT - 2 * margin
        input_h = 30
        nav_h = 20
        gap = 6
        bottom_used = 0

        if self._nav_visible:
            bottom_used += nav_h
        if self._followup_input.isVisible():
            bottom_used += input_h
            if self._nav_visible:
                bottom_used += gap

        if bottom_used:
            bottom_used += gap

        text_h = max(0, available - bottom_used)
        self._text_edit.setGeometry(margin, margin, width, text_h)

        current_y = margin + text_h
        if bottom_used:
            current_y += gap

        if self._followup_input.isVisible():
            self._followup_input.setGeometry(margin, current_y, width, input_h)
            current_y += input_h
            if self._nav_visible:
                current_y += gap

        if self._nav_visible:
            self._layout_nav_row(margin, current_y, width, nav_h)

    def _layout_nav_row(self, x: int, y: int, width: int, height: int) -> None:
        button_w = 26
        gap = 6
        counter_w = 60
        self._nav_prev.setGeometry(x, y, button_w, height)
        self._nav_next.setGeometry(x + button_w + gap, y, button_w, height)
        self._nav_counter.setGeometry(x + width - counter_w, y, counter_w, height)

    def _format_entry(self, question: str, answer: str) -> str:
        parts: list[str] = []
        if question:
            parts.append(f"**{question}**")
        if answer:
            parts.append(answer)
        return "\n\n".join(parts).strip()

    def _update_nav(self) -> None:
        if not self._history:
            self._nav_visible = False
            self._nav_prev.hide()
            self._nav_next.hide()
            self._nav_counter.hide()
            self._layout_text()
            return

        if self._history_index < 0:
            self._history_index = len(self._history) - 1

        self._nav_visible = True
        self._nav_prev.show()
        self._nav_next.show()
        self._nav_counter.show()

        counter = f"{self._history_index + 1}/{len(self._history)}"
        self._nav_counter.setText(counter)

        can_nav = self._nav_enabled and not self._loading and not self._type_timer.isActive()
        self._nav_prev.setEnabled(can_nav and self._history_index > 0)
        self._nav_next.setEnabled(can_nav and self._history_index < len(self._history) - 1)
        self._layout_text()

    def _show_history_index(self, index: int) -> None:
        if index < 0 or index >= len(self._history):
            return
        self._history_index = index
        self._stop_loading()
        self._type_timer.stop()
        self._question_prefix_pending = False
        question, answer = self._history[index]
        self._raw_text = self._format_entry(question, answer)
        self._render_markdown()
        self._update_nav()

    def _show_prev_entry(self) -> None:
        if self._history_index > 0:
            self._show_history_index(self._history_index - 1)

    def _show_next_entry(self) -> None:
        if self._history_index < len(self._history) - 1:
            self._show_history_index(self._history_index + 1)

    def _on_followup_submit(self) -> None:
        self.followup_submitted.emit(self._followup_input.text().strip())

    def _show_current_quote(self) -> None:
        quote = self._thinking_quotes[self._quote_index]
        dots = "." * ((self._dot_count % 3) + 1)
        self._text_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._text_edit.setHtml(
            f'<p style="font-size:13px; color:#555; text-align:center; '
            f'margin-top:50%; font-style:italic;">{quote}</p>'
            f'<p style="font-size:18px; color:#888; text-align:center; '
            f'letter-spacing:4px;">{dots}</p>'
        )

    def _animate_loading(self) -> None:
        self._dot_count += 1
        self._dot_timer_count += 1
        # Change quote every 10 ticks (5 seconds at 500ms interval)
        if self._dot_timer_count >= 10:
            self._dot_timer_count = 0
            self._quote_index = (self._quote_index + 1) % len(self._thinking_quotes)
        self._show_current_quote()

    def _stop_loading(self) -> None:
        self._loading_timer.stop()
        if self._loading:
            self._loading = False
            self._text_edit.clear()
            self._text_edit.setAlignment(Qt.AlignmentFlag.AlignLeft)

    def start_typing(self) -> None:
        """Begin consuming the character queue."""
        if not self._type_timer.isActive():
            self._type_timer.start()

    def stop_typing(self) -> None:
        """Flush remaining chars and stop the timer."""
        self._flush_all()
        self._type_timer.stop()

    def append_char(self, text: str) -> None:
        """Queue text to be typed out character by character."""
        if self._loading:
            self._stop_loading()
        if self._question_prefix_pending and not self._raw_text:
            self._raw_text = self._question_prefix
            self._question_prefix_pending = False
        self._char_queue.extend(text)
        if not self._type_timer.isActive():
            self._type_timer.start()

    def generation_finished(self) -> None:
        """Called when the LLM / generator is done sending tokens.
        
        The typing timer continues to drain the queue char by char.
        """
        self._generation_done = True

    # -- internal ---------------------------------------------------------

    def set_typing_speed(self, chars_per_sec: int) -> None:
        """Set the typewriter speed (chars per second)."""
        self._chars_per_sec = max(1, chars_per_sec)
        self._update_type_interval()

    def _update_type_interval(self) -> None:
        interval = max(5, int(1000 / self._chars_per_sec))
        self._type_timer.setInterval(interval)

    def _flush_chars(self) -> None:
        """Type one character at a time for typewriter effect."""
        if not self._char_queue:
            if self._generation_done:
                self._type_timer.stop()
                self._update_nav()
            return
        ch = self._char_queue.pop(0)

        self._raw_text += ch
        self._render_markdown()

    def _flush_all(self) -> None:
        if self._char_queue:
            if self._question_prefix_pending and not self._raw_text:
                self._raw_text = self._question_prefix
                self._question_prefix_pending = False
            self._raw_text += "".join(self._char_queue)
            self._char_queue.clear()
            self._render_markdown()
            self._update_nav()

    def _render_markdown(self) -> None:
        """Render the raw markdown buffer into the text edit."""
        sb = self._text_edit.verticalScrollBar()
        old_value = sb.value()
        old_max = sb.maximum()
        self._suppress_scroll_event = True
        try:
            self._text_edit.setMarkdown(self._raw_text)
            if self._user_scrolling and old_max > 0:
                ratio = old_value / old_max
                sb.setValue(int(ratio * sb.maximum()))
            else:
                sb.setValue(sb.maximum())
        finally:
            self._suppress_scroll_event = False

    def _on_scroll(self, value: int) -> None:
        if self._suppress_scroll_event:
            return
        sb = self._text_edit.verticalScrollBar()
        self._user_scrolling = value < sb.maximum()

    # -- mouse wheel forwarding -------------------------------------------

    def wheelEvent(self, event) -> None:  # noqa: N802
        """Forward wheel events to the internal text edit."""
        self._user_scrolling = True
        self._text_edit.wheelEvent(event)

    # -- paint the bubble shape -------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        body = self.body_rect()
        radius = 16.0

        # Gradient background
        grad = QLinearGradient(body.topLeft(), body.bottomLeft())
        grad.setColorAt(0, QColor(255, 255, 255, 250))
        grad.setColorAt(1, QColor(245, 248, 255, 250))

        # Shadow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_SHADOW))
        p.drawRoundedRect(body.translated(3, 3), radius, radius)

        # Body
        p.setPen(QPen(_BORDER, 1.5))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(body, radius, radius)

        # Tail
        tail_x = body.right()
        tail_cy = body.top() + 60
        tail = QPolygonF([
            QPointF(tail_x, tail_cy - 10),
            QPointF(tail_x + self.TAIL, tail_cy),
            QPointF(tail_x, tail_cy + 10),
        ])
        p.setBrush(QBrush(QColor(250, 252, 255, 250)))
        p.setPen(QPen(_BORDER, 1.5))
        p.drawPolygon(tail)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(252, 253, 255, 250)))
        p.drawRect(QRectF(tail_x - 1.5, tail_cy - 9, 3, 18))

        if self._debug_hitboxes:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(200, 200, 200, 180), 1, Qt.PenStyle.DashLine))
            p.drawRect(QRectF(0, 0, self.width() - 1, self.height() - 1))
            p.setPen(QPen(QColor(255, 193, 7, 200), 1.2, Qt.PenStyle.DashLine))
            p.drawRect(body)
            p.setPen(QPen(QColor(33, 150, 243, 200), 1.2, Qt.PenStyle.DashLine))
            p.drawRect(self._text_edit.geometry())
            if self._followup_input.isVisible():
                p.setPen(QPen(QColor(156, 39, 176, 200), 1.2, Qt.PenStyle.DashLine))
                p.drawRect(self._followup_input.geometry())

        p.end()
