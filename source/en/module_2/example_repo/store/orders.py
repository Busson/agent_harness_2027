"""Order rules for a fictional store, used in the lab for module 2."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    price: float
    quantity: int


def total(items: list[Item]) -> float:
    return round(sum(i.price * i.quantity for i in items), 2)


def apply_coupon(value: float, coupon: str | None) -> float:
    discounts = {"WELCOME10": 0.10, "FREESHIPPING": 0.0, "VIP20": 0.20}
    return round(value * (1 - discounts.get(coupon or "", 0.0)), 2)


def freight(cep: str, weight_kg: float) -> float:
    base = 12.0 if cep.startswith(("0", "1")) else 25.0
    return round(base + 2.5 * max(0.0, weight_kg - 1), 2)


def unique_skus(skus: list[str]) -> list[str]:
    """Remove duplicate SKUs while preserving the order of first appearance."""
    seen: list[str] = []
    for sku in skus:
        if sku not in seen:
            seen.append(sku)
    return seen
