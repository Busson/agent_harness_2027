"""Regras de pedidos de uma loja fictícia, usadas no laboratório do módulo 2."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    preco: float
    quantidade: int


def total(itens: list[Item]) -> float:
    return round(sum(i.preco * i.quantidade for i in itens), 2)


def aplicar_cupom(valor: float, cupom: str | None) -> float:
    descontos = {"BEMVINDO10": 0.10, "FRETEGRATIS": 0.0, "VIP20": 0.20}
    return round(valor * (1 - descontos.get(cupom or "", 0.0)), 2)


def frete(cep: str, peso_kg: float) -> float:
    base = 12.0 if cep.startswith(("0", "1")) else 25.0
    return round(base + 2.5 * max(0.0, peso_kg - 1), 2)


def skus_unicos(skus: list[str]) -> list[str]:
    """Remove SKUs repetidos mantendo a ordem da primeira aparição."""
    vistos: list[str] = []
    for sku in skus:
        if sku not in vistos:
            vistos.append(sku)
    return vistos
