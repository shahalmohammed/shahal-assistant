"""Everything the assistant can *do*. Add a module here and import it below to register it."""

from .registry import registry, tool
from . import system, web, timers  # noqa: F401  (importing a module registers its tools)
from .timers import timer_manager

__all__ = ["registry", "tool", "timer_manager"]
