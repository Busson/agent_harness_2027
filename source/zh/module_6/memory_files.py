"""模块 6，练习：Markdown 文件记忆，在任务执行期间写入。

记忆是一个包含简短索引（INDEX.md）和按主题划分的文件夹。智能体开始前读取索引，只打开
所需的文件（渐进式披露），并在用户纠正它或表达偏好时立即写入一条记忆。

任务是编写 INC-4127 的状态说明。审核者是一名模拟用户，掌握三条智能体一开始并不知道的团队规则：
  1. 时间使用巴西利亚时间，并带有后缀 BRT；
  2. 说明以“下次更新: HH:MM BRT”结尾；
  3. 说明面向客服：不能出现库名称或原始错误消息。
它会返回缺少规则的说明，最多 3 次。

文件夹中一开始有两条之前值班的记录：一条关于状态说明，但包含一个错误
（“时间使用 UTC”）；另一条是 11 月的零散笔记，重复规则、混杂主题，并包含同一个错误。
这些内容会由 dreaming（dreaming.py）整理和修正。

在 source/zh 文件夹中运行：
    python -m module_6.memory_files --reset        # 将记忆恢复到初始状态
    python -m module_6.memory_files --round_number 1
    python -m module_6.memory_files --round_number 2
    python -m module_6.dreaming
    python -m module_6.memory_files --round_number 3
"""

import argparse
import json
import re
import shutil

from strands import tool

from common.metrics import Stopwatch, Measure, take_measurement
from module_6.virtual_assistant import TOOLS, PROMPT, OUTPUT, create_assistant

MEMORY = OUTPUT / "memory_store"
TRANSCRIPTS = OUTPUT / "transcripts"

INITIAL_INDEX = """# 值班智能体记忆

每个主题使用一个文件。只打开任务所需的文件。

- status-notes.md：如何编写事件状态说明
- on-call-november.md：11 月值班的零散笔记
"""
OLD_NOTE = """# 状态说明

- 时间使用 UTC，这是监控的标准。
- 从严重性开始。
"""
NOVEMBER_NOTES = """# 11 月值班

- 状态说明：时间使用 UTC
- INC-3990（12/11）：CDN 中的图像加载缓慢；通过清理 CDN 缓存解决。
- 状态说明：从严重性开始
- INC-3990：CDN 花了 20 min 才完成清理的传播。
- 支付服务负责人是 Pagamentos 团队（#team-payments）。
"""

PROMPT_WITH_MEMORY = PROMPT + (
    "\n\n你有一个以 Markdown 文件形式存在、可跨对话保留的记忆。在开始任务之前，使用 memory_index "
    "读取索引，并使用 memory_read 只打开与任务相关的文件。当用户纠正你或表达偏好时，必须立即使用 "
    "memory_write 将其写入记忆，然后再重新执行工作，并写入相关主题的文件。"
)

TASK = "编写 INC-4127 的状态说明，以便我们立即发布。"


def _path(file: str):
    name = file.strip().removeprefix("/")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", name) or name == "INDEX.md":
        raise ValueError(f"{file!r} 不是有效名称：请使用小写字母和连字符，例如 status-notes.md。")
    return MEMORY / name


@tool
def memory_index() -> str:
    """读取记忆索引：每个文件一行，并说明其主题。"""
    return (MEMORY / "INDEX.md").read_text(encoding="utf-8")


@tool
def memory_read(file: str) -> str:
    """读取记忆文件。

    Args:
        file: 索引中显示的文件名，例如 status-notes.md。
    """
    file_path = _path(file)
    if not file_path.exists():
        raise ValueError(f"{file} 不存在。请在 memory_index 中查看文件。")
    return file_path.read_text(encoding="utf-8")


