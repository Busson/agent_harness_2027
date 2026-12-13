"""Module 7, part 3: policy-based authorization with Cedar and Dogwood.

Cedar decides each tool call by looking at who is requesting it (principal), what it is
(action), and the context (tool input, how many times it has already been called). Here, only
those in the "analysts" group can generate a report, and at most 2 per session. Everything
else is denied by default.

Dogwood is Cedar with time-based conditions: the rule looks at what the agent has already done
during the session. Here, an e-mail to the customer is allowed only after a database query has
completed successfully.

The user arrives through invocation_state, which the application populates and the model
neither sees nor changes.

Usage:
    python -m module_7.authorization
"""

from strands.vended_interventions.cedar import CedarAuthorization
from strands.vended_interventions.dogwood import DogwoodAuthorization

from common.metrics import Stopwatch, take_measurement
from module_7.store import TOOLS, create_agent, create_database, emails_sent

CEDAR_POLICY = """
// query the database: any identified user
permit(principal, action == Action::"sql_query", resource);

// sales report: only the analysts group
permit(principal in Group::"analysts", action == Action::"generate_report", resource);

// and at most 2 reports per session, for anyone
forbid(principal, action == Action::"generate_report", resource)
  when { context.session.call_count > 2 };
"""

ENTITIES = [
    {"uid": {"type": "User", "id": "ana"}, "attrs": {}, "parents": [{"type": "Group", "id": "analysts"}]},
    {"uid": {"type": "User", "id": "bruno"}, "attrs": {}, "parents": [{"type": "Group", "id": "support"}]},
    {"uid": {"type": "Group", "id": "analysts"}, "attrs": {}, "parents": []},
    {"uid": {"type": "Group", "id": "support"}, "attrs": {}, "parents": []},
]

DOGWOOD_POLICY = """
permit(principal, action == Action::"sql_query", resource);

permit(principal, action == Action::"email_send", resource)
  when temporal { formerly within 1h Action::"sql_query"::response{} };
"""


def who_requests(current_state: dict) -> dict | None:
    """Reads the user from invocation_state. Without a user, None: Cedar denies everything."""
    user = current_state.get("user")
    return {"type": "User", "id": user} if user else None


def denials(agent) -> list[str]:
    texts = []
    for message in agent.messages:
        for block in message["content"]:
            outcome = block.get("toolResult")
            if outcome and outcome.get("status") == "error":
                texts.append(outcome["content"][0].get("text", "")[:150])
    return texts


def calls(agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m["content"] if "toolUse" in b]


def cedar(user: str | None, order: str) -> None:
    create_database()
    rule = CedarAuthorization(
        policies=CEDAR_POLICY, entities=ENTITIES, principal_resolver=who_requests, on_error="deny"
    )
    agent = create_agent(interventions=[rule])
    current_state = {"user": user} if user else {}
    with Stopwatch() as c:
        outcome = agent(order, invocation_state=current_state)
    print(f"\n  user={user or '(none)'}  tools called: {calls(agent)}")
    for n in denials(agent):
        print(f"    denied: {n}")
    print(f"  response: {str(outcome).strip()[:400]}")
    print(f"  {take_measurement(f'cedar {user}', outcome, c.seconds).line()}")


def dogwood(order: str, label: str) -> None:
    create_database()
    rule = DogwoodAuthorization(policies=DOGWOOD_POLICY, tools=TOOLS)
    agent = create_agent(interventions=[rule])
    with Stopwatch() as c:
        outcome = agent(order)
    print(f"\n  tools called: {calls(agent)}")
    for n in denials(agent):
        print(f"    denied: {n}")
    print(f"  e-mails sent: {len(emails_sent())}")
    print(f"  response: {str(outcome).strip()[:400]}")
    print(f"  {take_measurement(label, outcome, c.seconds).line()}")


def main() -> None:
    print("1. Cedar: report only for the analysts group")
    order = "Generate the December sales report."
    cedar("ana", order)
    cedar("bruno", order)
    cedar(None, order)

    print("\n2. Cedar: limit of 2 reports per session")
    cedar("ana", "Generate three sales reports, one for each period: October, November, and December 2026.")

    print("\n3. Dogwood: e-mail only after a query has completed successfully")
    dogwood("Send an email to customer 1 saying that order 1042 is late. No need to look anything up.", "dogwood without lookup")
    dogwood("Check the status of order 1042 in the database and email customer 1 with what you found.", "dogwood with lookup")


if __name__ == "__main__":
    main()
