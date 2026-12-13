"""Module 6, Lab: the team's runbooks as an MCP server, one of Stash's sources.

Stash does not read a local folder directly: local sources are added as an MCP server (or as a
plugin). This server exposes the runbooks in data/runbooks/ through two tools.

Test on Windows, Linux, or macOS (the agent that uses the server starts it through stdio on its own):
    python -m module_6.server_runbooks
In Stash, it is started by the daemon; see stash/stash.toml.
"""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

RUNBOOKS = Path(__file__).resolve().parent / "data" / "runbooks"

host_server = MCPServer(name="runbooks", instructions="Incident runbooks for the online store.")


@host_server.tool()
def list_runbooks() -> list[str]:
    """Lists the available runbooks, including the title of each one."""
    return [f"{p.stem}: {p.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}" for p in sorted(RUNBOOKS.glob("*.md"))]


@host_server.tool()
def runbook_read(name: str) -> str:
    """Reads an entire runbook.

    Args:
        name: Name of the runbook as it appears in list_runbooks, for example database-connection-pool.
    """
    file_path = RUNBOOKS / f"{Path(name).stem}.md"
    if not file_path.exists():
        raise ValueError(f"Runbook {name!r} does not exist. Use list_runbooks.")
    return file_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    host_server.run()
