"""Module 2: what create_harness() assembles, and how to override each default.

Assembles the harness in several ways and shows, for each one, the tools, the system
prompt length, and memory. No model calls are made.

The provider's native web search (web_search) runs on the model server and does not
appear in tool_names; web_fetch does.

Run from the source/en directory:
    python -m module_2.x_ray
"""

from strands import Agent
from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from common.models import model_label

MODEL = model_label()

VARIANTS: dict[str, dict] = {
    # Everything uses the default.
    "default": {},
    # A map EDITS the default set of tools: False removes one, True adds one.
    "no web and no subagent": {
        "builtin_tools": {"web_fetch": False, "web_search": False, "subagent": False},
    },
    # A list FIXES the tools to exactly those given.
    "read-only files": {"builtin_tools": ["read"]},
    # The task list is optional: it comes from the SDK as a plugin.
    "with task list": {"plugins": [Todos()]},
    # instructions comes after the harness contract, at the end of the system prompt.
    "with domain instructions": {
        "instructions": "You review Python code for an online store. Respond in English.",
    },
    # Long-term memory and sessions saved to disk are enabled; they can be turned off.
    "no memory and no session": {"memory": False, "session": False},
    # Any Agent argument is passed through and takes precedence over the harness shortcut.
    "own system prompt": {"system_prompt": "You are an assistant. Respond in one sentence."},
}


def describe(name: str, options: dict) -> None:
    agent = create_harness(model=MODEL, **options)
    assert isinstance(agent, Agent)  # the harness returns a regular SDK Agent
    memory_store = "enabled" if agent.memory_manager is not None else "disabled"
    print(f"\n{name}")
    print(f"  tools: {', '.join(sorted(agent.tool_names))}")
    print(f"  system prompt: {len(agent.system_prompt or '')} characters")
    print(f"  long-term memory: {memory_store}")


if __name__ == "__main__":
    print(f"Model: {MODEL}")
    for name, options in VARIANTS.items():
        describe(name, options)
