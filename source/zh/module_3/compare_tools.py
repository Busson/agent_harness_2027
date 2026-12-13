"""模块 3：使用两种方式编写工具来回答同一个问题。

“差”：每个 API endpoint 一个包装器，只有一行描述、技术 id、原始且完整的返回值，以及没有说明该怎么做的错误。这是最常见的起步方式。

“好”：即 internal_base.py 中的工具，按照“为智能体编写工具”的标准编写。

此脚本比较正确率、模型调用次数、token 数量和耗时。

请在 source/zh 文件夹中运行：
    python -m module_3.compare_tools
"""

import re

from strands import Agent, tool

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.internal_base import CLIENTS, ORDERS, search_clients, search_orders

QUESTION = "考虑订单日期，2026 年 11 月交付了多少个订单？这些订单的总金额是多少？"
CORRECT_ANSWER = (38, 110836.0)


# --- 较差的版本：每个 endpoint 一个包装器 -------------------------------------------------


@tool
def list_customers() -> list:
    """列出客户。"""
    return list(CLIENTS.values())


@tool
def get_customer(customer_id: str) -> dict:
    """获取客户。"""
    return CLIENTS[customer_id]  # 原始 KeyError，没有说明该怎么做


@tool
def list_orders(customer_id: str) -> list:
    """列出客户的订单。"""
    return [p for p in ORDERS if p["client_id"] == customer_id]


@tool
def get_order(order_id: str) -> dict:
    """获取订单。"""
    return next(p for p in ORDERS if p["id"] == order_id)


BAD = [list_customers, get_customer, list_orders, get_order]
GOOD = [search_clients, search_orders]


def succeeded(text: str) -> bool:
    """检查回答是否以任意格式包含正确的数量和金额。"""
    quantity, value = CORRECT_ANSWER
    digits = re.sub(r"[^\d]", "", text)
    return str(quantity) in text and f"{value:.0f}" in digits


def run(label: str, tools: list):
    agent = Agent(
        model=build_model(),
        tools=tools,
        system_prompt="你要使用工具回答有关商店订单的问题。请用简体中文回答。",
        callback_handler=ShowSteps(input_limit=120),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print(f"\n  正确: {'是' if succeeded(str(outcome)) else '否'}")
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("较差", BAD), run("较好", GOOD)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