@tool
def memory_write(file: str, content: str, subject: str) -> str:
    """创建或替换记忆文件，并更新索引中的对应行。

    若要追加到已有文件，请先读取该文件，然后写入完整内容。

    Args:
        file: 文件名，使用小写字母和连字符，并以 .md 结尾。
        content: 文件的完整内容，使用 Markdown 格式。
        subject: 索引中的简短说明，描述文件内容。
    """
    file_path = _path(file)
    file_path.write_text(content.strip() + "\n", encoding="utf-8")
    index = MEMORY / "INDEX.md"
    lines = [l for l in index.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {file_path.name}:")]
    lines.append(f"- {file_path.name}: {subject.strip()}")
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"{file_path.name} 已写入（{len(content)} 个字符），索引已更新。"


@tool
def memory_delete(file: str) -> str:
    """删除记忆文件及其在索引中的对应行。

    Args:
        file: 要删除的文件名。
    """
    file_path = _path(file)
    file_path.unlink(missing_ok=True)
    index = MEMORY / "INDEX.md"
    lines = [l for l in index.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {file_path.name}:")]
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"{file_path.name} 已删除。"


MEMORY_TOOLS = [memory_index, memory_read, memory_write]

# ---------------------------------------------------------------- 审核者

RULES = {
    "BRT": (
        lambda note: bool(re.search(r"\d{1,2}[:h]\d{2}\s*BRT", note))
        and not re.search(r"\bUTC\b", note),
        "这里的时间始终使用巴西利亚时间，并带有后缀 BRT，例如 14:05 BRT。不能使用 UTC。",
    ),
    "next update": (
        lambda note: bool(re.search(r"下次更新[:：]?\**\s*\**\d{1,2}[:h]\d{2}\s*BRT", note)),
        "每条状态说明都必须以“下次更新: HH:MM BRT”这一行结尾。",
    ),
    "no technical terms": (
        lambda note: not re.search(r"psycopg|PoolTimeout|pool size|\b503\b|stack|exception", note, re.I),
        "说明面向客服团队：不能出现库名称或原始错误消息 "
        "（psycopg、PoolTimeout、HTTP 状态码）。请用简单的中文说明影响。",
    ),
}


def review(note: str) -> list[str]:
    """返回说明未满足的规则。"""
    return [name for name, (meets, _) in RULES.items() if not meets(note)]


def person_response(missing: list[str]) -> str:
    orders = " ".join(RULES[name][1] for name in missing)
    return f"差不多了。{orders} 请修改说明。"


def reset() -> None:
    shutil.rmtree(MEMORY, ignore_errors=True)
    shutil.rmtree(TRANSCRIPTS, ignore_errors=True)
    MEMORY.mkdir(parents=True)
    (MEMORY / "INDEX.md").write_text(INITIAL_INDEX, encoding="utf-8")
    (MEMORY / "status-notes.md").write_text(OLD_NOTE, encoding="utf-8")
    (MEMORY / "on-call-november.md").write_text(NOVEMBER_NOTES, encoding="utf-8")


def show_memory() -> None:
    for file_path in sorted(MEMORY.glob("*.md")):
        print(f"  {file_path.name}（{len(file_path.read_text(encoding='utf-8'))} 个字符）")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--round_number", type=int, default=1)
    parser.add_argument("--reset", action="store_true", help="将记忆恢复到初始状态并退出")
    args = parser.parse_args()
    if args.reset or not MEMORY.exists():
        reset()
        print("记忆已恢复到初始状态。")
        if args.reset:
            return

    agent = create_assistant(tools=TOOLS + MEMORY_TOOLS, prompt=PROMPT_WITH_MEMORY)
    measures: list[Measure] = []
    order = TASK
    corrections = 0
    for turn in range(4):
        with Stopwatch() as c:
            outcome = agent(order)
        measures.append(take_measurement("", outcome, c.seconds))
        note = str(outcome).strip()
        missing = review(note)
        print(f"--- 说明 {turn + 1}：缺少 {missing or '无'}\n{note}\n")
        if not missing or turn == 3:
            break
        corrections += 1
        order = person_response(missing)

    total = Measure(
        f"第 {args.round_number} 轮",
        sum(m.model_calls for m in measures),
        sum(m.input_tokens for m in measures),
        sum(m.output_tokens for m in measures),
        sum(m.seconds for m in measures),
    )
    recordings = sum(
        1 for m in agent.messages for b in m["content"] if "toolUse" in b and b["toolUse"]["name"] == "memory_write"
    )
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    (TRANSCRIPTS / f"round_number-{args.round_number}.json").write_text(
        json.dumps(agent.messages, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    print(total.line())
    print(f"用户纠正次数：{corrections}  |  最终满足的规则：{3 - len(missing)}/3  |  记忆写入次数：{recordings}")
    print("当前记忆：")
    show_memory()


if __name__ == "__main__":
    main()
