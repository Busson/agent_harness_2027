"""模块 3：使用 Background Tasks 执行一项长时间运行的后台任务。

交付报告需要 20 秒。在前台运行时，智能体循环会停止并等待。
在后台运行时，调用会立即返回任务已启动的提示，模型继续处理其他问题，
结果准备就绪后会自动到达：Strands 会像模型调用 manage_background_task 来获取结果一样交付结果。

方括号中的秒数表示每个步骤发生的时间。

请从 source/zh 文件夹运行：
    python -m module_3.background
"""

from strands import Agent

from common.metrics import Stopwatch, take_measurement, table
from common.models import build_model
from common.steps import ShowSteps
from module_3.internal_base import search_orders, generate_delivery_report

QUESTION = (
    "生成 2026 年 11 月的交付报告。"
    "在此期间，告诉我有多少个订单正在运输中，以及它们的总金额。"
)

# always：这些工具始终在后台运行。
# agentic：模型通过 Strands 添加到工具中的额外参数进行选择。
# never：从不运行。这里仅将报告放到后台运行，模型不做任何选择。
BACKGROUND = {"always": [generate_delivery_report], "agentic": []}


def run(label: str, background_tasks) -> object:
    agent = Agent(
        model=build_model(),
        tools=[search_orders, generate_delivery_report],
        background_tasks=background_tasks,
        callback_handler=ShowSteps(show_time=True),
    )
    print(f"\n=== {label}")
    with Stopwatch() as elapsed_time:
        outcome = agent(QUESTION)
    print()
    return take_measurement(label, outcome, elapsed_time.seconds)


def main() -> None:
    measures = [run("前台", None), run("后台", BACKGROUND)]
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
