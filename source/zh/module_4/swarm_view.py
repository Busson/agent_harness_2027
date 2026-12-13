"""模块 4，模式 4：Swarm，仅作概览（模块 5 将完整介绍它）。

Swarm 中没有协调器，也没有边。每位专家都会获得一个工具，用于将工作交给另一位智能体（handoff_to_agent），
路径从任务中自然产生：当前轮到谁，由谁决定将工作交给谁，直到有人直接作答，不再继续转交。限制条件（max_handoffs、timeouts）
用于防止工作在智能体之间不断跳转。

请从 source/zh 文件夹运行：
    python -m module_4.swarm_view
"""

from strands import Agent
from strands.multiagent import Swarm

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read


def main() -> None:
    triage = Agent(
        name="triage",
        model=build_model(),
        system_prompt="你负责根据告警和 runbook 对事件进行分诊，并将调查工作交给分析师。掌握带有证据的根本原因的人负责完成响应：严重性、原因和第一项行动。",
        tools=[read_alert, runbook_read],
        callback_handler=None,
    )
    analysts = [
        Agent(name=name, model=build_model(), system_prompt=prompt, tools=tools, callback_handler=None)
        for name, (prompt, tools) in SPECIALISTS.items()
    ]
    agent_swarm = Swarm([triage, *analysts], entry_point=triage, max_handoffs=8, execution_timeout=300)

    with Stopwatch() as elapsed_time:
        outcome = agent_swarm(TASK)
    print("路径：", " → ".join(node.node_id for node in outcome.node_history))
    last = outcome.node_history[-1].node_id
    text = str(outcome.results[last].result)
    print(f"\n{text}\n\n正确：{accuracy(text)}")
    print(take_measurement("swarm", outcome, elapsed_time.seconds, calls=model_calls([triage, *analysts])).line())


if __name__ == "__main__":
    main()
