"""模块 4，模式 5：A2A，服务器端。

假设部署历史属于另一个团队，该团队维护自己的智能体。通过 Agent-to-Agent 协议，
该团队将智能体发布为 HTTP 服务，并提供一个卡片（agent card），其中包含名称、描述和技能。
使用方看不到提示词、模型或工具：只需发送消息并接收响应。

请在 source/zh 文件夹中于终端运行，并保持终端打开：
    python -m module_4.a2a_server
卡片位于 http://127.0.0.1:9000/.well-known/agent-card.json
"""

import logging

from strands import Agent
from strands.multiagent.a2a import A2AServer

from common.models import build_model
from module_4.incident import SPECIALISTS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_analyst(_context: str | None = None) -> Agent:
    """为每个 A2A 对话（上下文）创建一个新的分析师。"""
    prompt, tools = SPECIALISTS["change_analyst"]
    return Agent(
        name="change_analyst",
        description="分析商店近期的部署和配置变更，并指出哪些变更与某个症状相吻合。",
        model=build_model(),
        system_prompt=prompt,
        tools=tools,
        callback_handler=None,
    )


if __name__ == "__main__":
    # agent_factory 为每个上下文创建一个智能体：不同客户的对话不会混在一起。
    host_server = A2AServer(agent_factory=create_analyst, host="127.0.0.1", port=9000)
    host_server.serve()
