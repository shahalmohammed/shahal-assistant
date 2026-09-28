"""Tool registry: decorate a function with @tool(...) and the brain can call it."""

from __future__ import annotations

import inspect
import json
from typing import Any, Callable


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, dict[str, Any]] = {}

    def tool(
        self,
        description: str,
        params: dict | None = None,
        required: list[str] | None = None,
        name: str | None = None,
    ) -> Callable:
        def decorator(fn: Callable) -> Callable:
            tool_name = name or fn.__name__
            self._tools[tool_name] = {
                "fn": fn,
                "schema": {
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "description": description,
                        "parameters": {
                            "type": "object",
                            "properties": params or {},
                            "required": required or [],
                        },
                    },
                },
            }
            return fn

        return decorator

    def schemas(self) -> list[dict]:
        return [t["schema"] for t in self._tools.values()]

    def describe(self) -> list[dict]:
        return [
            {"name": n, "description": t["schema"]["function"]["description"]}
            for n, t in self._tools.items()
        ]

    def run(self, name: str, args: Any) -> str:
        entry = self._tools.get(name)
        if entry is None:
            return f"Unknown tool {name}."
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except json.JSONDecodeError:
                args = {}
        if not isinstance(args, dict):
            args = {}
        # Drop arguments the function doesn't accept, so a chatty model can't crash a tool.
        params = inspect.signature(entry["fn"]).parameters
        if not any(p.kind is p.VAR_KEYWORD for p in params.values()):
            args = {k: v for k, v in args.items() if k in params}
        try:
            return str(entry["fn"](**args))
        except Exception as e:
            return f"Tool {name} failed: {e}"


registry = ToolRegistry()
tool = registry.tool
