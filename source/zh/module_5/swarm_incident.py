"""模块 5：实时跟踪的事件响应 Swarm。

脚本使用 stream_async 显示每次交接（事件 multiagent_handoff），以及智能体留给下一个智能体的消息。当通信专家要发布通知时，工具会通过 interrupt 请求批准：Swarm 会以状态 INTERRUPTED 停止，你在终端中作出响应，然后它会从中断处继续。

最后会显示状态、路径（node_history）、共享上下文、token，以及 Swarm 是否因达到限制而停止；如果是，还会显示具体限制。

请在 source/zh 文件夹中运行：
    python -m module_5.swarm_incident            # 在终端中批准通知
    python -m module_5.swarm_incident --approve  # 自动批准
    python -m module_5.swarm_incident --vague    # 使用对智能体的模糊描述
"""

import argparse
import asyncio
import json
import logging

from strands.multiagent.base import Status

from common.metrics import CallCounter, Stopwatch
from module_4.incident import accuracy
from module_5.team import VAGUE_DESCRIPTIONS, TASK, create_agents, create_swarm


class StopReason(logging.Handler):
    """Swarm 会以 DEBUG 级别记录停止原因；此处理程序会保存该消息。"""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.reason: str | None = None

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "stopping execution" in message:
            self.reason = message.split("reason=<", 1)[-1].split(">", 1)[0]


def listen_reason() -> StopReason:
    handler = StopReason()
    logger = logging.getLogger("strands.multiagent.swarm")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    logger.propagate = False
    return handler


async def follow(agent_swarm, user_input, current_state: dict):
    """运行（或恢复）Swarm，打印交接过程并返回结果。"""
    outcome = None
    async for event_record in agent_swarm.stream_async(user_input, invocation_state=current_state):
        kind = event_record.get("type")
        if kind == "multiagent_node_start":
            print(f"→ {event_record['node_id']} 已开始")
        elif kind == "multiagent_handoff":
            message = event_record.get("message", "")
            print(f"  交接：{event_record['from_node_ids'][0]} → {event_record['to_node_ids'][0]}：{message[:160]}")
        elif kind == "multiagent_result":
            outcome = event_record["result"]
    return outcome


def respond_interrupts(outcome, approve: bool) -> list[dict]:
    responses = []
    for interruption in outcome.interrupts:
        print(f"\n[请求批准：{interruption.name}]")
        print(json.dumps(interruption.reason, ensure_ascii=False, indent=2))
        response_data = "是" if approve else input("发布吗？（是，或说出要修改的内容）").strip()
        responses.append({"interruptResponse": {"interruptId": interruption.id, "response": response_data}})
    return responses


def run(label: str, agents, agent_swarm, approve: bool, current_state: dict | None = None):
    """运行至结束，并响应 interrupts。返回（最终文本、指标、结果）。"""
    current_state = current_state or {"automatic_approval": False}
    reason = listen_reason()
    counter = CallCounter(agents)  # 每次恢复只返回该部分的一个结果
    user_input = TASK
    with Stopwatch() as elapsed_time:
        while True:
            outcome = asyncio.run(follow(agent_swarm, user_input, current_state))
            counter.calculate_total(outcome)
            if outcome.status != Status.INTERRUPTED:
                break
            user_input = respond_interrupts(outcome, approve)
    file_path = [node.node_id for node in outcome.node_history]
    last = file_path[-1] if file_path else None
    text = str(outcome.results[last].result) if last in outcome.results else ""
    print(f"\n状态：{outcome.status.value}" + (f" | 停止原因：{reason.reason}" if reason.reason else ""))
    print("路径：", " → ".join(file_path))
    print("共享上下文：", json.dumps(agent_swarm.shared_context.context, ensure_ascii=False)[:600])
    return text, counter.measurement(label, elapsed_time.seconds), outcome


def main() -> None:
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--approve", action="store_true", help="无需询问，直接批准通知")
    arguments.add_argument("--vague", action="store_true", help="使用对智能体的模糊描述")
    options = arguments.parse_args()

    agents = create_agents(descriptions=VAGUE_DESCRIPTIONS if options.vague else None)
    agent_swarm = create_swarm(agents)
    text, measurement, _ = run("swarm", agents, agent_swarm, options.approve)
    print(f"\n{text}\n\n准确率：{accuracy(text)}")
    print(measurement.line())


if __name__ == "__main__":
    main()
