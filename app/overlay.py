"""
Main overlay window for Standup Steve.

Creates a transparent, frameless, always-on-top window that hosts:
* the hanging character
* the three option bubbles (hover)
* the keyword input field (click)
* the response speech bubble (after submit)
* a right-click context menu (Settings / Close)

A dynamic QRegion mask ensures that transparent areas are click-through.
"""

from __future__ import annotations

from PyQt6.QtCore import (
    Qt,
    QRect,
    QSettings,
    QTimer,
    QEvent,
    pyqtSignal,
    QObject,
    QUrl,
    QPoint,
)
from PyQt6.QtGui import QAction, QFont, QRegion, QCursor, QGuiApplication
from PyQt6.QtWidgets import (
    QWidget,
    QMenu,
    QApplication,
)
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer

from app.character import CharacterWidget
from app.bubbles import InputBubble, ResponseBubble
from app.llm_client import LLMClient
from app.settings import SettingsDialog
from app.i18n import tr, set_language
from app.tts_client import TTSClient


# ── bridge signals (thread → main) ──────────────────────────────────────

class _ResponseSignals(QObject):
    """Signals emitted from the LLM worker thread, received on the UI thread."""
    token = pyqtSignal(str)
    done = pyqtSignal()
    error = pyqtSignal(str)


class _TtsSignals(QObject):
    audio_ready = pyqtSignal(bytes, str, int)
    error = pyqtSignal(str)


# ═══════════════════════════════════════════════════════════════════════════
#  OverlayWindow
# ═══════════════════════════════════════════════════════════════════════════

