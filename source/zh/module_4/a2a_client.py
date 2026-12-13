"""模块 4，模式 5：A2A，客户端。

agents_as_tools.py 中的智能体协调器，做出一处替换：变更分析师现在是远程智能体，
来自 a2a_server.py。A2AAgent 读取远程智能体卡片，并通过协议与其通信；在这里，它会成为协调器的工具。

在 source/zh 文件夹中运行，并在另一个终端中启动服务器：
    python -m module_4.a2a_client
"""

import asyncio

from strands import Agent, tool
from strands.agent import A2AAgent

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from common.steps import ShowSteps
from module_4.agents_as_tools import COORDINATOR, create_specialist
from module_4.incident import TASK, accuracy, read_alert, runbook_read

remote = A2AAgent(endpoint="http://127.0.0.1:9000")


@tool
async def change_analyst(question: str) -> str:
    """通过 A2A 向变更分析师提问，该分析师属于另一个团队。它了解最近的部署和配置变更，并指出哪些变更与该症状相符。

    Args:
        question: 要调查的内容，包括症状开始的时间。
    """
    outcome = await remote.invoke_async(question)
    return str(outcome)


def main() -> None:
    card = asyncio.run(remote.get_agent_card())  # 卡片说明远程智能体是谁，以及它负责什么
    print(f"远程智能体：{card.name}：{card.description}\n")
    coordinator = Agent(
        model=build_model(),
        system_prompt=COORDINATOR,
        tools=[
            read_alert,
            runbook_read,
            create_specialist("log_analyst").as_tool(),
            create_specialist("metrics_analyst").as_tool(),
            change_analyst,
        ],
        callback_handler=ShowSteps(show_time=True),
    )
    with Stopwatch() as elapsed_time:
        outcome = coordinator(TASK)
    print(f"\n\n正确：{accuracy(str(outcome))}")
    # 远程智能体的 token 不计入统计：它运行在服务器上，而服务器属于另一个团队。
    print(take_measurement("协调器 + A2A", outcome, elapsed_time.seconds).line())


if __name__ == "__main__":
    main()
