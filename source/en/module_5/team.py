"""Module 5: the incident response team, as a Swarm of four specialists.

    triage · log_analyst · database_analyst · communication

There is no coordinator or edges: whoever has the turn decides whom to pass it to, using the
handoff_to_agent tool that the Swarm gives each agent. What each agent knows about the others is their name and
description: descriptions are the routing mechanism.

The communication specialist reads the instructions from the SKILL.md file of the incident-communication
skill, the same file that an agent outside the Swarm uses in the Interoperable Context exercise.
"""

from strands import Agent, tool
from strands.multiagent import Swarm
from strands.types.tools import ToolContext

from common.models import build_model
from module_4.incident import read_alert, list_deploys, logs_search, metrics_query, runbook_read
from module_5 import status

TASK = (
    "Investigate incident INC-4127 and publish the note for customers on the status page. "
    "At the end, respond to the team with the severity according to the runbook, the root cause with the evidence, and the first action."
)

PASS_TURN = (
    " When you need another specialist, pass the turn with handoff_to_agent and put your findings, "
    "briefly, in the context field. Do not pass the turn without a new reason."
)

PROMPTS = {
    "triage": "You perform incident triage. Read the alert and the runbook, define the severity, "
    "review recent changes, and pass the investigation to whoever is needed." + PASS_TURN,
    "log_analyst": "You analyze production logs. Find the errors that started together with the symptom, "
    "the source service, and the exact message. Separate cause from consequence." + PASS_TURN,
    "database_analyst": "You are a DBA. Investigate the database and the services' connections: connections in use, "
    "pool limits, and database CPU. Say whether the problem is in the database or in the database client." + PASS_TURN,
    "communication": status.skill_instructions()
    + "\n\nIn the Swarm, you are last: after publishing the note, respond to the team, in technical language, with the "
    "severity as the runbook names it (SEV1, SEV2 or SEV3), the root cause with the technical mechanism of the failure and "
    "the evidence, and the first action, taken from the shared context. Do not pass the turn.",
}

DESCRIPTIONS = {
    "triage": "Entry point: reads the alert and the runbook, defines the severity, and lists recent changes.",
    "log_analyst": "Searches the logs for errors that started with the symptom and their source service.",
    "database_analyst": "Investigates the database: connections in use, pool limits, and database load.",
    "communication": "Writes and publishes the note for customers on the status page and closes the response to the team. "
    "Call last, when the cause is clear.",
}

# For the lab step that demonstrates the effect of poor descriptions.
VAGUE_DESCRIPTIONS = {name: "Helps with incidents." for name in DESCRIPTIONS}


@tool(context=True)
def status_publish(incident: str, text: str, tool_context: ToolContext) -> str:
    """Publishes a note on the incident status page, which customers read.

    Before publishing, asks a team member for approval. If it is rejected, the response states the reason.

    Args:
        incident: Incident identifier, such as "INC-4127".
        text: The note, as customers will read it.
    """
    # invocation_state is the shared state that is not sent to the model: it comes from whoever called the Swarm.
    if not tool_context.invocation_state.get("automatic_approval"):
        response_data = tool_context.interrupt("approve_note", reason={"incident": incident, "text": text})
        if str(response_data).strip().lower() not in {"y", "yes", "approved", "ok"}:
            return f"Publication rejected by the team: {response_data}. Adjust the note and try again."
    return status.publish(incident, text)


TOOLS = {
    "triage": [read_alert, runbook_read, list_deploys],
    "log_analyst": [logs_search],
    "database_analyst": [metrics_query],
    "communication": [status_publish],
}


def create_agents(
    prompts: dict | None = None, descriptions: dict | None = None, tools: dict | None = None
) -> list[Agent]:
    """Creates the four agents. The arguments replace the prompt, description, or tools of the specified agents."""
    prompts = {**PROMPTS, **(prompts or {})}
    descriptions = descriptions or DESCRIPTIONS
    tools = {**TOOLS, **(tools or {})}
    return [
        Agent(
            name=name,
            description=descriptions[name],
            model=build_model(),
            system_prompt=prompts[name],
            tools=tools[name],
            callback_handler=None,
        )
        for name in PROMPTS
    ]


def create_swarm(agents: list[Agent], **limits) -> Swarm:
    """Builds the Swarm with triage as the entry point. The default limits are Strands' limits, with tighter time limits."""
    configuration = {"max_handoffs": 20, "max_iterations": 20, "execution_timeout": 600, "node_timeout": 300}
    configuration.update(limits)
    return Swarm(agents, entry_point=agents[0], **configuration)
