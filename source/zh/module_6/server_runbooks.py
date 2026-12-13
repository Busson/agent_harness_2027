"""模块 6，实验：团队的 runbook 作为 MCP 服务器，作为 Stash 的来源之一。

Stash 不会直接读取本地文件夹：本地来源会作为 MCP 服务器（或插件）接入。此服务器通过两个工具暴露 data/runbooks/ 中的 runbook。

可在 Windows、Linux 或 macOS 上测试（使用该服务器的智能体会自行通过 stdio 启动）：
    python -m module_6.server_runbooks
在 Stash 中，它由 daemon 启动；请参阅 stash/stash.toml。
"""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

RUNBOOKS = Path(__file__).resolve().parent / "data" / "runbooks"

host_server = MCPServer(name="runbooks", instructions="在线商店的事件 runbook。")


@host_server.tool()
def list_runbooks() -> list[str]:
    """列出可用的 runbook 及其标题。"""
    return [f"{p.stem}: {p.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}" for p in sorted(RUNBOOKS.glob("*.md"))]


@host_server.tool()
def runbook_read(name: str) -> str:
    """读取完整的 runbook。

    Args:
        name: 在 list_runbooks 中显示的 runbook 名称，例如 database-connection-pool。
    """
    file_path = RUNBOOKS / f"{Path(name).stem}.md"
    if not file_path.exists():
        raise ValueError(f"Runbook {name!r} 不存在。请使用 list_runbooks。")
    return file_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    host_server.run()
