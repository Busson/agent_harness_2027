"""Module 3: connect an MCP server to the agent, via stdio or HTTP.

MCPClient is a "tool provider": it enters the Agent's tools list like any
tool, and the agent opens the connection, lists the server's tools, and closes it at the end.

Run from the source/en folder:
    python -m module_3.mcp_connect            # stdio: the agent starts the server
    python -m module_3.mcp_connect http       # HTTP: start the server first, in another terminal,
                                               # with python -m module_3.server_carrier --http
"""

import sys

from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.tools.mcp import MCPClient

from common.models import build_model
from common.steps import ShowSteps
from module_3.servers import SOURCE

QUESTION = "How is the shipment BR309508501LJ? And how long does a delivery to Bahia take, with 2 kg?"


def client_stdio() -> MCPClient:
    # stdio: the client starts the server as a child process and communicates through standard input and output.
    # Good for local servers: no port is needed, and the server dies along with the agent.
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "module_3.server_carrier"], cwd=SOURCE
    )
    return MCPClient(lambda: stdio_client(parameters))


def client_http() -> MCPClient:
    # Streamable HTTP: the server is already running, locally or remotely, and serves multiple clients.
    # This is the transport for cloud servers; headers= carries a token, auth= performs OAuth.
    return MCPClient(url="http://127.0.0.1:8765/mcp")


def main() -> None:
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    client = client_http() if transport == "http" else client_stdio()
    agent = Agent(
        model=build_model(),
        tools=[client],
        system_prompt="You serve customers of an online store. Respond in English, in a few lines.",
        callback_handler=ShowSteps(),
    )
    print(f"Transport: {transport} | server tools: {', '.join(agent.tool_names)}\n")
    print(f"you> {QUESTION}")
    agent(QUESTION)
    print()


if __name__ == "__main__":
    main()
