"""The brain: a local LLM served by Ollama, with tool calling."""

from __future__ import annotations

import re
import threading

import requests

from ..config import Settings
from ..events import EventBus
from ..tools import registry as default_registry
from ..tools.registry import ToolRegistry
from .prompts import system_prompt

MAX_TOOL_ROUNDS = 4


class Brain:
    def __init__(
        self,
        settings: Settings,
        tools: ToolRegistry = default_registry,
        bus: EventBus | None = None,
    ) -> None:
        self.settings = settings
        self.tools = tools
        self.bus = bus
        self.history: list[dict] = []
        self._lock = threading.Lock()

    # ---------------------------------------------------------------- public
    def ask(self, text: str) -> str:
        with self._lock:
            self.history.append({"role": "user", "content": text})
            try:
                return self._run()
            except requests.exceptions.ConnectionError:
                return "I can't reach my brain. Please make sure Ollama is running."
            except requests.exceptions.HTTPError as e:
                if e.response is not None and e.response.status_code == 404:
                    m = self.settings.ollama_model
                    return f"The model {m} isn't installed. Run ollama pull {m}."
                return f"My brain returned an error: {e}"
            except requests.exceptions.Timeout:
                return "That took too long to think about. Try a smaller model."
            finally:
                self._trim()

    def reset(self) -> None:
        with self._lock:
            self.history.clear()

    def check(self) -> tuple[bool, str]:
        """Startup health check: is Ollama running and is the model downloaded?"""
        model = self.settings.ollama_model
        try:
            resp = requests.get(f"{self.settings.ollama_host}/api/tags", timeout=3)
            resp.raise_for_status()
        except requests.RequestException:
            return False, "Ollama isn't running. Open the Ollama app (or run: ollama serve)."
        names = {m.get("name", "") for m in resp.json().get("models", [])}
        wanted = model if ":" in model else f"{model}:latest"
        if wanted not in names:
            return False, f"Model {model} not found. Run: ollama pull {model}"
        return True, f"Brain ready: {model}"

    # ---------------------------------------------------------------- internals
    def _run(self) -> str:
        for _ in range(MAX_TOOL_ROUNDS):
            msg = self._chat()
            self.history.append(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                return clean_for_speech(msg.get("content", "")) or "Done."
            for call in calls:
                fn = call.get("function", {})
                name, args = fn.get("name", ""), fn.get("arguments", {})
                result = self.tools.run(name, args)
                if self.bus:
                    self.bus.publish("tool", name=name, args=args, result=result)
                self.history.append({"role": "tool", "content": result, "tool_name": name})
        return "Sorry, I got a bit tangled up there."

    def _chat(self) -> dict:
        resp = requests.post(
            f"{self.settings.ollama_host}/api/chat",
            json={
                "model": self.settings.ollama_model,
                "messages": [{"role": "system", "content": system_prompt(self.settings)}]
                + self.history,
                "tools": self.tools.schemas(),
                "stream": False,
            },
            timeout=180,
        )
        resp.raise_for_status()
        return resp.json()["message"]

    def _trim(self) -> None:
        while len(self.history) > self.settings.max_history:
            self.history.pop(0)
            while self.history and self.history[0].get("role") != "user":
                self.history.pop(0)


def clean_for_speech(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)  # reasoning models
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*#`_>\[\]]", "", text)
    return re.sub(r"\s+", " ", text).strip()
