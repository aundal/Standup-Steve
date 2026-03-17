"""
LLM API client with streaming support.

Supports OpenAI-compatible APIs (OpenAI, Azure, local models, etc.).
Falls back to local generators when no API key is configured.
"""

import json
import threading
import time
from typing import Callable, Optional

import requests

from app.debug_log import debug_log
from app.i18n import tr
from app.generators import (
    generate_standup_nonsense,
    generate_story_point,
    generate_sprint_goals,
    generate_ask_steve,
)

# Maps mode names to system prompts for the LLM
SYSTEM_PROMPTS = {
    "standup": (
        "You are a hilarious AI that generates fake standup meeting updates. "
        "Be creative, funny, and slightly sarcastic. Include sections for "
        "'Yesterday', 'Today', and 'Blockers'. Use agile/scrum terminology "
        "in absurd ways. Keep it under 150 words."
    ),
    "story_point": (
        "You are a chaotic agile coach who gives absurd story point estimations. "
        "Pick a number (Fibonacci preferred but chaos is welcome) and give a "
        "ridiculous but oddly logical reason for the estimation. "
        "Keep it under 100 words."
    ),
    "sprint_goals": (
        "You are a satirical scrum master generating sprint goals. "
        "Create 2-4 sprint goals that sound professional but are subtly "
        "hilarious. Mix real agile language with absurdity. "
        "Keep it under 150 words."
    ),
    "ask_steve": (
        "You are Steve, a friendly but sarcastic developer who is literally "
        "hanging from the side of someone's screen. Answer questions with "
        "humor, developer insight, and occasional self-deprecation about "
        "your precarious physical situation. Keep answers helpful but funny. "
        "Keep it under 200 words."
    ),
}

# Maps mode names to local fallback generator functions
GENERATORS = {
    "standup": generate_standup_nonsense,
    "story_point": generate_story_point,
    "sprint_goals": generate_sprint_goals,
    "ask_steve": generate_ask_steve,
}


