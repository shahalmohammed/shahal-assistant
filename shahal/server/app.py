"""FastAPI layer: a REST API and a live dashboard on top of the assistant.

GET  /              dashboard (open in your browser, or on your phone on the same Wi-Fi)
GET  /api/status    current state, model, wake word, timers
GET  /api/tools     what the assistant can do
POST /api/ask       {"text": "...", "speak": true} -> {"reply": "..."}
POST /api/reset     forget the conversation
WS   /ws            live stream of events (state, transcripts, tool calls)
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..core import Assistant
from ..events import EventBus
from ..tools import registry, timer_manager

STATIC = Path(__file__).parent / "static"


class AskRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    speak: bool = True


class AskResponse(BaseModel):
    reply: str


def create_app(assistant: Assistant, bus: EventBus) -> FastAPI:
    s = assistant.settings

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        bus.bind_loop(asyncio.get_running_loop())
        yield

    app = FastAPI(title=f"{s.assistant_name} assistant", lifespan=lifespan)

    def status() -> dict:
        return {
            "name": s.assistant_name,
            "user": s.user_name,
            "state": assistant.state,
            "model": s.ollama_model,
            "wake_phrase": s.wake_phrase,
            "wake_backend": assistant.wake_backend,
            "voice_active": assistant.voice_active,
            "timers": timer_manager.pending(),
        }

    @app.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/status")
    def get_status() -> dict:
        return status()

    @app.get("/api/tools")
    def get_tools() -> list[dict]:
        return registry.describe()

    # Plain `def` (not async): FastAPI runs it in a worker thread, so a slow
    # model never blocks the dashboard's live updates.
    @app.post("/api/ask", response_model=AskResponse)
    def ask(req: AskRequest) -> AskResponse:
        return AskResponse(reply=assistant.handle_text(req.text, speak=req.speak))

    @app.post("/api/reset")
    def reset() -> dict:
        assistant.brain.reset()
        return {"ok": True}

    @app.websocket("/ws")
    async def events(ws: WebSocket) -> None:
        await ws.accept()
        queue = bus.subscribe()
        try:
            await ws.send_json({"type": "status", **status()})
            while True:
                await ws.send_json(await queue.get())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            bus.unsubscribe(queue)

    return app
