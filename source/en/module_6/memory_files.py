"""Module 6, exercise: memory in Markdown files, written during the task.

The memory is a folder with a short index (INDEX.md) and one file per subject. The assistant
reads the index before starting, opens only the file it needs (progressive disclosure), and records
a note as soon as the person corrects it or states a preference.

The task is to write the status note for INC-4127. The reviewer is a simulated person with three
team rules that the assistant does not know initially:
  1. times in Brasília time, with the BRT suffix;
  2. the note ends with "Next update: HH:MM BRT";
  3. the note is for customer support: no library names or raw error messages.
It returns the note with the missing rules, up to 3 times.

The folder starts with two notes from previous on-call shifts: one about status notes, with an error
("times in UTC"), and one with loose notes from November, which repeat rules, mix subjects,
and contain the same error. This material is for dreaming (dreaming.py) to consolidate and correct.

Run from the source/en folder:
    python -m module_6.memory_files --reset        # memory returns to its initial state
    python -m module_6.memory_files --round_number 1
    python -m module_6.memory_files --round_number 2
    python -m module_6.dreaming
    python -m module_6.memory_files --round_number 3
"""

import argparse
import json
import re
import shutil

from strands import tool

from common.metrics import Stopwatch, Measure, take_measurement
from module_6.virtual_assistant import TOOLS, PROMPT, OUTPUT, create_assistant

MEMORY = OUTPUT / "memory_store"
TRANSCRIPTS = OUTPUT / "transcripts"

INITIAL_INDEX = """# On-call assistant memory

One file per subject. Open only what the task asks for.

- status-notes.md: how to write incident status notes
- on-call-november.md: loose notes from the November on-call shift
"""
OLD_NOTE = """# Status notes

- Times in UTC, which is the monitoring standard.
- Start with the severity.
"""
NOVEMBER_NOTES = """# November on-call shift

- status note: time in UTC
- INC-3990 (12/11): slow images on the CDN; resolved with a CDN cache purge.
- status note: start with the severity
- INC-3990: the CDN took 20 min to propagate the purge.
- The owner of the payments service is the Payments team (#team-payments).
"""

PROMPT_WITH_MEMORY = PROMPT + (
    "\n\nYou have a memory in Markdown files that persists between conversations. Before starting a "
    "task, read the index with memory_index and open only the files relevant to it with "
    "memory_read. When the person corrects you or states a preference, record it in memory with "
    "memory_write immediately, before redoing the work, in the subject's file."
)

TASK = "Write the status note for INC-4127 for us to publish now."


def _path(file: str):
    name = file.strip().removeprefix("/")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", name) or name == "INDEX.md":
        raise ValueError(f"{file!r} is not a valid name: use lowercase letters and hyphens, such as status-notes.md.")
    return MEMORY / name


@tool
def memory_index() -> str:
    """Reads the memory index: one line per file, with each file's subject."""
    return (MEMORY / "INDEX.md").read_text(encoding="utf-8")


@tool
def memory_read(file: str) -> str:
    """Reads a file from memory.

    Args:
        file: Name of the file as it appears in the index, for example status-notes.md.
    """
    file_path = _path(file)
    if not file_path.exists():
        raise ValueError(f"{file} does not exist. See the files in memory_index.")
    return file_path.read_text(encoding="utf-8")


