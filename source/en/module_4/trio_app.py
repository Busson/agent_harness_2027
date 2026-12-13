"""Module 4, exercise: planner, generator, and evaluator as a Graph.

    planner ── generator ── evaluator ──┐
                       ▲                │ rejected
                       └────────────────┘

The builder is not the judge: the evaluator is another agent, with instructions to be skeptical.
The evaluator's edge back to the generator is followed only if the verdict is REJECTED. The
execution and time limits ensure that the loop terminates.

The app is in module_4/output_data/app: index.html (the screen), tasks.js (the logic, which runs in the
browser and in Node), and tasks.test.js (the tests, using node:test). Node.js is required.

Run from the source/en folder:
    python -m module_4.trio_app
Then open module_4/output_data/app/index.html in the browser.
"""

import shutil
import subprocess
from pathlib import Path

from strands import Agent, tool
from strands.multiagent import GraphBuilder

from common.metrics import Stopwatch, model_calls, take_measurement
from common.models import build_model
from common.steps import ShowSteps

APP = Path(__file__).resolve().parent / "output_data" / "app"

ORDER = (
    "A task list with three features: add a task, mark it as completed, and filter "
    "between all, open, and completed. Tasks are saved in the browser."
)


def _inside_app(file_path: str) -> Path:
    target = (APP / file_path).resolve()
    if APP.resolve() not in target.parents:
        raise ValueError(f"{file_path!r} leaves the app folder. Use relative paths, such as 'tasks.js'.")
    return target


@tool
def write_file(file_path: str, content: str) -> str:
    """Creates or replaces an app file.

    Args:
        path: Path relative to the app folder, such as "index.html" or "CONTRACT.md".
        content: The entire file contents.
    """
    target = _inside_app(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"{file_path} saved ({len(content)} characters)."


@tool
def read_file(file_path: str) -> str:
    """Reads an app file.

    Args:
        path: Path relative to the app folder, such as "tasks.js".
    """
    target = _inside_app(file_path)
    if not target.exists():
        raise ValueError(f"{file_path!r} does not exist. Files: {', '.join(_list()) or 'none'}.")
    return target.read_text(encoding="utf-8")


@tool
def list_files() -> list[str]:
    """Lists the app files."""
    return _list()


@tool
def run_tests() -> str:
    """Runs the app tests with `node --test` and returns the output, including how many passed and failed."""
    if not shutil.which("node"):
        raise RuntimeError("Node.js not found. Install Node 22 to run the tests.")
    process = subprocess.run(
        ["node", "--test"], cwd=APP, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    output_data = (process.stdout + process.stderr).strip()
    return output_data[-4000:] or f"node --test finished with code {process.returncode} and no output."


def _list() -> list[str]:
    return sorted(str(p.relative_to(APP)).replace("\\", "/") for p in APP.rglob("*") if p.is_file())


PLANNER = """You are the planner. Turn the request into a product specification for a small web app:
what the user sees and does, each feature with acceptance criteria, and edge cases.
Do not decide technical implementation details, except for this mandatory structure:
index.html (the screen, with no external dependencies), tasks.js (the logic, in pure functions that run in the
browser and in Node, exported with module.exports when available), and tasks.test.js (tests using node:test).
Respond only with the specification, in up to 40 lines."""

GENERATOR = """You are the generator. Build the app from the specification in the app folder.
Before programming, write CONTRACT.md: what you will deliver and how the evaluator can verify each item.
Then write index.html, tasks.js, and tasks.test.js, run the tests, and fix them until they pass.
If you receive a rejected evaluation, fix each of its points and update the contract.
End with a summary of up to 5 lines of what you did."""

EVALUATOR = """You are the evaluator, and you are skeptical: the generator tends to think it is finished too soon.
Read the specification, CONTRACT.md, and all files, run the tests, and check each contract item
in the code. Give a score from 1 to 5 for each criterion:
- functionality: all three features work, and the tests pass and genuinely cover them;
- depth: specification edge cases (an empty task or one containing only spaces, persistence after reloading);
- design: the screen is clear, with visible states (active filter, completed task, empty list);
- code: readable, without duplication, with logic separated from the screen.
The cutoff is 4 in every category. Below that, list what must be fixed, specifically and verifiably.
Do not approve based on a good impression: if you did not check it, it does not count. A specification behavior without
an automated test proving it, including persistence (simulate localStorage in the test), is worth at most 3
in its criterion: a limitation you noted yourself cannot turn into approval.
End with a line exactly like this: VERDICT: APPROVED or VERDICT: REJECTED"""


def rejected(current_state) -> bool:
    """Condition for the evaluator → generator edge: follows only if the last verdict was REJECTED."""
    outcome = current_state.results.get("evaluator")
    return outcome is not None and "VERDICT: REJECTED" in str(outcome.result).upper()


def main() -> None:
    if APP.exists():
        shutil.rmtree(APP)
    APP.mkdir(parents=True)

    planner = Agent(name="planner", model=build_model(), system_prompt=PLANNER, callback_handler=None)
    generator = Agent(
        name="generator",
        model=build_model(max_tokens=16000),
        system_prompt=GENERATOR,
        tools=[write_file, read_file, list_files, run_tests],
        callback_handler=ShowSteps(input_limit=80, show_time=True),
    )
    evaluator = Agent(
        name="evaluator",
        model=build_model(),
        system_prompt=EVALUATOR,
        tools=[read_file, list_files, run_tests],
        callback_handler=ShowSteps(input_limit=80, show_time=True),
    )

    builder = GraphBuilder()
    builder.add_node(planner, "planner")
    builder.add_node(generator, "generator")
    builder.add_node(evaluator, "evaluator")
    builder.add_edge("planner", "generator")
    builder.add_edge("generator", "evaluator")
    builder.add_edge("evaluator", "generator", condition=rejected)
    builder.set_entry_point("planner")
    # Without limits, an evaluator that never approves would trap the loop forever.
    builder.set_max_node_executions(7)  # planner + up to 3 generator and evaluator rounds
    builder.set_execution_timeout(1500)
    builder.set_node_timeout(600)
    network_graph = builder.build()

    with Stopwatch() as elapsed_time:
        outcome = network_graph(ORDER)

    print("\n\nexecution order:", " → ".join(node.node_id for node in outcome.execution_order))
    print("graph status:", outcome.status.value)
    rounds = sum(1 for node in outcome.execution_order if node.node_id == "evaluator")
    print(f"evaluation rounds: {rounds}")
    print("files:", ", ".join(_list()))
    print(take_measurement("trio", outcome, elapsed_time.seconds, calls=model_calls([planner, generator, evaluator])).line())


if __name__ == "__main__":
    main()
