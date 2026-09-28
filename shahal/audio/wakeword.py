"""Wake word detection for "Hey Shahal".

There is no ready-made "Hey Shahal" model anywhere, so two detectors are offered:

* WhisperWakeDetector (default, works immediately): whenever someone speaks, the
  short clip is transcribed with Whisper and checked for "hey shahal". It also lets
  you say everything in one breath: "Hey Shahal, open notepad".
* OpenWakeWordDetector (optional, lighter on CPU): uses a model you train for free
  with openWakeWord's Colab notebook and save as models/hey_shahal.onnx.

With ASSISTANT_WAKE_BACKEND=auto (default) the trained model is used if it exists.
"""

from __future__ import annotations

import difflib
import re
import threading
from dataclasses import dataclass
from typing import Protocol

# Words people say before the name ("hey shahal", "ok shahal", "hi shahal").
PREFIXES = {"hey", "hi", "hay", "hei", "heh", "he", "a", "ok", "okay", "yo", "hello"}
WORD_RE = re.compile(r"[A-Za-z]+")


@dataclass
class WakeResult:
    command: str = ""  # anything said right after the wake phrase


class WakeDetector(Protocol):
    name: str

    def wait(self, stop: threading.Event) -> WakeResult | None: ...


# ------------------------------------------------------------------ matching
def _ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def match_wake_phrase(text: str, name: str, min_ratio: float = 0.75) -> tuple[bool, str]:
    """Does `text` contain "<prefix> <name>"? Returns (matched, rest_of_sentence).

    Fuzzy, because Whisper may write Shahal as "Sahal", "Shaal" or "Sha hal".
    A prefix word ("hey") is required so ordinary words like "shall" don't wake it.
    """
    name = name.lower()
    words = list(WORD_RE.finditer(text))
    lowered = [w.group().lower() for w in words]

    for i in range(len(words)):
        for span in (1, 2):  # "shahal" or split in two: "sha hal"
            if i + span > len(words):
                break
            candidate = "".join(lowered[i : i + span])
            has_prefix = i > 0 and lowered[i - 1] in PREFIXES
            glued = any(  # "heyshahal"
                candidate.startswith(p)
                and len(candidate) > len(p) + 2
                and _ratio(candidate[len(p):], name) >= min_ratio
                for p in ("hey", "hi")
            )
            if glued or (has_prefix and _ratio(candidate, name) >= min_ratio):
                rest = text[words[i + span - 1].end():].strip(" ,.!?;:-")
                return True, rest
    return False, ""


# ------------------------------------------------------------------ detectors
class WhisperWakeDetector:
    name = "whisper"

    def __init__(self, mic, stt, wake_name: str) -> None:
        self.mic = mic
        self.stt = stt
        self.wake_name = wake_name
        self.prompt = f"Hey {wake_name.title()}."

    def wait(self, stop: threading.Event) -> WakeResult | None:
        while not stop.is_set():
            audio = self.mic.next_utterance(stop, max_seconds=6.0, silence_seconds=0.6)
            if audio is None:
                continue
            if len(audio) < 0.3 * 16000:  # clicks and coughs
                continue
            text = self.stt.transcribe(audio, prompt=self.prompt)
            matched, rest = match_wake_phrase(text, self.wake_name)
            if matched:
                self.mic.stop()
                return WakeResult(command=rest)
        self.mic.stop()
        return None


class OpenWakeWordDetector:
    name = "openwakeword"

    def __init__(self, mic, model_path, threshold: float) -> None:
        import openwakeword
        from openwakeword.model import Model

        try:  # makes sure the shared feature models are downloaded
            openwakeword.utils.download_models(["hey_jarvis"])
        except Exception:
            pass
        self.mic = mic
        self.threshold = threshold
        self.model = Model(wakeword_models=[str(model_path)], inference_framework="onnx")

    def wait(self, stop: threading.Event) -> WakeResult | None:
        self.mic.start()
        self.model.reset()
        while not stop.is_set():
            scores = self.model.predict(self.mic.read())
            if scores and max(scores.values()) >= self.threshold:
                self.mic.stop()
                self.model.reset()
                return WakeResult()
        self.mic.stop()
        return None


def create_wake_detector(settings, mic, stt) -> WakeDetector:
    backend = settings.wake_backend
    if backend == "auto":
        backend = "openwakeword" if settings.wake_model_path.exists() else "whisper"
    if backend == "openwakeword":
        return OpenWakeWordDetector(mic, settings.wake_model_path, settings.wake_threshold)
    return WhisperWakeDetector(mic, stt, settings.wake_name)
