"""模块 10，练习：在智能体执行任务期间终止进程并恢复。

任务：通知三个订单的客户当前配送时限，每个订单一条通知，并将通知记录到发件箱
（output_data/outbox.jsonl）。进程会在第二条通知时通过 os._exit(1) 崩溃，不执行清理。
随后，一个使用相同会话（FileSessionManager）的新进程调用 agent()，从中断处继续。

两个崩溃点：
- 之前：进程在记录通知之前崩溃。恢复时会重新执行待处理的调用，既不会丢失，也不会重复；
- 之后：通知已经记录，但进程在将结果返回给智能体之前崩溃。会话不知道通知已经发出，
  恢复时会再次发送：客户会收到两条。

使用 --idempotent 时，send_notice 使用调用 ID（toolUseId）作为键，不会重复记录同一条通知。
重新执行的调用与崩溃调用具有相同的 ID。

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

ORDER = ("通知订单 ORDER-1001、ORDER-1002 和 ORDER-1003 的客户当前配送时限。对于每个订单，查询运费，并使用 "
          "send_notice 发送一条通知，一次处理一个订单。最后说明发送了多少条通知。")


def child(args) -> None:
    """在可能崩溃的进程中运行。"""
    sys.path.insert(0, str(HERE.parent))
    from strands import tool
    from strands.session import FileSessionManager
    from strands.tools.executors import SequentialToolExecutor

    from module_10.agent import create_agent, usage_mode

    @tool(context=True)
    def send_notice(order_id: str, message: str, tool_context) -> str:
        """向订单客户发送通知。

        Args:
            order_id: 订单代码。
            message: 简短的通知文本。
        """
        access_key = tool_context.tool_use["toolUseId"]
        sent_items = [json.loads(l) for l in CRATE.read_text(encoding="utf-8").splitlines()] if CRATE.exists() else []
        if args.idempotent and any(e["access_key"] == access_key for e in sent_items):
            return f"{order_id} 的通知已经发送过了（键为 {access_key[-8:]}）。"
        n = len(sent_items) + 1
        if args.crash == "before" and n == 2 and not args.resuming:
            print(f"  [进程 {os.getpid()}] 在发送 {order_id} 的通知之前崩溃", flush=True)
            os._exit(1)
        with CRATE.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"access_key": access_key, "order_id": order_id, "message": message,
                                "process": os.getpid()}, ensure_ascii=False) + "\n")
        if args.crash == "after" and n == 2 and not args.resuming:
            print(f"  [进程 {os.getpid()}] 已发送 {order_id} 的通知，但在回复之前崩溃", flush=True)
            os._exit(1)
        return f"{order_id} 的通知已发送。"

    session = FileSessionManager(session_id="warnings", storage_dir=str(SESSIONS))
    agent = create_agent(session_manager=session, extra_tools=[send_notice])
    agent.tool_executor = SequentialToolExecutor()
    if args.resuming:
        latest = agent.messages[-1]
        pending = [c["toolUse"]["name"] for c in latest["content"] if "toolUse" in c]
        print(f"  [进程 {os.getpid()}] 会话已恢复：{len(agent.messages)} 条消息，"
              f"最后一条消息来自 {latest['role']}，待处理调用：{pending}", flush=True)
        outcome = agent()  # 不提供提示词：从历史记录继续，执行未完成的任务
    else:
        outcome = agent(ORDER)
    print(f"  [进程 {os.getpid()}] {str(outcome).strip()[:160]}")
    print(f"  [进程 {os.getpid()}] {usage_mode(outcome)}", flush=True)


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
    print(f"第 1 个进程以代码 {first.returncode} 结束")
    second = subprocess.run([*base, "--resuming"], cwd=HERE.parent, env=env)
    print(f"第 2 个进程以代码 {second.returncode} 结束（总计 {time.perf_counter() - starting_point:.1f} 秒）")
    warnings = [json.loads(l) for l in CRATE.read_text(encoding="utf-8").splitlines()]
    orders = [a["order_id"] for a in warnings]
    print(f"\n发件箱：{len(warnings)} 条通知 -> {orders}")
    duplicates = sorted({p for p in orders if orders.count(p) > 1})
    print(f"重复项：{duplicates or '无'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--crash", choices=["before", "after"], default="before")
    p.add_argument("--idempotent", action="store_true")
    p.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--resuming", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    child(a) if a.child else run(a.crash, a.idempotent)
