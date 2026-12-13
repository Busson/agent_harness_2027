"""Reglas de pedidos de una tienda ficticia, usadas en el Laboratorio del Módulo 2."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    precio: float
    cantidad: int


def total(item_list: list[Item]) -> float:
    return round(sum(i.precio * i.cantidad for i in item_list), 2)


def aplicar_cupon(valor: float, cupon: str | None) -> float:
    descuentos = {"BIENVENIDA10": 0.10, "ENVIOGRATIS": 0.0, "VIP20": 0.20}
    return round(valor * (1 - descuentos.get(cupon or "", 0.0)), 2)


def flete(cep: str, peso_kg: float) -> float:
    base = 12.0 if cep.startswith(("0", "1")) else 25.0
    return round(base + 2.5 * max(0.0, peso_kg - 1), 2)


def skus_unicos(skus: list[str]) -> list[str]:
    """Elimina SKUs repetidos manteniendo el orden de la primera aparición."""
    vistos: list[str] = []
    for sku in skus:
        if sku not in vistos:
            vistos.append(sku)
    return vistos
