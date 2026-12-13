"""课程始终比较的指标：模型调用次数、token 数量和耗时。

用法：
    with Stopwatch() as c:
        outcome = agent("question")
    print(summary(outcome, c.seconds))
"""

import time
from dataclasses import dataclass


class Stopwatch:
    """测量 `with` 代码块的墙钟时间。"""

    def __enter__(self) -> "Stopwatch":
        self._start = time.perf_counter()
        self.seconds = 0.0
        return self

    def __exit__(self, *_exc: object) -> None:
        self.seconds = time.perf_counter() - self._start


@dataclass
class Measure:
    label: str
    model_calls: int
    input_tokens: int
    output_tokens: int
    seconds: float

    def line(self) -> str:
        return (
            f"{self.label:<28} 调用次数={self.model_calls:<3} "
            f"输入={self.input_tokens:<7} 输出={self.output_tokens:<6} 耗时={self.seconds:.1f}s"
        )


def take_measurement(label: str, outcome, seconds: float, calls: int | None = None) -> Measure:
    """从 AgentResult（或多智能体结果）中提取指标。

    对于 AgentResult，使用 invocation_context.usage：只统计本次智能体调用，
    包括嵌套调用，例如子智能体的调用。

    多智能体结果（Graph、Swarm）会提供汇总后的 token 数量，但不会提供模型调用次数：
    请通过 `calls` 传入该次数，例如使用 model_calls(agents)。
    """
    execution_context = getattr(outcome, "invocation_context", None)
    if execution_context is not None:
        usage_mode = execution_context.usage
        return Measure(
            label=label,
            model_calls=usage_mode.get("turns_taken", 0),
            input_tokens=usage_mode.get("inputTokens", 0),
            output_tokens=usage_mode.get("outputTokens", 0),
            seconds=seconds,
        )
    usage_mode = getattr(outcome, "accumulated_usage", None)
    cycles = 0
    metrics = getattr(outcome, "metrics", None)
    if metrics is not None and hasattr(metrics, "accumulated_usage"):
        usage_mode = metrics.accumulated_usage
        cycles = metrics.cycle_count
    usage_mode = usage_mode or {}
    return Measure(
        label=label,
        model_calls=calls if calls is not None else cycles or getattr(outcome, "execution_count", 0),
        input_tokens=usage_mode.get("inputTokens", 0),
        output_tokens=usage_mode.get("outputTokens", 0),
        seconds=seconds,
    )


def model_calls(agents) -> int:
    """汇总为单次执行创建的智能体的模型调用次数（智能体循环的周期数）。"""
    return sum(agent.event_loop_metrics.cycle_count for agent in agents)


class CallCounter:
    """通过为每个智能体添加 hook，统计多个智能体的模型调用次数。

    当结果不包含该计数时使用，例如稍后恢复的 Swarm：
    每次恢复只会返回仅包含该次恢复部分的结果。
    """

    def __init__(self, agents) -> None:
        from strands.hooks import AfterModelCallEvent

        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        for agent in agents:
            agent.add_hook(self._count, AfterModelCallEvent)

    def _count(self, event_record) -> None:
        self.calls += 1

    def calculate_total(self, outcome) -> None:
        """汇总多智能体结果中的 token 数量（每次执行或恢复调用一次）。"""
        usage_mode = getattr(outcome, "accumulated_usage", None) or {}
        self.input_tokens += usage_mode.get("inputTokens", 0)
        self.output_tokens += usage_mode.get("outputTokens", 0)

    def measurement(self, label: str, seconds: float) -> Measure:
        return Measure(label, self.calls, self.input_tokens, self.output_tokens, seconds)


def table(measures: list[Measure]) -> str:
    """每个指标占一行，可直接打印。"""
    return "\n".join(m.line() for m in measures)
