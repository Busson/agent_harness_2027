"""Module 1: the smallest useful agent, chatting in the terminal.

An agent in Strands is a model, a system prompt, and tools,
connected by a loop: the model requests a tool, the SDK executes it, the result
returns to the model, until it responds without requesting anything else.

The agent retains the conversation between one question and the next (agent.messages),
so you can ask follow-up questions.

Run from the source/en folder:
    python -m module_1.minimal_agent

Questions to test:
    How many days are left until January 15, 2027?
    What day of the week does that date fall on, and how many full weeks are left?
    How much is 15% of 4,200 times 12?
"""

import ast
import operator
from datetime import date

from strands import Agent, tool
from strands.vended_tools import http_request

from common.models import build_model, model_label

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@tool
def days_until(date_iso: str) -> int:
    """Counts how many days there are from today until a date. Negative if the date has already passed.

    Args:
        date_iso: Date in the YYYY-MM-DD format, for example 2027-01-15.
    """
    return (date.fromisoformat(date_iso) - date.today()).days


@tool
def day_of_week(date_iso: str) -> str:
    """Says which day of the week a date falls on.

    Args:
        date_iso: Date in the YYYY-MM-DD format, for example 2027-01-15.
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
            raise ValueError("exponent greater than 100 is not accepted")
        return _OPERATIONS[type(node.op)](left_side, right_side)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATIONS:
        return _OPERATIONS[type(node.op)](_evaluate(node.operand))
    raise ValueError("use only numbers, parentheses, and + - * / // % **")


@tool
def calculate(expression: str) -> float:
    """Calculates an arithmetic expression. Use instead of doing calculations mentally.

    Accepts numbers, parentheses, and the + - * / // % ** operators.
    Does not accept variables or functions. Use a period as the decimal separator.

    Args:
        expression: The calculation, for example (4200 * 0.15) * 12.
    """
    return _evaluate(ast.parse(expression, mode="eval").body)


agent = Agent(
    model=build_model(),
    system_prompt=(
        "You are a direct assistant. Respond in English, in no more than three sentences. "
        "Use the tools for dates and calculations instead of calculating mentally."
    ),
    tools=[days_until, day_of_week, calculate, http_request],
)


def converse() -> None:
    print(f"Model: {model_label()}")
    print("Ask anything. Type 'exit' to finish.\n")
    while True:
        try:
            question = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"exit", "quit"}:
            break
        if not question:
            continue

        # The agent's default output prints the response in streaming mode and a line
        # "Tool #N: name" for each tool the model requests.
        outcome = agent(question)
        used = list(outcome.metrics.tool_metrics)
        print(f"\n  [stop: {outcome.stop_reason} | tools so far: {', '.join(used) or 'none'}]\n")


if __name__ == "__main__":
    converse()
