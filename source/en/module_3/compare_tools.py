"""Module 3: the same question with tools written in two ways.

"poor": one wrapper for each API endpoint, with a one-line description, technical IDs,
raw and complete returns, and errors that do not say what to do. This is the most common way to start.

"good": those in internal_base.py, written according to the criteria in "Writing tools for agents".

The script compares accuracy, model calls, tokens, and time.

Run it from the source/en folder:
    python -m module_3.compare_tools
"""

import re

from strands import Agent, tool

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.internal_base import CLIENTS, ORDERS, search_clients, search_orders

QUESTION = "How many orders were delivered in November 2026, considering the order date, and what was their total value?"
CORRECT_ANSWER = (38, 110836.0)


# --- poor version: one wrapper per endpoint -------------------------------------------------


@tool
def list_customers() -> list:
    """List customers."""
    return list(CLIENTS.values())


@tool
def get_customer(customer_id: str) -> dict:
    """Get customer."""
    return CLIENTS[customer_id]  # Raw KeyError, without saying what to do


@tool
def list_orders(customer_id: str) -> list:
    """List orders for a customer."""
    return [p for p in ORDERS if p["client_id"] == customer_id]


@tool
def get_order(order_id: str) -> dict:
    """Get order."""
    return next(p for p in ORDERS if p["id"] == order_id)


BAD = [list_customers, get_customer, list_orders, get_order]
GOOD = [search_clients, search_orders]


def succeeded(text: str) -> bool:
    """Checks whether the answer contains the correct quantity and value, in any format."""
    quantity, value = CORRECT_ANSWER
    digits = re.sub(r"[^\d]", "", text)
    return str(quantity) in text and f"{value:.0f}" in digits


def run(label: str, tools: list):
    agent = Agent(
        model=build_model(),
        tools=tools,
        system_prompt="You answer questions about the store's orders using the tools. Answer in English.",
        callback_handler=ShowSteps(input_limit=120),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print(f"\n  correct: {'yes' if succeeded(str(outcome)) else 'node'}")
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("poor", BAD), run("good", GOOD)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
