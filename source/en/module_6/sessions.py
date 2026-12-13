"""Module 6: save the conversation on one day and resume it on another, by session id.

FileSessionManager saves each message and the agent's state to JSON files as soon as
they change. A new process that creates the agent with the same session_id starts with the conversation
and state from where the previous one left off.

Run from the source/en folder, each day in a separate process:
    python -m module_6.sessions --day 1
    python -m module_6.sessions --day 2
    python -m module_6.sessions --day 2 --without-session     # the same request, without yesterday's session
    python -m module_6.sessions --delete                 # starts over from scratch
"""

import argparse
import shutil

from strands.session import FileSessionManager

from common.metrics import Stopwatch, take_measurement
from module_6.virtual_assistant import OUTPUT, accuracy, create_assistant

SESSIONS = OUTPUT / "sessions"
SESSION = "on-call-inc-4127"

DAY_1 = (
    "An incident has started, INC-4127. For now, just read the alert and the runbook and state the "
    "probable severity. I made two agreements with management: Carla Menezes is responsible for the "
    "incident, and the final summary will go to the #crisis-checkout channel. My on-call shift is over: "
    "we'll continue tomorrow."
)
DAY_2 = (
    "Good morning! Let's continue where we left off yesterday: find the root cause and write the final "
    "summary for the channel we agreed on, stating who is responsible for the incident."
)


def verify_day_2(text: str) -> str:
    """The technical score from module 4 plus the two agreements that exist only in yesterday's conversation."""
    combined = {"Carla": "Carla" in text, "#crisis-checkout": "#crisis-checkout" in text}
    remembered = [name for name, ok in combined.items() if ok]
    return f"{accuracy(text)}; agreements {len(remembered)}/2 ({', '.join(remembered) or 'none'})"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--day", type=int, choices=(1, 2), default=1)
    parser.add_argument("--without-session", action="store_true", help="runs without the FileSessionManager")
    parser.add_argument("--delete", action="store_true", help="deletes the saved session and exits")
    args = parser.parse_args()

    if args.delete:
        shutil.rmtree(SESSIONS, ignore_errors=True)
        print("Session deleted.")
        return

    extras = {}
    if not args.without_session:
        extras["session_manager"] = FileSessionManager(session_id=SESSION, storage_dir=str(SESSIONS))
    agent = create_assistant(**extras)

    print(f"Messages on opening: {len(agent.messages)}  |  state: {agent.state.get()}")
    if args.day == 1:
        agent.state.set("incident", "INC-4127")
        agent.state.set("stage", "triage")

    with Stopwatch() as c:
        outcome = agent(DAY_1 if args.day == 1 else DAY_2)
    if args.day == 2:
        agent.state.set("stage", "cause found")

    print(f"\n{outcome}\n")
    print(take_measurement(f"day {args.day}{' without session' if args.without_session else ''}", outcome, c.seconds).line())
    print(f"Messages on closing: {len(agent.messages)}  |  state: {agent.state.get()}")
    if args.day == 2:
        print(f"Score: {verify_day_2(str(outcome))}")
    if not args.without_session:
        files = sorted(p.relative_to(SESSIONS).as_posix() for p in SESSIONS.rglob("*.json"))
        print(f"\n{len(files)} files in output_data/sessions/, for example:")
        for name in files[:4]:
            print(f"  {name}")


if __name__ == "__main__":
    main()
