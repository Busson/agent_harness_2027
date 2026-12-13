"""模块 6：所有模块示例中使用的值班助手。

这是一个智能体，配备模块 4 中事件 INC-4127 的可观测性工具。
每个示例都会为它启用不同的功能：会话、上下文管理、限制或记忆。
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
    "你是一个在线商店的值班助手。使用可观测性工具帮助值班人员调查事件。请用简体中文回答，"
    "直入主题，并引用支持每个结论的时间、版本和消息。"
)

TOOLS = [read_alert, runbook_read, logs_search, metrics_query, list_deploys]

TASK = (
    "调查事件 INC-4127。根据 runbook 说明严重性，给出带有证据（时间、版本、消息）的根本原因，"
    "以及建议采取的第一项措施。"
)


def create_assistant(tools=None, prompt: str = PROMPT, **extras) -> Agent:
    """值班助手。`extras` 会直接传递给 Agent（session_manager、plugins……）。"""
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
