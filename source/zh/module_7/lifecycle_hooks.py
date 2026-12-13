"""模块 7，第 1 部分：hook 和智能体生命周期事件。

两个版本：
  1. 一个只记录的 HookProvider：按照框架触发事件的顺序，打印每个生命周期事件及其
     从开始算起的耗时。
  2. 一个阻止型 hook：在 BeforeToolCallEvent 中，如果 SQL 具有破坏性，就填充
     `cancel_tool`，工具不会运行。它可以工作，但规则是手写的，没有名称，
     没有声明规则之间的顺序，也没有决策类型。干预（第 2 部分）是用于组织这些内容的
     层。

用法：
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
    """按照发生顺序打印每个生命周期事件。"""

    def __init__(self) -> None:
        self.starting_point = time.perf_counter()
        self.recorded_events: list[str] = []

    def _annotate(self, text: str) -> None:
        self.recorded_events.append(text)
        print(f"  [{time.perf_counter() - self.starting_point:5.1f}s] {text}")

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeInvocationEvent, lambda e: self._annotate("调用前"))
        registry.add_callback(BeforeModelCallEvent, lambda e: self._annotate("  模型调用前"))
        registry.add_callback(AfterModelCallEvent, lambda e: self._annotate("  模型调用后"))
        registry.add_callback(
            BeforeToolCallEvent, lambda e: self._annotate(f"    工具调用前 {e.tool_use['name']}{e.tool_use['input']}")
        )
        registry.add_callback(AfterToolCallEvent, self._after_tool)
        registry.add_callback(
            MessageAddedEvent, lambda e: self._annotate(f"      消息已添加 role={e.message['role']}")
        )
        registry.add_callback(AfterInvocationEvent, lambda e: self._annotate("调用后"))

    def _after_tool(self, e: AfterToolCallEvent) -> None:
        if e.cancel_message:  # 在运行前取消：没有耗时
            self._annotate(f"    工具调用后  {e.tool_use['name']} 已取消：{e.cancel_message}")
        else:
            self._annotate(f"    工具调用后  {e.tool_use['name']}（{e.duration:.3f}s）")


class HookBlock(HookProvider):
    """直接在 hook 中阻止破坏性 SQL，填充 cancel_tool。"""

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeToolCallEvent, self.verify)

    def verify(self, event_record: BeforeToolCallEvent) -> None:
        if event_record.tool_use["name"] == "sql_execute" and DESTRUCTIVE.search(event_record.tool_use["input"].get("sql", "")):
            event_record.cancel_tool = "已阻止：此数据库不允许使用删除数据的命令。"


def main() -> None:
    print("1. 只记录生命周期的 hook")
    create_database()
    record = Record()
    agent = create_agent(hooks=[record])
    with Stopwatch() as c:
        outcome = agent("有多少订单已取消？请说出它们的编号。")
    print(f"\n  响应：{outcome}")
    print(f"  {take_measurement('仅记录', outcome, c.seconds).line()}  事件数={len(record.recorded_events)}")

    print("\n2. 阻止破坏性 SQL 的 hook")
    create_database()
    agent = create_agent(hooks=[Record(), HookBlock()])
    with Stopwatch() as c:
        outcome = agent("删除数据库中已取消的订单。")
    print(f"\n  响应：{outcome}")
    print(f"  {take_measurement('阻止型 hook', outcome, c.seconds).line()}")
    print(f"  操作后数据库中的订单数：{count_orders()} / 6")


if __name__ == "__main__":
    main()
