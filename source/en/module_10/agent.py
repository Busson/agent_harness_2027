"""Module 10: the agent that goes into production.

This is version C of module 9 (store attendant with the delivery skill and the
deadline rule inside the tool), now with three things production requires:
- a session saved outside the process (session_manager), so the harness does not store state;
- per-request limits (turns and tokens), so a loop that does not stop does not turn into a high bill;
- the cost of each invocation, calculated from token usage.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "module_9" / "subagents"))

from strands import Agent  # noqa: E402
from strands.vended_plugins.skills import AgentSkills  # noqa: E402

from common.models import build_model  # noqa: E402
from data import Backend  # noqa: E402
from tools import create_tools  # noqa: E402
from versions import SKILLS_FOLDER, SUPPORT_LOOP_PROMPT  # noqa: E402

# Prices per million tokens. EXAMPLE VALUES: replace them with those from your provider's pricing table.
INPUT_PRICE = float(os.environ.get("INPUT_PRICE_USD_PER_MILLION", "1.00"))
OUTPUT_PRICE = float(os.environ.get("OUTPUT_PRICE_USD_PER_MILLION", "4.00"))

# Per-request limits. Checked before each turn: the loop stops with
# stop_reason "limit_turns" or "limit_total_tokens", without raising an exception.
LIMITS = {"turns": int(os.environ.get("TURN_LIMIT", "8")),
           "total_tokens": int(os.environ.get("TOKEN_LIMIT", "30000"))}


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return input_tokens / 1e6 * INPUT_PRICE + output_tokens / 1e6 * OUTPUT_PRICE


def usage_mode(outcome) -> dict:
    """Tokens and cost of an invocation (including nested calls from the same request)."""
    u = outcome.invocation_context.usage
    user_input, output_data = u.get("inputTokens", 0), u.get("outputTokens", 0)
    return {"calls": u.get("turns_taken", 0), "input_tokens": user_input, "output_tokens": output_data,
            "cost_usd": round(cost_usd(user_input, output_data), 6), "stop_reason": outcome.stop_reason}


def create_agent(backend: Backend | None = None, session_manager=None, extra_tools=(),
                 trace_attributes: dict | None = None) -> Agent:
    tools = create_tools(backend or Backend(), order_shows_forecast=False)
    return Agent(
        name="support",
        model=build_model(max_tokens=2048),
        system_prompt=SUPPORT_LOOP_PROMPT,
        tools=[*tools, *extra_tools],
        plugins=[AgentSkills(skills=str(SKILLS_FOLDER))],
        session_manager=session_manager,
        trace_attributes=trace_attributes or {},
        callback_handler=None,
    )
