"""Module 6, exercise: dreaming, organizing memory outside the session.

A separate agent, without observability tools, reads the round transcripts and the memory
folder and reorganizes them: it combines repeated notes, corrects those the person disproved,
separates mixed topics, and keeps the index short. It does not come ready-made in Strands: it is
a regular agent, with file tools, run in batch after the sessions.

Run from the source/en folder, after rounds 1 and 2 of memory_files.py:
    python -m module_6.dreaming
"""

import json

from strands import Agent, tool

from common.metrics import Stopwatch, take_measurement
from common.models import build_model
from module_6.memory_files import (
    MEMORY,
    TRANSCRIPTS,
    memory_delete,
    memory_write,
    memory_index,
    memory_read,
    show_memory,
)

PROMPT = """You take care of the on-call assistant's memory between one on-call shift and the next.

The memory is a folder of Markdown files with an index. The assistant reads it at the beginning of
each task, so it needs to be short, accurate, and easy to search. Your work:

1. Read the index, all memory files, and the transcripts of recent conversations.
2. Correct anything the transcripts disprove. A correction from the person takes precedence over
   an old note.
3. Combine repeated notes into a single file, by topic, and delete files that become empty.
4. Separate mixed topics: each file should cover one topic, with a name that says what it is.
5. Keep only what is useful for future work: team rules, preferences, contacts, and
   incident lessons. Do not keep the step-by-step details of an investigation.
6. Keep the index to one short line per file.

At the end, say in a few lines what changed and why."""


@tool
def list_transcripts() -> list[str]:
    """Lists the available transcripts, from oldest to newest."""
    return sorted(p.stem for p in TRANSCRIPTS.glob("*.json"))


@tool
def read_transcript(name: str) -> str:
    """Reads a transcript: the person's and assistant's messages and the tools it called.

    The observability tool results are left out to keep the reading short.

    Args:
        name: Transcript name, as returned by list_transcripts, for example round-1.
    """
    messages = json.loads((TRANSCRIPTS / f"{name}.json").read_text(encoding="utf-8"))
    lines = []
    for message in messages:
        for block in message["content"]:
            if "text" in block and block["text"].strip():
                lines.append(f"[{message['role']}] {block['text'].strip()}")
            elif "toolUse" in block:
                usage_mode = block["toolUse"]
                lines.append(f"[tool] {usage_mode['name']} {json.dumps(usage_mode.get('input', {}), ensure_ascii=False)[:300]}")
    return "\n".join(lines)


def main() -> None:
    print("Memory before:")
    show_memory()
    agent = Agent(
        name="dreaming",
        model=build_model(),
        system_prompt=PROMPT,
        tools=[memory_index, memory_read, memory_write, memory_delete, list_transcripts, read_transcript],
        callback_handler=None,
    )
    with Stopwatch() as c:
        outcome = agent("Organize the memory based on the recent transcripts.")
    print(f"\n{str(outcome).strip()}\n")
    print(take_measurement("dreaming", outcome, c.seconds).line())
    print("\nMemory after:")
    show_memory()
    for file_path in sorted(MEMORY.glob("*.md")):
        print(f"\n===== {file_path.name}\n{file_path.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()
