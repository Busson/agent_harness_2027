"""Module 2: a complete agent in one line, with the Strands harness.

create_harness() returns a regular strands.Agent, already set up with a system prompt,
shell, file tools, web access, context management and caching, long-term memory,
sessions, a subagent, and Agent Skills.

The model is specified by name, in the "provider/name" format, the same STRANDS_MODEL from .env.

Warning: the shell and file tools act on your machine, in the folder where
you ran the script, without isolation. Module 8 covers how to isolate execution.

Run from the source/en folder:
    python -m module_2.minimal_harness

Questions to try:
    What is in this folder? Summarize it in three lines.
    What is the largest Python file here, and what does it do?
    Remember that I prefer answers in bullet points.
"""

from strands_harness import create_harness

from common.models import model_label
from common.steps import ShowSteps, request_reasoning_summary

# ShowSteps prints the reasoning, each tool call, and the response as they arrive.
agent = create_harness(model=model_label(), callback_handler=ShowSteps())
request_reasoning_summary(agent)


def converse() -> None:
    print(f"Model: {model_label()} | session: {agent.session_id}")
    print(f"Tools: {', '.join(sorted(agent.tool_names))}")
    print("Ask anything. Type 'exit' to finish.\n")
    try:
        while True:
            try:
                question = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if question.lower() in {"exit", "quit"}:
                break
            if question:
                agent(question)
                print("\n")
    finally:
        # Long-term memory is extracted in the background; shutdown() saves anything remaining.
        agent.shutdown()
        print(f"To resume this conversation, pass session={{'id': '{agent.session_id}'}} to create_harness.")


if __name__ == "__main__":
    converse()
