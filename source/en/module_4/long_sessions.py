"""Module 4, exercise: long-lived agents across sessions.

Each session starts without remembering previous ones. What connects one to the next are files in the
project folder: the feature list in JSON, the progress note, and git.

  start  the initializer agent, with its own prompt, prepares the project: copies the app from
           trio_app.py, writes features.json (all failed), progress.md, the
           initialization script, and makes the first commit.
  session   the coding agent does ONE feature: it uses the files for guidance, implements,
           tests, marks "passes": true, and leaves a commit and note. A GoalLoop checks the result
           by reading the files and returns the reason if the session did not meet the agreement.

These are two configurations of the same create_harness, with no memory or saved session: on purpose,
the only link between sessions is what was written to the project.

Run from the source/en folder, after trio_app.py:
    python -m module_4.long_sessions start
    python -m module_4.long_sessions session
    python -m module_4.long_sessions session
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from strands.vended_plugins.goal import GoalLoop
from strands_harness import create_harness

from common.metrics import Stopwatch, take_measurement
from common.models import model_label
from common.steps import ShowSteps

OUTPUT = Path(__file__).resolve().parent / "output_data"
PROJECT = OUTPUT / "project"
LIST = PROJECT / "features.json"

OBJECTIVE = (
    "Evolve the task list app in this folder. In addition to adding, completing, and filtering, "
    "it must allow editing a task's text, show how many tasks are open, and "
    "clear all completed tasks at once."
)

INITIALIZER = """You are preparing a project to be developed across multiple sessions by another agent that will not
remember anything from one session to the next. Prepare the current folder:
1. features.json: a list of objects {"id", "description", "test_steps", "passes"}, covering
   the features that already exist and the new ones in the objective, one per item, with "passes": false for all.
2. progress.md: the project status and how to continue.
3. An initialization script that runs the tests (init.ps1 on Windows, init.sh on other systems).
4. git init and a first commit with everything.
Do not implement new features."""

ENCODER = """You are working on a project developed across multiple sessions, and you do not remember previous ones.
Start by getting oriented: read the git log, progress.md, and features.json, and run the initialization script.
Then do ONE feature only, the first one with "passes": false: implement it, write or adjust its tests,
and test it end to end. Only then change its "passes" to true.
In features.json, you may change only the "passes" field: never delete, rewrite, or reorder items.
Finish with a short note in progress.md and a commit."""


def harness(usage_instructions: str, plugins: list | None = None):
    return create_harness(
        model=model_label(),
        instructions=usage_instructions,  # adds to the harness contract instead of replacing it
        builtin_tools=["shell", "read", "write", "edit"],
        memory=False,
        session=False,
        skills=False,
        plugins=plugins or [],
        callback_handler=ShowSteps(input_limit=120, show_time=True),
    )


def read_list() -> list[dict]:
    return json.loads(LIST.read_text(encoding="utf-8")) if LIST.exists() else []


def commits() -> int:
    output_data = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=PROJECT, capture_output=True, text=True)
    return int(output_data.stdout.strip() or 0) if output_data.returncode == 0 else 0


def create_validator(before: list[dict], commits_before: int):
    """Builds the GoalLoop validation: checks in the files what was agreed with the coding agent."""

    def no_passes(item_collection: list[dict]) -> list[dict]:
        return [{k: v for k, v in item.items() if k != "passes"} for item in item_collection]

    def validate(response_data, agent) -> bool | dict:
        try:
            after = read_list()
        except json.JSONDecodeError as error:
            return {"passed": False, "feedback": f"features.json is not valid JSON: {error}. Fix the file."}
        problems = []
        if no_passes(after) != no_passes(before):
            problems.append("features.json changed beyond the passes field; restore the items as they were")
        new = sum(i["passes"] for i in after) - sum(i["passes"] for i in before)
        if new != 1:
            problems.append(f"{new} features became true in this session; the agreement is exactly 1")
        if commits() <= commits_before:
            problems.append("there is no new commit; commit the session's work")
        return True if not problems else {"passed": False, "feedback": "; ".join(problems)}

    return validate


def start() -> None:
    if PROJECT.exists():
        shutil.rmtree(PROJECT, onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))  # .git contains read-only files
    app = OUTPUT / "app"
    if app.exists():
        shutil.copytree(app, PROJECT)
    else:
        PROJECT.mkdir(parents=True)
        print("Warning: module_4/output_data/app does not exist; the project starts empty. Run trio_app.py first.")
    os.chdir(PROJECT)  # harness tools act in the current folder
    agent = harness(INITIALIZER)
    with Stopwatch() as elapsed_time:
        outcome = agent(f"Project objective: {OBJECTIVE}")
    print("\n\n" + take_measurement("initializer", outcome, elapsed_time.seconds).line())
    summary()


def session() -> None:
    if not LIST.exists():
        sys.exit("Run first: python -m module_4.long_sessions start")
    os.chdir(PROJECT)
    validator = GoalLoop(goal=create_validator(read_list(), commits()), max_attempts=3, timeout=900)
    agent = harness(ENCODER, plugins=[validator])
    with Stopwatch() as elapsed_time:
        outcome = agent("Continue the project.")
    final = validator.last_result(agent)
    print(f"\n\nGoalLoop: {'passed' if final.passed else 'did not pass'} in {len(final.attempts)} attempt(s)")
    for attempt_count in final.attempts:
        if not attempt_count.passed:
            print(f"  attempt {attempt_count.attempt} failed: {attempt_count.feedback}")
    print(take_measurement("session", outcome, elapsed_time.seconds).line())
    summary()


def summary() -> None:
    item_collection = read_list()
    print(f"\nfeatures: {sum(i['passes'] for i in item_collection)} of {len(item_collection)} passing")
    for item in item_collection:
        print(f"  [{'x' if item['passes'] else ' '}] {item['id']}: {item['description']}")
    log = subprocess.run(["git", "log", "--oneline"], cwd=PROJECT, capture_output=True, text=True, encoding="utf-8")
    print("\ngit log:\n" + log.stdout)


if __name__ == "__main__":
    shell_command = sys.argv[1] if len(sys.argv) > 1 else ""
    if shell_command == "start":
        start()
    elif shell_command == "session":
        session()
    else:
        sys.exit("Use: python -m module_4.long_sessions start | session")
