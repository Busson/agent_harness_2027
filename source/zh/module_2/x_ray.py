"""模块 2：create_harness() 会构建什么，以及如何覆盖每个默认设置。

以多种方式构建 harness，并针对每种方式显示工具、系统提示词长度和内存状态。
不会调用模型。

提供商原生的网页搜索（web_search）在模型服务器上运行，不会出现在 tool_names
中；而 web_fetch 会出现。

请在 source/zh 文件夹中运行：
    python -m module_2.x_ray
"""

from strands import Agent
from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from common.models import model_label

MODEL = model_label()

VARIANTS: dict[str, dict] = {
    # 全部使用默认设置。
    "默认": {},
    # 一个映射会编辑默认工具集合：False 移除，True 添加。
    "无网页和无子智能体": {
        "builtin_tools": {"web_fetch": False, "web_search": False, "subagent": False},
    },
    # 一个列表会精确指定给出的工具。
    "仅文件读取": {"builtin_tools": ["read"]},
    # 任务列表是可选的：由 SDK 作为插件提供。
    "带任务列表": {"plugins": [Todos()]},
    # instructions 会在 harness 契约之后加入，位于系统提示词末尾。
    "带领域指令": {
        "instructions": "你负责审查一家网上商店的 Python 代码。请用简体中文回答。",
    },
    # 长期内存和保存在磁盘上的会话默认启用；可以将其关闭。
    "无内存和无会话": {"memory": False, "session": False},
    # Agent 的任何参数都会直接传入，并覆盖 harness 的快捷设置。
    "自定义系统提示词": {"system_prompt": "你是一个助手。请用一句话回答。"},
}


def describe(name: str, options: dict) -> None:
    agent = create_harness(model=MODEL, **options)
    assert isinstance(agent, Agent)  # harness 返回 SDK 中普通的 Agent
    memory_store = "已启用" if agent.memory_manager is not None else "已禁用"
    print(f"\n{name}")
    print(f"  工具：{', '.join(sorted(agent.tool_names))}")
    print(f"  系统提示词：{len(agent.system_prompt or '')} 个字符")
    print(f"  长期内存：{memory_store}")


if __name__ == "__main__":
    print(f"模型：{MODEL}")
    for name, options in VARIANTS.items():
        describe(name, options)
