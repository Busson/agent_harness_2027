"""Module 3: the MCP router, for when there are many servers.

Connecting each server directly puts all their tools into the context on every call.
With the router, the agent sees a single tool, mcp_router, and the list of allowed servers.
It connects to the server it needs, lists its tools, and calls the one it wants on demand.

The script asks the same question in both ways and compares calls, tokens, and time.

Run from the source/en folder:
    python -m module_3.mcp_router
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands.vended_tools.mcp_router import make_mcp_router

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.servers import SERVERS

QUESTION = (
    "Is the order with tracking number BR669251555LJ delayed? "
    "And does the supplier have the Monitor Lince 27 in stock? If not, how many days until it is restocked?"
)
SYSTEM = "You assist customers of an online store. Respond in English, in a few lines."


def run(label: str, tools: list):
    agent = Agent(model=build_model(), tools=tools, system_prompt=SYSTEM, callback_handler=ShowSteps())
    print(f"\n=== {label} | tools in context: {', '.join(agent.tool_names)}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print()
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    # Direct: one MCPClient per server; all tools are added to the context.
    # prefix_with_server_name prevents collisions when two servers have tools with the same name.
    direct_paths = MCPClient.load_servers(SERVERS, prefix_with_server_name=True)

    # Router: one tool, restricted to a list of allowed servers.
    router = make_mcp_router(servers=SERVERS)

    measures = [run("direct", direct_paths), run("router", [router])]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
