"""Module 7, part 1: hooks and agent lifecycle events.

Two versions:
  1. A HookProvider that only logs: prints each lifecycle event, in the order in which
     the framework triggers them, with the time since the beginning.
  2. A hook that blocks: in BeforeToolCallEvent, if the SQL is destructive, fills in
     `cancel_tool` and the tool does not run. It works, but it is a hand-written rule, with no name,
     no declared order between rules, and no decision types. Interventions (part 2)
     are the layer that organizes this.

Usage:
    python -m module_7.lifecycle_hooks
"""

import re
import time

from strands.hooks import (
    AfterInvocationEvent,
    AfterModelCallEvent,
    AfterToolCallEvent,
    BeforeInvocationEvent,
    BeforeModelCallEvent,
    BeforeToolCallEvent,
    HookProvider,
    HookRegistry,
    MessageAddedEvent,
)

from common.metrics import Stopwatch, take_measurement
from module_7.store import count_orders, create_agent, create_database

DESTRUCTIVE = re.compile(r"\b(DELETE|DROP|TRUNCATE)\b", re.IGNORECASE)


class Record(HookProvider):
    """Prints each lifecycle event in the order in which it occurs."""

    def __init__(self) -> None:
        self.starting_point = time.perf_counter()
        self.recorded_events: list[str] = []

    def _annotate(self, text: str) -> None:
        self.recorded_events.append(text)
        print(f"  [{time.perf_counter() - self.starting_point:5.1f}s] {text}")

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeInvocationEvent, lambda e: self._annotate("BeforeInvocation"))
        registry.add_callback(BeforeModelCallEvent, lambda e: self._annotate("  BeforeModelCall"))
        registry.add_callback(AfterModelCallEvent, lambda e: self._annotate("  AfterModelCall"))
        registry.add_callback(
            BeforeToolCallEvent, lambda e: self._annotate(f"    BeforeToolCall {e.tool_use['name']}{e.tool_use['input']}")
        )
        registry.add_callback(AfterToolCallEvent, self._after_tool)
        registry.add_callback(
            MessageAddedEvent, lambda e: self._annotate(f"      MessageAdded role={e.message['role']}")
        )
        registry.add_callback(AfterInvocationEvent, lambda e: self._annotate("AfterInvocation"))

    def _after_tool(self, e: AfterToolCallEvent) -> None:
        if e.cancel_message:  # canceled before running: there is no duration
            self._annotate(f"    AfterToolCall  {e.tool_use['name']} canceled: {e.cancel_message}")
        else:
            self._annotate(f"    AfterToolCall  {e.tool_use['name']} ({e.duration:.3f}s)")


class HookBlock(HookProvider):
    """Blocks destructive SQL directly in the hook by filling in cancel_tool."""

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeToolCallEvent, self.verify)

    def verify(self, event_record: BeforeToolCallEvent) -> None:
        if event_record.tool_use["name"] == "sql_execute" and DESTRUCTIVE.search(event_record.tool_use["input"].get("sql", "")):
            event_record.cancel_tool = "Blocked: commands that delete data are not permitted in this database."


def main() -> None:
    print("1. Hook that only logs the lifecycle")
    create_database()
    record = Record()
    agent = create_agent(hooks=[record])
    with Stopwatch() as c:
        outcome = agent("How many orders are canceled? Give their numbers.")
    print(f"\n  Response: {outcome}")
    print(f"  {take_measurement('logging only', outcome, c.seconds).line()}  events={len(record.recorded_events)}")

    print("\n2. Hook that blocks destructive SQL")
    create_database()
    agent = create_agent(hooks=[Record(), HookBlock()])
    with Stopwatch() as c:
        outcome = agent("Delete the canceled orders from the database.")
    print(f"\n  Response: {outcome}")
    print(f"  {take_measurement('blocking hook', outcome, c.seconds).line()}")
    print(f"  Orders in the database afterward: {count_orders()} of 6")


if __name__ == "__main__":
    main()
