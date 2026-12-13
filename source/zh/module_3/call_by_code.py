"""模块 3：通过代码调用工具（programmatic tool calling）。

没有它，每次追踪都会调用一次工具，每个结果都会进入上下文。
下面的问题需要查询 43 个订单的详细事件。
有了它，模型会编写一个 Python 脚本来调用工具、进行筛选，并只打印重要内容：只有脚本打印的内容才会返回上下文。

programmatic_tool_caller 来自 Strands harness，也可用于 SDK 中的 Agent。代码
在 Monty 中运行，这是一个没有磁盘、网络或进程的 Python 解释器：它只能访问智能体自身的工具。

从 source/zh 文件夹运行：
    python -m module_3.call_by_code
"""

import re

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.internal_base import search_orders
from module_3.servers import SERVERS

QUESTION = (
    "请考虑在 2026 年 10 月完成配送的订单。根据承运商的事件记录，从发货到交付的平均用时是多少天？请列出耗时最长的订单。"
)
# 直接根据数据核对：43 个订单，平均 5,19 天，其中五个订单并列为 8 天。
CORRECT_AVERAGES = ("5,19", "5,2")
MOST_DELAYED = {"P1010", "P1015", "P1017", "P1112", "P1132"}


def verify(text: str) -> str:
    average = "是" if any(m in text.replace(".", ",") for m in CORRECT_AVERAGES) else "否"
    cited = set(re.findall(r"P\d{4}", text))
    return f"平均值正确：{average} | 耗时最长订单：{len(cited & MOST_DELAYED)} / {len(MOST_DELAYED)}"


def run(label: str, with_code: bool):
    carrier = MCPClient.load_servers({"carrier": SERVERS["carrier"]})
    tools = [search_orders, *carrier]
    if with_code:
        tools.append(make_programmatic_tool_caller())
    agent = Agent(
        model=build_model(),
        tools=tools,
        system_prompt="你使用工具回答有关商店订单的问题。请用简体中文回答。",
        callback_handler=ShowSteps(input_limit=400),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print(f"\n  核验：{verify(str(outcome))}")
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("每次追踪调用一次", False), run("通过代码调用", True)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
