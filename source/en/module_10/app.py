"""Module 10, lab: the agent as a service, under the AgentCore Runtime contract.

BedrockAgentCoreApp starts an HTTP server on port 8080 with:
- POST /invocations: the JSON body is sent to the @app.entrypoint function;
- GET /ping: service health check.
The session ID arrives in the X-Amzn-Bedrock-AgentCore-Runtime-Session-Id header.

The process does not retain conversation state: each request creates the agent, loads the
session from disk (FileSessionManager; in production, S3SessionManager or AgentCore
memory), responds, and saves it. If the process crashes or is replaced by another one,
the next request in the same session continues from where it left off.

Each invocation writes one line to output_data/costs.jsonl and logs a warning when it exceeds
the per-invocation cost limit. dashboard.py adds everything up and alerts based on the daily
budget.

    python -m module_10.app                       # locally, at http://127.0.0.1:8080
    docker build -f module_10/Dockerfile -t support .   # from source/ (not executed here)
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands.session import FileSessionManager

from module_10.agent import LIMITS, create_agent, usage_mode
from module_10.telemetry_data import OUTPUT, enable_telemetry

from data import Backend  # fake data from module 9, shared across requests

ALERT_PER_INVOCATION_USD = float(os.environ.get("ALERT_PER_INVOCATION_USD", "0.004"))
SESSIONS = Path(os.environ.get("SESSION_FOLDER", OUTPUT / "sessions_app"))

log = logging.getLogger("support")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
enable_telemetry(OUTPUT / "spans_app.jsonl")
backend = Backend()
app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict, context) -> dict:
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        return {"error": "Send {\"prompt\": \"...\"} with up to 2000 characters."}
    session = context.session_id or "without-session"
    agent = create_agent(backend, session_manager=FileSessionManager(session_id=session, storage_dir=str(SESSIONS)),
                          trace_attributes={"session.id": session})
    starting_point = time.perf_counter()
    outcome = agent(prompt, limits=LIMITS)
    measurement = {**usage_mode(outcome), "seconds": round(time.perf_counter() - starting_point, 2)}
    with (OUTPUT / "costs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"when": time.time(), "session": session, "process": os.getpid(), **measurement}) + "\n")
    if measurement["cost_usd"] > ALERT_PER_INVOCATION_USD:
        log.warning("COST_ALERT session=%s cost_usd=%.4f limit=%.4f", session, measurement["cost_usd"],
                    ALERT_PER_INVOCATION_USD)
    text = str(outcome).strip()
    if outcome.stop_reason.startswith("limit_"):
        # Stopping at the limit does not generate a final response: the last message is from a tool. Without this,
        # the client would receive empty text. The session remains valid; "continue" resumes the work.
        log.warning("LIMIT session=%s stop_reason=%s", session, outcome.stop_reason)
        text = ("This request requires more steps than I can perform at once. "
                 "Respond \"continue\" so I can continue from where I stopped, or ask for one request at a time.")
    return {"response_data": text, "session": session, "process": os.getpid(), **measurement}


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "8080")))
