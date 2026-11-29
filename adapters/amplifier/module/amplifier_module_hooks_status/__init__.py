"""Amplifier hook adapter for status.py.

A thin wrapper: all logic lives in `status hook json`, which prints
{"due", "reasons", "report", "instruction"}. Any failure means "nothing to say".
"""

__amplifier_module_type__ = "hook"

import asyncio
import json
import logging
import os
import subprocess
from typing import Any

from amplifier_core import HookResult

logger = logging.getLogger(__name__)


def run_status(command: list[str], event: str, cwd: str, timeout: float = 20) -> dict:
    try:
        p = subprocess.run([*command, "hook", "json", "--event", event, "-C", cwd],
                           input="", capture_output=True, text=True, timeout=timeout)
        data = json.loads(p.stdout or "{}")
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        logger.debug("hooks-status: %s", e)
        return {}


async def mount(coordinator, config: dict[str, Any] | None = None):
    config = config or {}
    if not config.get("enabled", True):
        return
    command = config.get("status_command") or ["status"]
    if isinstance(command, str):
        command = [command]
    cwd = config.get("project_dir") or os.getcwd()
    priority = int(config.get("priority", 90))

    async def on_prompt(event: str, data: dict[str, Any]) -> HookResult:
        r = await asyncio.to_thread(run_status, command, "turn", cwd)
        if r.get("due") and config.get("inject_on_prompt", True):
            return HookResult(
                action="inject_context",
                context_injection=f"{r['instruction']}\n```text\n{r['report']}\n```",
                context_injection_role="system",
                ephemeral=True,
            )
        return HookResult(action="continue")

    async def on_complete(event: str, data: dict[str, Any]) -> HookResult:
        r = await asyncio.to_thread(run_status, command, "stop", cwd)
        if r.get("due") and config.get("show_on_complete", True):
            return HookResult(action="continue", user_message=r["report"],
                              user_message_level="info", user_message_source="status")
        return HookResult(action="continue")

    coordinator.hooks.register(event="prompt:submit", handler=on_prompt,
                               priority=priority, name="hooks-status:prompt")
    coordinator.hooks.register(event="orchestrator:complete", handler=on_complete,
                               priority=priority, name="hooks-status:complete")
