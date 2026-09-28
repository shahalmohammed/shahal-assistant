"""Entry point: python run.py  (or  python -m shahal)"""

from __future__ import annotations

import argparse

from .brain import Brain
from .config import load_settings
from .core import Assistant, is_exit
from .events import EventBus


def console_printer(assistant_name: str, show_user: bool = True):
    def printer(event: dict) -> None:
        kind = event["type"]
        if kind == "transcript":
            if event["role"] == "user" and show_user:
                print(f"You: {event['text']}")
            elif event["role"] == "assistant":
                print(f"{assistant_name}: {event['text']}")
        elif kind == "tool":
            print(f"   [tool] {event['name']}({event['args']}) -> {event['result']}")
        elif kind == "state" and event["value"] in ("listening", "thinking"):
            print(f"   ...{event['value']}")
        elif kind == "log":
            print(event["message"])

    return printer


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline voice assistant")
    parser.add_argument("--cli", action="store_true", help="type commands in the terminal")
    parser.add_argument("--no-voice", action="store_true", help="dashboard only, no microphone")
    parser.add_argument("--no-server", action="store_true", help="voice only, no dashboard")
    parser.add_argument("--mute", action="store_true", help="don't speak replies")
    parser.add_argument("--host", help="dashboard host (use 0.0.0.0 to open it from your phone)")
    parser.add_argument("--port", type=int, help="dashboard port")
    args = parser.parse_args()

    settings = load_settings()
    bus = EventBus()
    bus.add_listener(console_printer(settings.assistant_name, show_user=not args.cli))

    brain = Brain(settings, bus=bus)
    ok, message = brain.check()
    print(("OK  " if ok else "!!  ") + message)

    speaker = None
    if not args.mute:
        try:
            from .audio.tts import Speaker

            speaker = Speaker(settings.voice, settings.voice_rate)
        except Exception as e:
            print(f"!!  {e} (replies will be text only)")

    assistant = Assistant(settings, bus, brain, speaker)

    # ---- terminal chat
    if args.cli:
        assistant.start_background(voice=False)
        print("Type a command (or 'exit').")
        while True:
            try:
                text = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if is_exit(text):
                assistant.respond(f"Goodbye, {settings.user_name}.")
                break
            assistant.handle_text(text)
        return

    # ---- voice only
    if args.no_server:
        assistant.start_background(voice=False)
        try:
            assistant.run_voice_loop()
        except KeyboardInterrupt:
            print("\nShutting down.")
        return

    # ---- voice + dashboard (default)
    import uvicorn

    from .server import create_app

    host = args.host or settings.host
    port = args.port or settings.port
    server = uvicorn.Server(
        uvicorn.Config(create_app(assistant, bus), host=host, port=port, log_level="warning")
    )
    assistant.on_exit = lambda: setattr(server, "should_exit", True)
    assistant.start_background(voice=not args.no_voice)
    shown_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"Dashboard: http://{shown_host}:{port}   (Ctrl+C to quit)")
    server.run()
    assistant.stop()


if __name__ == "__main__":
    main()
