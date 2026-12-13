"""模块 4，练习：将规划器、生成器和评估器作为 Graph。

    规划器 ── 生成器 ── 评估器 ──┐
                         ▲                  │ 未通过
                         └──────────────────┘

构建者不负责评判：评估器是另一个智能体，并被指示保持怀疑。只有当评定结果为 REJECTED
时，才会沿着评估器返回生成器的边继续执行。执行次数和时间限制可确保智能体循环终止。

应用位于 module_4/output_data/app：index.html（界面）、tasks.js（在浏览器和 Node 中运行的逻辑）
以及 tasks.test.js（使用 node:test 的测试）。需要 Node.js。

在 source/zh 文件夹中运行：
    python -m module_4.trio_app
然后在浏览器中打开 module_4/output_data/app/index.html。
"""

import shutil
import subprocess
from pathlib import Path

from strands import Agent, tool
from strands.multiagent import GraphBuilder

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from common.steps import ShowSteps

APP = Path(__file__).resolve().parent / "output_data" / "app"

ORDER = (
    "一个包含三项功能的任务列表：添加任务、将任务标记为已完成，以及在全部、未完成和已完成任务之间进行筛选。任务保存在浏览器中。"
)


def _inside_app(file_path: str) -> Path:
    target = (APP / file_path).resolve()
    if APP.resolve() not in target.parents:
        raise ValueError(f"{file_path!r} 超出了应用文件夹。请使用相对路径，例如 'tasks.js'。")
    return target


@tool
def write_file(file_path: str, content: str) -> str:
    """创建或替换应用文件。

    Args:
        path: 相对于应用文件夹的路径，例如 "index.html" 或 "CONTRACT.md"。
        content: 文件的完整内容。
    """
    target = _inside_app(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"{file_path} 已保存（{len(content)} 个字符）。"


@tool
def read_file(file_path: str) -> str:
    """读取应用文件。

    Args:
        path: 相对于应用文件夹的路径，例如 "tasks.js"。
    """
    target = _inside_app(file_path)
    if not target.exists():
        raise ValueError(f"{file_path!r} 不存在。文件：{', '.join(_list()) or '无'}。")
    return target.read_text(encoding="utf-8")


@tool
def list_files() -> list[str]:
    """列出应用文件。"""
    return _list()


@tool
def run_tests() -> str:
    """使用 `node --test` 运行应用测试，并返回输出以及通过和失败的数量。"""
    if not shutil.which("node"):
        raise RuntimeError("未找到 Node.js。请安装 Node 22 以运行测试。")
    process = subprocess.run(
        ["node", "--test"], cwd=APP, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    output_data = (process.stdout + process.stderr).strip()
    return output_data[-4000:] or f"node --test 已以代码 {process.returncode} 结束，但没有输出。"


def _list() -> list[str]:
    return sorted(str(p.relative_to(APP)).replace("\\", "/") for p in APP.rglob("*") if p.is_file())


PLANNER = """你是规划器。将请求转换为一个小型 Web 应用的产品规格：
用户能看到什么、能做什么，每项功能的验收标准，以及边界情况。
除以下强制结构外，不要决定实现技术细节：
index.html（界面，不依赖外部依赖）、tasks.js（逻辑，使用可在浏览器和 Node 中运行的纯函数，并在存在 module.exports 时导出）
以及 tasks.test.js（使用 node:test 的测试）。
只用规格说明作答，最多 40 行。"""

GENERATOR = """你是生成器。根据规格在应用文件夹中构建应用。
编程前，先写入 CONTRACT.md：说明你将交付的内容，以及评估器如何验证每一项。
然后写入 index.html、tasks.js 和 tasks.test.js，运行测试并修复问题，直到测试通过。
如果收到未通过的评估，请修复其中的每个问题并更新契约。
最后用最多 5 行总结你所做的工作。"""

EVALUATOR = """你是评估器，而且持怀疑态度：生成器往往会觉得自己还没完成就已经结束了。
阅读规格说明、CONTRACT.md 和所有文件，运行测试，并在代码中核对契约的每一项。按照以下标准分别给出 1 到 5 的评分：
- 功能：三项功能均可正常工作，测试通过并且确实覆盖了这些功能；
- 深度：规格说明中的边界情况（空任务或仅包含空格的任务、重新加载后的持久化）；
- 设计：界面清晰，状态可见（活动筛选条件、已完成任务、空列表）；
- 代码：易读、没有重复，逻辑与界面分离。
所有标准都达到 4 才算通过。低于该分数时，具体且可验证地列出需要修复的内容。
不要因为印象良好就通过：未核查的内容不算。如果规格说明中的某项行为没有自动化测试证明，包括持久化（在测试中模拟 localStorage），该项标准最高只能得 3 分：
你自己记录的限制不能变成通过依据。
最后单独一行，必须严格写成：VERDICT: APPROVED 或 VERDICT: REJECTED"""


def rejected(current_state) -> bool:
    """评估器 → 生成器边的条件：仅当最近一次评定结果为 REJECTED 时才继续。"""
    outcome = current_state.results.get("evaluator")
    return outcome is not None and "VERDICT: REJECTED" in str(outcome.result).upper()


def main() -> None:
    if APP.exists():
        shutil.rmtree(APP)
    APP.mkdir(parents=True)

    planner = Agent(name="planner", model=build_model(), system_prompt=PLANNER, callback_handler=None)
    generator = Agent(
        name="generator",
        model=build_model(max_tokens=16000),
        system_prompt=GENERATOR,
        tools=[write_file, read_file, list_files, run_tests],
        callback_handler=ShowSteps(input_limit=80, show_time=True),
    )
    evaluator = Agent(
        name="evaluator",
        model=build_model(),
        system_prompt=EVALUATOR,
        tools=[read_file, list_files, run_tests],
        callback_handler=ShowSteps(input_limit=80, show_time=True),
    )

    builder = GraphBuilder()
    builder.add_node(planner, "planner")
    builder.add_node(generator, "generator")
    builder.add_node(evaluator, "evaluator")
    builder.add_edge("planner", "generator")
    builder.add_edge("generator", "evaluator")
    builder.add_edge("evaluator", "generator", condition=rejected)
    builder.set_entry_point("planner")
    # 没有限制时，永远不通过的评估器会让智能体循环永远运行。
    builder.set_max_node_executions(7)  # 规划器 + 最多 3 轮生成器和评估器
    builder.set_execution_timeout(1500)
    builder.set_node_timeout(600)
    network_graph = builder.build()

    with Stopwatch() as elapsed_time:
        outcome = network_graph(ORDER)

    print("\n\n执行顺序：", " → ".join(node.node_id for node in outcome.execution_order))
    print("Graph 状态：", outcome.status.value)
    rounds = sum(1 for node in outcome.execution_order if node.node_id == "evaluator")
    print(f"评估轮次：{rounds}")
    print("文件：", ", ".join(_list()))
    print(take_measurement("trio", outcome, elapsed_time.seconds, calls=model_calls([planner, generator, evaluator])).line())


if __name__ == "__main__":
    main()
