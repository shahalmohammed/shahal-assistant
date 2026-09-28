"""API tests with a fake brain, so no Ollama, microphone or speakers are needed."""

from fastapi.testclient import TestClient

from shahal.config import load_settings
from shahal.core import Assistant
from shahal.events import EventBus
from shahal.server import create_app


class FakeBrain:
    def __init__(self):
        self.cleared = False

    def ask(self, text):
        return f"You said {text}"

    def reset(self):
        self.cleared = True


def make_client():
    settings = load_settings()
    bus = EventBus()
    brain = FakeBrain()
    assistant = Assistant(settings, bus, brain, speaker=None)
    return TestClient(create_app(assistant, bus)), brain


def test_status_and_dashboard():
    client, _ = make_client()
    with client:
        status = client.get("/api/status").json()
        assert status["wake_phrase"] == "hey shahal"
        assert status["name"] == "Shahal"
        assert status["state"] == "idle"
        assert "<html" in client.get("/").text


def test_ask_streams_events_over_websocket():
    client, _ = make_client()
    with client, client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "status"
        resp = client.post("/api/ask", json={"text": "hello", "speak": False})
        assert resp.json() == {"reply": "You said hello"}

        seen = [ws.receive_json() for _ in range(4)]
        transcripts = [(e["role"], e["text"]) for e in seen if e["type"] == "transcript"]
        states = [e["value"] for e in seen if e["type"] == "state"]
        assert transcripts == [("user", "hello"), ("assistant", "You said hello")]
        assert states == ["thinking", "idle"]


def test_reset_and_validation():
    client, brain = make_client()
    with client:
        assert client.post("/api/reset").json() == {"ok": True}
        assert brain.cleared
        assert client.post("/api/ask", json={"text": ""}).status_code == 422
        assert any(t["name"] == "set_timer" for t in client.get("/api/tools").json())
