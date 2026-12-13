"""Módulo 1: el agente útil más pequeño, conversando en la terminal.

Un agente en Strands es un modelo, un prompt de sistema y herramientas,
conectados por un bucle: el modelo solicita una herramienta, el SDK la ejecuta, el resultado
vuelve al modelo, hasta que responde sin solicitar nada más.

El agente conserva la conversación entre una pregunta y otra (agente.messages),
por lo que puedes hacer preguntas de seguimiento.

Ejecuta desde la carpeta source/es:
    python -m modulo_1.agente_minimo

Preguntas para probar:
    ¿Cuántos días faltan para el 15 de enero de 2027?
    ¿Qué día de la semana cae esa fecha y cuántas semanas completas faltan?
    ¿Cuánto es el 15% de 4.200 multiplicado por 12?
"""

import ast
import operator
from datetime import date

from strands import Agent, tool
from strands.vended_tools import http_request

from comun.modelos import crear_modelo, nombre_del_modelo

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


@tool
def dias_hasta(fecha_iso: str) -> int:
    """Cuenta cuántos días faltan desde hoy hasta una fecha. Es negativo si la fecha ya pasó.

    Args:
        fecha_iso: Fecha en formato AAAA-MM-DD, por ejemplo 2027-01-15.
    """
    return (date.fromisoformat(fecha_iso) - date.today()).days


@tool
def dia_de_la_semana(fecha_iso: str) -> str:
    """Indica en qué día de la semana cae una fecha.

    Args:
        fecha_iso: Fecha en formato AAAA-MM-DD, por ejemplo 2027-01-15.
    """
    return DIAS[date.fromisoformat(fecha_iso).weekday()]


_OPERACIONES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _evaluar(nodo: ast.AST) -> float:
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERACIONES:
        izquierda, derecha = _evaluar(nodo.left), _evaluar(nodo.right)
        if isinstance(nodo.op, ast.Pow) and abs(derecha) > 100:
            raise ValueError("no se aceptan exponentes mayores que 100")
        return _OPERACIONES[type(nodo.op)](izquierda, derecha)
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in _OPERACIONES:
        return _OPERACIONES[type(nodo.op)](_evaluar(nodo.operand))
    raise ValueError("usa solo números, paréntesis y + - * / // % **")


@tool
def calcular(expresion: str) -> float:
    """Calcula una expresión aritmética. Úsala en lugar de hacer cálculos mentalmente.

    Acepta números, paréntesis y los operadores + - * / // % **.
    No acepta variables ni funciones. Usa un punto como separador decimal.

    Args:
        expresion: El cálculo, por ejemplo (4200 * 0.15) * 12.
    """
    return _evaluar(ast.parse(expresion, mode="eval").body)


agente = Agent(
    model=crear_modelo(),
    system_prompt=(
        "Eres un asistente directo. Responde en español, en un máximo de tres frases. "
        "Usa las herramientas para fechas y cálculos en lugar de calcular mentalmente."
    ),
    tools=[dias_hasta, dia_de_la_semana, calcular, http_request],
)


def conversar() -> None:
    print(f"Modelo: {nombre_del_modelo()}")
    print("Pregunta lo que quieras. Escribe 'exit' para terminar.\n")
    while True:
        try:
            pregunta = input("tú> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if pregunta.lower() in {"salir", "exit", "quit"}:
            break
        if not pregunta:
            continue

        # La salida estándar del agente imprime la respuesta en streaming y una línea
        # "Tool #N: nombre" por cada herramienta que el modelo solicita.
        resultado = agente(pregunta)
        usadas = list(resultado.metrics.tool_metrics)
        print(f"\n  [parada: {resultado.stop_reason} | herramientas hasta ahora: {', '.join(usadas) or 'ninguna'}]\n")


if __name__ == "__main__":
    conversar()
