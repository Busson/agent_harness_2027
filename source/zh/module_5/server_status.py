"""模块 5，互操作上下文练习：通信专家的工具作为 MCP 服务器。

这是 Swarm 使用的同一个 status.publish 函数。通过 MCP，任何智能体都可以使用它：Strands harness、Claude Code 或其他提供商的智能体。

请从 source/zh 文件夹运行；使用该服务器的智能体会自行通过 stdio 启动它：
    python -m module_5.server_status
"""

from mcp.server.mcpserver import MCPServer

from module_5 import status

host_server = MCPServer(name="status", instructions="在线商店的状态页面。")


@host_server.tool()
def status_publish(incident: str, text: str) -> str:
    """在事件状态页面发布一条客户可以阅读的说明。

    Args:
        incident: 事件标识符，例如 "INC-4127"。
        text: 客户将要阅读的说明。
    """
    return status.publish(incident, text)


if __name__ == "__main__":
    host_server.run()
