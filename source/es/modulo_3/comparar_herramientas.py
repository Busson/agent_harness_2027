"""Módulo 3: la misma pregunta con herramientas escritas de dos maneras.

"malas": un envoltorio para cada endpoint de la API, con una descripción de una línea, ids técnicos,
retorno crudo y completo, y errores que no indican qué hacer. Es la manera más común de comenzar.

"buenas": las de base_interna.py, escritas con los criterios de "Escribir herramientas para agentes".

El script compara aciertos, llamadas al modelo, tokens y tiempo.

Ejecuta desde la carpeta source/es:
    python -m modulo_3.comparar_herramientas
"""

import re

from strands import Agent, tool

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_3.base_interna import CLIENTES, PEDIDOS, buscar_clientes, buscar_pedidos

PREGUNTA = "¿Cuántos pedidos fueron entregados en noviembre de 2026, considerando la fecha del pedido, y cuál fue el valor total de estos?"
RESPUESTA_CORRECTA = (38, 110836.0)


# --- versión mala: un envoltorio por endpoint -------------------------------------------------


@tool
def list_customers() -> list:
    """Lista clientes."""
    return list(CLIENTES.values())


@tool
def get_customer(customer_id: str) -> dict:
    """Obtiene un cliente."""
    return CLIENTES[customer_id]  # KeyError crudo, sin indicar qué hacer


@tool
def list_orders(customer_id: str) -> list:
    """Lista los pedidos de un cliente."""
    return [p for p in PEDIDOS if p["cliente_id"] == customer_id]


@tool
def get_order(order_id: str) -> dict:
    """Obtiene un pedido."""
    return next(p for p in PEDIDOS if p["id"] == order_id)


MALAS = [list_customers, get_customer, list_orders, get_order]
BUENAS = [buscar_clientes, buscar_pedidos]


def acertado(texto: str) -> bool:
    """Comprueba que la respuesta incluya la cantidad y el valor correctos, en cualquier formato."""
    cantidad, valor = RESPUESTA_CORRECTA
    digitos = re.sub(r"[^\d]", "", texto)
    return str(cantidad) in texto and f"{valor:.0f}" in digitos


def ejecutar(rotulo: str, herramientas: list):
    agente = Agent(
        model=crear_modelo(),
        tools=herramientas,
        system_prompt="Respondes preguntas sobre los pedidos de la tienda usando las herramientas. Responde en español.",
        callback_handler=MostrarPasos(limite_entrada=120),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tiempo:
        resultado = agente(PREGUNTA)
    print(f"\n  acierto: {'sí' if acertado(str(resultado)) else 'nodo'}")
    return medir(rotulo, resultado, tiempo.segundos)


def main() -> None:
    medidas = [ejecutar("malas", MALAS), ejecutar("buenas", BUENAS)]
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
