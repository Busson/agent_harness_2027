"""模块 3：通过 stdio 或 HTTP 将 MCP 服务器连接到智能体。

MCPClient 是一个“工具提供商”：它会像任何工具一样进入 Agent 的 tools 列表，智能体会打开连接，列出服务器的工具，并在最后关闭连接。

从 source/zh 文件夹运行：
    python -m module_3.mcp_connect            # stdio：智能体启动服务器
    python -m module_3.mcp_connect http       # HTTP：先在另一个终端中启动服务器，
                                               # 使用 python -m module_3.server_carrier --http
"""

import sys

from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.tools.mcp import MCPClient

from common.models import build_model
from common.steps import ShowSteps
from module_3.servers import SOURCE

QUESTION = "BR309508501LJ 号包裹现在是什么状态？从这里配送 2 kg 的货物到 Bahia 需要多长时间？"


def client_stdio() -> MCPClient:
    # stdio：客户端将服务器作为子进程启动，并通过标准输入和标准输出进行通信。
    # 适合本地服务器：无需端口，服务器会随智能体一起终止。
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "module_3.server_carrier"], cwd=SOURCE
    )
    return MCPClient(lambda: stdio_client(parameters))


def client_http() -> MCPClient:
    # Streamable HTTP：服务器已经在本地或远程运行，并可以为多个客户端提供服务。
    # 这是云端服务器使用的传输方式；headers= 用于传递 token，auth= 用于执行 OAuth。
    return MCPClient(url="http://127.0.0.1:8765/mcp")


def main() -> None:
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    client = client_http() if transport == "http" else client_stdio()
    agent = Agent(
        model=build_model(),
        tools=[client],
        system_prompt="你为一家网上商店的客户提供服务。请用简体中文，用几行简短回答。",
        callback_handler=ShowSteps(),
    )
    print(f"传输方式：{transport} | 服务器工具：{', '.join(agent.tool_names)}\n")
    print(f"你> {QUESTION}")
    agent(QUESTION)
    print()


if __name__ == "__main__":
    main()