class OverlayWindow(QWidget):
    """Transparent overlay hosting the character and speech bubbles."""

    language_changed = pyqtSignal()

    # Window & layout constants
    # The window is intentionally wider than the screen edge so the
    # character widget has room to rotate off-screen to the right.
    WIN_W = 620
    WIN_H = 520
    WIN_VISIBLE_W = 520  # portion that is actually on-screen

    # Character widget — right-aligned so image hits screen edge
    CHAR_X = 330
    CHAR_Y = 10

    # The middle area where input & response appear
    MID_X = 140
    MID_Y = 120

    RESP_X = 65
    RESP_Y = 80

    INPUT_X = 170
    INPUT_Y = 260

    def __init__(self) -> None:
        super().__init__()

        # ---- window flags ------------------------------------------------
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(self.WIN_W, self.WIN_H)

        # ---- position: right edge, vertically centred --------------------
        # Only WIN_VISIBLE_W is on-screen; the rest extends off the right
        # edge so the character has room to rotate out.
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            screen.right() - self.WIN_VISIBLE_W + 1,
            screen.top() + (screen.height() - self.WIN_H) // 3,
        )
        self._anchor_screen = QApplication.primaryScreen()

        # ---- language ----------------------------------------------------
        self._language_code = self._load_language_setting()

        # ---- children ----------------------------------------------------
        self._character = CharacterWidget(self)
        self._character.move(self.CHAR_X, self.CHAR_Y)
        self._character.clicked.connect(self._on_character_clicked)

        self._response = ResponseBubble(self)
        self._response.move(self.RESP_X, self.RESP_Y)
        self._response.hide()
        self._response.followup_submitted.connect(self._on_followup_submit)

        # Input bubble (speech-bubble-shaped input field)
        self._input_bubble = InputBubble(self, rotation=0.0)
        self._input_bubble.move(self.MID_X, self.MID_Y)
        self._input_bubble.submitted.connect(self._on_input_submit)
        self._input_bubble.text_changed.connect(self._on_input_text_changed)
        self._input_bubble.hide()
        self._input_bubble.installEventFilter(self)
        self._input_bubble.input_widget().installEventFilter(self)

        # ---- state -------------------------------------------------------
        self._responding = False
        self._selected_mode: str = "ask_steve"
        self._generation_id: int = 0  # guards against stale callbacks
        self._idle_timeout_s: int = 10   # seconds (loaded from settings)
        self._hide_angle: int = 30       # degrees (loaded from settings)
        self._typing_speed: int = 5     # chars/sec (loaded from settings)
        self._debug_hitboxes: bool = False

        # Idle timer — Steve rotates out after inactivity
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._on_idle_timeout)

        # Input auto-hide timer (empty + not hovered)
        self._input_hide_timer = QTimer(self)
        self._input_hide_timer.setSingleShot(True)
        self._input_hide_timer.setInterval(10_000)
        self._input_hide_timer.timeout.connect(self._on_input_hide_timeout)

        # ---- LLM ---------------------------------------------------------
        self._llm = LLMClient()
        self._signals = _ResponseSignals()
        self._signals.token.connect(self._on_token)
        self._signals.done.connect(self._on_generation_done)
        self._signals.error.connect(self._on_generation_error)

        # ---- TTS ---------------------------------------------------------
        self._tts = TTSClient()
        self._tts_signals = _TtsSignals()
        self._tts_signals.audio_ready.connect(self._play_tts)
        self._tts_signals.error.connect(self._on_tts_error)
        self._tts_audio = QAudioOutput(self)
        self._tts_player = QMediaPlayer(self)
        self._tts_player.setAudioOutput(self._tts_audio)
        self._tts_temp_path: str | None = None
        self._current_response = ""
        self._current_question = ""

        # ---- load persisted settings -------------------------------------
        self._load_settings()
        self._apply_translations()

        # ---- start idle timer (after settings loaded) --------------------
        self._idle_timer.start(self._idle_timeout_s * 1000)

        # ---- initial mask ------------------------------------------------
        self._update_mask()

        # enable hover tracking
        self.setMouseTracking(True)
        self._character.setMouseTracking(True)

    # ==================================================================
    #  Mask management
    # ==================================================================

    def _update_mask(self) -> None:
        region = QRegion()

        # Character (with hover padding)
        char_rect = self._character.geometry().adjusted(-12, -8, 8, 8)
        region = region.united(QRegion(char_rect))

        if self._input_bubble.isVisible():
            body = self._input_bubble.body_rect()
            top_left = self._input_bubble.mapToParent(body.topLeft().toPoint())
            rect = QRect(top_left, body.size().toSize())
            region = region.united(QRegion(rect.adjusted(-2, -2, 2, 2)))
            input_geo = self._input_bubble.input_widget().geometry()
            input_top_left = self._input_bubble.mapToParent(input_geo.topLeft())
            input_rect = QRect(input_top_left, input_geo.size())
            region = region.united(QRegion(input_rect.adjusted(-2, -2, 2, 2)))

        if self._response.isVisible():
            region = region.united(QRegion(self._response.geometry().adjusted(-4, -4, 4, 4)))
            # Bridge between response bubble and character
            resp_geo = self._response.geometry()
            char_geo = self._character.geometry()
            bridge2 = QRect(
                resp_geo.right() - 4,
                min(resp_geo.top(), char_geo.top()),
                char_geo.left() - resp_geo.right() + 8,
                max(resp_geo.bottom(), char_geo.bottom()) - min(resp_geo.top(), char_geo.top()),
            )
            region = region.united(QRegion(bridge2))

        anchor = self._resolve_anchor_screen()
        if anchor:
            screen_geo = anchor.availableGeometry()
            window_origin = self.mapToGlobal(QPoint(0, 0))
            clip_rect = QRect(
                screen_geo.left() - window_origin.x(),
                screen_geo.top() - window_origin.y(),
                screen_geo.width(),
                screen_geo.height(),
            )
            region = region.intersected(QRegion(clip_rect))
        self.setMask(region)

    def _resolve_anchor_screen(self):
        anchor_pos = self.mapToGlobal(QPoint(self.WIN_VISIBLE_W // 2, self.WIN_H // 2))
        screen = QGuiApplication.screenAt(anchor_pos) or QApplication.primaryScreen()
        self._anchor_screen = screen
        return screen

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        self._resolve_anchor_screen()
        self._update_mask()

    # ==================================================================
    #  Debug hitboxes
    # ==================================================================

    def set_debug_hitboxes(self, enabled: bool) -> None:
        """Enable or disable Steve hitbox overlays."""
        self._debug_hitboxes = enabled
        self._character.set_debug_hitboxes(enabled)
        self._input_bubble.set_debug_hitboxes(enabled)
        self._response.set_debug_hitboxes(enabled)
        self.update()

    # ==================================================================
    #  Hover → show / hide options
    # ==================================================================

    def enterEvent(self, event) -> None:  # noqa: N802
        self._idle_timer.stop()
        self._input_hide_timer.stop()
        self._character.animate_show()
        if not self._responding and not self._response.isVisible():
            self._show_input()

    def leaveEvent(self, event) -> None:  # noqa: N802
        # Restart the idle countdown
        if not self._responding:
            self._idle_timer.start(self._idle_timeout_s * 1000)
        if (
            self._input_bubble.isVisible()
            and not self._responding
            and not self._response.isVisible()
            and not self._input_bubble.text().strip()
        ):
            self._input_hide_timer.start()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if (
            self._input_bubble.isVisible()
            and obj in (self._input_bubble, self._input_bubble.input_widget())
            and event.type() == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
        ):
            global_pos = event.globalPosition().toPoint()
            if self._is_character_hit(global_pos):
                bubble_pos = self._input_bubble.mapFromGlobal(global_pos)
                if not self._input_bubble.hit_test(bubble_pos):
                    self._on_character_clicked()
                    return True
        return super().eventFilter(obj, event)

    def _is_character_hit(self, global_pos: QPoint) -> bool:
        """Return True if a global mouse position overlaps the character."""
        local_pos = self.mapFromGlobal(global_pos)
        return self._character.geometry().contains(local_pos)

    def _position_primary_input(self) -> None:
        """Place input bubble in its default position."""
        self._input_bubble.move(self.MID_X, self.MID_Y)

    def _on_idle_timeout(self) -> None:
        """Steve hasn't been hovered for a while — rotate him out."""
        if not self._responding and not self._input_bubble.isVisible() and not self._response.isVisible():
            self._character.animate_hide(self._hide_angle)

    def _on_character_clicked(self) -> None:
        """Clicking Steve toggles input or dismisses the response."""
        if self._response.isVisible():
            self._dismiss_bubble()
            return
        if self._input_bubble.isVisible():
            self._dismiss_bubble()
        else:
            self._show_input()

    def _input_placeholder(self) -> str:
        placeholder = tr("bubbles.placeholder_ask_steve")
        return placeholder if isinstance(placeholder, str) else "Type here..."

    def _followup_placeholder(self) -> str:
        placeholder = tr("bubbles.placeholder_followup")
        return placeholder if isinstance(placeholder, str) else "Ask Steve followup question."

    def _show_input(self) -> None:
        self._position_primary_input()
        self._input_bubble.show()
        has_text = bool(self._input_bubble.text().strip())
        self._input_bubble.focus_input(self._input_placeholder(), clear=not has_text)
        self._input_hide_timer.stop()
        self._update_mask()

    def _show_followup_input(self) -> None:
        """Show follow-up input inside the response bubble."""
        self._input_bubble.hide()
        self._response.clear_followup_text()
        self._response.show_followup_input(self._followup_placeholder(), enabled=True)
        self._response.set_followup_enabled(True, focus=True)
        self._input_hide_timer.stop()
        self._update_mask()

    def _on_input_text_changed(self, text: str) -> None:
        if text.strip():
            self._input_hide_timer.stop()
            return
        if (
            self._input_bubble.isVisible()
            and not self._responding
            and not self._response.isVisible()
            and not self.underMouse()
        ):
            self._input_hide_timer.start()

    def _on_input_hide_timeout(self) -> None:
        if (
            self._input_bubble.isVisible()
            and not self._responding
            and not self._response.isVisible()
            and not self._input_bubble.text().strip()
            and not self.underMouse()
        ):
            self._input_bubble.hide()
            self._update_mask()
            # Restart idle timer so Steve can rotate out after input disappears
            self._idle_timer.start(self._idle_timeout_s * 1000)

    # ==================================================================
    #  Input submitted → generate response
    # ==================================================================

    def _on_input_submit(self, keywords: str) -> None:
        self._start_generation(keywords, from_followup=False)

    def _on_followup_submit(self, keywords: str) -> None:
        self._start_generation(keywords, from_followup=True)

    def _start_generation(self, keywords: str, *, from_followup: bool) -> None:
        self._current_response = ""
        self._current_question = keywords
        if from_followup:
            self._response.hide_followup_input(clear=True)
        else:
            self._input_bubble.hide()
            self._input_bubble.clear_text()

        # Show response bubble with loading indicator
        self._response.clear_text()
        self._response.show()
        self._response.show_loading()
        self._response.set_current_question(self._current_question)
        self._response.set_navigation_enabled(False)
        self._responding = True
        self._character.set_expression("steve-think")
        self._update_mask()

        # Increment generation id so stale callbacks from a previous run
        # are silently dropped.
        self._generation_id += 1
        gid = self._generation_id

        self._llm.generate(
            mode=self._selected_mode,
            keywords=keywords,
            on_token=lambda t, _g=gid: self._signals.token.emit(t) if _g == self._generation_id else None,
            on_done=lambda _g=gid: self._signals.done.emit() if _g == self._generation_id else None,
            on_error=lambda e, _g=gid: self._signals.error.emit(e) if _g == self._generation_id else None,
        )

    def _on_token(self, text: str) -> None:
        self._current_response += text
        self._response.append_char(text)

    def _on_generation_done(self) -> None:
        self._response.generation_finished()
        self._responding = False
        self._character.set_expression("steve")
        self._response.add_history_entry(self._current_question, self._current_response)
        self._response.set_navigation_enabled(True)
        self._show_followup_input()
        self._maybe_tts(self._current_response)

    def _on_generation_error(self, msg: str) -> None:
        error_text = tr("bubbles.error_prefix", msg=msg)
        self._current_response = error_text if isinstance(error_text, str) else str(error_text)
        self._response.clear_text()
        self._response.set_current_question(self._current_question)
        self._response.append_char(self._current_response)
        self._character.set_expression("steve-mad")
        self._responding = False
        self._response.add_history_entry(self._current_question, self._current_response)
        self._response.set_navigation_enabled(True)
        self._show_followup_input()

    # ==================================================================
    #  Right-click → context menu
    # ==================================================================

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu {"
            "  background: white; border: 1px solid #ccc; border-radius: 6px;"
            "  padding: 4px 0;"
            "}"
            "QMenu::item {"
            "  padding: 6px 28px 6px 14px; font-size: 12px;"
            "}"
            "QMenu::item:selected { background: #E3F2FD; }"
        )

        settings_action = QAction(tr("menu.settings"), self)
        settings_action.triggered.connect(self._open_settings)
        menu.addAction(settings_action)

        menu.addSeparator()

        dismiss_action = QAction(tr("menu.dismiss"), self)
        dismiss_action.triggered.connect(self._dismiss_bubble)
        menu.addAction(dismiss_action)

        menu.addSeparator()

        close_action = QAction(tr("menu.close"), self)
        close_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(close_action)

        menu.exec(event.globalPos())

    # ==================================================================
    #  Dismiss current bubble
    # ==================================================================

    def _dismiss_bubble(self) -> None:
        self._response.stop_typing()
        self._response.hide_followup_input(clear=True)
        self._response.hide()
        self._response.clear_history()
        self._input_bubble.hide()
        self._input_hide_timer.stop()
        self._responding = False
        self._character.set_expression("steve")
        self._position_primary_input()
        self._update_mask()
        self._current_response = ""
        self._current_question = ""

    def mousePressEvent(self, event) -> None:  # noqa: N802
        """Click on empty space dismisses any active bubble / input."""
        child = self.childAt(event.pos())
        if child is None or child is self:
            if self._responding or self._response.isVisible() or self._input_bubble.isVisible():
                self._dismiss_bubble()
        super().mousePressEvent(event)

    def changeEvent(self, event) -> None:  # noqa: N802
        """Keep input/response visible when the window loses focus."""
        super().changeEvent(event)

    # ==================================================================
    #  Key presses
    # ==================================================================

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self._dismiss_bubble()
        else:
            super().keyPressEvent(event)

    # ==================================================================
    #  Settings persistence (QSettings)
    # ==================================================================

    def _open_settings(self) -> None:
        dlg = SettingsDialog(
            self,
            api_key=self._llm.api_key or "",
            base_url=self._llm.base_url,
            model=self._llm.model,
            scale=self._character.scale_factor,
            idle_timeout=self._idle_timeout_s,
            hide_angle=self._hide_angle,
            typing_speed=self._typing_speed,
            verbosity=self._llm.verbosity,
            language=self._language_code,
            playful_tone=self._llm.humor_enabled,
            tts_enabled=self._tts.enabled,
            tts_provider=self._tts.provider,
            tts_api_key=self._tts.api_key,
            tts_url=self._tts.base_url,
            tts_voice=self._tts.voice_name,
            tts_language=self._tts.language_code,
            tts_model=self._tts.model_name,
            tts_encoding=self._tts.audio_encoding,
            tts_rate=self._tts.speaking_rate,
            tts_pitch=self._tts.pitch,
            tts_prompt=self._tts.prompt,
            tts_sample_rate=self._tts.sample_rate_hz,
        )
        if dlg.exec() == SettingsDialog.DialogCode.Accepted:
            self._llm.configure(
                api_key=dlg.api_key,
                base_url=dlg.base_url,
                model=dlg.model,
            )
            self._llm.verbosity = dlg.verbosity
            self._llm.humor_enabled = dlg.playful_tone
            self._character.set_scale(dlg.scale)
            self._idle_timeout_s = dlg.idle_timeout
            self._hide_angle = dlg.hide_angle
            self._typing_speed = dlg.typing_speed
            self._response.set_typing_speed(self._typing_speed)
            self._idle_timer.start(self._idle_timeout_s * 1000)
            self._tts.configure(
                enabled=dlg.tts_enabled,
                provider=dlg.tts_provider,
                api_key=dlg.tts_api_key,
                base_url=dlg.tts_url,
                voice_name=dlg.tts_voice,
                language_code=dlg.tts_language,
                model_name=dlg.tts_model,
                audio_encoding=dlg.tts_encoding,
                speaking_rate=dlg.tts_rate,
                pitch=dlg.tts_pitch,
                prompt=dlg.tts_prompt,
                sample_rate_hz=dlg.tts_sample_rate,
            )
            if dlg.language != self._language_code:
                self._language_code = dlg.language
                set_language(self._language_code)
                self._apply_translations()
                self.language_changed.emit()
            self._save_settings()

    def _save_settings(self) -> None:
        s = QSettings("StandupSteve", "StandupSteve")
        s.setValue("llm/api_key", self._llm.api_key or "")
        s.setValue("llm/base_url", self._llm.base_url)
        s.setValue("llm/model", self._llm.model)
        s.setValue("appearance/scale", self._character.scale_factor)
        s.setValue("appearance/idle_timeout", self._idle_timeout_s)
        s.setValue("appearance/hide_angle", self._hide_angle)
        s.setValue("appearance/typing_speed", self._typing_speed)
        s.setValue("llm/verbosity", self._llm.verbosity)
        s.setValue("ui/language", self._language_code)
        s.setValue("llm/playful_tone", self._llm.humor_enabled)
        s.setValue("tts/enabled", int(self._tts.enabled))
        s.setValue("tts/provider", self._tts.provider)
        s.setValue("tts/api_key", self._tts.api_key)
        s.setValue("tts/url", self._tts.base_url)
        s.setValue("tts/voice", self._tts.voice_name)
        s.setValue("tts/language", self._tts.language_code)
        s.setValue("tts/model", self._tts.model_name)
        s.setValue("tts/encoding", self._tts.audio_encoding)
        s.setValue("tts/rate", self._tts.speaking_rate)
        s.setValue("tts/pitch", self._tts.pitch)
        s.setValue("tts/prompt", self._tts.prompt)
        s.setValue("tts/sample_rate", self._tts.sample_rate_hz)

    def _load_language_setting(self) -> str:
        s = QSettings("StandupSteve", "StandupSteve")
        code = s.value("ui/language", "en")
        set_language(code)
        return code

    def _apply_translations(self) -> None:
        if self._input_bubble.isVisible():
            self._input_bubble.set_placeholder(self._input_placeholder())

    def _load_settings(self) -> None:
        s = QSettings("StandupSteve", "StandupSteve")
        self._llm.configure(
            api_key=s.value("llm/api_key", ""),
            base_url=s.value("llm/base_url", "https://api.openai.com/v1"),
            model=s.value("llm/model", "gpt-3.5-turbo"),
        )
        scale = float(s.value("appearance/scale", 1.0))
        self._character.set_scale(scale)
        self._idle_timeout_s = int(s.value("appearance/idle_timeout", 10))
        self._hide_angle = int(s.value("appearance/hide_angle", 30))
        self._typing_speed = int(s.value("appearance/typing_speed", 5))
        self._response.set_typing_speed(self._typing_speed)
        self._llm.verbosity = int(s.value("llm/verbosity", 5))
        play_val = s.value("llm/playful_tone", 1)
        if isinstance(play_val, str):
            self._llm.humor_enabled = play_val.strip().lower() not in ("0", "false", "no")
        else:
            self._llm.humor_enabled = bool(play_val)
        tts_provider = str(s.value("tts/provider", "gemini"))
        tts_model = str(s.value("tts/model", "gemini-2.5-flash-preview-tts"))
        default_url = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"
        if tts_provider == "gemini":
            default_url = f"https://generativelanguage.googleapis.com/v1beta/models/{tts_model}:generateContent"
        self._tts.configure(
            enabled=bool(int(s.value("tts/enabled", 0))),
            provider=tts_provider,
            api_key=str(s.value("tts/api_key", "")),
            base_url=str(s.value("tts/url", default_url)),
            voice_name=str(s.value("tts/voice", "Schedar")),
            language_code=str(s.value("tts/language", "sv-se")),
            model_name=tts_model,
            audio_encoding=str(s.value("tts/encoding", "LINEAR16")),
            speaking_rate=float(s.value("tts/rate", 1.0)),
            pitch=float(s.value("tts/pitch", 0.0)),
            prompt=str(s.value("tts/prompt", "Read aloud in a warm, welcoming tone.")),
            sample_rate_hz=int(s.value("tts/sample_rate", 24000)),
        )

    def _maybe_tts(self, text: str) -> None:
        if not text.strip():
            return
        if not self._tts.enabled or not self._tts.api_key:
            return
        self._tts.synthesize(
            text,
            on_audio=lambda b, e, r: self._tts_signals.audio_ready.emit(b, e, r),
            on_error=lambda e: self._tts_signals.error.emit(e),
        )

    def _play_tts(self, audio: bytes, encoding: str, sample_rate: int) -> None:
        import io
        import os
        import tempfile
        import wave

        # Stop current playback and remove previous temp file
        if self._tts_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._tts_player.stop()
        if self._tts_temp_path and os.path.isfile(self._tts_temp_path):
            try:
                os.remove(self._tts_temp_path)
            except OSError:
                pass

        enc = (encoding or "").lower()
        suffix = ".wav"
        if "mpeg" in enc or "mp3" in enc or enc.upper() == "MP3":
            suffix = ".mp3"
        elif "ogg" in enc or "opus" in enc or enc.upper() == "OGG_OPUS":
            suffix = ".ogg"

        if enc.startswith("audio/"):
            if "wav" in enc:
                audio_bytes = audio
            elif "pcm" in enc or "l16" in enc or "linear16" in enc:
                audio_bytes = self._wrap_pcm(audio, sample_rate)
            else:
                audio_bytes = audio
        elif enc.upper() == "LINEAR16":
            audio_bytes = self._wrap_pcm(audio, sample_rate)
        else:
            audio_bytes = audio

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            self._tts_temp_path = tmp.name

        self._tts_player.setSource(QUrl.fromLocalFile(self._tts_temp_path))
        self._tts_player.play()

    @staticmethod
    def _wrap_pcm(audio: bytes, sample_rate: int) -> bytes:
        import io
        import wave

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate or 24000)
            wf.writeframes(audio)
        return buf.getvalue()

    def _on_tts_error(self, msg: str) -> None:
        # TTS errors are logged by the client; no UI interruption
        pass
