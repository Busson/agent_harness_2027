"""Measures that the course compares all the time: model calls, tokens, and time.

Usage:
    with Stopwatch() as c:
        outcome = agent("question")
    print(summary(outcome, c.seconds))
"""

import time
from dataclasses import dataclass


class Stopwatch:
    """Measures the wall-clock time of a `with` block."""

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
            f"{self.label:<28} calls={self.model_calls:<3} "
            f"input={self.input_tokens:<7} output={self.output_tokens:<6} time={self.seconds:.1f}s"
        )


def take_measurement(label: str, outcome, seconds: float, calls: int | None = None) -> Measure:
    """Extracts measurements from an AgentResult (or a multi-agent result).

    For an AgentResult, it uses invocation_context.usage: it counts only this call
    to the agent, including nested calls, such as those made by a subagent.

    A multi-agent result (Graph, Swarm) contains the summed tokens, but not the number of
    model calls: pass it in `calls`, for example with model_calls(agents).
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
    """Sums model calls (agent loop cycles) for agents created for a single execution."""
    return sum(agent.event_loop_metrics.cycle_count for agent in agents)


class CallCounter:
    """Counts model calls from multiple agents with a hook on each one.

    Useful when the result does not include this count, such as in a Swarm resumed after an
    interrupt, where each resumption returns a result containing only its own portion.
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
        """Adds the tokens from a multi-agent result (call once per execution or resumption)."""
        usage_mode = getattr(outcome, "accumulated_usage", None) or {}
        self.input_tokens += usage_mode.get("inputTokens", 0)
        self.output_tokens += usage_mode.get("outputTokens", 0)

    def measurement(self, label: str, seconds: float) -> Measure:
        return Measure(label, self.calls, self.input_tokens, self.output_tokens, seconds)


def table(measures: list[Measure]) -> str:
    """One line per measurement, ready to print."""
    return "\n".join(m.line() for m in measures)
