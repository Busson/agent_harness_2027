"""模块 1：最小可用智能体，在终端中进行对话。

Strands 中的智能体由模型、系统提示词和工具组成，它们通过一个循环连接起来：模型请求工具，SDK 执行工具，结果返回给模型，直到模型在不再请求其他工具的情况下作出回答。

智能体会保留两次提问之间的对话（agent.messages），
因此可以继续提问。

请在 source/zh 文件夹中运行：
    python -m module_1.minimal_agent

测试问题：
    距离 2027 年 1 月 15 日还有多少天？
    这一天是星期几，还剩多少个完整周？
    4.200 的 15% 乘以 12 是多少？
"""

import ast
import operator
from datetime import date

from strands import Agent, tool
from strands.vended_tools import http_request

from common.models import build_model, model_label

DAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


@tool
def days_until(date_iso: str) -> int:
    """计算从今天到某个日期还有多少天。如果日期已过去，则返回负数。

    Args:
        date_iso: 格式为 YYYY-MM-DD 的日期，例如 2027-01-15。
    """
    return (date.fromisoformat(date_iso) - date.today()).days


@tool
def day_of_week(date_iso: str) -> str:
    """说明某个日期是星期几。

    Args:
        date_iso: 格式为 YYYY-MM-DD 的日期，例如 2027-01-15。
    """
    return DAYS[date.fromisoformat(date_iso).weekday()]


_OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _evaluate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
        left_side, right_side = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right_side) > 100:
            raise ValueError("不接受大于 100 的指数")
        return _OPERATIONS[type(node.op)](left_side, right_side)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATIONS:
        return _OPERATIONS[type(node.op)](_evaluate(node.operand))
    raise ValueError("只能使用数字、括号和 + - * / // % **")


@tool
def calculate(expression: str) -> float:
    """计算算术表达式。请使用此工具，而不是直接心算。

    支持数字、括号和运算符 + - * / // % **。
    不支持变量或函数。请使用英文句点作为小数分隔符。

    Args:
        expression: 要计算的表达式，例如 (4200 * 0.15) * 12。
    """
    return _evaluate(ast.parse(expression, mode="eval").body)


agent = Agent(
    model=build_model(),
    system_prompt=(
        "你是一个直接简洁的助手。请使用简体中文回答，最多三句话。"
        "对于日期和计算，请使用工具，而不是直接心算。"
    ),
    tools=[days_until, day_of_week, calculate, http_request],
)


def converse() -> None:
    print(f"模型：{model_label()}")
    print("请随意提问。输入 'exit' 结束。\n")
    while True:
        try:
            question = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"退出", "exit", "quit"}:
            break
        if not question:
            continue

        # 智能体的标准输出会以流式方式打印回答，并在模型请求每个工具时打印一行
        # “Tool #N: 名称”。
        outcome = agent(question)
        used = list(outcome.metrics.tool_metrics)
        print(f"\n  [停止原因：{outcome.stop_reason} | 当前使用的工具：{', '.join(used) or '无'}]\n")


if __name__ == "__main__":
    converse()
