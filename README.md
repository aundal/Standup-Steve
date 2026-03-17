# Standup Steve

A transparent desktop overlay app featuring a cartoon developer hanging from the right edge of your screen. Steve generates agile/scrum-themed humor, answers questions via LLM, and lives in your system tray.

<p align="right">
  <img src="app/steve.png" />
</p>

---

## Download

Grab the latest **StandupSteve.exe** from the [Releases](../../releases) page — no Python installation required. Just run the EXE and Steve appears on your screen.

---

## Features

### Character & Overlay
- **Transparent always-on-top overlay** — Steve clings to the right edge of your screen with full click-through transparency
- **Custom sprite** with 5 expressions: idle, blink, thinking (2 frames), and mad
- **Blinking animation** — 100ms blink every 10 seconds while idle
- **Thinking animation** — alternates between two think frames every 500ms
- **Vertical drag** — drag Steve up or down along the screen edge
- **Auto-hide** — Steve rotates behind the screen edge after an idle timeout, slides back on hover
- **System tray icon** — Steve lives next to your clock; double-click to toggle visibility
- **Debug log window** — open from tray menu to see LLM request activity

### Speech Bubbles
- **Hover-to-input** — hovering Steve shows the input bubble immediately
- **Click Steve to hide input** — clicking the character again dismisses the input
- **Speech-bubble input** — styled as a speech bubble, not a plain text box
- **Typewriter response** — answers appear character-by-character with configurable speed
- **Markdown rendering** — responses interpret Markdown (bold, lists, code)
- **Scrollable overflow** — if the response overflows, scroll with the mouse wheel
- **Thinking quotes** — 30 rotating idle quotes while waiting for LLM ("Let me think...", "Hmm...", etc.)
- **Click Steve to dismiss** input or response

### LLM Integration
- **OpenAI-compatible API** — works with OpenAI, Google Gemini, local models, etc.
- **Streaming responses** — real-time token streaming with cross-thread signal bridge
- **Automatic retry** — retries once on timeout before showing an error
- **Error expression** — Steve shows his mad face on LLM errors
- **Fallback generators** — built-in joke generators when no API key is configured

### Text-to-Speech (TTS)
- **Gemini TTS support** — uses `.../models/{model}:generateContent` with audio responses
- **Google Cloud TTS support** — uses `https://texttospeech.googleapis.com/v1beta1/text:synthesize`
- **Configurable voice** — language code, voice name, model, rate, pitch, encoding

### Settings (right-click → Settings)
- **LLM Configuration** — API key, base URL, model name
- **Verbosity slider (0–10)** — controls response length from terse (`LEN(string)`) to detailed documentation
- **Playful tone** — toggle humorous prompts on/off for the LLM
- **Text-to-Speech** — enable TTS and configure Google voice settings
- **Typing speed** — 1–50 characters per second
- **Character scale** — 50–200%
- **Idle timeout** — 1–60 seconds before auto-hide
- **Hide angle** — 5–90° rotation when hidden
- **Start with Windows** — adds Steve to Windows startup (uses EXE path when compiled)
- **Language selector** — load translations from `app/lang/*.json`
- All settings persisted via `QSettings` (Windows registry)

---

## Quick Start (from source)

### Requirements

| Dependency | Version  |
|------------|----------|
| Python     | >= 3.10  |
| PyQt6      | >= 6.5   |
| requests   | >= 2.28  |

### Install & Run

```bash
cd Standup-Steve
pip install -r requirements.txt
python main.py
```

### Interaction

| Action              | How                                              |
|---------------------|--------------------------------------------------|
| Show input          | Hover over Steve                                 |
| Ask Steve           | Type keywords → press Enter                      |
| Hide input/response | Click on Steve                                   |
| Dismiss bubble      | Click outside / press Escape                     |
| Auto-hide input     | If empty and not hovered for 10 seconds          |
| Open settings       | Right-click Steve → Settings                     |
| Hide/Show Steve     | Double-click system tray icon                    |
| Open debug log      | Tray icon → Debug log...                         |
| Close the app       | Right-click Steve → Close, or tray → Quit        |

Auto-open the debug log on startup: run with `--debug-log`.

---

## Building the EXE

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "StandupSteve" ^
  --add-data "app\steve.png;app" ^
  --add-data "app\steve-blink.png;app" ^
  --add-data "app\steve-think.png;app" ^
  --add-data "app\steve-think-2.png;app" ^
  --add-data "app\steve-mad.png;app" ^
  --add-data "app\lang\*.json;app\lang" ^
  main.py
```

The output is `dist/StandupSteve.exe` — a single-file executable with all assets bundled.

---

## Project Structure

```
Standup-Steve/
  main.py                Entry point + system tray icon
  requirements.txt       Dependencies (PyQt6, requests)
  app/
    __init__.py
    overlay.py           Main transparent overlay + state machine
    character.py         Sprite rendering + expressions + animations
    bubbles.py           Option/Input/Response speech bubbles
    settings.py          Settings dialog + Windows startup registry
    llm_client.py        OpenAI-compatible streaming client
    generators.py        Built-in fallback joke generators
    steve.png            Main character sprite
    steve-blink.png      Blink expression
    steve-think.png      Thinking expression (frame 1)
    steve-think-2.png    Thinking expression (frame 2)
    steve-mad.png        Error/angry expression
    lang/
      en.json            English strings
      da.json            Danish strings
  tests/
    test_generators.py   Generator unit tests
    test_llm_client.py   LLM client unit tests
    test_i18n.py         i18n unit tests
  dist/
    StandupSteve.exe     Compiled release executable
```

---

## Configuration Details

### Verbosity Levels (0–10)

The verbosity slider controls how detailed Steve's answers are:

| Level | Style                              | Example (What is 1+1?)              |
|-------|------------------------------------|--------------------------------------|
| 0     | Bare answer only                   | `2`                                  |
| 1     | One-liner                          | `1+1 is 2.`                         |
| 2–3   | Brief explanation                  | Short context + answer               |
| 4–5   | Standard answer with examples      | Explanation + code example           |
| 6–8   | Detailed with personality          | Full explanation, Steve's character   |
| 9–10  | Full Steve personality + rambling  | Long narrative, jokes, tangents      |

### LLM Providers

Steve works with any OpenAI-compatible API:

| Provider       | Base URL                                                     | Model Example              |
|----------------|--------------------------------------------------------------|----------------------------|
| OpenAI         | `https://api.openai.com/v1`                                  | `gpt-4o-mini`              |
| Google Gemini  | `https://generativelanguage.googleapis.com/v1beta/openai`    | `gemini-2.0-flash`         |
| Local (Ollama) | `http://localhost:11434/v1`                                  | `llama3`                   |

---

## Running Tests

```bash
python -m pytest tests/ -v
```

---

## Architecture Notes

- **Dynamic `QRegion` mask** — transparent areas are truly click-through; mask updates whenever child widgets show/hide
- **Cross-thread signal bridge** — LLM streaming runs in daemon threads; `pyqtSignal` marshals tokens to the Qt event loop
- **Generation ID pattern** — prevents stale callbacks from previous requests from polluting new responses
- **Hit-tested bubbles** — OptionBubbles use inverse rotation transforms to check if clicks land on the actual painted body (not the oversized rotation container)
- **Window extends off-screen** — 100px extends past the right screen edge to allow room for the hide/show rotation animation

---

## License

MIT
