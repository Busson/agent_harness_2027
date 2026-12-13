"""Module 2, lab: a harness that finds the slowest test and explains the cause.

The same task runs in harness variants, and the script compares accuracy, model calls,
tokens, and time. Each variant changes only one piece to measure its value.

The harness works inside module_2/example_repo: it runs pytest, reads the code, and
responds. The shell actually runs on your machine (module 8 covers isolation).

Run from the source/en directory:
    python -m module_2.slow_test                         # "complete" variant
    python -m module_2.slow_test without-subagent with-skill  # whichever variants you want
    python -m module_2.slow_test --every                  # all, in sequence
    python -m module_2.slow_test --list_items                 # what each variant changes
"""

import os
import sys
from pathlib import Path

from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from common.metrics import Stopwatch, take_measurement, table
from common.models import model_label

HERE = Path(__file__).resolve().parent
REPO = HERE / "example_repo"
SKILLS = str(HERE / "skills")

TASK = (
    "Find the slowest test in this repository and explain the cause. "
    "Give the test name, the measured time, and the cause in the code, with file and line. "
    "Do not alter any files."
)
CORRECT_ANSWER = "test_unique_skus_large_catalog"

# Extra part of the lab: the same request written as strict rules or as an objective.
RULES_PROMPT = """MANDATORY RULES. Follow all of them, always, without exception.
1. ALWAYS run first: python -m pytest --durations=10 -p node:cacheprovider
2. NEVER read more than three files.
3. NEVER use the internet.
4. NEVER alter files.
5. ALWAYS cite the file and line of the cause.
6. ALWAYS report the time in seconds with two decimal places.
7. Respond in EXACTLY four lines: test, time, cause, fix.
8. Do NOT use markdown, lists, or bold.
9. If you are not sure, write I DON'T KNOW.
10. NEVER delegate the task to another agent."""

OBJECTIVES_PROMPT = """The team wants to speed up this project's test suite. A good answer
points out the slowest test with the measured time and the cause in the code, with file and line,
so that someone can fix it without repeating the investigation. Do not alter files."""

# Everything that is disabled to avoid hindering the comparison: memory and disk sessions would make one
# run learn from the previous one; skills are included only in the variants that request them.
BASE = {"memory": False, "session": False, "skills": False, "callback_handler": None}

VARIANTS: dict[str, tuple[str, dict]] = {
    "complete": ("all harness defaults", {}),
    "without-web": ("without web_fetch and web_search", {"builtin_tools": {"web_fetch": False, "web_search": False}}),
    "with-skill": ("with the test-profile skill", {"skills": SKILLS}),
    "without-subagent": ("without the auxiliary subagent", {"builtin_tools": {"subagent": False}}),
    "with-tasks": ("with the task list (todo_write)", {"plugins": [Todos()]}),
    "model-alt": ("with the STRANDS_MODEL_ALT model", {"model": os.environ.get("STRANDS_MODEL_ALT")}),
    "rules": ("domain prompt as strict rules", {"instructions": RULES_PROMPT}),
    "objectives": ("domain prompt as objective + skill", {"instructions": OBJECTIVES_PROMPT, "skills": SKILLS}),
}


def run(name: str):
    _, adjustments = VARIANTS[name]
    options = {**BASE, "model": model_label(), **adjustments}
    if not options["model"]:
        sys.exit("The model-alt variant requires STRANDS_MODEL_ALT in .env.")
    agent = create_harness(**options)
    with Stopwatch() as c:
        outcome = agent(TASK)
    text = str(outcome)
    succeeded = CORRECT_ANSWER in text
    print(f"\n=== {name} ({options['model']})")
    print(text.strip())
    print(f"  tools: {', '.join(outcome.metrics.tool_metrics) or 'none'}")
    print(f"  got the test right: {'yes' if succeeded else 'NO'}")
    return take_measurement(f"{name} {'ok' if succeeded else 'error'}", outcome, c.seconds)


def main(arguments: list[str]) -> None:
    if "--list_items" in arguments:
        for name, (description, _) in VARIANTS.items():
            print(f"{name:<15} {description}")
        return
    labels = list(VARIANTS) if "--every" in arguments else [a for a in arguments if not a.startswith("-")]
    labels = labels or ["complete"]
    unknowns = [n for n in labels if n not in VARIANTS]
    if unknowns:
        sys.exit(f"Unknown variant: {', '.join(unknowns)}. See --list_items.")

    os.chdir(REPO)  # the shell and file tools work from here
    measures = [run(name) for name in labels]
    print("\n" + table(measures))


if __name__ == "__main__":
    main(sys.argv[1:])
