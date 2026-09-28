"""Text to speech with your system's built-in voices (pyttsx3).

All speech happens on one dedicated thread, because the Windows speech engine
misbehaves when it is called from several threads.
"""

from __future__ import annotations

import platform
import queue
import threading


class Speaker:
    def __init__(self, voice_hint: str = "", rate: int = 180) -> None:
        self.voice_hint = voice_hint
        self.rate = rate
        self._queue: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._error: Exception | None = None
        threading.Thread(target=self._run, name="speaker", daemon=True).start()
        self._ready.wait(timeout=10)
        if self._error:
            raise RuntimeError(f"Text-to-speech unavailable: {self._error}")

    def say(self, text: str) -> None:
        """Speak and block until finished."""
        done = threading.Event()
        self._queue.put((text, done))
        done.wait()

    # ---------------------------------------------------------------- worker
    def _run(self) -> None:
        try:
            if platform.system() == "Windows":
                import comtypes

                comtypes.CoInitialize()
            import pyttsx3

            self._pyttsx3 = pyttsx3
            self._voice_id = self._pick_voice()
        except Exception as e:  # no speech engine installed, etc.
            self._error = e
            self._ready.set()
            return
        self._ready.set()

        while True:
            text, done = self._queue.get()
            try:
                engine = self._pyttsx3.init()
                engine.setProperty("rate", self.rate)
                if self._voice_id:
                    engine.setProperty("voice", self._voice_id)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
                del engine
            except Exception as e:
                print(f"   [voice error] {e}")
            finally:
                done.set()

    def _pick_voice(self) -> str | None:
        engine = self._pyttsx3.init()
        voices = engine.getProperty("voices") or []
        hints = [self.voice_hint] if self.voice_hint else ["daniel", "david", "george", "male"]
        for hint in hints:
            for v in voices:
                if hint.lower() in f"{v.name} {v.id}".lower():
                    return v.id
        return None
