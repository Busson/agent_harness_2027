"""Módulo 3: llamada de herramientas mediante código (programmatic tool calling).

Sin ella, cada rastreo es una llamada de herramienta y cada resultado entra en el contexto.
La pregunta a continuación necesita los eventos detallados de 43 pedidos.
Con ella, el modelo escribe un script de Python que llama a las herramientas, filtra e imprime solo lo
importante: solo lo que imprime el script vuelve al contexto.

El programmatic_tool_caller proviene del Strands harness y también sirve en un Agent del SDK. El código
se ejecuta en Monty, un intérprete de Python sin disco, red ni procesos: solo puede acceder a las
herramientas del propio agente.

Ejecuta desde la carpeta source/es:
    python -m modulo_3.llamada_por_codigo
"""

import re

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo
from comun.pasos import MostrarPasos
from modulo_3.base_interna import buscar_pedidos
from modulo_3.servidores import SERVIDORES

PREGUNTA = (
    "Considera los pedidos entregados realizados en octubre de 2026. Según los eventos de la transportadora, "
    "¿cuál fue el tiempo promedio, en días, entre el envío y la entrega? Enumera los pedidos que tardaron más."
)
# Verificado directamente en los datos: 43 pedidos, promedio de 5,19 días, cinco empatados en 8 días.
PROMEDIOS_CORRECTOS = ("5,19", "5,2")
MAS_DEMORADOS = {"P1010", "P1015", "P1017", "P1112", "P1132"}


def verificar(texto: str) -> str:
    media = "sí" if any(m in texto.replace(".", ",") for m in PROMEDIOS_CORRECTOS) else "nodo"
    citados = set(re.findall(r"P\d{4}", texto))
    return f"promedio correcto: {media} | pedidos más demorados: {len(citados & MAS_DEMORADOS)} de {len(MAS_DEMORADOS)}"


def ejecutar(rotulo: str, con_codigo: bool):
    transportadora = MCPClient.load_servers({"transportadora": SERVIDORES["transportadora"]})
    herramientas = [buscar_pedidos, *transportadora]
    if con_codigo:
        herramientas.append(make_programmatic_tool_caller())
    agente = Agent(
        model=crear_modelo(),
        tools=herramientas,
        system_prompt="Respondes preguntas sobre los pedidos de la tienda usando las herramientas. Responde en español.",
        callback_handler=MostrarPasos(limite_entrada=400),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tiempo:
        resultado = agente(PREGUNTA)
    print(f"\n  verificación: {verificar(str(resultado))}")
    return medir(rotulo, resultado, tiempo.segundos)


def main() -> None:
    medidas = [ejecutar("una llamada por rastreo", False), ejecutar("llamada mediante código", True)]
    print()
    print(tabla(medidas))


if __name__ == "__main__":
    main()
