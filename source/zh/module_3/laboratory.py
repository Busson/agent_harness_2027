"""模块 3，实验：商店客服智能体。

整合本模块的全部内容：
  - 基于内部数据库（internal_base.py）的自有工具；
  - 通过 MCP 使用 stdio 的两个外部服务：承运商和供应商；
  - 通过代码调用工具，用于需要多次查询的问题；
  - 后台生成交付报告：对话会在报告运行期间继续，结果会在下一次提问时到达。

请从 source/zh 文件夹运行：
    python -m module_3.laboratory

按以下顺序测试问题：
    生成 2026 年 11 月的交付报告。
    Carolina Freitas 的哪些订单已延迟？它们在哪里？
    供应商有这些订单中产品的库存吗？
    哪些客户有多个延迟订单？
"""

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from common.models import build_model, model_label
from common.steps import ShowSteps, request_reasoning_summary
from module_3.internal_base import TOOLS, generate_delivery_report
from module_3.servers import SERVERS

SYSTEM = """你是在线商店的客服助手，为内部团队提供帮助。

商店数据（客户和订单）位于自有工具中。包裹追踪和供应商库存是外部服务，分别位于带有
carrier_ 和 supplier_ 前缀的工具中。当问题需要多次查询时，优先使用
programmatic_tool_caller 编写脚本，并且只打印摘要。

好的回答应简短，引用订单号，并说明每项数据的来源。"""


def create_agent() -> Agent:
    external = MCPClient.load_servers(SERVERS, prefix_with_server_name=True)
    agent = Agent(
        model=build_model(),
        system_prompt=SYSTEM,
        tools=[*TOOLS, *external, make_programmatic_tool_caller()],
        # 报告始终在后台运行。wait_for_completion=False 会在等待报告完成之前返回
        # 响应；结果会在下一次提问时加入对话。
        background_tasks={"always": [generate_delivery_report], "agentic": [], "wait_for_completion": False},
        callback_handler=ShowSteps(),
    )
    request_reasoning_summary(agent)
    return agent


def converse() -> None:
    agent = create_agent()
    print(f"模型：{model_label()}")
    print(f"工具：{', '.join(sorted(agent.tool_names))}")
    print("请随意提问。输入 'exit' 结束。\n")
    while True:
        try:
            question = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"退出", "exit", "quit"}:
            break
        if question:
            agent(question)
            print("\n")


if __name__ == "__main__":
    converse()
