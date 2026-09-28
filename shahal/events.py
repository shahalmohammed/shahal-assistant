"""A tiny event bus.

The assistant runs in background threads; the dashboard lives in FastAPI's async
event loop. Everything the assistant does (state changes, what you said, what it
replied, which tools it used) is published here, and the bus fans it out to the
terminal and to every connected dashboard over WebSocket.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Callable

Event = dict


class EventBus:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queues: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._listeners: list[Callable[[Event], None]] = []

    def add_listener(self, fn: Callable[[Event], None]) -> None:
        """Synchronous listener, called in the publishing thread (e.g. console printer)."""
        self._listeners.append(fn)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        with self._lock:
            self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        with self._lock:
            self._queues.discard(queue)

    def publish(self, type_: str, **data) -> Event:
        event = {"type": type_, "ts": time.time(), **data}
        for fn in list(self._listeners):
            try:
                fn(event)
            except Exception:
                pass
        loop = self._loop
        if loop is not None and not loop.is_closed():
            with self._lock:
                queues = list(self._queues)
            for queue in queues:
                loop.call_soon_threadsafe(_put_latest, queue, event)
        return event


def _put_latest(queue: asyncio.Queue, event: Event) -> None:
    if queue.full():  # a slow client drops its oldest event rather than blocking us
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
    queue.put_nowait(event)
