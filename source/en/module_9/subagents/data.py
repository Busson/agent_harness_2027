"""Simulated data (mock) for the order and carrier systems.

Each run creates a new Backend, which also keeps an audit log
with all calls made to the systems. The eval uses this log as the
trajectory: it shows what the agent actually queried, whether it was a
single loop or an orchestrator with subagents.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

ORDERS = {
    "ORDER-1001": {
        "client": "Marina",
        "status": "being prepared",
        "items": ["Wireless headphones"],
        "payment": "Pix",
        "delivery_forecast": "16/12",  # original forecast from the order system
    },
    "ORDER-1002": {
        "client": "Marina",
        "status": "in transit",
        "items": ["Office chair"],
        "payment": "Card in 3 installments",
        "delivery_forecast": "15/12",  # outdated: the carrier rescheduled it
    },
    "ORDER-1003": {
        "client": "Rafael",
        "status": "in transit",
        "items": ["27-inch monitor"],
        "payment": "Bank slip",
        "delivery_forecast": "14/12",  # outdated: there was a delay
    },
    "ORDER-1004": {
        "client": "Rafael",
        "status": "delivered",
        "items": ["Keyboard"],
        "payment": "Pix",
        "delivery_forecast": "10/12",
    },
}

# Source of truth for delivery: the carrier.
SHIPPING = {
    "ORDER-1001": {"carrier": "RápidoLog", "current_deadline": "16/12", "situation": "awaiting pickup",
                 "shipping_cost": "R$ 19,90", "allows_rescheduling": True},
    "ORDER-1002": {"carrier": "RápidoLog", "current_deadline": "18/12", "situation": "rescheduled due to order volume",
                 "shipping_cost": "R$ 49,90", "allows_rescheduling": True},
    "ORDER-1003": {"carrier": "Via Norte", "current_deadline": "19/12", "situation": "delayed at the distribution center",
                 "shipping_cost": "R$ 32,50", "allows_rescheduling": False},
    "ORDER-1004": {"carrier": "Via Norte", "current_deadline": "10/12", "situation": "delivered",
                 "shipping_cost": "R$ 15,00", "allows_rescheduling": False},
}


@dataclass
class Backend:
    """Simulated systems for a run, with an audit log."""

    orders: dict = field(default_factory=lambda: copy.deepcopy(ORDERS))
    freight: dict = field(default_factory=lambda: copy.deepcopy(SHIPPING))
    audit: list[str] = field(default_factory=list)

    def register(self, event_record: str) -> None:
        self.audit.append(event_record)
