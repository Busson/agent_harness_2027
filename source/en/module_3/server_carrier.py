"""Module 3: MCP server for a fictional carrier, the lab's "external service."

It knows nothing about the store: it only knows tracking codes. It is a separate process that speaks
the MCP protocol, so it could be written in another language or run on another machine.

Run it from the source/en folder. Over stdio, the agent starts the server on its own; you do not need to run anything.
Over HTTP, start the server in a terminal and leave it open:
    python -m module_3.server_carrier --http
It runs at http://127.0.0.1:8765/mcp
"""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer

RECORDS = json.loads((Path(__file__).resolve().parent / "data" / "carrier.json").read_text(encoding="utf-8"))
TODAY = date.fromisoformat(RECORDS["today"])
TRACKING = RECORDS["trackings"]
DEADLINE_BY_STATE = {"SP": 2, "RJ": 3, "MG": 3, "PR": 3, "SC": 4, "RS": 4, "GO": 4, "BA": 5, "PE": 6, "CE": 6, "AM": 9}

host_server = MCPServer(
    name="carrier",
    instructions="Package tracking and delivery-time estimates from Fast Carrier.",
)


@host_server.tool()
async def query_tracking(code: str, output_format: Literal["summarized", "detailed"] = "summarized") -> dict:
    """Checks the status of a package by its tracking code.

    The status is "delivered", "en_route", or "late" (the estimated delivery date has passed).
    "summarized" returns the status, estimate, and latest location; "detailed" returns all events.

    Args:
        code: Tracking code, in the format BR123456789LJ.
        output_format: How much detail to return.
    """
    await asyncio.sleep(0.3)  # simulates the latency of a real service
    code = code.strip().upper()
    if code not in TRACKING:
        raise ValueError(f"Code {code!r} not found. Check that it has the format BR123456789LJ.")
    tracking = TRACKING[code]
    last = tracking["recorded_events"][-1]
    response_data = {
        "code": code,
        "situation": tracking["situation"],
        "delivery_forecast": tracking["delivery_forecast"],
        "last_location": last["local"],
        "last_event": f"{last['calendar_date']}: {last['description']}",
    }
    if tracking["situation"] == "late":
        response_data["days_late"] = (TODAY - date.fromisoformat(tracking["delivery_forecast"])).days
    if output_format == "detailed":
        response_data["recorded_events"] = tracking["recorded_events"]
    return response_data


@host_server.tool()
def estimate_deadline(uf_destination: str, weight_kg: float) -> dict:
    """Estimates the delivery time, in business days, from Cajamar (SP).

    Args:
        uf_destination: Destination state abbreviation, such as "BA".
        weight_kg: Package weight in kilograms. Above 30 kg, the delivery time increases by 2 days.
    """
    uf = uf_destination.strip().upper()
    if uf not in DEADLINE_BY_STATE:
        raise ValueError(f"We do not serve {uf!r}. Served states: {', '.join(sorted(DEADLINE_BY_STATE))}.")
    day_count = DEADLINE_BY_STATE[uf] + (2 if weight_kg > 30 else 0)
    return {"uf_destination": uf, "business_days": day_count}


if __name__ == "__main__":
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--http", action="store_true", help="serve over HTTP instead of stdio")
    arguments.add_argument("--network_port", type=int, default=8765)
    options = arguments.parse_args()
    if options.http:
        host_server.run("streamable-http", host="127.0.0.1", port=options.network_port)
    else:
        host_server.run()
