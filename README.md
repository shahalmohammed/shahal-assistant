# Shahal — a free, offline, JARVIS-style voice assistant

Say **"Hey Shahal"** and talk. Everything runs on your own PC: no API keys, no subscriptions, no cloud.

## The stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11 | Every good local speech/AI library is Python-first |
| Brain | Ollama + Llama 3.2 | Free local LLM with tool calling |
| Ears | faster-whisper | Accurate offline speech-to-text |
| Wake word | Whisper phrase-matching, or a trained openWakeWord model | "Hey Shahal" has no ready-made model (see below) |
| Voice | pyttsx3 | Uses your system voices, zero setup |
| API + dashboard | **FastAPI** + WebSocket | Control panel, live transcript, phone access, future apps |

**Why FastAPI sits on top instead of in the middle:** a voice assistant is a long-running loop (listen → think → speak), not a request/response web app. So the assistant core is plain Python running in background threads, and FastAPI is a thin layer over it. That keeps the core usable on its own (`--no-server`), while the API lets you add a dashboard, a phone remote, or a React/Tauri desktop app later without touching the core.

## Project structure

```
shahal-assistant/
├── run.py                   # python run.py
├── requirements.txt
├── .env.example             # copy to .env to change settings
├── models/                  # drop hey_shahal.onnx here if you train one
├── shahal/
│   ├── config.py            # all settings, loaded from .env
│   ├── events.py            # event bus: threads → terminal + dashboard
│   ├── main.py              # CLI flags, wires everything together
│   ├── core/
│   │   └── assistant.py     # orchestrator: wake → listen → think → speak, timers
│   ├── audio/
│   │   ├── mic.py           # microphone stream, calibration, recording
│   │   ├── stt.py           # speech to text (faster-whisper)
│   │   ├── tts.py           # text to speech (pyttsx3, own thread)
│   │   └── wakeword.py      # "Hey Shahal" detection
│   ├── brain/
│   │   ├── llm.py           # Ollama chat + tool-calling loop
│   │   └── prompts.py       # personality / system prompt
│   ├── tools/               # everything it can DO
│   │   ├── registry.py      # @tool decorator
│   │   ├── system.py        # time, apps, system status, lock PC
│   │   ├── web.py           # websites, Google, YouTube
│   │   └── timers.py
│   └── server/
│       ├── app.py           # FastAPI routes + WebSocket
│       └── static/index.html
└── tests/                   # pytest, runs without mic or Ollama
```

## Setup (Windows)

1. Install **Python 3.11** from python.org. During install, tick **"Add Python to PATH"**.
2. Install **Ollama** from ollama.com, then download the brain (about 2 GB, one time):
   ```
   ollama pull llama3.2:3b
   ```
3. Open Command Prompt in the project folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
4. Run it:
   ```
   python run.py
   ```
   Open **http://127.0.0.1:8000** for the dashboard. Stay quiet for a second while it calibrates, then say **"Hey Shahal"**.

The first launch downloads the speech model (about 150 MB).

## Ways to run it

| Command | What you get |
|---|---|
| `python run.py` | Voice + dashboard (default) |
| `python run.py --no-voice` | Dashboard only, type commands |
| `python run.py --no-server` | Voice only, no web server |
| `python run.py --cli` | Type in the terminal |
| `python run.py --mute` | Replies as text, no speech |
| `python run.py --host 0.0.0.0` | Open the dashboard from your phone on the same Wi-Fi |

## Talking to it

- **"Hey Shahal"** → beep → "open notepad"
- Or in one breath: **"Hey Shahal, play Arijit Singh on YouTube"**
- "Set a timer for 10 minutes for tea", "what timers are running?"
- "What's my battery at?", "lock the computer", "search for cricket scores"
- Follow-up questions work, because it remembers the conversation
- "Goodbye" shuts it down

## About the "Hey Shahal" wake word

No pre-trained "Hey Shahal" model exists, so there are two options.

**1. Whisper phrase-matching (default, works right away).** When you speak, the short clip is transcribed and checked for "hey shahal". It tolerates Whisper spellings like "Sahal" or "Shaal", and needs "hey/hi/ok" before the name, so words like "shall" don't wake it. The trade-off is that it transcribes anything said near the mic, so it uses more CPU than a dedicated model, and there is roughly half a second of delay.

**2. Train your own model (free, about 1 hour, lighter on CPU).**
1. Open the openWakeWord GitHub page and find the "Training New Models" section. It links a Google Colab notebook that trains from synthetic speech, so you don't need to record anything.
2. Enter `hey shahal` as the target phrase and run all cells.
3. Download the resulting `.onnx` file, rename it `hey_shahal.onnx`, and put it in `models/`.
4. Restart. With `ASSISTANT_WAKE_BACKEND=auto`, it switches over by itself.

If the trained model triggers too often or not enough, adjust `ASSISTANT_WAKE_THRESHOLD`.

## Adding a new ability

Create a file in `shahal/tools/`, for example `shahal/tools/music.py`:

```python
from .registry import tool

@tool("Pause or play media.", {"action": {"type": "string", "enum": ["play", "pause"]}}, ["action"])
def media(action: str = "play") -> str:
    import pyautogui
    pyautogui.press("playpause")
    return f"Media {action}."
```

Then add `music` to the import line in `shahal/tools/__init__.py`. The brain sees the new tool automatically.

## API

The dashboard uses the same API that you can call from anywhere. Interactive docs are at **http://127.0.0.1:8000/docs**.

```
POST /api/ask     {"text": "what time is it", "speak": true}
GET  /api/status
GET  /api/tools
POST /api/reset
WS   /ws          live events: state, transcript, tool
```

## Choosing a brain for your PC

| RAM | Model | `.env` |
|---|---|---|
| 8 GB | `llama3.2:3b` | `ASSISTANT_MODEL=llama3.2:3b` |
| 16 GB | `qwen2.5:7b` (smarter) | `ASSISTANT_MODEL=qwen2.5:7b` |
| 16 GB + NVIDIA GPU | `llama3.1:8b` | `ASSISTANT_MODEL=llama3.1:8b` |

Run `ollama pull <model>` first.

## Tests

```
pytest
```

The tests cover the wake-phrase matcher, the tools, and the API. They run without a microphone or Ollama.

## Troubleshooting

- **"Ollama isn't running"** → open the Ollama app, or run `ollama serve`.
- **Doesn't wake** → check the right mic is the default in Windows Sound settings. Say "Hey Shahal" clearly with a short pause after it. Check the terminal to see what it heard.
- **Wakes by accident** → train the openWakeWord model (above), which is much stricter.
- **Cuts you off** → raise `ASSISTANT_SILENCE_SECONDS` to 1.6.
- **pip install fails** → use Python 3.10–3.12, not 3.13.
- **Mac / Linux** → Linux needs `sudo apt install libportaudio2 espeak-ng` first; macOS will ask for microphone permission.
