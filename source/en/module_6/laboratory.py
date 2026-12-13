"""Module 6, lab: the on-call assistant that resumes the session and respects a budget.

Part 1. The conversation is kept in a file-based session (FileSessionManager): close the program, open it
again with the same --session, and continue where you left off. Each question has a token budget; if
it runs out in the middle of the investigation, the assistant stops and responds with what it has
already found. Large tool results go to files (ContextOffloader).

Part 2. With --stash, the assistant gains access to a directory mounted by Stash: generic reading
tools (list, read, search) and one for calling tools from Stash's MCP sources.
No tool is specific to a source; each new source appears as files. Stash runs on
Linux and macOS; see stash/stash.toml and stash/prepare.sh.

Run from the source/en directory:
    python -m module_6.laboratory
    python -m module_6.laboratory --session yesterday --budget 6000
    python -m module_6.laboratory --stash /tmp/on-call-context
    python -m module_6.laboratory --question "..."      # one question only, without a conversation
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from strands import tool
from strands.session import FileSessionManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from common.metrics import Stopwatch, take_measurement
from common.steps import ShowSteps
from module_6.virtual_assistant import TOOLS, PROMPT, OUTPUT, create_assistant
from module_6.budget import close_with_what_exists

STASH_PROMPT = (
    "\n\nYou also have a context directory mounted by Stash. Start by reading the files in "
    "_sources/, which explain what each source contains and how to read it. The team's notes are in "
    "local/memories/. Read only what the question requires."
)


def tools_from_stash(root: Path, mount: str):
    """Generic tools for the mounted directory. They work for any source."""

    def inside(file_path: str) -> Path:
        target = (root / file_path.lstrip("/")).resolve()
        if target != root.resolve() and root.resolve() not in target.parents:
            raise ValueError("Use paths relative to the context directory.")
        return target

    @tool
    def list_context(file_path: str = "") -> list[str]:
        """Lists files and directories at a path in the context directory (directories end in /).

        Args:
            path: Path relative to the context directory root; empty for the root.
        """
        folder = inside(file_path)
        return sorted(f"{p.name}/" if p.is_dir() else p.name for p in folder.iterdir())

    @tool
    def context_read(file_path: str, starting_point: int = 1, lines: int = 200) -> str:
        """Reads a file from the context directory, starting at a line.

        Args:
            path: Path relative to the root, for example _sources/runbooks.md.
            starting_point: First line to read, counting from 1.
            lines: Number of lines to read.
        """
        text = inside(file_path).read_text(encoding="utf-8").splitlines()
        segment = text[starting_point - 1 : starting_point - 1 + lines]
        remainder = len(text) - (starting_point - 1 + len(segment))
        return "\n".join(segment) + (f"\n[... {remainder} more lines]" if remainder > 0 else "")

    @tool
    def context_search(text: str, file_path: str = "") -> list[str]:
        """Searches for text, case-insensitively, in the files at a path in the context directory.

        Args:
            text: What to search for.
            path: Directory in which to search, relative to the root; empty for everything.
        """
        pattern = re.compile(re.escape(text), re.IGNORECASE)
        findings = []
        for file in sorted(inside(file_path).rglob("*")):
            if file.is_file() and file.suffix in {".md", ".json", ".txt"}:
                for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                    if pattern.search(line):
                        findings.append(f"{file.relative_to(root).as_posix()}:{number}: {line.strip()[:200]}")
        return findings[:50] or ["nothing found"]

    @tool
    def context_call(data_source: str, utility_tool: str, user_input: dict) -> str:
        """Calls a tool from an MCP source in Stash. The schema for each tool is in mcp/<data_source>/_tools/.

        The result is also saved in mcp/<data_source>/_tools_results/.

        Args:
            data_source: Name of the source, as in _sources/.
            utility_tool: Name of the tool, as in mcp/<data_source>/_tools/.
            user_input: The tool arguments.
        """
        if not shutil.which("stash"):
            raise RuntimeError("The stash command is not in this machine's PATH.")
        output_data = subprocess.run(
            ["stash", "tool", "call", mount, f"{data_source}/{utility_tool}", "--input", json.dumps(user_input)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if output_data.returncode != 0:
            raise RuntimeError(output_data.stderr.strip() or f"stash exited with code {output_data.returncode}")
        return output_data.stdout

    return [list_context, context_read, context_search, context_call]


def ask(agent, question: str, budget: int) -> None:
    with Stopwatch() as c:
        outcome = agent(question, limits={"total_tokens": budget})
    measurement = take_measurement("question", outcome, c.seconds)
    if outcome.stop_reason.startswith("limit_"):
        print(f"\n[{budget}-token budget exhausted ({outcome.stop_reason}); responding with what I have found so far]")
        final = close_with_what_exists(agent)
        print(f"\n{str(final).strip()}")
        # The closing response is added to the session so the conversation can continue from it.
        agent.messages.append({"role": "user", "content": [{"text": "(budget exhausted: summarize what has already been found)"}]})
        agent.messages.append(final.message)
    print(f"\n[{measurement.line().strip()}  stopped={outcome.stop_reason}]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="on_call", help="session id; the same id resumes the conversation")
    parser.add_argument("--budget", type=int, default=20000, help="tokens (input + output) per question")
    parser.add_argument("--stash", help="directory mounted by Stash, such as /tmp/on-call-context")
    parser.add_argument("--mount", default="on_call", help="mount name in Stash, for calling tools")
    parser.add_argument("--question", help="asks one question and exits")
    args = parser.parse_args()

    tools = list(TOOLS)
    prompt = PROMPT
    if args.stash:
        tools += tools_from_stash(Path(args.stash), args.mount)
        prompt += STASH_PROMPT

    agent = create_assistant(
        tools=tools,
        prompt=prompt,
        session_manager=FileSessionManager(session_id=args.session, storage_dir=str(OUTPUT / "lab_sessions")),
        plugins=[ContextOffloader(storage=FileStorage(str(OUTPUT / "lab_artifacts")))],
        callback_handler=ShowSteps(),
    )
    print(f"Session {args.session!r}: {len(agent.messages)} previous messages. Budget: {args.budget} tokens per question.")

    if args.question:
        ask(agent, args.question, args.budget)
        return
    print("Type your question (or 'exit').")
    while True:
        try:
            question = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            ask(agent, question, args.budget)


if __name__ == "__main__":
    main()
