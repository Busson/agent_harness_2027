"""模块 4，模式 1：智能体作为工具。

协调器接收任务，并决定要调用哪些专家、调用顺序以及调用次数。每个专家都是一个完整的 Agent，拥有自己的提示词和工具，并通过 as_tool() 封装：对协调器而言，它只是另一个工具。

调用路径没有预先写死：由协调器模型选择。

请从 source/zh 文件夹运行：
    python -m module_4.agents_as_tools
"""

from strands import Agent

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from common.steps import ShowSteps
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read

COORDINATOR = """你负责协调一家网上商店的事故响应。
阅读告警和 runbook，咨询所需的专家，并以以下内容结束：
严重性、附有证据的根本原因，以及建议采取的第一项行动。请简明扼要。"""


def create_specialist(name: str) -> Agent:
    prompt, tools = SPECIALISTS[name]
    return Agent(
        name=name,
        # 描述是协调器用来决定何时调用该专家的内容。
        description=prompt.split(".")[0] + ".",
        model=build_model(),
        system_prompt=prompt,
        tools=tools,
        callback_handler=None,
    )


def create_coordinator() -> Agent:
    specialists = [create_specialist(name).as_tool() for name in SPECIALISTS]
    return Agent(
        model=build_model(),
        system_prompt=COORDINATOR,
        tools=[read_alert, runbook_read, *specialists],
        callback_handler=ShowSteps(show_time=True),
    )


def resolve():
    """运行该模式并返回（响应文本、测量结果）。"""
    coordinator = create_coordinator()
    with Stopwatch() as elapsed_time:
        outcome = coordinator(TASK)
    return str(outcome), take_measurement("智能体作为工具", outcome, elapsed_time.seconds)


if __name__ == "__main__":
    text, measurement = resolve()
    print(f"\n\n正确率：{accuracy(text)}")
    print(measurement.line())
