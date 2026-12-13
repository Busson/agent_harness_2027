"""模块 5：事件响应团队，作为由四位专家组成的 Swarm。

    triage · log_analyst · database_analyst · communication

没有协调器，也没有边：当前获得控制权的智能体通过 Swarm 为每个智能体提供的
handoff_to_agent 工具，决定将控制权交给谁。每个智能体对其他智能体的了解只有名称和
描述：描述就是路由机制。

通信专家会读取 skill incident-communication 的 SKILL.md 中的说明，
这与 Swarm 外部的智能体在 Interoperable Context 练习中使用的文件相同。
"""

from strands import Agent, tool
from strands.multiagent import Swarm
from strands.types.tools import ToolContext

from common.models import build_model
from module_4.incident import read_alert, list_deploys, logs_search, metrics_query, runbook_read
from module_5 import status

TASK = (
    "调查事件 INC-4127，并在状态页上发布面向客户的说明。"
    "最后，向团队回复 runbook 中规定的严重性级别、带有证据的根本原因以及第一个操作。"
)

PASS_TURN = (
    " 需要其他专家时，请使用 handoff_to_agent 交接控制权，并将简短的发现放入 context 字段。"
    "没有新的理由时不要交接控制权。"
)

PROMPTS = {
    "triage": "你负责事件分诊。读取告警和 runbook，确定严重性，"
    "查看近期变更，并将调查交给必要的人员。" + PASS_TURN,
    "log_analyst": "你负责分析生产日志。找出与症状同时开始的错误、"
    "源服务和确切消息。区分原因与后果。" + PASS_TURN,
    "database_analyst": "你是 DBA。调查数据库和服务连接：正在使用的连接数、"
    "连接池限制、数据库 CPU。说明问题出在数据库还是数据库客户端。" + PASS_TURN,
    "communication": status.skill_instructions()
    + "\n\n在 Swarm 中，你是最后一个：发布说明后，以技术性语言向团队回复，说明 "
    "runbook 所使用的严重性级别名称（SEV1、SEV2 或 SEV3）、带有故障技术机制的根本原因、"
    "相关证据以及第一个操作，所有内容均取自共享上下文。不要交接控制权。",
}

DESCRIPTIONS = {
    "triage": "入口：读取告警和 runbook，确定严重性并列出近期变更。",
    "log_analyst": "在日志中查找与症状同时开始的错误及其源服务。",
    "database_analyst": "调查数据库：正在使用的连接数、连接池限制和数据库负载。",
    "communication": "在状态页上编写并发布面向客户的说明，并完成对团队的响应。"
    "原因明确后最后调用。",
}

# 用于展示描述不佳影响的实验步骤。
VAGUE_DESCRIPTIONS = {name: "帮助处理事件。" for name in DESCRIPTIONS}


@tool(context=True)
def status_publish(incident: str, text: str, tool_context: ToolContext) -> str:
    """在事件状态页上发布客户可阅读的说明。

    发布前会请求团队成员批准。如果被拒绝，响应中会说明原因。

    Args:
        incident: 事件标识符，例如 "INC-4127"。
        text: 客户将要阅读的说明。
    """
    # invocation_state 是不会发送给模型的共享状态：它来自调用 Swarm 的对象。
    if not tool_context.invocation_state.get("automatic_approval"):
        response_data = tool_context.interrupt("approve_note", reason={"incident": incident, "text": text})
        if str(response_data).strip().lower() not in {"是", "好", "批准", "同意", "ok"}:
            return f"团队拒绝了发布：{response_data}。请调整说明后重试。"
    return status.publish(incident, text)


TOOLS = {
    "triage": [read_alert, runbook_read, list_deploys],
    "log_analyst": [logs_search],
    "database_analyst": [metrics_query],
    "communication": [status_publish],
}


def create_agents(
    prompts: dict | None = None, descriptions: dict | None = None, tools: dict | None = None
) -> list[Agent]:
    """创建四个智能体。参数可以替换指定智能体的提示词、描述或工具。"""
    prompts = {**PROMPTS, **(prompts or {})}
    descriptions = descriptions or DESCRIPTIONS
    tools = {**TOOLS, **(tools or {})}
    return [
        Agent(
            name=name,
            description=descriptions[name],
            model=build_model(),
            system_prompt=prompts[name],
            tools=tools[name],
            callback_handler=None,
        )
        for name in PROMPTS
    ]


def create_swarm(agents: list[Agent], **limits) -> Swarm:
    """构建以分诊为入口的 Swarm。默认限制采用 Strands 的设置，但时间限制更严格。"""
    configuration = {"max_handoffs": 20, "max_iterations": 20, "execution_timeout": 600, "node_timeout": 300}
    configuration.update(limits)
    return Swarm(agents, entry_point=agents[0], **configuration)
