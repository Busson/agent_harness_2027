"""Module 6: the on-call assistant used in all examples in the module.

It is a single agent, with the observability tools for incident INC-4127 from Module 4.
Each example connects a different piece to it: session, context management, limits, or memory.
"""

from pathlib import Path

from strands import Agent

from common.models import build_model
from module_4.incident import (
    accuracy,
    read_alert,
    list_deploys,
    logs_search,
    metrics_query,
    runbook_read,
)

FOLDER = Path(__file__).resolve().parent
OUTPUT = FOLDER / "output_data"

PROMPT = (
    "You are the on-call assistant for an online store. Help the on-call person investigate "
    "incidents using the observability tools. Respond in English, get straight to the point, "
    "citing times, versions, and messages that support each conclusion."
)

TOOLS = [read_alert, runbook_read, logs_search, metrics_query, list_deploys]

TASK = (
    "Investigate incident INC-4127. State the severity according to the runbook, the root cause with the evidence "
    "(times, versions, messages), and the first recommended action."
)


def create_assistant(tools=None, prompt: str = PROMPT, **extras) -> Agent:
    """The on-call assistant. `extras` is passed directly to Agent (session_manager, plugins...)."""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="on_call_assistant",
        agent_id="on_call_assistant",
        model=build_model(),
        system_prompt=prompt,
        tools=TOOLS if tools is None else tools,
        **extras,
    )


__all__ = ["TOOLS", "PROMPT", "OUTPUT", "TASK", "accuracy", "create_assistant"]
