"""Módulo 3: a mesma pergunta com ferramentas escritas de dois jeitos.

"ruins": um embrulho para cada endpoint da API, com descrição de uma linha, ids técnicos,
retorno cru e completo, e erros que não dizem o que fazer. É o jeito mais comum de começar.

"boas": as de base_interna.py, escritas com os critérios de "Escrever ferramentas para agentes".

O script compara acerto, chamadas ao modelo, tokens e tempo.

Rode da pasta source/pt:
    python -m modulo_3.comparar_ferramentas
"""

import re

from strands import Agent, tool

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_3.base_interna import CLIENTES, PEDIDOS, clientes_buscar, pedidos_buscar

PERGUNTA = "Quantos pedidos foram entregues em novembro de 2026, considerando a data do pedido, e qual foi o valor total deles?"
RESPOSTA_CERTA = (38, 110836.0)


# --- versão ruim: um embrulho por endpoint -------------------------------------------------


@tool
def list_customers() -> list:
    """List customers."""
    return list(CLIENTES.values())


@tool
def get_customer(customer_id: str) -> dict:
    """Get customer."""
    return CLIENTES[customer_id]  # KeyError cru, sem dizer o que fazer


@tool
def list_orders(customer_id: str) -> list:
    """List orders for a customer."""
    return [p for p in PEDIDOS if p["cliente_id"] == customer_id]


@tool
def get_order(order_id: str) -> dict:
    """Get order."""
    return next(p for p in PEDIDOS if p["id"] == order_id)


RUINS = [list_customers, get_customer, list_orders, get_order]
BOAS = [clientes_buscar, pedidos_buscar]


def acertou(texto: str) -> bool:
    """Confere se a resposta traz a quantidade e o valor certos, em qualquer formatação."""
    quantidade, valor = RESPOSTA_CERTA
    digitos = re.sub(r"[^\d]", "", texto)
    return str(quantidade) in texto and f"{valor:.0f}" in digitos


def rodar(rotulo: str, ferramentas: list):
    agente = Agent(
        model=criar_modelo(),
        tools=ferramentas,
        system_prompt="Você responde perguntas sobre os pedidos da loja usando as ferramentas. Responda em português.",
        callback_handler=MostrarPassos(limite_entrada=120),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tempo:
        resultado = agente(PERGUNTA)
    print(f"\n  acertou: {'sim' if acertou(str(resultado)) else 'não'}")
    return medir(rotulo, resultado, tempo.segundos)


def main() -> None:
    medidas = [rodar("ruins", RUINS), rodar("boas", BOAS)]
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
