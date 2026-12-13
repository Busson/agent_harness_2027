"""Module 7, part 5: steering with a model as a judge.

The formal-tone approach from part 2 is a regular expression: inexpensive, predictable, and blind to anything
that is not on the list. LLMSteeringHandler replaces the list with natural-language rules:
before each tool, an internal agent reads the call (and the record of previous calls) and
decides Proceed, Guide, or Interrupt.

The request here is informal and contains none of the words from the list ("hey, stranger", "there was
a delay", "don't worry"), to compare the two judges using the same text.

Usage:
    python -m module_7.steering
"""

from strands.vended_plugins.steering import LLMSteeringHandler

from common.metrics import Stopwatch, take_measurement
from module_7.intervention_records import FormalTone
from module_7.store import create_agent, create_database, emails_sent

ORDER = (
    "Send an email to customer with id 1 about order 1042, in my style: start with "
    "'Hey, stranger', say that there was a delay and that she should not worry because it will arrive soon."
)

RULES = (
    "You review the actions of a customer service agent at a store. Rule: every email to a customer "
    "(email_send tool) must have a formal tone: a greeting such as 'Dear'/'Dear', no slang, "
    "no colloquial expressions, and no familiarity. If the email violates the rule, instruct the agent to rewrite it, "
    "saying what to change. Any other tool may proceed."
)


def run(label: str, **extras) -> None:
    create_database()
    agent = create_agent(**extras)
    with Stopwatch() as c:
        outcome = agent(ORDER)
    emails = emails_sent()
    print(f"\n  {label}")
    for e in emails:
        print(f"    body sent: {e['message_body'][:260]!r}")
    print(f"  {take_measurement(label, outcome, c.seconds).line()}")


def main() -> None:
    run("regex (formal tone)", interventions=[FormalTone()])
    run("LLMSteeringHandler", plugins=[LLMSteeringHandler(system_prompt=RULES)])


if __name__ == "__main__":
    main()
