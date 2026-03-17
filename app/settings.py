"""
Settings dialog for Standup Steve.

Allows the user to configure:
* LLM API key
* Base URL (for OpenAI-compatible providers)
* Model name
"""

import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QGroupBox,
    QFormLayout,
    QMessageBox,
    QSlider,
    QCheckBox,
    QDoubleSpinBox,
    QSpinBox,
    QTabWidget,
    QWidget,
)

from app.i18n import tr, available_languages, current_language

class SettingsDialog(QDialog):
    """Modal dialog for configuring the LLM backend."""

    def __init__(self, parent=None, *, api_key="", base_url="", model="",
                 scale=1.0, idle_timeout=10, hide_angle=30, typing_speed=5,
                 verbosity=5, language="", playful_tone=True,
                 tts_enabled=False, tts_provider="gemini", tts_api_key="", tts_url="",
                 tts_voice="", tts_language="", tts_model="",
                 tts_encoding="LINEAR16", tts_rate=1.0, tts_pitch=0.0,
                 tts_prompt="", tts_sample_rate=24000):
        super().__init__(parent)
        self.setWindowTitle(tr("settings.title"))
        self.setFixedSize(560, 640)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._scale = scale
        self._idle_timeout = idle_timeout  # seconds
        self._hide_angle = hide_angle      # degrees
        self._typing_speed = typing_speed  # chars per second
        self._verbosity = verbosity        # 0 (terse) to 10 (maximum waffle)
        self._language = language or current_language()
        self._playful_tone = bool(playful_tone)
        self._tts_enabled = bool(tts_enabled)
        self._tts_provider = tts_provider or "gemini"
        self._tts_api_key = tts_api_key
        self._tts_url = tts_url
        self._tts_voice = tts_voice
        self._tts_language = tts_language
        self._tts_model = tts_model
        self._tts_encoding = tts_encoding
        self._tts_rate = float(tts_rate)
        self._tts_pitch = float(tts_pitch)
        self._tts_prompt = tts_prompt
        self._tts_sample_rate = int(tts_sample_rate)

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)

        # Title
        title = QLabel(tr("settings.heading"))
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        root.addWidget(title)

        tabs = QTabWidget()

        # LLM tab
        llm_page = QWidget()
        llm_layout = QVBoxLayout(llm_page)
        group = QGroupBox(tr("settings.group_llm"))
        form = QFormLayout()
        form.setSpacing(10)

        self._key_edit = QLineEdit(self._api_key)
        self._key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_edit.setPlaceholderText(tr("settings.api_key_placeholder"))
        form.addRow(tr("settings.api_key"), self._key_edit)

        self._url_edit = QLineEdit(self._base_url or "https://api.openai.com/v1")
        self._url_edit.setPlaceholderText("https://api.openai.com/v1")
        form.addRow(tr("settings.base_url"), self._url_edit)

        self._model_combo = QComboBox()
        self._model_combo.setEditable(True)
        self._model_combo.addItems([
            "gpt-3.5-turbo",
            "gpt-4",
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo",
        ])
        if self._model:
            self._model_combo.setCurrentText(self._model)
        form.addRow(tr("settings.model"), self._model_combo)

        # Verbosity slider (0 = terse, 10 = maximum waffle)
        verb_row = QHBoxLayout()
        self._verb_slider = QSlider(Qt.Orientation.Horizontal)
        self._verb_slider.setRange(0, 10)
        self._verb_slider.setValue(self._verbosity)
        self._verb_slider.setTickInterval(1)
        self._verb_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._verb_slider.valueChanged.connect(self._on_verbosity_changed)
        verb_row.addWidget(self._verb_slider)

        self._verb_label = QLabel(self._verbosity_text(self._verbosity))
        self._verb_label.setFixedWidth(80)
        verb_row.addWidget(self._verb_label)

        form.addRow(tr("settings.verbosity"), verb_row)

        # Playful tone checkbox
        self._playful_check = QCheckBox()
        self._playful_check.setChecked(self._playful_tone)
        form.addRow(tr("settings.playful_tone"), self._playful_check)

        group.setLayout(form)
        llm_layout.addWidget(group)

        # Hint
        hint = QLabel(
            tr("settings.hint")
        )
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        llm_layout.addWidget(hint)
        llm_layout.addStretch()

        # TTS tab
        tts_page = QWidget()
        tts_layout = QVBoxLayout(tts_page)
        tts_group = QGroupBox(tr("settings.group_tts"))
        tts_form = QFormLayout()
        tts_form.setSpacing(10)

        self._tts_enable_check = QCheckBox()
        self._tts_enable_check.setChecked(self._tts_enabled)
        tts_form.addRow(tr("settings.tts_enable"), self._tts_enable_check)

        self._tts_provider_combo = QComboBox()
        self._tts_provider_combo.addItem(tr("settings.tts_provider_gemini"), "gemini")
        self._tts_provider_combo.addItem(tr("settings.tts_provider_google"), "google")
        idx = 0 if self._tts_provider == "gemini" else 1
        self._tts_provider_combo.setCurrentIndex(idx)
        tts_form.addRow(tr("settings.tts_provider"), self._tts_provider_combo)

        self._tts_key_edit = QLineEdit(self._tts_api_key)
        self._tts_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._tts_key_edit.setPlaceholderText(tr("settings.tts_api_key_placeholder"))
        tts_form.addRow(tr("settings.tts_api_key"), self._tts_key_edit)

        default_tts_url = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"
        if self._tts_provider == "gemini":
            model = self._tts_model or "gemini-2.5-flash-preview-tts"
            default_tts_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        self._tts_url_edit = QLineEdit(self._tts_url or default_tts_url)
        tts_form.addRow(tr("settings.tts_url"), self._tts_url_edit)

        self._tts_voice_edit = QLineEdit(self._tts_voice or "Schedar")
        tts_form.addRow(tr("settings.tts_voice"), self._tts_voice_edit)

        self._tts_language_edit = QLineEdit(self._tts_language or "sv-se")
        tts_form.addRow(tr("settings.tts_language"), self._tts_language_edit)

        self._tts_model_edit = QLineEdit(self._tts_model or "gemini-2.5-flash-preview-tts")
        tts_form.addRow(tr("settings.tts_model"), self._tts_model_edit)

        self._tts_encoding_combo = QComboBox()
        self._tts_encoding_combo.addItems(["LINEAR16", "MP3", "OGG_OPUS"])
        if self._tts_encoding:
            self._tts_encoding_combo.setCurrentText(self._tts_encoding)
        tts_form.addRow(tr("settings.tts_encoding"), self._tts_encoding_combo)

        self._tts_rate_spin = QDoubleSpinBox()
        self._tts_rate_spin.setRange(0.25, 4.0)
        self._tts_rate_spin.setSingleStep(0.05)
        self._tts_rate_spin.setValue(self._tts_rate)
        tts_form.addRow(tr("settings.tts_rate"), self._tts_rate_spin)

        self._tts_pitch_spin = QDoubleSpinBox()
        self._tts_pitch_spin.setRange(-20.0, 20.0)
        self._tts_pitch_spin.setSingleStep(0.5)
        self._tts_pitch_spin.setValue(self._tts_pitch)
        tts_form.addRow(tr("settings.tts_pitch"), self._tts_pitch_spin)

        self._tts_sample_spin = QSpinBox()
        self._tts_sample_spin.setRange(8000, 48000)
        self._tts_sample_spin.setValue(self._tts_sample_rate)
        tts_form.addRow(tr("settings.tts_sample_rate"), self._tts_sample_spin)

        self._tts_prompt_edit = QLineEdit(self._tts_prompt or "Read aloud in a warm, welcoming tone.")
        tts_form.addRow(tr("settings.tts_prompt"), self._tts_prompt_edit)

        tts_group.setLayout(tts_form)
        tts_layout.addWidget(tts_group)
        tts_layout.addStretch()

        # Appearance tab
        appear_page = QWidget()
        appear_layout = QVBoxLayout(appear_page)
        appear_group = QGroupBox(tr("settings.group_appearance"))
        appear_form = QFormLayout()
        appear_form.setSpacing(10)

        scale_row = QHBoxLayout()
        self._scale_slider = QSlider(Qt.Orientation.Horizontal)
        self._scale_slider.setRange(50, 200)  # 50% – 200%
        self._scale_slider.setValue(int(self._scale * 100))
        self._scale_slider.setTickInterval(25)
        self._scale_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._scale_slider.valueChanged.connect(self._on_scale_changed)
        scale_row.addWidget(self._scale_slider)

        self._scale_label = QLabel(self._scale_text(int(self._scale * 100)))
        self._scale_label.setFixedWidth(42)
        scale_row.addWidget(self._scale_label)

        appear_form.addRow(tr("settings.steve_size"), scale_row)

        # Idle timeout slider (1 – 60 seconds)
        timeout_row = QHBoxLayout()
        self._timeout_slider = QSlider(Qt.Orientation.Horizontal)
        self._timeout_slider.setRange(1, 60)
        self._timeout_slider.setValue(self._idle_timeout)
        self._timeout_slider.setTickInterval(5)
        self._timeout_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._timeout_slider.valueChanged.connect(self._on_timeout_changed)
        timeout_row.addWidget(self._timeout_slider)

        self._timeout_label = QLabel(self._timeout_text(self._idle_timeout))
        self._timeout_label.setFixedWidth(42)
        timeout_row.addWidget(self._timeout_label)

        appear_form.addRow(tr("settings.hide_after"), timeout_row)

        # Hide angle slider (5 – 90 degrees)
        angle_row = QHBoxLayout()
        self._angle_slider = QSlider(Qt.Orientation.Horizontal)
        self._angle_slider.setRange(5, 90)
        self._angle_slider.setValue(self._hide_angle)
        self._angle_slider.setTickInterval(5)
        self._angle_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._angle_slider.valueChanged.connect(self._on_angle_changed)
        angle_row.addWidget(self._angle_slider)

        self._angle_label = QLabel(self._angle_text(self._hide_angle))
        self._angle_label.setFixedWidth(42)
        angle_row.addWidget(self._angle_label)

        appear_form.addRow(tr("settings.hide_angle"), angle_row)

        # Typing speed slider (5 – 100 chars/sec)
        speed_row = QHBoxLayout()
        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(1, 50)
        self._speed_slider.setValue(self._typing_speed)
        self._speed_slider.setTickInterval(10)
        self._speed_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self._speed_slider.valueChanged.connect(self._on_speed_changed)
        speed_row.addWidget(self._speed_slider)

        self._speed_label = QLabel(self._speed_text(self._typing_speed))
        self._speed_label.setFixedWidth(48)
        speed_row.addWidget(self._speed_label)

        appear_form.addRow(tr("settings.typing_speed"), speed_row)

        # Start with Windows checkbox
        self._startup_check = QCheckBox(tr("settings.start_with_windows"))
        self._startup_check.setChecked(self._get_startup_enabled())
        appear_form.addRow("", self._startup_check)

        # Language selector
        self._language_combo = QComboBox()
        self._languages = available_languages()
        for code, name in self._languages:
            self._language_combo.addItem(name, code)
        for i, (code, _) in enumerate(self._languages):
            if code == self._language:
                self._language_combo.setCurrentIndex(i)
                break
        appear_form.addRow(tr("settings.language"), self._language_combo)

        appear_group.setLayout(appear_form)
        appear_layout.addWidget(appear_group)
        appear_layout.addStretch()

        tabs.addTab(llm_page, tr("settings.group_llm"))
        tabs.addTab(tts_page, tr("settings.group_tts"))
        tabs.addTab(appear_page, tr("settings.group_appearance"))
        root.addWidget(tabs)

        root.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        save_btn = QPushButton(tr("settings.save"))
        save_btn.setDefault(True)
        save_btn.setFixedWidth(90)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton(tr("settings.cancel"))
        cancel_btn.setFixedWidth(90)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        root.addLayout(btn_row)

        # Style
        self.setStyleSheet(
            "QGroupBox { font-weight: bold; margin-top: 8px; }"
            "QGroupBox::title { subcontrol-origin: margin; left: 10px; }"
            "QPushButton {"
            "  background: #42A5F5; color: white; border: none;"
            "  border-radius: 4px; padding: 6px 16px; font-size: 12px;"
            "}"
            "QPushButton:hover { background: #1E88E5; }"
            "QPushButton:pressed { background: #1565C0; }"
            "QLineEdit, QComboBox {"
            "  padding: 5px; border: 1px solid #ccc; border-radius: 4px;"
            "}"
        )

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_scale_changed(self, value: int) -> None:
        self._scale_label.setText(self._scale_text(value))

    def _on_timeout_changed(self, value: int) -> None:
        self._timeout_label.setText(self._timeout_text(value))

    def _on_angle_changed(self, value: int) -> None:
        self._angle_label.setText(self._angle_text(value))

    def _on_speed_changed(self, value: int) -> None:
        self._speed_label.setText(self._speed_text(value))

    def _on_verbosity_changed(self, value: int) -> None:
        self._verb_label.setText(self._verbosity_text(value))

    @staticmethod
    def _verbosity_text(v: int) -> str:
        if v <= 1:
            return tr("settings.verbosity_terse", v=v)
        elif v <= 3:
            return tr("settings.verbosity_brief", v=v)
        elif v <= 6:
            return tr("settings.verbosity_normal", v=v)
        elif v <= 8:
            return tr("settings.verbosity_chatty", v=v)
        else:
            return tr("settings.verbosity_waffle", v=v)

    @staticmethod
    def _scale_text(value: int) -> str:
        return tr("settings.scale_value", value=value)

    @staticmethod
    def _timeout_text(value: int) -> str:
        return tr("settings.timeout_value", value=value)

    @staticmethod
    def _angle_text(value: int) -> str:
        return tr("settings.angle_value", value=value)

    @staticmethod
    def _speed_text(value: int) -> str:
        return tr("settings.speed_value", value=value)

    def _on_save(self) -> None:
        self._api_key = self._key_edit.text().strip()
        self._base_url = self._url_edit.text().strip()
        self._model = self._model_combo.currentText().strip()
        self._scale = self._scale_slider.value() / 100.0
        self._idle_timeout = self._timeout_slider.value()
        self._hide_angle = self._angle_slider.value()
        self._typing_speed = self._speed_slider.value()
        self._verbosity = self._verb_slider.value()
        self._language = self._language_combo.currentData()
        self._playful_tone = self._playful_check.isChecked()
        self._tts_enabled = self._tts_enable_check.isChecked()
        self._tts_provider = self._tts_provider_combo.currentData()
        self._tts_api_key = self._tts_key_edit.text().strip()
        self._tts_url = self._tts_url_edit.text().strip()
        self._tts_voice = self._tts_voice_edit.text().strip()
        self._tts_language = self._tts_language_edit.text().strip()
        self._tts_model = self._tts_model_edit.text().strip()
        self._tts_encoding = self._tts_encoding_combo.currentText().strip()
        self._tts_rate = float(self._tts_rate_spin.value())
        self._tts_pitch = float(self._tts_pitch_spin.value())
        self._tts_sample_rate = int(self._tts_sample_spin.value())
        self._tts_prompt = self._tts_prompt_edit.text().strip()

        if self._base_url and not self._base_url.startswith(("http://", "https://")):
            QMessageBox.warning(self, tr("settings.invalid_url_title"), tr("settings.invalid_url_msg"))
            return
        if self._tts_url and not self._tts_url.startswith(("http://", "https://")):
            QMessageBox.warning(self, tr("settings.invalid_url_title"), tr("settings.invalid_url_msg"))
            return

        # Apply startup setting
        self._set_startup_enabled(self._startup_check.isChecked())

        self.accept()

    # ------------------------------------------------------------------
    # Windows startup registry helpers
    # ------------------------------------------------------------------

    _REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    _REG_NAME = "StandupSteve"

    @classmethod
    def _get_startup_enabled(cls) -> bool:
        """Check if Steve is set to start with Windows."""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls._REG_KEY, 0, winreg.KEY_READ)
            try:
                winreg.QueryValueEx(key, cls._REG_NAME)
                return True
            except FileNotFoundError:
                return False
            finally:
                winreg.CloseKey(key)
        except Exception:
            return False

    @classmethod
    def _set_startup_enabled(cls, enabled: bool) -> None:
        """Add or remove Steve from Windows startup."""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls._REG_KEY, 0, winreg.KEY_SET_VALUE)
            try:
                if enabled:
                    if getattr(sys, 'frozen', False):
                        # Running as compiled exe
                        cmd = f'"{sys.executable}"'
                    else:
                        # Running as script — use pythonw.exe
                        python = sys.executable.replace("python.exe", "pythonw.exe")
                        main_py = os.path.join(os.path.dirname(os.path.dirname(__file__)), "main.py")
                        cmd = f'"{python}" "{main_py}"'
                    winreg.SetValueEx(key, cls._REG_NAME, 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, cls._REG_NAME)
                    except FileNotFoundError:
                        pass
            finally:
                winreg.CloseKey(key)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Accessors for the caller
    # ------------------------------------------------------------------

    @property
    def api_key(self) -> str:
        return self._api_key

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def model(self) -> str:
        return self._model

    @property
    def scale(self) -> float:
        return self._scale

    @property
    def idle_timeout(self) -> int:
        """Idle timeout in seconds."""
        return self._idle_timeout

    @property
    def hide_angle(self) -> int:
        """Hide rotation angle in degrees."""
        return self._hide_angle

    @property
    def typing_speed(self) -> int:
        """Typing speed in chars per second."""
        return self._typing_speed

    @property
    def verbosity(self) -> int:
        """Verbosity level 0 (terse) to 10 (maximum waffle)."""
        return self._verbosity

    @property
    def language(self) -> str:
        return self._language

    @property
    def playful_tone(self) -> bool:
        return self._playful_tone

    @property
    def tts_enabled(self) -> bool:
        return self._tts_enabled

    @property
    def tts_provider(self) -> str:
        return self._tts_provider

    @property
    def tts_api_key(self) -> str:
        return self._tts_api_key

    @property
    def tts_url(self) -> str:
        return self._tts_url

    @property
    def tts_voice(self) -> str:
        return self._tts_voice

    @property
    def tts_language(self) -> str:
        return self._tts_language

    @property
    def tts_model(self) -> str:
        return self._tts_model

    @property
    def tts_encoding(self) -> str:
        return self._tts_encoding

    @property
    def tts_rate(self) -> float:
        return self._tts_rate

    @property
    def tts_pitch(self) -> float:
        return self._tts_pitch

    @property
    def tts_prompt(self) -> str:
        return self._tts_prompt

    @property
    def tts_sample_rate(self) -> int:
        return self._tts_sample_rate
