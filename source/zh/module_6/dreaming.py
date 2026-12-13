"""模块 6，练习：dreaming，会话外的记忆整理。

一个独立的智能体不使用可观测性工具，读取各轮对话的转录和记忆文件夹，并重新整理它们：合并重复的笔记，修正被用户否认的内容，分离混杂的主题，并让索引保持简短。Strands 不会预先提供这一功能：它是一个使用文件工具的普通智能体，在会话结束后批量运行。

在 source/zh 文件夹中运行，并在 memory_files.py 的第 1 轮和第 2 轮之后运行：
    python -m module_6.dreaming
"""

import json

from strands import Agent, tool

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from module_6.memory_files import (
    MEMORY,
    TRANSCRIPTS,
    memory_delete,
    memory_write,
    memory_index,
    memory_read,
    show_memory,
)

PROMPT = """你负责值班助手在两次值班之间的记忆。

记忆是一个带有索引的 Markdown 文件夹。助手会在每项任务开始时读取它，因此记忆必须简短、正确且易于查找。你的工作：

1. 阅读索引、记忆中的所有文件，以及近期对话的转录。
2. 修正转录中被否认的内容。用户的更正优先于旧笔记。
3. 按主题将重复的笔记合并到一个文件中，并删除变为空的文件。
4. 分离混杂的主题：每个文件只处理一个主题，并使用能说明主题的名称。
5. 只保留对未来工作有用的内容：团队规则、偏好、联系人和事件教训。不要保存调查的具体步骤。
6. 让索引对每个文件只保留一行简短说明。

最后，用几行简要说明发生了哪些变化以及原因。"""


@tool
def list_transcripts() -> list[str]:
    """按从最旧到最新的顺序列出可用的转录。"""
    return sorted(p.stem for p in TRANSCRIPTS.glob("*.json"))


@tool
def read_transcript(name: str) -> str:
    """读取一份转录：用户和助手的发言，以及助手调用的工具。

    不包含可观测性工具的结果，以便内容简短易读。

    Args:
        name: 转录名称，例如 round-1，由 list_transcripts 返回。
    """
    messages = json.loads((TRANSCRIPTS / f"{name}.json").read_text(encoding="utf-8"))
    lines = []
    for message in messages:
        for block in message["content"]:
            if "text" in block and block["text"].strip():
                lines.append(f"[{message['role']}] {block['text'].strip()}")
            elif "toolUse" in block:
                usage_mode = block["toolUse"]
                lines.append(f"[工具] {usage_mode['name']} {json.dumps(usage_mode.get('input', {}), ensure_ascii=False)[:300]}")
    return "\n".join(lines)


def main() -> None:
    print("整理前的记忆：")
    show_memory()
    agent = Agent(
        name="dreaming",
        model=build_model(),
        system_prompt=PROMPT,
        tools=[memory_index, memory_read, memory_write, memory_delete, list_transcripts, read_transcript],
        callback_handler=None,
    )
    with Stopwatch() as c:
        outcome = agent("根据近期转录整理记忆。")
    print(f"\n{str(outcome).strip()}\n")
    print(take_measurement("dreaming", outcome, c.seconds).line())
    print("\n整理后的记忆：")
    show_memory()
    for file_path in sorted(MEMORY.glob("*.md")):
        print(f"\n===== {file_path.name}\n{file_path.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()
