"""Module 6: turn and token limits, cancellation, and a useful response when the budget runs out.

Limits go in each call, in `limits`. When one of them is reached, the loop stops at the start
of the next turn, without exception, and the reason is recorded in `outcome.stop_reason`: limit_turns,
limit_total_tokens, or limit_output_tokens. Cancellation comes from outside, through a threading.Event
passed in `cancel_signal`, and ends with stop_reason "cancelled".

Stopping is not enough: the last message is usually a tool request, with no text for the person.
The close_with_what_exists() function makes one more call, without tools, using the conversation up to that point,
and asks for the best possible response based on what has already been determined and what remains to be verified.

Run from the source/en directory:
    python -m module_6.budget
"""

import threading

from strands import Agent

from common.metrics import Stopwatch, Measure, take_measurement
from module_6.virtual_assistant import PROMPT, TASK, accuracy, create_assistant

CLOSING = (
    "The budget for this investigation has run out, and no more tools can be used. Based on what has already been "
    "determined above, respond to the person on call: what is already known (with the evidence), the best "
    "hypothesis for the cause, and what still needs to be verified."
)


def close_with_what_exists(agent: Agent):
    """One more call to the model, without tools, about the conversation that stopped at the limit."""
    messages = [dict(m) for m in agent.messages]
    # The conversation may end with a tool request without a result (the loop stopped before
    # executing it). The model requires a result for each request, so that request is removed.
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
    line = f"{measurement.line()} stopped={outcome.stop_reason:<19}"

    if outcome.stop_reason != "end_turn":
        print(f"--- {label}: stopped because of {outcome.stop_reason}; text when stopping: {len(text)} characters")
        with Stopwatch() as c2:
            final = close_with_what_exists(agent)
        closing = take_measurement("closing", final, c2.seconds)
        text = str(final).strip()
        total = calculate_total(measurement, closing, label=f"{label} + closing")
        line += f"\n{total.line()} stopped=end_turn"
    print(f"--- {label}\n{text}\n")
    SUMMARY.append(f"{line}  accuracy {accuracy(text)}")


SUMMARY: list[str] = []


def main() -> None:
    run("no limit")
    run("3-turn limit", limits={"turns": 3})
    run("8-thousand-token limit", limits={"total_tokens": 8000})
    run("5-thousand-token limit", limits={"total_tokens": 5000})
    run("cancelled after 4 s", cancel_after=4.0)
    print("\n".join(SUMMARY))


if __name__ == "__main__":
    main()
