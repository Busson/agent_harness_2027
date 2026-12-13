"""模块 3：并发或顺序的工具执行器。

当模型在同一个回答中请求多个工具时，执行器会决定如何运行它们。
Agent 的默认执行器是 ConcurrentToolExecutor，会同时运行所有工具。SequentialToolExecutor
则会按照请求顺序逐个运行：当一个工具依赖前一个工具产生的结果，或者另一端的系统无法承受并行时，请使用它。

下面的每次报价都需要 2 秒。脚本使用两个执行器提出相同的问题。

在 source/zh 文件夹中运行：
    python -m module_3.task_executors
"""

import asyncio
from typing import Literal

from strands import Agent, tool
from strands.tools.executors import ConcurrentToolExecutor, SequentialToolExecutor

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps

PRICES = {"Fast": 42.9, "Economy": 27.5, "Express": 68.0}
QUESTION = "请为寄往 Bahia 的 3 kg 包裹，向三家承运商询价，并说明哪家最便宜。"


@tool
async def quote_freight(carrier: Literal["Fast", "Economy", "Express"], uf_destination: str, weight_kg: float) -> dict:
    """向合作承运商询价。每次询价都会查询其系统，并需要一定时间。

    Args:
        carrier: 要查询的承运商。
        uf_destination: 目的州的缩写，例如 "BA"。
        weight_kg: 包裹重量，单位为千克。
    """
    await asyncio.sleep(2)
    return {"carrier": carrier, "price": round(PRICES[carrier] + 3.1 * weight_kg, 2)}


def main() -> None:
    measures = []
    for label, executor in [("并发", ConcurrentToolExecutor()), ("顺序", SequentialToolExecutor())]:
        agent = Agent(
            model=build_model(), tools=[quote_freight], tool_executor=executor, callback_handler=ShowSteps()
        )
        print(f"\n=== {label}")
        with Stopwatch() as elapsed_time:
            outcome = agent(QUESTION)
        print()
        measures.append(take_measurement(label, outcome, elapsed_time.seconds))
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
