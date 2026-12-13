"""Data tools (what becomes an MCP tool in the article).

Article rule: procedures go into a skill; strict limits (validation,
permission, approval) stay inside the tool, which returns a readable refusal.
"""

from __future__ import annotations

import json

from strands import tool

from data import Backend


def _json(given: dict) -> str:
    return json.dumps(given, ensure_ascii=False)


def create_tools(backend: Backend, *, order_shows_forecast: bool = True):
    """Creates the tools connected to a backend.

    order_shows_forecast: when False, consult_order no longer returns the
    original estimate. This is the "inside the tool" fix used in version C.
    """

    @tool
    def consult_order(order_id: str) -> str:
        """Queries the order system: status, items, and payment method.

        Args:
            order_id: Order code, for example ORDER-1001.
        """
        backend.register("consult_order")
        order = backend.orders.get(order_id)
        if order is None:
            return _json({"error": f"Order {order_id} not found."})
        given = {"order_id": order_id, **order}
        if not order_shows_forecast:
            given.pop("delivery_forecast")
            given["observation"] = "The delivery estimate is not in this system. Use consult_freight."
        return _json(given)

    @tool
    def consult_freight(order_id: str) -> str:
        """Queries the carrier: current delivery estimate, status, and shipping cost.

        Args:
            order_id: Order code, for example ORDER-1001.
        """
        backend.register("consult_freight")
        freight = backend.freight.get(order_id)
        if freight is None:
            return _json({"error": f"No shipping data for {order_id}."})
        return _json({"order_id": order_id, **freight})

    @tool
    def reschedule_delivery(order_id: str, new_date: str) -> str:
        """Requests a new delivery date from the carrier.

        Args:
            order_id: Order code.
            new_date: Desired date, in DD/MM format.
        """
        # Strict rule inside the tool: applies to any architecture and
        # does not depend on the model remembering it.
        order = backend.orders.get(order_id)
        freight = backend.freight.get(order_id)
        if order is None or freight is None:
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True, "reason": f"Order {order_id} not found."})
        if order["status"] == "delivered":
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True, "reason": "The order has already been delivered, so there is no delivery to reschedule."})
        if not freight["allows_rescheduling"]:
            backend.register("reschedule_delivery:rejected")
            return _json({"rejected": True,
                          "reason": f"{freight['carrier']} does not allow this order to be rescheduled."})
        backend.register("reschedule_delivery:ok")
        freight["current_deadline"] = new_date
        return _json({"rejected": False, "order_id": order_id, "new_date": new_date})

    return consult_order, consult_freight, reschedule_delivery
