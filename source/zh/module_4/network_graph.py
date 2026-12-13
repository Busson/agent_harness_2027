"""模块 4，模式 3：Graph。

路径预先声明为节点和边：

    triage ──┬── log_analyst ─────┐
              ├── metrics_analyst ─┼── diagnosis
              └── change_analyst ─┘

三个分析员彼此不依赖，因此会并行运行。每个节点都会接收原始任务，以及它所依赖节点的输出。运行时不会有人决定路径：除非使用条件边（参见 trio_app.py），否则每轮运行的路径都相同。

请从 source/zh 文件夹运行：
    python -m module_4.network_graph
"""

from strands import Agent
from strands.multiagent import GraphBuilder

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read


def create_graph():
    triage = Agent(
        name="triage",
        model=build_model(),
        system_prompt="你负责进行事件分诊。请阅读告警和 runbook，并在不超过 6 行的内容中总结症状、开始时间和严重性。",
        tools=[read_alert, runbook_read],
        callback_handler=None,
    )
    analysts = [
        Agent(name=name, model=build_model(), system_prompt=prompt, tools=tools, callback_handler=None)
        for name, (prompt, tools) in SPECIALISTS.items()
    ]
    diagnosis = Agent(
        name="diagnosis",
        model=build_model(),
        system_prompt="你负责完成事件诊断。根据分诊结果和分析员的发现，回答：严重性、带有证据的根本原因，以及建议采取的第一项行动。请简明扼要。",
        callback_handler=None,
    )

    builder = GraphBuilder()
    builder.add_node(triage, "triage")
    for analyst in analysts:
        builder.add_node(analyst, analyst.name)
        builder.add_edge("triage", analyst.name)
    builder.add_node(diagnosis, "diagnosis")
    for analyst in analysts:
        builder.add_edge(analyst.name, "diagnosis")
    builder.set_entry_point("triage")
    # 限制：没有智能体循环的图不需要这些限制，但养成这个习惯比较好。
    builder.set_execution_timeout(300)
    builder.set_max_node_executions(10)
    return builder.build(), [triage, *analysts, diagnosis]


def resolve():
    """运行该模式，并返回（响应文本、测量结果）。"""
    network_graph, agents = create_graph()
    with Stopwatch() as elapsed_time:
        outcome = network_graph(TASK)
    order = " → ".join(node.node_id for node in outcome.execution_order)
    print(f"执行顺序：{order}")
    text = str(outcome.results["diagnosis"].result)
    return text, take_measurement("graph", outcome, elapsed_time.seconds, calls=model_calls(agents))


if __name__ == "__main__":
    text, measurement = resolve()
    print(f"\n{text}\n")
    print(f"正确率：{accuracy(text)}")
    print(measurement.line())
