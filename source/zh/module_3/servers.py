"""模块 3：实验中的 MCP 服务器，采用标准 mcpServers 格式。

这与 Claude Desktop、Claude Code 和 Strands CLI 的 MCP 配置文件格式相同：stdio 使用 "command" 和 "args"，HTTP 使用 "url"。Strands 在 MCPClient.load_servers(...) 和 create_harness(mcp_servers=...) 中读取此格式。
"""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[1])

SERVERS = {
    "carrier": {
        "command": sys.executable,  # 此 venv 使用的同一个 Python
        "args": ["-m", "module_3.server_carrier"],
        "cwd": SOURCE,
    },
    "supplier": {
        "command": sys.executable,
        "args": ["-m", "module_3.server_supplier"],
        "cwd": SOURCE,
    },
}

# 通过 HTTP 使用同一个 carrier 服务器。请先使用以下命令启动：
#   python -m module_3.server_carrier --http
CARRIER_HTTP = {"carrier": {"url": "http://127.0.0.1:8765/mcp"}}
