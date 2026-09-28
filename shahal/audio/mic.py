"""Microphone input: one shared 16 kHz mono stream, plus silence-based recording."""

from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np

SAMPLE_RATE = 16000
CHUNK = 1280  # 80 ms, the frame size openWakeWord expects
CHUNK_SECONDS = CHUNK / SAMPLE_RATE


def rms(chunk: np.ndarray) -> float:
    return float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))


class Microphone:
    def __init__(self) -> None:
        import sounddevice as sd

        self.sd = sd
        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK
        )
        self.speech_threshold = 300.0

    def start(self) -> None:
        if not self.stream.active:
            self.stream.start()

    def stop(self) -> None:
        if self.stream.active:
            self.stream.stop()

    def read(self) -> np.ndarray:
        data, _overflowed = self.stream.read(CHUNK)
        return data[:, 0].copy()

    def calibrate(self, seconds: float = 1.0) -> float:
        """Measure room noise so we know what counts as speech."""
        self.start()
        levels = [rms(self.read()) for _ in range(max(1, int(seconds / CHUNK_SECONDS)))]
        self.stop()
        noise = float(np.median(levels))
        self.speech_threshold = max(noise * 3.0, 300.0)
        return noise

    def beep(self, freq: float = 880.0, duration: float = 0.15) -> None:
        t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
        tone = 0.25 * np.sin(2 * np.pi * freq * t) * np.hanning(t.size)
        self.sd.play(tone.astype(np.float32), SAMPLE_RATE)
        self.sd.wait()

    def next_utterance(
        self,
        stop: threading.Event,
        max_seconds: float,
        silence_seconds: float,
        wait_seconds: float | None = None,
        preroll_chunks: int = 4,
    ) -> np.ndarray | None:
        """Wait for speech, record until the speaker pauses, return int16 audio.

        Returns None if nobody spoke within wait_seconds (None = wait forever) or stop is set.
        """
        self.start()
        preroll: deque = deque(maxlen=preroll_chunks)  # keeps the first syllable ("hey")
        frames: list[np.ndarray] = []
        started, silent = False, 0.0
        begin = time.time()
        while not stop.is_set():
            chunk = self.read()
            loud = rms(chunk) > self.speech_threshold
            if not started:
                preroll.append(chunk)
                if loud:
                    started = True
                    frames = list(preroll)
                elif wait_seconds is not None and time.time() - begin > wait_seconds:
                    return None
                continue
            frames.append(chunk)
            silent = 0.0 if loud else silent + CHUNK_SECONDS
            if silent >= silence_seconds or len(frames) * CHUNK_SECONDS >= max_seconds:
                break
        if not started or stop.is_set():
            return None
        return np.concatenate(frames)
