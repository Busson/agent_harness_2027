"""The three versions of the support agent.

A: orchestrator + shipping specialist subagent called as a tool
   (the intermediate step recommended by the article).
B: single loop. The specialist's prompt became the delivery-and-shipping skill,
   loaded on demand by the AgentSkills plugin, and the data calls became
   tools for the main agent.
C: same as B, with the fix made inside the tool: consult_order no
   longer returns the original estimate, so the only source for the delivery
   timeframe is shipping.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from strands import Agent
from strands.hooks import BeforeModelCallEvent
from strands.vended_plugins.skills import AgentSkills

from data import Backend
from tools import create_tools

SKILLS_FOLDER = Path(__file__).parent / "skills"

SUPPORT_PROMPT_A = """You are the support agent for an online store. Respond in English, in a few sentences.
Use consult_order for status, items, and payment.
For any question about delivery, timeframe, delay, shipping cost, or rescheduling,
ask shipping_specialist and respond based on what it says."""

SPECIALIST_PROMPT = (SKILLS_FOLDER / "delivery-and-shipping" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]

SUPPORT_LOOP_PROMPT = """You are the support agent for an online store. Respond in English, in a few sentences.
Before responding, make a short plan and review it as results arrive.
You can call several tools in the same turn. When the question matches the
description of an available skill, load the skill before responding."""

# Model factory: receives the role ("support" or "specialist") and returns a Model.
ModelFactory = Callable[[str], object]


def _count_calls(agent: Agent, counter: dict) -> None:
    """Counts model calls and stores the agent to add tokens and latency later.

    In version A, both agents are included: the orchestrator and the specialist.
    The subagent's cost is hidden if you look only at the main agent's result."""

    def on_model_call(_event: BeforeModelCallEvent) -> None:
        counter["model_calls"] = counter.get("model_calls", 0) + 1

    agent.hooks.add_callback(BeforeModelCallEvent, on_model_call)
    counter.setdefault("agents", []).append(agent)


def cost(counter: dict) -> dict:
    """Adds up model tokens and latency for all agents in an execution.

    Uses event_loop_metrics.accumulated_usage and accumulated_metrics, which Strands
    accumulates from the "metadata" event of each model call."""
    total = {"calls": counter.get("model_calls", 0), "user_input": 0, "output_data": 0, "latency_ms": 0}
    for agent in counter.get("agents", []):
        m = agent.event_loop_metrics
        total["user_input"] += m.accumulated_usage["inputTokens"]
        total["output_data"] += m.accumulated_usage["outputTokens"]
        total["latency_ms"] += m.accumulated_metrics["latencyMs"]
    return total


def version_a(backend: Backend, model: ModelFactory, counter: dict, plugins: tuple = ()) -> Agent:
    consult_order, consult_freight, reschedule_delivery = create_tools(backend)
    specialist = Agent(
        name="shipping_specialist",
        model=model("specialist"),
        system_prompt=SPECIALIST_PROMPT,
        tools=[consult_freight, reschedule_delivery],
        plugins=list(plugins),
        callback_handler=None,
    )
    _count_calls(specialist, counter)
    support = Agent(
        name="support",
        model=model("support"),
        system_prompt=SUPPORT_PROMPT_A,
        tools=[
            consult_order,
            specialist.as_tool(
                name="shipping_specialist",
                description="Shipping specialist: current delivery timeframe, delays, shipping cost, and rescheduling.",
            ),
        ],
        plugins=list(plugins),
        callback_handler=None,
    )
    _count_calls(support, counter)
    return support


def version_b(backend: Backend, model: ModelFactory, counter: dict, plugins: tuple = (), *,
             order_shows_forecast: bool = True) -> Agent:
    tools = create_tools(backend, order_shows_forecast=order_shows_forecast)
    support = Agent(
        name="support",
        model=model("support"),
        system_prompt=SUPPORT_LOOP_PROMPT,
        tools=list(tools),
        plugins=[AgentSkills(skills=str(SKILLS_FOLDER)), *plugins],
        callback_handler=None,
    )
    _count_calls(support, counter)
    return support


def version_c(backend: Backend, model: ModelFactory, counter: dict, plugins: tuple = ()) -> Agent:
    return version_b(backend, model, counter, plugins, order_shows_forecast=False)


VERSIONS = {"A": version_a, "B": version_b, "C": version_c}
