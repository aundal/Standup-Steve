"""
Internationalization (i18n) module for Standup Steve.

Loads JSON language files from the ``lang/`` directory.  Each file is named
``<code>.json`` (e.g. ``en.json``, ``da.json``) and contains a flat or
nested dict of translation keys.

Usage::

    from app.i18n import tr, set_language, available_languages

    set_language("da")
    print(tr("settings.title"))          # "Standup Steve - Indstillinger"
    print(tr("generators.yesterday"))    # returns a list
"""

import json
import os
import sys
from typing import Any

_strings: dict[str, Any] = {}
_current_lang: str = "en"


def _lang_dir() -> str:
    """Return the directory containing language JSON files."""
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "app", "lang")
    return os.path.join(os.path.dirname(__file__), "lang")


def available_languages() -> list[tuple[str, str]]:
    """Return sorted list of (code, display_name) for every language file found.

    The display name is read from the ``"_language_name"`` key inside each
    JSON file (e.g. ``"English"``, ``"Dansk"``).  Falls back to the file
    code if the key is missing.
    """
    langs: list[tuple[str, str]] = []
    lang_path = _lang_dir()
    if not os.path.isdir(lang_path):
        return [("en", "English")]
    for fname in sorted(os.listdir(lang_path)):
        if not fname.endswith(".json"):
            continue
        code = fname[:-5]
        try:
            with open(os.path.join(lang_path, fname), "r", encoding="utf-8") as f:
                data = json.load(f)
            name = data.get("_language_name", code)
        except Exception:
            name = code
        langs.append((code, name))
    return langs if langs else [("en", "English")]


def set_language(code: str) -> None:
    """Load the language file for *code* (e.g. ``"en"``, ``"da"``)."""
    global _strings, _current_lang
    path = os.path.join(_lang_dir(), f"{code}.json")
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        _strings = json.load(f)
    _current_lang = code


def current_language() -> str:
    """Return the currently active language code."""
    return _current_lang


def tr(key: str, **kwargs: Any) -> Any:
    """Look up a translation key using dot-notation.

    Supports nested keys (``"settings.title"``) and optional ``str.format``
    kwargs for interpolation.  Returns the raw value — a ``str``, ``list``,
    or ``dict`` depending on the JSON structure.

    If the key is not found the dotted key itself is returned so missing
    translations are immediately visible in the UI.
    """
    parts = key.split(".")
    node: Any = _strings
    for p in parts:
        if isinstance(node, dict):
            node = node.get(p)
        else:
            return key  # missing
        if node is None:
            return key
    if isinstance(node, str) and kwargs:
        return node.format(**kwargs)
    return node


# Load English by default on import
set_language("en")
