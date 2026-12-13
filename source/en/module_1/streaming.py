"""Module 1: streaming agent loop events while chatting in the terminal.

`stream_async` returns each event as the agent works: text chunks,
messages that enter the conversation (including tool requests), and the final
result. This is what an interface uses to show the response as it appears.

Run from the source/en folder:
    python -m module_1.streaming

Questions to try:
    Which product generated the most revenue in April?
    And in the South, for the entire semester?
    Compare March and June by region.
"""

import asyncio

from strands import Agent

from common.models import build_model, model_label
from module_1.sales_csv import summarize_sales


async def respond(agent: Agent, question: str) -> None:
    """Prints each loop event as it happens."""
    async for event_record in agent.stream_async(question):
        if "data" in event_record:
            # A chunk of the text the model is generating.
            print(event_record["data"], end="", flush=True)
        elif "message" in event_record and event_record["message"]["role"] == "assistant":
            # A complete message from the model: show the tool requests.
            for block in event_record["message"]["content"]:
                if "toolUse" in block:
                    order = block["toolUse"]
                    print(f"\n  [tool] {order['name']}({order['input']})")
        elif "result" in event_record:
            # The final AgentResult. invocation_context.usage counts only this question.
            usage_mode = event_record["result"].invocation_context.usage
            print(
                f"\n  [end: {usage_mode['turns_taken']} calls to the model, "
                f"{usage_mode['inputTokens']} input tokens, {usage_mode['outputTokens']} output tokens]\n"
            )


async def main() -> None:
    agent = Agent(
        model=build_model(),
        system_prompt="You analyze sales. Use the tool before responding; never make up numbers.",
        tools=[summarize_sales],
        callback_handler=None,  # disables automatic printing: respond() does the printing
    )
    print(f"Model: {model_label()}")
    print("Ask about sales from January to June 2026. Type 'exit' to finish.\n")
    while True:
        try:
            question = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            await respond(agent, question)


if __name__ == "__main__":
    asyncio.run(main())
