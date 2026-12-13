"""智能体支持的三个版本。

A：编排器 + 作为工具调用的运输专家子智能体
   （文章推荐的中间步骤）。
B：单循环。专家提示词改为 delivery-and-shipping skill，
   由 AgentSkills 插件按需加载，数据调用改为主智能体的工具。
C：与 B 相同，在工具内部完成修正：consult_order 不再返回原始预计时间，
   因此时效信息的唯一来源是运输信息。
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

SUPPORT_PROMPT_A = """你是在线商店的支持智能体。请用简洁的几句话以中文回答。
使用 consult_order 查询状态、商品和付款信息。
对于任何有关配送、时效、延误、运费金额或重新安排配送的问题，
请询问 shipping_specialist，并根据它提供的信息回答。"""

SPECIALIST_PROMPT = (SKILLS_FOLDER / "delivery-and-shipping" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]

SUPPORT_LOOP_PROMPT = """你是在线商店的支持智能体。请用简洁的几句话以中文回答。
回答前先制定简短计划，并根据结果返回情况进行复核。
你可以在同一轮中调用多个工具。当问题符合可用 skill 的描述时，
请先加载该 skill 再回答。"""

# 模型工厂：接收角色（“支持”或“专家”），并返回一个 Model。
ModelFactory = Callable[[str], object]


def _count_calls(agent: Agent, counter: dict) -> None:
    """统计模型调用次数，并保存智能体，以便之后汇总 token 和延迟。

    在版本 A 中会计入两个智能体：编排器和专家。如果只查看主智能体的结果，
    子智能体的成本会被隐藏。"""

    def on_model_call(_event: BeforeModelCallEvent) -> None:
        counter["model_calls"] = counter.get("model_calls", 0) + 1

    agent.hooks.add_callback(BeforeModelCallEvent, on_model_call)
    counter.setdefault("agents", []).append(agent)


def cost(counter: dict) -> dict:
    """汇总一次执行中所有智能体的模型 token 和延迟。

    使用 event_loop_metrics.accumulated_usage 和 accumulated_metrics，它们会根据每次模型调用的
    “metadata”事件进行累积。"""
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
                description="运输专家：当前配送时效、延误、运费金额和重新安排配送。",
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
