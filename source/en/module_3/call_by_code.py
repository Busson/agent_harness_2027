"""Module 3: programmatic tool calling.

Without it, each tracking lookup is a tool call, and each result enters the context.
The question below requires the detailed events for 43 orders.
With it, the model writes a Python script that calls the tools, filters the results, and prints only
what matters: only what the script prints returns to the context.

programmatic_tool_caller comes from the Strands harness and can also be used in an SDK Agent. The code
runs in Monty, a Python interpreter without disk, network, or processes: it can only reach the tools
of the agent itself.

Run from the source/en directory:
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
    "Consider the orders delivered that were placed in October 2026. According to the carrier's events, "
    "what was the average time, in days, between posting and delivery? List the orders that took the longest."
)
# Verified directly against the data: 43 orders, an average of 5,19 days, five tied at 8 days.
CORRECT_AVERAGES = ("5,19", "5,2")
MOST_DELAYED = {"P1010", "P1015", "P1017", "P1112", "P1132"}


def verify(text: str) -> str:
    average = "yes" if any(m in text.replace(".", ",") for m in CORRECT_AVERAGES) else "node"
    cited = set(re.findall(r"P\d{4}", text))
    return f"correct average: {average} | longest-running orders: {len(cited & MOST_DELAYED)} of {len(MOST_DELAYED)}"


def run(label: str, with_code: bool):
    carrier = MCPClient.load_servers({"carrier": SERVERS["carrier"]})
    tools = [search_orders, *carrier]
    if with_code:
        tools.append(make_programmatic_tool_caller())
    agent = Agent(
        model=build_model(),
        tools=tools,
        system_prompt="You answer questions about the store's orders using the tools. Answer in English.",
        callback_handler=ShowSteps(input_limit=400),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print(f"\n  verification: {verify(str(outcome))}")
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("one call per tracking lookup", False), run("programmatic tool call", True)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
