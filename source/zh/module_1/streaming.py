"""模块 1：流式传输智能体循环事件，在终端中进行交互。

`stream_async` 会在智能体工作时返回每个事件：文本片段、
加入对话的消息（包括工具请求）以及最终结果。这正是界面用来显示逐步生成的响应的方式。

在 source/zh 文件夹中运行：
    python -m module_1.streaming

用于测试的问题：
    4 月份收入最高的产品是什么？
    那南部地区整个半年度的情况呢？
    按地区比较 3 月和 6 月。
"""

import asyncio

from strands import Agent

from common.models import build_model, model_label
from module_1.sales_csv import summarize_sales


async def respond(agent: Agent, question: str) -> None:
    """在事件发生时逐个打印智能体循环中的事件。"""
    async for event_record in agent.stream_async(question):
        if "data" in event_record:
            # 模型正在生成的文本片段。
            print(event_record["data"], end="", flush=True)
        elif "message" in event_record and event_record["message"]["role"] == "assistant":
            # 模型的一条完整消息：显示工具请求。
            for block in event_record["message"]["content"]:
                if "toolUse" in block:
                    order = block["toolUse"]
                    print(f"\n  [工具] {order['name']}({order['input']})")
        elif "result" in event_record:
            # 最终的 AgentResult。invocation_context.usage 只统计本次问题。
            usage_mode = event_record["result"].invocation_context.usage
            print(
                f"\n  [结束：调用模型 {usage_mode['turns_taken']} 次，"
                f"输入 {usage_mode['inputTokens']} 个 token，输出 {usage_mode['outputTokens']} 个 token]\n"
            )


async def main() -> None:
    agent = Agent(
        model=build_model(),
        system_prompt="你负责分析销售数据。回答前请使用工具；绝不要编造数字。",
        tools=[summarize_sales],
        callback_handler=None,  # 关闭自动打印：由 respond() 负责打印
    )
    print(f"模型：{model_label()}")
    print("请询问 2026 年 1 月至 6 月的销售情况。输入 'exit' 以结束。\n")
    while True:
        try:
            question = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"退出", "exit", "quit"}:
            break
        if question:
            await respond(agent, question)


if __name__ == "__main__":
    asyncio.run(main())
