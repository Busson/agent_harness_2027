"""Module 5, Interoperable Context exercise: the communication specialist's context in an agent outside Swarm.

The Swarm communication specialist has two pieces: the instructions in the SKILL.md file for the
incident-communication skill, and the status_publish tool. Here, both go to a
different agent, assembled by the Strands harness, without rewriting anything:
  - the skill is included through the Agent Skills patterns (skills=);
  - the tool is included through MCP (mcp_servers=), in server_status.py.

These are two of the patterns that the Interoperable Context charter promises to adopt and extend.

The incident is different: the agent has never seen INC-4127 or Swarm.

Run from the source/en directory:
    python -m module_5.other_agent
"""

import sys
from pathlib import Path

from strands_harness import create_harness

from common.models import model_label
from common.steps import ShowSteps

FOLDER = Path(__file__).resolve().parent

INCIDENT = """INC-4190, opened on 2026-12-11 09:20. Since 09:12, the product search has returned no results for
about half of all searches. The search team is rebuilding the index; the estimated time is 40 minutes.
The catalog and checkout are working normally."""

agent = create_harness(
    model=model_label(),
    skills=str(FOLDER / "skills"),
    mcp_servers={"status": {"command": sys.executable, "args": ["-m", "module_5.server_status"], "cwd": str(FOLDER.parent)}},
    builtin_tools=[],  # only the skill and MCP: no shell or file access
    memory=False,
    session=False,
    callback_handler=ShowSteps(),
)


if __name__ == "__main__":
    print(f"Tools: {', '.join(sorted(agent.tool_names))}\n")
    agent(f"Notify customers about this incident:\n{INCIDENT}")
    print()
