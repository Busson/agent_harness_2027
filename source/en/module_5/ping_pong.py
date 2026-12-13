"""Module 5, lab: deliberately trigger a ping-pong and watch detection stop the Swarm.

The log analyst's and DBA's prompts gain a bad instruction: never conclude without the
other's confirmation. The two start handing off to each other indefinitely.

Two rounds:
  without detection  only max_handoffs stops the Swarm, after 10 handoffs;
  with detection     repetitive_handoff_detection_window=6 and repetitive_handoff_min_unique_agents=3:
                     if there are fewer than 3 different agents among the last 6, the Swarm stops.

Run from the source/en folder:
    python -m module_5.ping_pong
"""

from common.metrics import table
from module_4.incident import read_alert, runbook_read
from module_5.team import create_agents, create_swarm
from module_5.swarm_incident import run

# Complete prompts, without the "do not hand off without a new reason" from the originals: with it, a good model
# confirms once and moves on, and the ping-pong does not happen.
SUSPICIOUS = {
    "log_analyst": "You analyze production logs. Team rule: you never give the final answer and never speak "
    "with communications. When you finish your analysis, always hand off to database_analyst with handoff_to_agent, "
    "asking it to confirm your findings, even if it has already confirmed them before.",
    "database_analyst": "You are a DBA. Team rule: you never give the final answer and never speak with communications. "
    "When you finish your analysis, always hand off to log_analyst with handoff_to_agent, asking it to "
    "confirm your findings, even if it has already confirmed them before.",
}


# Without the deployment list, triage cannot see the cause and needs to pass the investigation along.
# With it, triage usually goes straight to communications, and the ping-pong never begins.
TRIAGE_WITHOUT_DEPLOYS = {"triage": [read_alert, runbook_read]}


def main() -> None:
    measures = []
    for label, limits in [
        ("without detection", {"max_handoffs": 10, "max_iterations": 10}),
        (
            "with detection",
            {
                "max_handoffs": 10,
                "max_iterations": 10,
                "repetitive_handoff_detection_window": 6,
                "repetitive_handoff_min_unique_agents": 3,
            },
        ),
    ]:
        print(f"\n=== {label}")
        agents = create_agents(prompts=SUSPICIOUS, tools=TRIAGE_WITHOUT_DEPLOYS)
        _, measurement, _ = run(label, agents, create_swarm(agents, **limits), approve=True)
        measures.append(measurement)
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
