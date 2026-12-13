"""Module 6: an oversized tool result and three ways to handle it.

The logs_export tool returns the raw lines from a service: 387 lines from payments,
about 66 thousand characters. Without management, this text enters the conversation in its entirety
and is resent to the model with every subsequent call. The other two versions remove the text from
the conversation:

- context_manager: the ContextManager with the large_tool_offloading preset replaces the result with
  a 1,000-token excerpt and stores the original in a file; the retrieve_context tool searches it.
- offloader: the ContextOffloader plugin does the same when the tool finishes and saves
  the original in output files/artifacts/.

Run from the source/en folder:
    python -m module_6.execution_context
"""

import json
import re

from strands import tool
from strands.context_manager import ContextManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from common.metrics import Stopwatch, take_measurement, table
from module_4.incident import LOGS, SERVICES
from module_6.virtual_assistant import OUTPUT, create_assistant


@tool
def logs_export(service: SERVICES) -> str:
    """Exports all log lines from a service on 2026-12-09, from 13:00 to 14:45, one per line.

    Args:
        service: The service whose logs to export.
    """
    lines = [line for line in LOGS if line["service"] == service]
    return "\n".join(f"{l['ts']} {l['severity_level']} {l['message']}" for l in lines)


QUESTION = (
    "Export the logs from payments and answer: how many PoolTimeout lines were there, at what time "
    "(including seconds) did the first one appear, and at what time did the last one appear?"
)

_POOL = [l for l in LOGS if l["service"] == "payments" and "PoolTimeout" in l["message"]]
EXPECTED = {"total": str(len(_POOL)), "first": _POOL[0]["ts"][11:19], "latest": _POOL[-1]["ts"][11:19]}


def verify(text: str) -> str:
    findings = [name for name, value in EXPECTED.items() if re.search(rf"(?<!\d){re.escape(value)}(?!\d)", text)]
    return f"{len(findings)}/3 ({', '.join(findings) or 'nothing'})"


def versions():
    yield "without management", {}
    yield "context_manager", {
        "context_manager": ContextManager(strategies=["large_tool_offloading"], archive=True),
    }
    yield "offloader", {
        "plugins": [ContextOffloader(storage=FileStorage(str(OUTPUT / "artifacts")))],
    }


def main() -> None:
    print(f"Expected: {json.dumps(EXPECTED)}\n")
    measures, accuracies = [], []
    for label, extras in versions():
        agent = create_assistant(tools=[logs_export], **extras)
        with Stopwatch() as c:
            outcome = agent(QUESTION)
        tools = [
            block["toolUse"]["name"]
            for message in agent.messages
            for block in message["content"]
            if "toolUse" in block
        ]
        measures.append(take_measurement(label, outcome, c.seconds))
        accuracies.append(f"{label:<16} accuracy {verify(str(outcome))}  tools: {', '.join(tools)}")
        print(f"--- {label}\n{str(outcome).strip()}\n")
    print(table(measures))
    print("\n".join(accuracies))


if __name__ == "__main__":
    main()
