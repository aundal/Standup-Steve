"""
Text-to-Speech (TTS) client for Google-compatible endpoints.
"""

from __future__ import annotations

import base64
import json
import threading
from typing import Callable, Optional

import requests

from app.debug_log import debug_log


class TTSClient:
    """Client for Google and Gemini TTS endpoints."""

    def __init__(self) -> None:
        self.enabled: bool = False
        self.provider: str = "gemini"  # "gemini" or "google"
        self.api_key: str = ""
        self.base_url: str = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
        self.voice_name: str = "Schedar"
        self.language_code: str = "sv-se"
        self.model_name: str = "gemini-2.5-flash-preview-tts"
        self.audio_encoding: str = "LINEAR16"
        self.speaking_rate: float = 1.0
        self.pitch: float = 0.0
        self.prompt: str = "Read aloud in a warm, welcoming tone."
        self.sample_rate_hz: int = 24000
        self._lock = threading.Lock()

    def configure(
        self,
        *,
        enabled: Optional[bool] = None,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        voice_name: Optional[str] = None,
        language_code: Optional[str] = None,
        model_name: Optional[str] = None,
        audio_encoding: Optional[str] = None,
        speaking_rate: Optional[float] = None,
        pitch: Optional[float] = None,
        prompt: Optional[str] = None,
        sample_rate_hz: Optional[int] = None,
    ) -> None:
        with self._lock:
            if enabled is not None:
                self.enabled = bool(enabled)
            if provider is not None:
                self.provider = provider.strip().lower() or "gemini"
            if api_key is not None:
                self.api_key = api_key.strip()
            if base_url is not None:
                self.base_url = base_url.strip()
            if voice_name is not None:
                self.voice_name = voice_name.strip()
            if language_code is not None:
                self.language_code = language_code.strip()
            if model_name is not None:
                self.model_name = model_name.strip()
            if audio_encoding is not None:
                self.audio_encoding = audio_encoding.strip()
            if speaking_rate is not None:
                self.speaking_rate = float(speaking_rate)
            if pitch is not None:
                self.pitch = float(pitch)
            if prompt is not None:
                self.prompt = prompt.strip()
            if sample_rate_hz is not None:
                self.sample_rate_hz = int(sample_rate_hz)

    def build_payload(self, text: str) -> dict:
        """Build payload for Google Cloud TTS API."""
        with self._lock:
            payload = {
                "input": {
                    "text": text,
                },
                "voice": {
                    "languageCode": self.language_code,
                    "name": self.voice_name,
                    "modelName": self.model_name,
                },
                "audioConfig": {
                    "audioEncoding": self.audio_encoding,
                    "pitch": self.pitch,
                    "speakingRate": self.speaking_rate,
                },
            }
            if self.prompt:
                payload["input"]["prompt"] = self.prompt
            if self.sample_rate_hz:
                payload["audioConfig"]["sampleRateHertz"] = self.sample_rate_hz
            return payload

    def build_gemini_payload(self, text: str) -> dict:
        """Build payload for Gemini generateContent audio responses."""
        with self._lock:
            payload = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": text}],
                    }
                ],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                },
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": self.voice_name,
                        }
                    }
                },
            }
            if self.prompt:
                payload["systemInstruction"] = {
                    "parts": [{"text": self.prompt}],
                }
            return payload

    def _gemini_url(self) -> str:
        """Build Gemini generateContent URL from base_url + model."""
        with self._lock:
            base = self.base_url.strip()
            model = self.model_name.strip()
        if "{model}" in base:
            return base.format(model=model)
        if base.rstrip("/").endswith("/models"):
            return f"{base.rstrip('/')}/{model}:generateContent"
        if base.endswith(":generateContent"):
            return base
        if "/models/" in base and base.endswith(":generateContent"):
            return base
        if base.rstrip("/").endswith(model):
            return f"{base}:generateContent"
        return base

    def synthesize(
        self,
        text: str,
        on_audio: Optional[Callable[[bytes, str, int], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        thread = threading.Thread(
            target=self._synthesize_worker,
            args=(text, on_audio, on_error),
            daemon=True,
        )
        thread.start()

    def _synthesize_worker(
        self,
        text: str,
        on_audio: Optional[Callable[[bytes, str, int], None]],
        on_error: Optional[Callable[[str], None]],
    ) -> None:
        with self._lock:
            enabled = self.enabled
            provider = self.provider
            api_key = self.api_key
            base_url = self.base_url
            audio_encoding = self.audio_encoding
            sample_rate = self.sample_rate_hz

        if not enabled:
            debug_log.add("TTS: disabled")
            return
        if not api_key:
            debug_log.add("TTS: missing API key")
            return

        if provider == "gemini":
            payload = self.build_gemini_payload(text)
            url = self._gemini_url()
        else:
            payload = self.build_payload(text)
            url = base_url
        debug_log.add(f"TTS provider: {provider}")
        debug_log.add(f"TTS HTTP POST: {url}")
        debug_log.add(f"TTS payload: {json.dumps(payload, ensure_ascii=False)}")

        try:
            params = {"key": api_key} if "key=" not in base_url else None
            response = requests.post(
                url,
                params=params,
                json=payload,
                timeout=30,
            )
            debug_log.add(f"TTS response status: {response.status_code}")
            response.raise_for_status()
            data = response.json()
            if provider == "gemini":
                audio_bytes, mime = self._extract_gemini_audio(data)
                if on_audio:
                    on_audio(audio_bytes, mime, sample_rate)
            else:
                audio_b64 = data.get("audioContent")
                if not audio_b64:
                    raise ValueError("Missing audioContent in response")
                audio_bytes = base64.b64decode(audio_b64)
                if on_audio:
                    on_audio(audio_bytes, audio_encoding, sample_rate)
        except Exception as exc:
            debug_log.add(f"TTS error: {type(exc).__name__}: {exc}")
            if on_error:
                on_error(str(exc))

    def _extract_gemini_audio(self, data: dict) -> tuple[bytes, str]:
        """Extract base64 audio from Gemini response."""
        candidates = data.get("candidates", [])
        for cand in candidates:
            content = cand.get("content", {})
            parts = content.get("parts", [])
            for part in parts:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and "data" in inline:
                    audio_b64 = inline["data"]
                    mime = inline.get("mimeType", "audio/pcm")
                    return base64.b64decode(audio_b64), mime
        audio_b64 = data.get("audioContent")
        if audio_b64:
            return base64.b64decode(audio_b64), "audio/pcm"
        raise ValueError("Missing audio data in Gemini response")