class LLMClient:
    """Client for OpenAI-compatible LLM APIs with streaming support.

    Thread-safe.  All public methods can be called from any thread.
    Callbacks (on_token, on_done, on_error) are invoked from a worker
    thread — callers must marshal to the UI thread themselves (e.g.
    via Qt signals).
    """

    def __init__(self):
        self.api_key: Optional[str] = None
        self.base_url: str = "https://api.openai.com/v1"
        self.model: str = "gpt-3.5-turbo"
        self.verbosity: int = 5  # 0 = terse, 10 = maximum waffle
        self.humor_enabled: bool = True
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def configure(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        """Update client configuration.  Pass ``None`` to leave a field unchanged."""
        with self._lock:
            if api_key is not None:
                self.api_key = api_key.strip() if api_key.strip() else None
            if base_url is not None:
                self.base_url = base_url.rstrip("/")
            if model is not None:
                self.model = model

    @property
    def has_api_key(self) -> bool:
        with self._lock:
            return bool(self.api_key)

    # ------------------------------------------------------------------
    # Public generation entry point
    # ------------------------------------------------------------------

    def generate(
        self,
        mode: str,
        keywords: str = "",
        on_token: Optional[Callable[[str], None]] = None,
        on_done: Optional[Callable[[], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """Start text generation in a background thread.

        Args:
            mode: One of ``'standup'``, ``'story_point'``, ``'sprint_goals'``.
            keywords: Optional keywords for extra context.
            on_token: Called with each new text chunk/token.
            on_done: Called when generation finishes.
            on_error: Called with an error message on failure.
        """
        thread = threading.Thread(
            target=self._generate_worker,
            args=(mode, keywords, on_token, on_done, on_error),
            daemon=True,
        )
        thread.start()

    # ------------------------------------------------------------------
    # Internal workers
    # ------------------------------------------------------------------

    def _generate_worker(
        self,
        mode: str,
        keywords: str,
        on_token: Optional[Callable[[str], None]],
        on_done: Optional[Callable[[], None]],
        on_error: Optional[Callable[[str], None]],
    ) -> None:
        kw = keywords.strip()
        debug_log.add(
            f"LLM request start: mode={mode}, keywords={'-' if not kw else kw}, "
            f"humor={'on' if self.humor_enabled else 'off'}, verbosity={self.verbosity}"
        )
        if not self.has_api_key:
            debug_log.add("LLM: missing API key, using fallback generator")
            self._fallback_generate(mode, keywords, on_token, on_done)
            debug_log.add("LLM: fallback generation complete")
            return

        try:
            self._stream_from_api(mode, keywords, on_token, on_done, on_error)
        except Exception as exc:
            # Retry once before falling back
            debug_log.add(f"LLM: request failed ({type(exc).__name__}: {exc}), retrying once")
            try:
                self._stream_from_api(mode, keywords, on_token, on_done, on_error)
            except Exception as exc2:
                debug_log.add(f"LLM: retry failed ({type(exc2).__name__}: {exc2}), using fallback generator")
                if on_error:
                    msg = tr("llm.error_timeout")
                    on_error(msg if isinstance(msg, str) else "Timeout to LLM")
                self._fallback_generate(mode, keywords, on_token, on_done)
                debug_log.add("LLM: fallback generation complete")

    def _build_messages(self, mode: str, keywords: str) -> list:
        prompt_key = "llm.system_prompts" if self.humor_enabled else "llm.system_prompts_neutral"
        system_prompt = tr(f"{prompt_key}.{mode}")
        if not isinstance(system_prompt, str) or system_prompt.startswith(prompt_key):
            system_prompt = SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["standup"])

        # Verbosity modifier: controls answer depth and detail level
        v = self.verbosity
        verb_key = f"llm.verbosity.{v}"
        verb_prompt = tr(verb_key)
        if isinstance(verb_prompt, str) and not verb_prompt.startswith("llm.verbosity."):
            if v in (0, 1):
                system_prompt = verb_prompt
            else:
                system_prompt += verb_prompt
        else:
            if v == 0:
                system_prompt = (
                    "Answer with ONLY the bare minimum. One word or number if possible. "
                    "No explanation. No punctuation beyond what's needed. "
                    "Example: Q='What is 1+1?' A='2'. Q='How to count chars in SQL?' A='LEN(string)'."
                )
            elif v == 1:
                system_prompt = (
                    "Answer in the fewest words possible. No filler, no personality, "
                    "no 'you can use' or 'try this'. Just the direct answer. "
                    "Max 10 words. Example: Q='What is 1+1?' A='2'."
                )
            elif v == 2:
                system_prompt += (
                    " Answer in one short sentence. Just state the solution. Max 15 words."
                )
            elif v == 3:
                system_prompt += (
                    " Answer in 2-3 sentences. State the solution and briefly explain what it does."
                )
            elif v == 4:
                system_prompt += (
                    " Answer in a short paragraph. Solution, brief explanation, one example."
                )
            elif v == 5:
                system_prompt += (
                    " Give a balanced answer. Explain the solution, provide an example, "
                    "mention common gotchas. Keep it focused."
                )
            elif v == 6:
                system_prompt += (
                    " Give a thorough answer with examples, alternatives, and edge cases."
                )
            elif v == 7:
                system_prompt += (
                    " Give a detailed answer with multiple examples, comparisons, and practical advice. "
                    "Add some personality."
                )
            elif v == 8:
                system_prompt += (
                    " Give an extensive answer covering examples, alternatives, best practices, "
                    "common mistakes, and your Steve personality."
                )
            elif v == 9:
                system_prompt += (
                    " Give a comprehensive tutorial-style answer. Multiple approaches, examples, "
                    "edge cases, performance notes. Be expressive and opinionated as Steve."
                )
            else:
                system_prompt += (
                    " Go FULL documentation mode. Exhaustive answer like a blog post. "
                    "Multiple sections, lots of examples, comparisons, references, "
                    "best practices, anti-patterns, war stories. Maximum Steve personality — "
                    "rant, analogies, break the fourth wall, complain about dangling from the screen."
                )

        mode_name = tr(f"llm.mode_names.{mode}")
        if not isinstance(mode_name, str) or mode_name.startswith("llm.mode_names."):
            mode_name = mode.replace("_", " ")
        about = ""
        if keywords:
            about_suffix = tr("llm.about_suffix", keywords=keywords)
            about = about_suffix if isinstance(about_suffix, str) and not about_suffix.startswith("llm.about_suffix") else f" about: {keywords}"
        prompt_template_key = "llm.user_prompt" if self.humor_enabled else "llm.user_prompt_neutral"
        template = tr(prompt_template_key, mode=mode_name, about=about)
        if isinstance(template, str) and template != prompt_template_key:
            user_message = template
        else:
            if self.humor_enabled:
                user_message = f"Generate a {mode_name}{about}. Be funny and creative!"
            else:
                user_message = f"Generate a {mode_name}{about}. Keep it direct and professional."
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

    def _stream_from_api(
        self,
        mode: str,
        keywords: str,
        on_token: Optional[Callable[[str], None]],
        on_done: Optional[Callable[[], None]],
        on_error: Optional[Callable[[str], None]],
    ) -> None:
        """Stream response from an OpenAI-compatible chat completions endpoint."""
        with self._lock:
            api_key = self.api_key
            base_url = self.base_url
            model = self.model

        messages = self._build_messages(mode, keywords)
        debug_log.add(f"LLM HTTP POST: {base_url}/chat/completions")
        debug_log.add(f"LLM prompt: {json.dumps(messages, ensure_ascii=False)}")
        debug_log.add(
            f"LLM payload: model={model}, stream=True, temperature=0.9, "
            f"messages={len(messages)}"
        )

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        # Cap tokens based on verbosity
        v_tokens = {0: 20, 1: 30, 2: 50, 3: 80, 4: 120, 5: 240,
                     6: 300, 7: 400, 8: 500, 9: 700, 10: 1000}
        max_tokens = v_tokens.get(self.verbosity, 200)
        debug_log.add(f"LLM max_tokens resolved: {max_tokens}")

        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
            "max_tokens": max_tokens,
            "temperature": 0.9,
        }

        start = time.time()
        response = requests.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=payload,
            stream=True,
            timeout=30,
        )
        debug_log.add(f"LLM response status: {response.status_code}")
        response.raise_for_status()

        truncation_marker_added = False
        for line in response.iter_lines():
            if not line:
                continue
            decoded = line.decode("utf-8")
            if not decoded.startswith("data: "):
                continue
            data = decoded[6:]
            if data.strip() == "[DONE]":
                debug_log.add("LLM stream: [DONE]")
                break
            preview = data.strip()
            if len(preview) > 200:
                preview = preview[:200] + "..."
            debug_log.add(f"LLM stream: {preview}")
            try:
                chunk = json.loads(data)
                choices = chunk.get("choices", [])
                if choices:
                    delta = choices[0].get("delta", {})
                    content = delta.get("content", "")
                    if content and on_token:
                        on_token(content)
                    finish_reason = choices[0].get("finish_reason")
                    if finish_reason == "length" and on_token and not truncation_marker_added:
                        on_token("...")
                        truncation_marker_added = True
                        debug_log.add("LLM stream: finish_reason=length, appended ellipsis")
            except json.JSONDecodeError:
                debug_log.add("LLM stream: JSON decode error")
                continue

        if on_done:
            on_done()
        debug_log.add(f"LLM request finished in {time.time() - start:.2f}s")

    def _fallback_generate(
        self,
        mode: str,
        keywords: str,
        on_token: Optional[Callable[[str], None]],
        on_done: Optional[Callable[[], None]],
    ) -> None:
        """Generate text using local generators, delivering all at once."""
        generator = GENERATORS.get(mode, GENERATORS["standup"])
        text = generator(keywords)

        if on_token:
            on_token(text)

        if on_done:
            on_done()
