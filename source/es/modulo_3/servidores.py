"""Módulo 3: los servidores MCP del laboratorio, en el formato estándar mcpServers.

Es el mismo formato del archivo de configuración de MCP de Claude Desktop, Claude Code y la
CLI de Strands: "command" y "args" para stdio, "url" para HTTP. Strands lee este formato en
MCPClient.load_servers(...) y en create_harness(mcp_servers=...).
"""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[1])

SERVIDORES = {
    "transportadora": {
        "command": sys.executable,  # el mismo Python de este venv
        "args": ["-m", "modulo_3.servidor_transportista"],
        "cwd": SOURCE,
    },
    "proveedor": {
        "command": sys.executable,
        "args": ["-m", "modulo_3.servidor_proveedor"],
        "cwd": SOURCE,
    },
}

# El mismo servidor de la transportadora, por HTTP. Inícialo antes con:
#   python -m modulo_3.servidor_transportista --http
TRANSPORTISTA_HTTP = {"transportadora": {"url": "http://127.0.0.1:8765/mcp"}}
