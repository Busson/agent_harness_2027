"""Module 4, pattern 2: workflow in code.

When the steps are known and the order is fixed, you do not need a multi-agent framework:
it is Python calling agents, one after another, and passing the text along. It is the cheapest
and easiest pattern to debug. The trade-off is rigidity: a case that requires another path will not fit.

Run from the source/en folder:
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
        # Step 1: triage, with the alert and the runbook.
        triage = agent("You perform incident triage. Be brief.", [read_alert, runbook_read])
        used.append(triage)
        summary = str(triage(f"{TASK}\nFor now, just summarize the symptom, start time, and severity."))
        print(f"[triage]\n{summary}\n")

        # Step 2: each specialist, in sequence, with the triage summary.
        findings = []
        for name, (prompt, tools) in SPECIALISTS.items():
            specialist = agent(prompt, tools)
            used.append(specialist)
            finding = str(specialist(f"Incident:\n{summary}"))
            findings.append(f"{name}:\n{finding}")
            print(f"[{name}]\n{finding}\n")

        # Step 3: diagnosis, bringing everything together.
        diagnosis = agent("You finalize incident diagnoses. Be brief.", [])
        used.append(diagnosis)
        final = str(diagnosis(f"{TASK}\n\nTriage:\n{summary}\n\nFindings:\n" + "\n\n".join(findings)))
    print(f"[diagnosis]\n{final}\n")
    print(f"accuracy: {accuracy(final)}")
    user_input = sum(a.event_loop_metrics.accumulated_usage["inputTokens"] for a in used)
    output_data = sum(a.event_loop_metrics.accumulated_usage["outputTokens"] for a in used)
    calls = sum(a.event_loop_metrics.cycle_count for a in used)
    print(Measure("workflow", calls, user_input, output_data, elapsed_time.seconds).line())


if __name__ == "__main__":
    main()
