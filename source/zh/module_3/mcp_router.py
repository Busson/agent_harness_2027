"""模块 3：MCP 路由器，适用于服务器较多的情况。

直接连接每个服务器会让所有服务器的所有工具都进入每次调用的上下文。
使用路由器时，智能体只会看到一个工具 mcp_router，以及允许使用的服务器列表。
它会连接到所需的服务器，列出该服务器的工具，并按需调用所需的工具。

该脚本会用两种方式提出同一个问题，并比较调用次数、token 数量和耗时。

请在 source/zh 文件夹中运行：
    python -m module_3.mcp_router
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands.vended_tools.mcp_router import make_mcp_router

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.servers import SERVERS

QUESTION = (
    "带有追踪号 BR669251555LJ 的订单是否延迟？"
    "另外，供应商有 Monitor Lince 27 现货吗？如果没有，需要多少天补货？"
)
SYSTEM = "你为一家在线商店的客户提供服务。请用中文，用简短的几行回答。"


def run(label: str, tools: list):
    agent = Agent(model=build_model(), tools=tools, system_prompt=SYSTEM, callback_handler=ShowSteps())
    print(f"\n=== {label} | 上下文中的工具：{', '.join(agent.tool_names)}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print()
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    # 直接连接：每个服务器使用一个 MCPClient；所有服务器的工具都会进入上下文。
    # prefix_with_server_name 可避免两个服务器拥有同名工具时发生冲突。
    direct_paths = MCPClient.load_servers(SERVERS, prefix_with_server_name=True)

    # 路由器：一个工具，绑定到允许使用的服务器列表。
    router = make_mcp_router(servers=SERVERS)

    measures = [run("直接连接", direct_paths), run("路由器", [router])]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
