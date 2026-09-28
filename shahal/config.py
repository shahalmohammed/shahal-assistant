"""All settings in one place. Override any of them in a .env file (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env(key: str, default: str) -> str:
    return os.environ.get(f"ASSISTANT_{key}", default)


@dataclass(frozen=True)
class Settings:
    # identity
    assistant_name: str
    user_name: str
    # wake word
    wake_phrase: str
    wake_backend: str          # "auto" | "whisper" | "openwakeword"
    wake_model_path: Path      # trained openWakeWord model, used when present
    wake_threshold: float
    # brain
    ollama_host: str
    ollama_model: str
    max_history: int
    # ears and voice
    whisper_model: str
    voice: str
    voice_rate: int
    silence_seconds: float
    max_record_seconds: float
    # dashboard / API
    host: str
    port: int

    @property
    def wake_name(self) -> str:
        """The name part of the wake phrase: "hey shahal" -> "shahal"."""
        return self.wake_phrase.split()[-1]


def load_settings() -> Settings:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    wake_phrase = _env("WAKE_PHRASE", "hey shahal").strip().lower()
    model_path = Path(_env("WAKE_MODEL_PATH", "models/hey_shahal.onnx"))
    if not model_path.is_absolute():
        model_path = ROOT / model_path

    return Settings(
        assistant_name=_env("NAME", wake_phrase.split()[-1].title()),
        user_name=_env("USER_NAME", "sir"),
        wake_phrase=wake_phrase,
        wake_backend=_env("WAKE_BACKEND", "auto").lower(),
        wake_model_path=model_path,
        wake_threshold=float(_env("WAKE_THRESHOLD", "0.5")),
        ollama_host=_env("OLLAMA_HOST", "http://localhost:11434").rstrip("/"),
        ollama_model=_env("MODEL", "llama3.2:3b"),
        max_history=int(_env("MAX_HISTORY", "20")),
        whisper_model=_env("WHISPER_MODEL", "base.en"),
        voice=_env("VOICE", ""),
        voice_rate=int(_env("VOICE_RATE", "180")),
        silence_seconds=float(_env("SILENCE_SECONDS", "1.2")),
        max_record_seconds=float(_env("MAX_RECORD_SECONDS", "12")),
        host=_env("HOST", "127.0.0.1"),
        port=int(_env("PORT", "8000")),
    )
