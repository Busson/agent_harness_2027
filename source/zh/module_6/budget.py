"""模块 6：回合数和 token 限制、取消，以及预算用尽时的有用响应。

限制在 `limits` 中传入每次调用。当达到其中一个限制时，智能体循环会在下一个回合开始时停止，
没有例外，原因会记录在 `outcome.stop_reason` 中：limit_turns、limit_total_tokens
或 limit_output_tokens。取消信号来自外部，通过传入 `cancel_signal` 的 threading.Event
触发，最终的 stop_reason 为 "cancelled"。

停止还不够：最后一条消息通常是工具请求，没有给人的文本。函数 close_with_what_exists()
会再进行一次不使用工具的调用，带上截至当时的对话，并要求根据已经查明的内容和仍未核实的内容，
给出最佳可能响应。

请从 source/zh 文件夹运行：
    python -m module_6.budget
"""

import threading

from strands import Agent

from common.metrics import Stopwatch, Measure, take_measurement
from module_6.virtual_assistant import PROMPT, TASK, accuracy, create_assistant

CLOSING = (
    "这次调查的预算已经用尽，无法再使用工具。请根据上面已经查明的内容，回答值班人员：已经知道的情况（附上证据）、最有可能的原因，以及仍需核实的内容。"
)


def close_with_what_exists(agent: Agent):
    """在达到限制而停止的对话基础上，再进行一次不使用工具的模型调用。"""
    messages = [dict(m) for m in agent.messages]
    # 对话可能以没有结果的工具请求结束（智能体循环在执行该工具前就停止了）。
    # 模型要求每个请求都有一个结果，因此移除这个请求。
    if messages and messages[-1]["role"] == "assistant":
        without_order = [b for b in messages[-1]["content"] if "toolUse" not in b]
        messages[-1] = {**messages[-1], "content": without_order}
        if not without_order:
            messages.pop()
    writer = Agent(
        model=agent.model,
        system_prompt=PROMPT,
        messages=messages,
        callback_handler=None,
    )
    return writer(CLOSING)


def calculate_total(*measures: Measure, label: str) -> Measure:
    return Measure(
        label,
        sum(m.model_calls for m in measures),
        sum(m.input_tokens for m in measures),
        sum(m.output_tokens for m in measures),
        sum(m.seconds for m in measures),
    )


def run(label: str, limits=None, cancel_after: float | None = None) -> None:
    agent = create_assistant()
    signal = threading.Event()
    if cancel_after is not None:
        threading.Timer(cancel_after, signal.set).start()
    with Stopwatch() as c:
        outcome = agent(TASK, limits=limits, cancel_signal=signal)
    measurement = take_measurement(label, outcome, c.seconds)
    text = str(outcome).strip()
    line = f"{measurement.line()} 停止原因={outcome.stop_reason:<19}"

    if outcome.stop_reason != "end_turn":
        print(f"--- {label}：因 {outcome.stop_reason} 停止；停止时的文本：{len(text)} 个字符")
        with Stopwatch() as c2:
            final = close_with_what_exists(agent)
        closing = take_measurement("收尾", final, c2.seconds)
        text = str(final).strip()
        total = calculate_total(measurement, closing, label=f"{label} + 收尾")
        line += f"\n{total.line()} 停止原因=end_turn"
    print(f"--- {label}\n{text}\n")
    SUMMARY.append(f"{line}  正确率 {accuracy(text)}")


SUMMARY: list[str] = []


def main() -> None:
    run("无限制")
    run("3 个回合的限制", limits={"turns": 3})
    run("8 千个 token 的限制", limits={"total_tokens": 8000})
    run("5 千个 token 的限制", limits={"total_tokens": 5000})
    run("4 s 后取消", cancel_after=4.0)
    print("\n".join(SUMMARY))


if __name__ == "__main__":
    main()
