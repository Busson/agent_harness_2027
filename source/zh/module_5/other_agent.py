"""模块 5，互操作上下文练习：在 Swarm 外部的智能体中使用通信专家的上下文。

Swarm 的通信专家由两部分组成：位于 skill
incident-communication 的 SKILL.md 中的指令，以及工具 status_publish。在这里，两者将原样交给
另一个由 Strands harness 构建的智能体：
  - skill 通过 Agent Skills 模式（skills=）接入；
  - 工具通过 MCP（mcp_servers=）在 server_status.py 中的服务器接入。

这是 Interoperable Context 章程承诺采用并扩展的两种模式。

这是另一个事件：智能体从未见过 INC-4127，也不了解 Swarm。

请在 source/zh 文件夹中运行：
    python -m module_5.other_agent
"""

import sys
from pathlib import Path

from strands_harness import create_harness

from common.models import model_label
from common.steps import ShowSteps

FOLDER = Path(__file__).resolve().parent

INCIDENT = """INC-4190，于 2026-12-11 09:20 报告。自 09:12 起，产品搜索对
约一半的搜索请求不返回结果。搜索团队正在重建索引；预计需要 40 分钟。
目录和结账功能运行正常。"""

agent = create_harness(
    model=model_label(),
    skills=str(FOLDER / "skills"),
    mcp_servers={"status": {"command": sys.executable, "args": ["-m", "module_5.server_status"], "cwd": str(FOLDER.parent)}},
    builtin_tools=[],  # 仅使用 skill 和 MCP：不使用 shell 或文件
    memory=False,
    session=False,
    callback_handler=ShowSteps(),
)


if __name__ == "__main__":
    print(f"工具：{', '.join(sorted(agent.tool_names))}\n")
    agent(f"请就这一事件通知客户：\n{INCIDENT}")
    print()
