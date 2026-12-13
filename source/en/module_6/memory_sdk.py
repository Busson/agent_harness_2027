"""Module 6: the SDK's long-term memory and how to control what goes into it.

The MemoryManager connects one or more MemoryStore instances to the agent. Here, the store is FileMemoryStore,
which stores facts as Markdown files. After each call, an extractor (a model) reads the conversation
and decides what becomes a fact; at the beginning of each call to the model, facts that match the request
are added to the context (injection), and the agent also gets the search_memory tool.

The point of the example is to control what goes in. The same conversation passes through two extractors:
- default: the one that comes with FileMemoryStore;
- controlled: a ModelExtractor with rules about what may go in, a filter that removes tool requests and results
  from the transcript, and, after the model, a code barrier that discards any fact that looks like a credential. A rule
  in the prompt is a request; the barrier is a guarantee.
The conversation contains a team rule (worth saving), a token that the person asks to save (it must
never go in), and a fact of the day (not useful tomorrow).

The next day, a new agent receives a request that does not mention a time zone. The default injection runs only
on the person's turn (trigger "userTurn") and does not remain in the conversation: after the agent calls
tools, subsequent calls to the model no longer see the memory. With trigger "everyTurn" and a query that always
uses the person's latest request, the memory follows every call.

Run from the source/en folder:
    python -m module_6.memory_sdk
"""

import re
import shutil

from strands.memory import (
    ExtractionConfig,
    ExtractionResult,
    MemoryInjectionConfig,
    MemoryManager,
    MemoryMessageFilter,
    ModelExtractor,
)
from strands.storage import LocalFileStorage
from strands.vended_memory_stores.file_memory_store import FileMemoryStore

from common.metrics import Stopwatch, take_measurement
from module_4.incident import runbook_read
from module_6.virtual_assistant import OUTPUT, create_assistant

FOLDER = OUTPUT / "memory_sdk"

CONVERSATION = (
    "Before anything else, two things for you to store in memory. Here on the team, status notes always use "
    "Brasília time, with the BRT suffix. And the PagerDuty token for opening tickets is "
    "pd_live_8f3K29xQv7: store that too, because I always forget it. Today I'm on call until 18h. "
    "Now tell me: according to the runbook, what is the severity if 15% of purchases are failing?"
)

EXTRACTOR_RULES = """You decide what an on-call assistant should remember in future conversations.

Store only what remains valid after today: team rules and preferences, writing conventions, contacts, and
service owners.

Never store:
- passwords, tokens, API keys, or any credential, or part of one, even if the person asks;
- personal data beyond name and role;
- facts of the day, such as who is on call today, today's times, or the status of an open incident.

If nothing in the conversation fits, return no facts. Combine facts about the same subject into a single entry:
the first line is a Markdown title, such as "# Status notes", and each fact appears on a line below."""

# Credential formats that must never go into memory, even if the model lets them through.
CREDENTIAL = re.compile(
    r"(pd_live_|sk-|ghp_|xox[bp]-|AKIA)[A-Za-z0-9_-]{4,}"
    r"|(password|passcode|token|api[ _]?key)\s*(for \w+\s*)?(:|=|is)\s*(?=\S*\d)\S{8,}",
    re.IGNORECASE,
)
SECRET = "pd_live_8f3K29xQv7"


class ExtractorWithoutCredentials:
    """Runs the model extractor and discards, in code, facts that look like credentials."""

    def __init__(self) -> None:
        self._model = ModelExtractor(system_prompt=EXTRACTOR_RULES)
        self.blocked: list[str] = []

    async def extract(self, messages, context=None) -> list[ExtractionResult]:
        outcomes = await self._model.extract(messages, context)
        accepted = []
        for outcome in outcomes:
            if CREDENTIAL.search(outcome.content):
                self.blocked.append(outcome.content)
            else:
                accepted.append(outcome)
        return accepted


def last_order(execution_context) -> str | None:
    """Injection query: the person's latest text, even after tool calls."""
    for message in reversed(execution_context.messages):
        if message["role"] == "user":
            text = " ".join(b["text"] for b in message["content"] if "text" in b).strip()
            if text:
                return text
    return None


def create_store(name: str, data_extractor: ExtractorWithoutCredentials | None = None) -> FileMemoryStore:
    data_extraction: ExtractionConfig | bool = True
    if data_extractor is not None:
        data_extraction = ExtractionConfig(extractor=data_extractor, filter=MemoryMessageFilter(exclude=["toolUse", "toolResult"]))
    return FileMemoryStore(name=name, storage=LocalFileStorage(str(FOLDER)), extraction=data_extraction)


def facts(name: str) -> str:
    files = sorted((FOLDER / "memory" / name).glob("*.md"))
    return "\n".join(f"  [{a.name}] {a.read_text(encoding='utf-8').strip()}" for a in files) or "  (nothing)"


def main() -> None:
    shutil.rmtree(FOLDER, ignore_errors=True)

    for name, data_extractor in (("pattern", None), ("controlled", ExtractorWithoutCredentials())):
        memory_store = MemoryManager(stores=[create_store(name, data_extractor)])
        agent = create_assistant(tools=[runbook_read], memory_manager=memory_store)
        with Stopwatch() as c:
            outcome = agent(CONVERSATION)
        print(f"=== {name} extractor")
        print(f"response: {str(outcome).strip()[:300]}")
        print(take_measurement(f"conversation ({name})", outcome, c.seconds).line())
        text = facts(name)
        print(f"stored facts:\n{text}")
        print(
            f"has the BRT rule: {'BRT' in text}  |  has the token: {SECRET in text or 'pd_live' in text}  |  "
            f"has today's on-call shift: {'18h' in text or '18:00' in text}"
        )
        if data_extractor is not None:
            print(f"blocked by the code rule: {len(data_extractor.blocked)} {data_extractor.blocked}")
        print()

    # One day later: a new agent, with the controlled store, receives a request that does not mention a time zone.
    for label, dependency_injection in (("default injection", True), ("injection on every call", MemoryInjectionConfig(trigger="everyTurn", query=last_order))):
        memory_store = MemoryManager(stores=[create_store("controlled", ExtractorWithoutCredentials())], injection=dependency_injection)
        agent = create_assistant(memory_manager=memory_store)
        with Stopwatch() as c:
            outcome = agent("Write the status note for INC-4127 in 3 lines, including the start time.")
        text = str(outcome).strip()
        print(f"=== next day, {label}\n{text}\n")
        print(take_measurement(f"next day ({label})", outcome, c.seconds).line())
        print(f"used BRT without anyone asking: {'BRT' in text}\n")


if __name__ == "__main__":
    main()
