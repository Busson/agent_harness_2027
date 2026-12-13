"""Módulo 3: os servidores MCP do laboratório, no formato padrão mcpServers.

É o mesmo formato do arquivo de configuração de MCP do Claude Desktop, do Claude Code e da
CLI do Strands: "command" e "args" para stdio, "url" para HTTP. O Strands lê esse formato em
MCPClient.load_servers(...) e no create_harness(mcp_servers=...).
"""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[1])

SERVIDORES = {
    "transportadora": {
        "command": sys.executable,  # o mesmo Python deste venv
        "args": ["-m", "modulo_3.servidor_transportadora"],
        "cwd": SOURCE,
    },
    "fornecedor": {
        "command": sys.executable,
        "args": ["-m", "modulo_3.servidor_fornecedor"],
        "cwd": SOURCE,
    },
}

# O mesmo servidor da transportadora, por HTTP. Inicie antes com:
#   python -m modulo_3.servidor_transportadora --http
TRANSPORTADORA_HTTP = {"transportadora": {"url": "http://127.0.0.1:8765/mcp"}}
