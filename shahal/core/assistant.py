"""The orchestrator: wake word -> listen -> think -> speak, plus timers and text input."""

from __future__ import annotations

import threading
import time
from typing import Callable

from ..brain import Brain
from ..config import Settings
from ..events import EventBus
from ..tools import timer_manager

EXIT_PHRASES = {"goodbye", "good bye", "go to sleep", "shut down", "exit", "quit"}


def is_exit(text: str) -> bool:
    return text.lower().strip(" .!?,") in EXIT_PHRASES


class Assistant:
    def __init__(self, settings: Settings, bus: EventBus, brain: Brain, speaker=None) -> None:
        self.settings = settings
        self.bus = bus
        self.brain = brain
        self.speaker = speaker          # None = text only (no speech output)
        self.state = "idle"             # idle | listening | thinking | speaking
        self.voice_active = False
        self.wake_backend: str | None = None
        self.on_exit: Callable[[], None] | None = None
        self._lock = threading.RLock()  # one conversation turn at a time
        self._stop = threading.Event()

    # ---------------------------------------------------------------- text in
    def handle_text(self, text: str, speak: bool = True) -> str:
        text = text.strip()
        if not text:
            return ""
        with self._lock:
            self.bus.publish("transcript", role="user", text=text)
            self._set_state("thinking")
            try:
                reply = self.brain.ask(text)
            finally:
                self._set_state("idle")
            self.respond(reply, speak=speak)
        return reply

    def respond(self, text: str, speak: bool = True) -> None:
        with self._lock:
            self.bus.publish("transcript", role="assistant", text=text)
            if speak and self.speaker:
                self._set_state("speaking")
                try:
                    self.speaker.say(text)
                finally:
                    self._set_state("idle")

    # ---------------------------------------------------------------- lifecycle
    def start_background(self, voice: bool = True) -> None:
        threading.Thread(target=self._timer_loop, name="timers", daemon=True).start()
        if voice:
            threading.Thread(target=self.run_voice_loop, name="voice", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def shutdown(self) -> None:
        self.stop()
        if self.on_exit:
            self.on_exit()

    # ---------------------------------------------------------------- loops
    def _timer_loop(self) -> None:
        while not self._stop.is_set():
            for label in timer_manager.pop_due():
                self.respond(f"{self.settings.user_name}, your {label} is done.")
            time.sleep(0.5)

    def run_voice_loop(self) -> None:
        from ..audio.mic import Microphone
        from ..audio.stt import SpeechToText
        from ..audio.wakeword import create_wake_detector

        s = self.settings
        try:
            self._log("Starting microphone...")
            mic = Microphone()
            self._log(f"Loading speech recognition ({s.whisper_model}), first run downloads it...")
            stt = SpeechToText(s.whisper_model)
            wake = create_wake_detector(s, mic, stt)
            self.wake_backend = wake.name
            self._log("Calibrating to room noise, stay quiet for a second...")
            mic.calibrate()
        except Exception as e:
            self._log(f"Voice disabled: {e}")
            return

        self.voice_active = True
        self._log(f'Say "{s.wake_phrase.title()}" to wake me (detector: {wake.name}).')
        self.respond(f"{s.assistant_name} online. How can I help, {s.user_name}?")
        prompt = f"{s.assistant_name}."

        while not self._stop.is_set():
            result = wake.wait(self._stop)
            if result is None:
                break
            with self._lock:
                command = result.command
                if not command:
                    mic.beep()
                    self._set_state("listening")
                    audio = mic.next_utterance(
                        self._stop, s.max_record_seconds, s.silence_seconds, wait_seconds=5.0
                    )
                    mic.stop()
                    self._set_state("idle")
                    command = stt.transcribe(audio, prompt=prompt) if audio is not None else ""
                if not command:
                    self.respond("I didn't catch that.")
                    continue
                if is_exit(command):
                    self.bus.publish("transcript", role="user", text=command)
                    self.respond(f"Goodbye, {s.user_name}.")
                    self.shutdown()
                    break
                self.handle_text(command)
        self.voice_active = False

    # ---------------------------------------------------------------- helpers
    def _set_state(self, value: str) -> None:
        self.state = value
        self.bus.publish("state", value=value)

    def _log(self, message: str) -> None:
        self.bus.publish("log", message=message)
