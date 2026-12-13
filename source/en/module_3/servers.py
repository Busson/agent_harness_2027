"""Module 3: the lab's MCP servers, in the standard mcpServers format.

This is the same format as the MCP configuration file for Claude Desktop, Claude Code, and the
Strands CLI: "command" and "args" for stdio, and "url" for HTTP. Strands reads this format in
MCPClient.load_servers(...) and in create_harness(mcp_servers=...).
"""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[1])

SERVERS = {
    "carrier": {
        "command": sys.executable,  # the same Python as this venv
        "args": ["-m", "module_3.server_carrier"],
        "cwd": SOURCE,
    },
    "supplier": {
        "command": sys.executable,
        "args": ["-m", "module_3.server_supplier"],
        "cwd": SOURCE,
    },
}

# The same carrier server, over HTTP. Start it first with:
#   python -m module_3.server_carrier --http
CARRIER_HTTP = {"carrier": {"url": "http://127.0.0.1:8765/mcp"}}
