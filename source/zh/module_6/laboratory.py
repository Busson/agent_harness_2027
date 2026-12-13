"""模块 6，实验：能够恢复会话并遵守预算的值班助手。

第 1 部分。对话保存在文件会话（FileSessionManager）中：关闭程序后，使用相同的 --session
重新打开，并从上次中断的地方继续。每个问题都有 token 预算；如果在调查过程中预算耗尽，
智能体会停止，并根据已经查明的内容作答。大型工具结果会写入文件（ContextOffloader）。

第 2 部分。使用 --stash 后，智能体可以访问由 Stash 挂载的目录：其中有通用的读取工具
（列出、读取、搜索），以及一个用于调用 Stash MCP 来源工具的工具。没有任何工具属于特定
来源；每个新来源都会以文件的形式出现。Stash 可在 Linux 和 macOS 上运行；请查看
stash/stash.toml 和 stash/prepare.sh。

请在 source/zh 目录中运行：
    python -m module_6.laboratory
    python -m module_6.laboratory --session yesterday --budget 6000
    python -m module_6.laboratory --stash /tmp/on-call-context
    python -m module_6.laboratory --question "..."      # 仅提问一次，不进行对话
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from strands import tool
from strands.session import FileSessionManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from common.metrics import Stopwatch, take_measurement
from common.steps import ShowSteps
from module_6.virtual_assistant import TOOLS, PROMPT, OUTPUT, create_assistant
from module_6.budget import close_with_what_exists

STASH_PROMPT = (
    "\n\n你还可以访问由 Stash 挂载的上下文目录。请先读取 _sources/ 中的文件，这些文件说明了每个来源包含的内容以及读取方式。团队笔记位于 "
    "local/memories/。只读取问题所需的内容。"
)


def tools_from_stash(root: Path, mount: str):
    """针对挂载目录的通用工具。适用于任何来源。"""

    def inside(file_path: str) -> Path:
        target = (root / file_path.lstrip("/")).resolve()
        if target != root.resolve() and root.resolve() not in target.parents:
            raise ValueError("请使用相对于上下文目录的路径。")
        return target

    @tool
    def list_context(file_path: str = "") -> list[str]:
        """列出上下文目录中某个路径下的文件和文件夹（文件夹以 / 结尾）。

        Args:
            path: 相对于上下文目录根目录的路径；为空时表示根目录。
        """
        folder = inside(file_path)
        return sorted(f"{p.name}/" if p.is_dir() else p.name for p in folder.iterdir())

    @tool
    def context_read(file_path: str, starting_point: int = 1, lines: int = 200) -> str:
        """从指定行开始读取上下文目录中的文件。

        Args:
            path: 相对于根目录的路径，例如 _sources/runbooks.md。
            starting_point: 要读取的第一行，从 1 开始计数。
            lines: 要读取的行数。
        """
        text = inside(file_path).read_text(encoding="utf-8").splitlines()
        segment = text[starting_point - 1 : starting_point - 1 + lines]
        remainder = len(text) - (starting_point - 1 + len(segment))
        return "\n".join(segment) + (f"\n[... 还有 {remainder} 行]" if remainder > 0 else "")

    @tool
    def context_search(text: str, file_path: str = "") -> list[str]:
        """在上下文目录中指定路径下的文件内搜索文本，不区分大小写。

        Args:
            text: 要查找的内容。
            path: 要搜索的文件夹，相对于根目录；为空时搜索全部内容。
        """
        pattern = re.compile(re.escape(text), re.IGNORECASE)
        findings = []
        for file in sorted(inside(file_path).rglob("*")):
            if file.is_file() and file.suffix in {".md", ".json", ".txt"}:
                for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                    if pattern.search(line):
                        findings.append(f"{file.relative_to(root).as_posix()}:{number}: {line.strip()[:200]}")
        return findings[:50] or ["未找到"]

    @tool
    def context_call(data_source: str, utility_tool: str, user_input: dict) -> str:
        """调用 Stash 的 MCP 来源中的工具。每个工具的 schema 位于 mcp/<data_source>/_tools/。

        结果也会保存到 mcp/<data_source>/_tools_results/。

        Args:
            data_source: 来源名称，与 _sources/ 中的名称相同。
            utility_tool: 工具名称，与 mcp/<data_source>/_tools/ 中的名称相同。
            user_input: 工具的参数。
        """
        if not shutil.which("stash"):
            raise RuntimeError("此计算机的 PATH 中没有 stash 命令。")
        output_data = subprocess.run(
            ["stash", "tool", "call", mount, f"{data_source}/{utility_tool}", "--input", json.dumps(user_input)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if output_data.returncode != 0:
            raise RuntimeError(output_data.stderr.strip() or f"stash 以代码 {output_data.returncode} 退出")
        return output_data.stdout

    return [list_context, context_read, context_search, context_call]


def ask(agent, question: str, budget: int) -> None:
    with Stopwatch() as c:
        outcome = agent(question, limits={"total_tokens": budget})
    measurement = take_measurement("question", outcome, c.seconds)
    if outcome.stop_reason.startswith("limit_"):
        print(f"\n[已耗尽 {budget} token 的预算（{outcome.stop_reason}）；将根据已查明的内容作答]")
        final = close_with_what_exists(agent)
        print(f"\n{str(final).strip()}")
        # 收尾回答会进入会话，以便继续进行对话。
        agent.messages.append({"role": "user", "content": [{"text": "（预算已耗尽：总结已经查明的内容）"}]})
        agent.messages.append(final.message)
    print(f"\n[{measurement.line().strip()}  停止原因={outcome.stop_reason}]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="on_call", help="会话 id；使用相同的 id 可以恢复对话")
    parser.add_argument("--budget", type=int, default=20000, help="每个问题的 token 数（输入 + 输出）")
    parser.add_argument("--stash", help="由 Stash 挂载的目录，例如 /tmp/on-call-context")
    parser.add_argument("--mount", default="on_call", help="Stash 中 mount 的名称，用于调用工具")
    parser.add_argument("--question", help="只提问一次，然后退出")
    args = parser.parse_args()

    tools = list(TOOLS)
    prompt = PROMPT
    if args.stash:
        tools += tools_from_stash(Path(args.stash), args.mount)
        prompt += STASH_PROMPT

    agent = create_assistant(
        tools=tools,
        prompt=prompt,
        session_manager=FileSessionManager(session_id=args.session, storage_dir=str(OUTPUT / "lab_sessions")),
        plugins=[ContextOffloader(storage=FileStorage(str(OUTPUT / "lab_artifacts")))],
        callback_handler=ShowSteps(),
    )
    print(f"会话 {args.session!r}：之前有 {len(agent.messages)} 条消息。预算：每个问题 {args.budget} token。")

    if args.question:
        ask(agent, args.question, args.budget)
        return
    print("请输入问题（或输入 'exit'）。")
    while True:
        try:
            question = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"退出", "exit", "quit"}:
            break
        if question:
            ask(agent, question, args.budget)


if __name__ == "__main__":
    main()
