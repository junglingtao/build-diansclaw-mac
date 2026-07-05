"""Startup helpers for the DiansClaw gateway.

These helpers split bootstrap concerns out of ``__main__.py``:

- :func:`configure_logging` replaces loguru's default ``DEBUG`` sink with one
  we control so info-level chatter doesn't drown out the curated startup
  output.
- :func:`load_runtime_config` ensures config files exist on disk and prompts
  the user for any required keys that have not been set yet.
- :func:`ensure_exec_tool_python_venv` prepares the bundled Windows venv used
  by the ``exec`` tool (idempotent — safe to call on every launch).
- :func:`sync_optional_skills` copies the bundled optional skills
  skills into the user's workspace ``skills/`` directory on first run, so
  they appear as workspace-managed (editable, toggleable) skills.
- :func:`diansclaw_url` / :func:`open_diansclaw_browser` resolve and open the
  DiansClaw web UI in the user's default browser once the gateway is ready.
"""

from DiansClaw.startup.browser import diansclaw_url, open_diansclaw_browser
from DiansClaw.startup.banner import print_diansclaw_startup_art
from DiansClaw.startup.config import (
    load_runtime_config,
    missing_gateway_config_keys,
)
from DiansClaw.startup.logs import configure_logging
from DiansClaw.startup.python_env import ensure_exec_tool_python_venv
from DiansClaw.startup.skills import sync_optional_skills

__all__ = [
    "configure_logging",
    "ensure_exec_tool_python_venv",
    "load_runtime_config",
    "missing_gateway_config_keys",
    "diansclaw_url",
    "open_diansclaw_browser",
    "print_diansclaw_startup_art",
    "sync_optional_skills",
]
