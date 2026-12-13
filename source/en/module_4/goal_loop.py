"""Module 4: GoalLoop, the lightweight version of "the builder is not the judge".

GoalLoop is a plugin: after each response, it checks whether it meets a goal. If it
doesn't, it returns the reason to the agent as a new message, and the agent tries again until it passes,
until max_attempts, or until the timeout. The goal can be:
  - text, judged by a judge agent that the plugin creates using the agent's own model;
  - one of your functions, which returns True or {"passed": False, "feedback": "..."}.

Here the agent writes the status page note for incident INC-4127.

Run from the source/en folder:
    python -m module_4.goal_loop
"""

import re

from strands import Agent
from strands.vended_plugins.goal import GoalLoop

from common.models import build_model
from module_4.incident import read_alert

ORDER = "Write the status page note about incident INC-4127 for the store's customers."

# Goal in natural language: the judge is another agent, with judge instructions.
OBJECTIVE = (
    "At most 3 sentences, without technical jargon (nothing about pool, deploy, 503, SEV), stating the impact on "
    "the customer, what is being done, and the time of the next update."
)


def validate(response_data, agent) -> bool | dict:
    """Goal as a function: checks what can be checked without a model.

    The feedback is returned to the agent: it needs to say what is wrong and what to do.
    """
    text = " ".join(block["text"] for block in response_data["content"] if "text" in block)
    problems = []
    sentences = len(re.findall(r"[.!?](\s|$)", text))
    if sentences > 3:
        problems.append(f"the note has {sentences} sentences; rewrite it with no more than 3, without a title")
    # A time near "update": any time would let the incident start time pass.
    if not re.search(r"update\w*\W+(\w+\W+){0,6}?(at\s+)?\d{1,2}(h|:)\d{0,2}", text, re.IGNORECASE):
        problems.append("state the time of the next update, such as 15h30")
    forbidden = [p for p in ("pool", "deploy", "503", "sev", "rollback") if p in text.lower()]
    if forbidden:
        problems.append(f"remove the technical terms: {', '.join(forbidden)}")
    return True if not problems else {"passed": False, "feedback": "; ".join(problems)}


def run(label: str, objective) -> None:
    loop = GoalLoop(goal=objective, max_attempts=3, timeout=120)
    agent = Agent(
        model=build_model(),
        system_prompt="You write announcements for customers of an online store.",
        tools=[read_alert],
        plugins=[loop],
        callback_handler=None,
    )
    response_data = agent(ORDER)
    outcome = loop.last_result(agent)
    print(f"\n=== {label}: {'passed' if outcome.passed else 'did not pass'} "
          f"in {len(outcome.attempts)} attempt(s), stopped because: {outcome.stop_reason}")
    for attempt_count in outcome.attempts:
        situation = "passed" if attempt_count.passed else f"failed: {attempt_count.feedback}"
        print(f"  attempt {attempt_count.attempt}: {situation}")
    print(f"\n{response_data}")


def main() -> None:
    run("text goal, with judge", OBJECTIVE)
    run("function goal", validate)


if __name__ == "__main__":
    main()
