"""Countdown timers. The assistant watches timer_manager and announces due timers."""

from __future__ import annotations

import threading
import time

from .registry import tool


class TimerManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._timers: list[tuple[float, str]] = []

    def add(self, seconds: float, label: str) -> None:
        with self._lock:
            self._timers.append((time.time() + seconds, label))

    def pop_due(self) -> list[str]:
        now = time.time()
        with self._lock:
            due = [label for t, label in self._timers if t <= now]
            self._timers = [(t, label) for t, label in self._timers if t > now]
        return due

    def pending(self) -> list[dict]:
        now = time.time()
        with self._lock:
            return [
                {"label": label, "seconds_left": max(0, int(t - now))}
                for t, label in sorted(self._timers)
            ]


timer_manager = TimerManager()


@tool(
    "Set a countdown timer that announces itself when done.",
    {
        "minutes": {"type": "number"},
        "seconds": {"type": "number"},
        "label": {"type": "string", "description": "what the timer is for, e.g. tea"},
    },
)
def set_timer(minutes: float = 0, seconds: float = 0, label: str = "timer") -> str:
    try:
        total = float(minutes or 0) * 60 + float(seconds or 0)
    except (TypeError, ValueError):
        return "That timer length didn't make sense."
    if total <= 0:
        return "The timer needs a length."
    label = str(label or "timer")
    timer_manager.add(total, label)
    return f"Timer '{label}' set for {int(total // 60)} min {int(total % 60)} sec."


@tool("List the timers that are still running.")
def list_timers() -> str:
    pending = timer_manager.pending()
    if not pending:
        return "No timers running."
    return "; ".join(
        f"{t['label']}: {t['seconds_left'] // 60} min {t['seconds_left'] % 60} sec left"
        for t in pending
    )
