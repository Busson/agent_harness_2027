"""Module 3, lab: the store's customer service agent.

Brings together everything from the module:
  - custom tools for the internal database (internal_base.py);
  - two external services through MCP, carrier and supplier, via stdio;
  - programmatic tool calls for questions that require many queries;
  - the delivery report in the background: the conversation continues while it runs, and the
    result arrives with your next question.

Run from the source/en directory:
    python -m module_3.laboratory

Questions to test, in this order:
    Generate the delivery report for November 2026.
    Which of Carolina Freitas's orders are delayed, and where are they?
    Does the supplier have the products from these orders in stock?
    Which customers have more than one delayed order?
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from common.models import build_model, model_label
from common.steps import ShowSteps, request_reasoning_summary
from module_3.internal_base import TOOLS, generate_delivery_report
from module_3.servers import SERVERS

SYSTEM = """You are the customer service assistant for an online store and help the internal team.

The store's data (customers and orders) is available through the custom tools. Shipment tracking
and supplier inventory are external services, available through tools with the prefixes
carrier_ and supplier_. When the question requires many queries, prefer writing a script
with the programmatic_tool_caller and printing only the summary.

A good answer is short, cites the order numbers, and says where each piece of data came from."""


def create_agent() -> Agent:
    external = MCPClient.load_servers(SERVERS, prefix_with_server_name=True)
    agent = Agent(
        model=build_model(),
        system_prompt=SYSTEM,
        tools=[*TOOLS, *external, make_programmatic_tool_caller()],
        # The report always runs in the background. wait_for_completion=False returns the
        # response without waiting for it; the result is added to the conversation in the next question.
        background_tasks={"always": [generate_delivery_report], "agentic": [], "wait_for_completion": False},
        callback_handler=ShowSteps(),
    )
    request_reasoning_summary(agent)
    return agent


def converse() -> None:
    agent = create_agent()
    print(f"Model: {model_label()}")
    print(f"Tools: {', '.join(sorted(agent.tool_names))}")
    print("Ask anything. Type 'exit' to finish.\n")
    while True:
        try:
            question = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            agent(question)
            print("\n")


if __name__ == "__main__":
    converse()
