"""Module 10, exercise: stopping the agent process in the middle of a task and resuming it.

The task: notify the customers of three orders about the current delivery deadline, one notice
per order, recorded in an outbox (output_data/outbox.jsonl). The process crashes
with os._exit(1), without cleanup, on the second notice. A new process, with the same session
(FileSessionManager), calls agent() without a prompt and continues from where it left off.

Two crash points:
- before: the process crashes before recording the notice. Resuming re-executes the pending call and
  nothing is lost or repeated;
- after: the notice was recorded, but the process crashes before returning the result to the agent.
  The session does not know that the notice was sent, and resuming sends it again: the customer receives two.

With --idempotent, send_notice uses the call ID (toolUseId) as the key and does not record
the same notice twice. The re-executed call has the same ID as the one that crashed.

    python -m module_10.resume --crash before
    python -m module_10.resume --crash after
    python -m module_10.resume --crash after --idempotent
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "output_data"
CRATE = OUTPUT / "outbox.jsonl"
SESSIONS = OUTPUT / "sessions"

ORDER = ("Notify the customers of orders ORDER-1001, ORDER-1002, and ORDER-1003 about the current delivery "
          "deadline. For each order, check the shipping cost and send a notice with send_notice, one order "
          "at a time. At the end, say how many notices you sent.")


def child(args) -> None:
    """Runs inside the process that may crash."""
    sys.path.insert(0, str(HERE.parent))
    from strands import tool
    from strands.session import FileSessionManager
    from strands.tools.executors import SequentialToolExecutor

    from module_10.agent import create_agent, usage_mode

    @tool(context=True)
    def send_notice(order_id: str, message: str, tool_context) -> str:
        """Sends a notice to the customer of the order.

        Args:
            order_id: Order code.
            message: Short notice text.
        """
        access_key = tool_context.tool_use["toolUseId"]
        sent_items = [json.loads(l) for l in CRATE.read_text(encoding="utf-8").splitlines()] if CRATE.exists() else []
        if args.idempotent and any(e["access_key"] == access_key for e in sent_items):
            return f"Notice for {order_id} had already been sent (key {access_key[-8:]})."
        n = len(sent_items) + 1
        if args.crash == "before" and n == 2 and not args.resuming:
            print(f"  [process {os.getpid()}] crashed before sending the notice for {order_id}", flush=True)
            os._exit(1)
        with CRATE.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"access_key": access_key, "order_id": order_id, "message": message,
                                "process": os.getpid()}, ensure_ascii=False) + "\n")
        if args.crash == "after" and n == 2 and not args.resuming:
            print(f"  [process {os.getpid()}] sent the notice for {order_id} and crashed before responding", flush=True)
            os._exit(1)
        return f"Notice for {order_id} sent."

    session = FileSessionManager(session_id="warnings", storage_dir=str(SESSIONS))
    agent = create_agent(session_manager=session, extra_tools=[send_notice])
    agent.tool_executor = SequentialToolExecutor()
    if args.resuming:
        latest = agent.messages[-1]
        pending = [c["toolUse"]["name"] for c in latest["content"] if "toolUse" in c]
        print(f"  [process {os.getpid()}] session restored: {len(agent.messages)} messages, "
              f"last from {latest['role']}, pending calls: {pending}", flush=True)
        outcome = agent()  # without a prompt: continues from the history, executing what remained pending
    else:
        outcome = agent(ORDER)
    print(f"  [process {os.getpid()}] {str(outcome).strip()[:160]}")
    print(f"  [process {os.getpid()}] {usage_mode(outcome)}", flush=True)


def run(crash: str, idempotent: bool) -> None:
    import shutil
    shutil.rmtree(SESSIONS / "session_warnings", ignore_errors=True)
    CRATE.unlink(missing_ok=True)
    OUTPUT.mkdir(exist_ok=True)
    base = [sys.executable, "-m", "module_10.resume", "--child", "--crash", crash]
    if idempotent:
        base.append("--idempotent")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    starting_point = time.perf_counter()
    first = subprocess.run(base, cwd=HERE.parent, env=env)
    print(f"1st process terminated with code {first.returncode}")
    second = subprocess.run([*base, "--resuming"], cwd=HERE.parent, env=env)
    print(f"2nd process terminated with code {second.returncode} ({time.perf_counter() - starting_point:.1f} s total)")
    warnings = [json.loads(l) for l in CRATE.read_text(encoding="utf-8").splitlines()]
    orders = [a["order_id"] for a in warnings]
    print(f"\nOutbox: {len(warnings)} notices -> {orders}")
    duplicates = sorted({p for p in orders if orders.count(p) > 1})
    print(f"Repeated: {duplicates or 'none'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--crash", choices=["before", "after"], default="before")
    p.add_argument("--idempotent", action="store_true")
    p.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--resuming", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    child(a) if a.child else run(a.crash, a.idempotent)
