"""模块 4，练习：跨会话的长期运行智能体。

每个会话开始时都不会记得之前的内容。将会话连接起来的是项目文件夹中的文件：
JSON 功能列表、进度记录和 git。

  start  初始智能体使用专用提示词准备项目：复制 trio_app.py 中的 app，写入
           features.json（全部未通过）、progress.md、初始化脚本，并完成首次提交。
  session   代码智能体完成一个功能：根据文件获取指导，实现功能、测试，将 "passes": true
           写入文件，并留下提交和记录。GoalLoop 通过读取文件检查结果，如果会话未完成约定，
           则返回原因。

这是同一个 create_harness 的两种配置，没有记忆，也没有保存的会话：特意如此设计，
会话之间唯一的连接就是写入项目的内容。

在 source/zh 文件夹中、运行 trio_app.py 之后执行：
    python -m module_4.long_sessions start
    python -m module_4.long_sessions session
    python -m module_4.long_sessions session
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from strands.vended_plugins.goal import GoalLoop
from strands_harness import create_harness

from common.metrics import Stopwatch, take_measurement
from common.models import model_label
from common.steps import ShowSteps

OUTPUT = Path(__file__).resolve().parent / "output_data"
PROJECT = OUTPUT / "project"
LIST = PROJECT / "features.json"

OBJECTIVE = (
    "改进此文件夹中的待办事项列表 app。除了添加、完成和筛选之外，"
    "它还必须支持编辑任务文本、显示未完成任务的数量，并一次性清除已完成的任务。"
)

INITIALIZER = """你要为一个由另一个智能体分多个会话完成的项目做准备，该智能体不会
记得不同会话之间的任何内容。准备当前文件夹：
1. features.json：一个对象列表，每个对象包含 {"id", "description", "test_steps", "passes"}，
   覆盖已有功能和目标中的新功能，每个功能一个对象，并将所有对象的 "passes": false。
2. progress.md：项目状态以及如何继续。
3. 一个运行测试的初始化脚本（Windows 上为 init.ps1，其他系统上为 init.sh）。
4. git init，并将所有内容完成首次提交。
不要实现任何新功能。"""

ENCODER = """你正在一个分多个会话完成的项目中工作，并且不记得之前的内容。
先获取项目状态：读取 git log、progress.md 和 features.json，并运行初始化脚本。
然后只完成一个功能，即第一个 "passes": false 的功能：实现它，编写或调整它的测试，
并进行端到端测试。只有这样才能将该功能的 "passes" 改为 true。
在 features.json 中，你只能修改 "passes" 字段：不得删除、重写或重新排序项目。
最后在 progress.md 中写一段简短记录，并完成一次提交。"""


def harness(usage_instructions: str, plugins: list | None = None):
    return create_harness(
        model=model_label(),
        instructions=usage_instructions,  # 添加到 harness 合约中，而不是替换合约
        builtin_tools=["shell", "read", "write", "edit"],
        memory=False,
        session=False,
        skills=False,
        plugins=plugins or [],
        callback_handler=ShowSteps(input_limit=120, show_time=True),
    )


def read_list() -> list[dict]:
    return json.loads(LIST.read_text(encoding="utf-8")) if LIST.exists() else []


def commits() -> int:
    output_data = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=PROJECT, capture_output=True, text=True)
    return int(output_data.stdout.strip() or 0) if output_data.returncode == 0 else 0


def create_validator(before: list[dict], commits_before: int):
    """构建 GoalLoop 的验证逻辑：检查文件中是否符合与代码智能体约定的内容。"""

    def no_passes(item_collection: list[dict]) -> list[dict]:
        return [{k: v for k, v in item.items() if k != "passes"} for item in item_collection]

    def validate(response_data, agent) -> bool | dict:
        try:
            after = read_list()
        except json.JSONDecodeError as error:
            return {"passed": False, "feedback": f"features.json 不是有效的 JSON：{error}。请修复该文件。"}
        problems = []
        if no_passes(after) != no_passes(before):
            problems.append("features.json 除 passes 字段外发生了变化；请将项目恢复原样")
        new = sum(i["passes"] for i in after) - sum(i["passes"] for i in before)
        if new != 1:
            problems.append(f"本会话有 {new} 个功能变为 true；约定是恰好 1 个")
        if commits() <= commits_before:
            problems.append("没有新的提交；请提交本会话的工作")
        return True if not problems else {"passed": False, "feedback": "; ".join(problems)}

    return validate


def start() -> None:
    if PROJECT.exists():
        shutil.rmtree(PROJECT, onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))  # .git 中有只读文件
    app = OUTPUT / "app"
    if app.exists():
        shutil.copytree(app, PROJECT)
    else:
        PROJECT.mkdir(parents=True)
        print("警告：module_4/output_data/app 不存在；项目将从空项目开始。请先运行 trio_app.py。")
    os.chdir(PROJECT)  # harness 工具在当前文件夹中运行
    agent = harness(INITIALIZER)
    with Stopwatch() as elapsed_time:
        outcome = agent(f"项目目标：{OBJECTIVE}")
    print("\n\n" + take_measurement("初始智能体", outcome, elapsed_time.seconds).line())
    summary()


def session() -> None:
    if not LIST.exists():
        sys.exit("请先运行：python -m module_4.long_sessions start")
    os.chdir(PROJECT)
    validator = GoalLoop(goal=create_validator(read_list(), commits()), max_attempts=3, timeout=900)
    agent = harness(ENCODER, plugins=[validator])
    with Stopwatch() as elapsed_time:
        outcome = agent("继续项目。")
    final = validator.last_result(agent)
    print(f"\n\nGoalLoop：{'通过' if final.passed else '未通过'}，共 {len(final.attempts)} 次尝试")
    for attempt_count in final.attempts:
        if not attempt_count.passed:
            print(f"  第 {attempt_count.attempt} 次尝试未通过：{attempt_count.feedback}")
    print(take_measurement("会话", outcome, elapsed_time.seconds).line())
    summary()


def summary() -> None:
    item_collection = read_list()
    print(f"\n功能：{sum(i['passes'] for i in item_collection)} / {len(item_collection)} 个通过")
    for item in item_collection:
        print(f"  [{'x' if item['passes'] else ' '}] {item['id']}：{item['description']}")
    log = subprocess.run(["git", "log", "--oneline"], cwd=PROJECT, capture_output=True, text=True, encoding="utf-8")
    print("\ngit log：\n" + log.stdout)


if __name__ == "__main__":
    shell_command = sys.argv[1] if len(sys.argv) > 1 else ""
    if shell_command == "start":
        start()
    elif shell_command == "session":
        session()
    else:
        sys.exit("使用：python -m module_4.long_sessions start | session")
