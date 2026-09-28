from shahal.tools import registry, timer_manager
from shahal.tools.registry import ToolRegistry


def test_all_tools_registered():
    names = {t["name"] for t in registry.describe()}
    assert {"get_time", "open_app", "open_website", "web_search", "play_on_youtube",
            "set_timer", "list_timers", "system_status", "lock_computer"} <= names


def test_run_accepts_json_string_and_drops_unknown_args():
    reg = ToolRegistry()

    @reg.tool("add", {"a": {"type": "number"}, "b": {"type": "number"}})
    def add(a=0, b=0):
        return a + b

    assert reg.run("add", '{"a": 2, "b": 3, "junk": 1}') == "5"
    assert reg.run("add", "not json") == "0"
    assert reg.run("missing", {}) == "Unknown tool missing."


def test_tool_errors_are_reported_not_raised():
    reg = ToolRegistry()

    @reg.tool("boom")
    def boom():
        raise ValueError("nope")

    assert reg.run("boom", {}) == "Tool boom failed: nope"


def test_timers():
    timer_manager.pop_due()
    assert "set for 1 min 30 sec" in registry.run("set_timer", {"minutes": 1.5, "label": "tea"})
    assert "tea" in registry.run("list_timers", {})
    assert registry.run("set_timer", {}) == "The timer needs a length."
    timer_manager.add(-1, "eggs")
    assert timer_manager.pop_due() == ["eggs"]