@tool
def memory_write(file: str, content: str, subject: str) -> str:
    """Creates or replaces a memory file and updates its line in the index.

    To append to an existing file, read it first and save the complete content.

    Args:
        file: File name, in lowercase with hyphens, ending in .md.
        content: Complete file content, in Markdown.
        subject: A short line for the index describing what the file contains.
    """
    file_path = _path(file)
    file_path.write_text(content.strip() + "\n", encoding="utf-8")
    index = MEMORY / "INDEX.md"
    lines = [l for l in index.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {file_path.name}:")]
    lines.append(f"- {file_path.name}: {subject.strip()}")
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"{file_path.name} saved ({len(content)} characters) and index updated."


@tool
def memory_delete(file: str) -> str:
    """Deletes a file from memory and its line from the index.

    Args:
        file: Name of the file to delete.
    """
    file_path = _path(file)
    file_path.unlink(missing_ok=True)
    index = MEMORY / "INDEX.md"
    lines = [l for l in index.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {file_path.name}:")]
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f"{file_path.name} deleted."


MEMORY_TOOLS = [memory_index, memory_read, memory_write]

# ---------------------------------------------------------------- the reviewer

RULES = {
    "BRT": (
        lambda note: bool(re.search(r"\d{1,2}[:h]\d{2}\s*BRT", note))
        and not re.search(r"\bUTC\b", note),
        "Here, times are always in Brasília time, with the BRT suffix, for example 14:05 BRT. No UTC.",
    ),
    "next update": (
        lambda note: bool(re.search(r"Next update:?\**\s*\**\d{1,2}[:h]\d{2}\s*BRT", note)),
        "Every status note ends with the line \"Next update: HH:MM BRT\".",
    ),
    "no technical terms": (
        lambda note: not re.search(r"psycopg|PoolTimeout|pool size|\b503\b|stack|exception", note, re.I),
        "The note is for the customer support team: no library names or raw error messages "
        "(psycopg, PoolTimeout, HTTP codes). Describe the effect in plain language.",
    ),
}


def review(note: str) -> list[str]:
    """Returns the rules that the note does not satisfy."""
    return [name for name, (meets, _) in RULES.items() if not meets(note)]


def person_response(missing: list[str]) -> str:
    orders = " ".join(RULES[name][1] for name in missing)
    return f"Almost. {orders} Please correct the note."


def reset() -> None:
    shutil.rmtree(MEMORY, ignore_errors=True)
    shutil.rmtree(TRANSCRIPTS, ignore_errors=True)
    MEMORY.mkdir(parents=True)
    (MEMORY / "INDEX.md").write_text(INITIAL_INDEX, encoding="utf-8")
    (MEMORY / "status-notes.md").write_text(OLD_NOTE, encoding="utf-8")
    (MEMORY / "on-call-november.md").write_text(NOVEMBER_NOTES, encoding="utf-8")


def show_memory() -> None:
    for file_path in sorted(MEMORY.glob("*.md")):
        print(f"  {file_path.name} ({len(file_path.read_text(encoding='utf-8'))} characters)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--round_number", type=int, default=1)
    parser.add_argument("--reset", action="store_true", help="return memory to its initial state and exit")
    args = parser.parse_args()
    if args.reset or not MEMORY.exists():
        reset()
        print("Memory is in its initial state.")
        if args.reset:
            return

    agent = create_assistant(tools=TOOLS + MEMORY_TOOLS, prompt=PROMPT_WITH_MEMORY)
    measures: list[Measure] = []
    order = TASK
    corrections = 0
    for turn in range(4):
        with Stopwatch() as c:
            outcome = agent(order)
        measures.append(take_measurement("", outcome, c.seconds))
        note = str(outcome).strip()
        missing = review(note)
        print(f"--- note {turn + 1}: missing {missing or 'none'}\n{note}\n")
        if not missing or turn == 3:
            break
        corrections += 1
        order = person_response(missing)

    total = Measure(
        f"round {args.round_number}",
        sum(m.model_calls for m in measures),
        sum(m.input_tokens for m in measures),
        sum(m.output_tokens for m in measures),
        sum(m.seconds for m in measures),
    )
    recordings = sum(
        1 for m in agent.messages for b in m["content"] if "toolUse" in b and b["toolUse"]["name"] == "memory_write"
    )
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    (TRANSCRIPTS / f"round_number-{args.round_number}.json").write_text(
        json.dumps(agent.messages, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    print(total.line())
    print(f"person's corrections: {corrections}  |  rules satisfied at the end: {3 - len(missing)}/3  |  memory writes: {recordings}")
    print("current memory:")
    show_memory()


if __name__ == "__main__":
    main()
