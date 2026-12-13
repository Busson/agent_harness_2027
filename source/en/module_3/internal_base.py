"""Module 3: custom tools for the store's internal database (customers and orders).

These are the "good" tools, written according to the criteria in "Writing tools for agents":
  - few and precise: search_orders resolves the customer, filters, and totals in a single call;
  - names with a resource prefix (clients_, orders_, report_);
  - informative return values: the customer's name instead of just the id, and a summarized or detailed format;
  - token savings: a sensible default limit and a warning when the list has been truncated;
  - errors that explain what to do next.

The "bad" version, for comparison, is in compare_tools.py.
"""

import asyncio
import csv
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from strands import tool

FOLDER = Path(__file__).resolve().parent
BASE = json.loads((FOLDER / "data" / "internal_base.json").read_text(encoding="utf-8"))
CLIENTS = {c["id"]: c for c in BASE["clients"]}
ORDERS = BASE["orders"]
STATUS = Literal["pending_shipment", "in_transit", "delivered", "canceled"]


def _without_accents(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _find_customers(label_or_id: str) -> list[dict]:
    if label_or_id.upper() in CLIENTS:
        return [CLIENTS[label_or_id.upper()]]
    target = _without_accents(label_or_id)
    return [c for c in CLIENTS.values() if target in _without_accents(c["name"])]


def _parse_date(text: str, field: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{field}={text!r} is not a date. Use the YYYY-MM-DD format, for example 2026-11-01.")


@tool
def search_clients(name: str) -> list[dict]:
    """Searches the store's customers by name, or part of a name. Ignores capitalization and accents.

    Use before search_orders only when you need contact details or to resolve
    an ambiguity; search_orders already accepts the customer's name directly.

    Args:
        name: Name or part of the name, for example "marina" or "Souza". Also accepts the id, such as "C001".
    """
    findings = _find_customers(name)
    if not findings:
        raise ValueError(f"No customer with {name!r} in the name. Try only the last name or only the first name.")
    return findings


@tool
def search_orders(
    client: str | None = None,
    status: STATUS | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int = 20,
    output_format: Literal["summarized", "detailed"] = "summarized",
) -> dict:
    """Searches the store's orders with filters and returns the list and totals.

    All filters are optional and are combined. The return value includes the quantity and total value
    of ALL orders found, even when the list is truncated by the limit.
    Orders in transit and delivered have tracking_code, which the carrier can look up.

    Args:
        client: Customer's name, part of the name, or id, for example "Marina Souza" or "C001".
        status: Order status in the store.
        since: Start date of the order, inclusive, in the YYYY-MM-DD format.
        until: End date of the order, inclusive, in the YYYY-MM-DD format.
        limit: Number of orders to list, from 1 to 100. Totals do not depend on it.
        output_format: "summarized" includes id, date, customer, status, value, and tracking;
            "detailed" also includes the items in each order.
    """
    orders = ORDERS
    if client:
        findings = _find_customers(client)
        if not findings:
            raise ValueError(f"No customer with {client!r} in the name. Use search_clients to check the spelling.")
        if len(findings) > 1:
            labels = ", ".join(f"{c['name']} ({c['id']})" for c in findings)
            raise ValueError(f"{client!r} corresponds to more than one customer: {labels}. Repeat with the id.")
        orders = [p for p in orders if p["client_id"] == findings[0]["id"]]
    if status:
        orders = [p for p in orders if p["status"] == status]
    if since:
        starting_point = _parse_date(since, "since")
        orders = [p for p in orders if date.fromisoformat(p["calendar_date"]) >= starting_point]
    if until:
        end = _parse_date(until, "until")
        orders = [p for p in orders if date.fromisoformat(p["calendar_date"]) <= end]

    limit = max(1, min(limit, 100))
    item_collection = []
    for p in orders[:limit]:
        line = {
            "id": p["id"],
            "calendar_date": p["calendar_date"],
            "client": CLIENTS[p["client_id"]]["name"],
            "status": p["status"],
            "value": p["value"],
        }
        if "tracking_code" in p:
            line["tracking_code"] = p["tracking_code"]
        if output_format == "detailed":
            line["items"] = p["items"]
        item_collection.append(line)

    response_data = {
        "found_items": len(orders),
        "total_value": round(sum(p["value"] for p in orders), 2),
        "orders": item_collection,
    }
    if len(orders) > limit:
        response_data["warning"] = f"List truncated to {limit} of {len(orders)}. Refine the filters or increase the limit."
    return response_data


@tool
async def generate_delivery_report(month: str) -> str:
    """Generates a delivery report for a month in CSV format, from all orders in the database.

    It takes about 20 seconds. Returns the file path and a summary by status.

    Args:
        month: Month in the YYYY-MM format, for example "2026-11".
    """
    try:
        year, number = (int(part) for part in month.split("-"))
        date(year, number, 1)
    except ValueError:
        raise ValueError(f"month={month!r} is not a month. Use the YYYY-MM format, for example 2026-11.")
    await asyncio.sleep(20)  # simulates a slow query to the store's system
    of_month = [p for p in ORDERS if p["calendar_date"].startswith(f"{year}-{number:02d}")]
    output_data = FOLDER / "output_data"
    output_data.mkdir(exist_ok=True)
    file = output_data / f"deliveries-{year}-{number:02d}.csv"
    with file.open("w", newline="", encoding="utf-8") as f:
        file_writer = csv.writer(f)
        file_writer.writerow(["order", "date", "customer", "state", "status", "value"])
        for p in of_month:
            c = CLIENTS[p["client_id"]]
            file_writer.writerow([p["id"], p["calendar_date"], c["name"], c["uf"], p["status"], p["value"]])
    count: dict[str, int] = {}
    for p in of_month:
        count[p["status"]] = count.get(p["status"], 0) + 1
    summary = ", ".join(f"{n} {s}" for s, n in sorted(count.items()))
    return f"Report saved to {file.relative_to(FOLDER.parent)}: {len(of_month)} orders ({summary})."


TOOLS = [search_clients, search_orders, generate_delivery_report]
