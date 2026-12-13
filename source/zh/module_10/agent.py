"""模块 10：走向生产的智能体。

这是模块 9 的 C 版本（带有交付 skill 和工具内期限规则的店铺客服），现在增加了生产环境所需的三项功能：
- 保存在进程外部的会话（session_manager），这样 harness 就不必保存状态；
- 每次请求的限制（轮次和 token），避免不会停止的智能体循环造成高额费用；
- 根据 token 使用量计算每次调用的成本。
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

# 每百万 token 的价格。示例值：请替换为提供商价格表中的价格。
INPUT_PRICE = float(os.environ.get("INPUT_PRICE_USD_PER_MILLION", "1.00"))
OUTPUT_PRICE = float(os.environ.get("OUTPUT_PRICE_USD_PER_MILLION", "4.00"))

# 每次请求的限制。在每一轮之前检查：智能体循环会以
# stop_reason "limit_turns" 或 "limit_total_tokens" 停止，不会抛出异常。
LIMITS = {"turns": int(os.environ.get("TURN_LIMIT", "8")),
           "total_tokens": int(os.environ.get("TOKEN_LIMIT", "30000"))}


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    return input_tokens / 1e6 * INPUT_PRICE + output_tokens / 1e6 * OUTPUT_PRICE


def usage_mode(outcome) -> dict:
    """一次调用的 token 和成本（包括同一请求中的嵌套调用）。"""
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
