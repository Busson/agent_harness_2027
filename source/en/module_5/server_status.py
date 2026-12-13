"""Module 5, Interoperable Context exercise: the communication specialist's tool as an MCP server.

It is the same status.publish function that Swarm uses. Through MCP, any agent can use it: a Strands harness,
Claude Code, an agent from another provider.

Run it from the source/en folder; the agent that uses the server starts it through stdio on its own:
    python -m module_5.server_status
"""

from mcp.server.mcpserver import MCPServer

from module_5 import status

host_server = MCPServer(name="status", instructions="Online store status page.")


@host_server.tool()
def status_publish(incident: str, text: str) -> str:
    """Publishes a note on the incident status page, which customers read.

    Args:
        incident: Incident identifier, such as "INC-4127".
        text: The note, as customers will read it.
    """
    return status.publish(incident, text)


if __name__ == "__main__":
    host_server.run()
