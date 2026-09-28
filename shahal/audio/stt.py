"""Speech to text with faster-whisper (runs locally on the CPU)."""

from __future__ import annotations

import numpy as np


class SpeechToText:
    def __init__(self, model_name: str) -> None:
        from faster_whisper import WhisperModel

        self.model = WhisperModel(model_name, device="cpu", compute_type="int8")
        self.language = "en" if model_name.endswith(".en") else None

    def transcribe(self, audio: np.ndarray, prompt: str | None = None) -> str:
        """audio: int16 mono at 16 kHz. prompt biases spelling, e.g. 'Hey Shahal.'"""
        samples = audio.astype(np.float32) / 32768.0
        segments, _ = self.model.transcribe(
            samples,
            beam_size=1,
            vad_filter=True,
            language=self.language,
            initial_prompt=prompt,
        )
        return " ".join(s.text for s in segments).strip()
