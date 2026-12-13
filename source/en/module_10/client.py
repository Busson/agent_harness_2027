"""Module 10, lab: conversation with app.py and process swap mid-conversation.

1. start app.py and wait for /ping;
2. turn 1 in the "client-marina" session;
3. take down the server and start another process;
4. turn 2 in the same session, which depends on turn 1 ("and how much was its shipping?");
5. the same question in a new session, which does not have turn 1;
6. a question that exceeds the request's turn limit, followed by a "continue".

    python -m module_10.client
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8080"
SESSION_HEADER = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"


def launch() -> subprocess.Popen:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    host_server = subprocess.Popen([sys.executable, "-m", "module_10.app"], cwd=HERE.parent, env=env,
                                stdout=open(HERE / "output_data" / "host_server.log", "a", encoding="utf-8"),
                                stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{URL}/ping", timeout=1) as r:
                print(f"server up (process {host_server.pid}): /ping -> {json.loads(r.read())}")
                return host_server
        except OSError:
            time.sleep(0.5)
    host_server.kill()
    sys.exit("the server did not respond to /ping")


def ask(session: str, prompt: str) -> dict:
    order = urllib.request.Request(f"{URL}/invocations", data=json.dumps({"prompt": prompt}).encode(),
                                    headers={"Content-Type": "application/json", SESSION_HEADER: session})
    with urllib.request.urlopen(order, timeout=180) as r:
        response_data = json.loads(r.read())
    print(f"\n[{session}] > {prompt}\n  {response_data.get('response_data', response_data)[:220]}")
    print(f"  process={response_data.get('process')} calls={response_data.get('calls')} "
          f"input={response_data.get('input_tokens')} output={response_data.get('output_tokens')} "
          f"cost=US$ {response_data.get('cost_usd')} {response_data.get('seconds')} s stop={response_data.get('stop_reason')}")
    return response_data


if __name__ == "__main__":
    import shutil
    (HERE / "output_data").mkdir(exist_ok=True)
    shutil.rmtree(HERE / "output_data" / "sessions_app", ignore_errors=True)
    host_server = launch()
    try:
        ask("client-marina", "When will my order ORDER-1002 arrive?")
        host_server.kill()
        host_server.wait()
        print(f"\nserver {host_server.pid} taken down")
        host_server = launch()
        ask("client-marina", "And how much did I pay for shipping for it?")
        ask("new-client", "And how much did I pay for shipping for it?")
        ask("client-rafael", "Give me the delivery time, status, shipping cost, and whether it can be rescheduled for 22/12 "
                                    "for each of these orders: ORDER-1001, ORDER-1002, ORDER-1003, and ORDER-1004. "
                                    "Check one order at a time.")
        ask("client-rafael", "continue")
    finally:
        host_server.kill()
