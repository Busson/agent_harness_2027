"""模块 4，模式 2：代码中的工作流。

当步骤已知且顺序固定时，不需要多智能体 framework：
只需用 Python 依次调用智能体，并将文本传递下去。这是成本最低、最容易调试的模式。
代价是僵化：需要采用其他路径的情况无法适用。

在 source/zh 文件夹中运行：
    python -m module_4.workflow
"""

from strands import Agent

from common.metrics import Stopwatch, Measure
from common.models import build_model
from module_4.incident import SPECIALISTS, TASK, accuracy, read_alert, runbook_read


def agent(prompt: str, tools: list) -> Agent:
    return Agent(model=build_model(), system_prompt=prompt, tools=tools, callback_handler=None)


def main() -> None:
    used = []
    with Stopwatch() as elapsed_time:
        # 步骤 1：使用告警和 runbook 进行分诊。
        triage = agent("你负责进行事件分诊。请简明扼要。", [read_alert, runbook_read])
        used.append(triage)
        summary = str(triage(f"{TASK}\n目前只总结症状、开始时间和严重程度。"))
        print(f"[分诊]\n{summary}\n")

        # 步骤 2：依次调用每位专家，并提供分诊摘要。
        findings = []
        for name, (prompt, tools) in SPECIALISTS.items():
            specialist = agent(prompt, tools)
            used.append(specialist)
            finding = str(specialist(f"事件：\n{summary}"))
            findings.append(f"{name}：\n{finding}")
            print(f"[{name}]\n{finding}\n")

        # 步骤 3：汇总所有内容，得出诊断。
        diagnosis = agent("你负责完成事件诊断。请简明扼要。", [])
        used.append(diagnosis)
        final = str(diagnosis(f"{TASK}\n\n分诊：\n{summary}\n\n发现：\n" + "\n\n".join(findings)))
    print(f"[诊断]\n{final}\n")
    print(f"命中：{accuracy(final)}")
    user_input = sum(a.event_loop_metrics.accumulated_usage["inputTokens"] for a in used)
    output_data = sum(a.event_loop_metrics.accumulated_usage["outputTokens"] for a in used)
    calls = sum(a.event_loop_metrics.cycle_count for a in used)
    print(Measure("workflow", calls, user_input, output_data, elapsed_time.seconds).line())


if __name__ == "__main__":
    main()
