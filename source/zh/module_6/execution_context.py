"""模块 6：工具结果过大及三种处理方式。

工具 logs_export 返回某个服务的原始日志行：payments 的 387 行，约 66 千个字符。如果不进行管理，
这些文本会完整进入对话，并在后续每次调用时重新发送给模型。另两个版本会将文本移出对话：

- context_manager：使用 large_tool_offloading 预设的 ContextManager 会将结果替换为 1.000 个 token 的片段，
  并将原始内容保存到文件中；工具 retrieve_context 会从中检索。
- offloader：ContextOffloader 插件会在工具结束时执行相同操作，并将原始内容保存到 output_data/artifacts/ 中的文件。

请在 source/zh 文件夹中运行：
    python -m module_6.execution_context
"""

import json
import re

from strands import tool
from strands.context_manager import ContextManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from common.metrics import Stopwatch, take_measurement, table
from module_4.incident import LOGS, SERVICES
from module_6.virtual_assistant import OUTPUT, create_assistant


@tool
def logs_export(service: SERVICES) -> str:
    """导出某个服务在 2026-12-09 13:00 至 14:45 期间的所有日志行，每行一条。

    Args:
        service: 要导出日志的服务。
    """
    lines = [line for line in LOGS if line["service"] == service]
    return "\n".join(f"{l['ts']} {l['severity_level']} {l['message']}" for l in lines)


QUESTION = (
    "导出 payments 的日志并回答：共有多少行 PoolTimeout，第一次出现的时间（含秒）是什么，最后一次出现的时间是什么？"
)

_POOL = [l for l in LOGS if l["service"] == "payments" and "PoolTimeout" in l["message"]]
EXPECTED = {"total": str(len(_POOL)), "first": _POOL[0]["ts"][11:19], "latest": _POOL[-1]["ts"][11:19]}


def verify(text: str) -> str:
    findings = [name for name, value in EXPECTED.items() if re.search(rf"(?<!\d){re.escape(value)}(?!\d)", text)]
    return f"{len(findings)}/3 ({', '.join(findings) or '无'})"


def versions():
    yield "无管理", {}
    yield "context_manager", {
        "context_manager": ContextManager(strategies=["large_tool_offloading"], archive=True),
    }
    yield "offloader", {
        "plugins": [ContextOffloader(storage=FileStorage(str(OUTPUT / "artifacts")))],
    }


def main() -> None:
    print(f"预期：{json.dumps(EXPECTED)}\n")
    measures, accuracies = [], []
    for label, extras in versions():
        agent = create_assistant(tools=[logs_export], **extras)
        with Stopwatch() as c:
            outcome = agent(QUESTION)
        tools = [
            block["toolUse"]["name"]
            for message in agent.messages
            for block in message["content"]
            if "toolUse" in block
        ]
        measures.append(take_measurement(label, outcome, c.seconds))
        accuracies.append(f"{label:<16} 正确率 {verify(str(outcome))}  工具：{', '.join(tools)}")
        print(f"--- {label}\n{str(outcome).strip()}\n")
    print(table(measures))
    print("\n".join(accuracies))


if __name__ == "__main__":
    main()
