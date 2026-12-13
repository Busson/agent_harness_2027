"""Módulo 1: streaming de los eventos del bucle del agente, conversando en la terminal.

`stream_async` devuelve cada evento mientras el agente trabaja: fragmentos de texto,
mensajes que entran en la conversación (incluidas solicitudes de herramientas) y el resultado
final. Es lo que una interfaz usa para mostrar la respuesta a medida que aparece.

Ejecuta desde la carpeta source/es:
    python -m modulo_1.streaming

Preguntas para probar:
    ¿Qué producto facturó más en abril?
    ¿Y en el Sur, durante todo el semestre?
    Compara marzo y junio por región.
"""

import asyncio

from strands import Agent

from comun.modelos import crear_modelo, nombre_del_modelo
from modulo_1.ventas_csv import resumir_ventas


async def responder(agente: Agent, pregunta: str) -> None:
    """Imprime cada evento del bucle mientras ocurre."""
    async for evento in agente.stream_async(pregunta):
        if "data" in evento:
            # Un fragmento del texto que el modelo está generando.
            print(evento["data"], end="", flush=True)
        elif "message" in evento and evento["message"]["role"] == "assistant":
            # Un mensaje completo del modelo: mostramos las solicitudes de herramientas.
            for bloque in evento["message"]["content"]:
                if "toolUse" in bloque:
                    pedido = bloque["toolUse"]
                    print(f"\n  [herramienta] {pedido['name']}({pedido['input']})")
        elif "result" in evento:
            # El AgentResult final. invocation_context.usage cuenta solo esta pregunta.
            uso = evento["result"].invocation_context.usage
            print(
                f"\n  [fin: {uso['turns_taken']} llamadas al modelo, "
                f"{uso['inputTokens']} tokens de entrada, {uso['outputTokens']} de salida]\n"
            )


async def main() -> None:
    agente = Agent(
        model=crear_modelo(),
        system_prompt="Analizas ventas. Usa la herramienta antes de responder; nunca inventes números.",
        tools=[resumir_ventas],
        callback_handler=None,  # desactiva la impresión automática: quien imprime es responder()
    )
    print(f"Modelo: {nombre_del_modelo()}")
    print("Pregunta sobre las ventas de enero a junio de 2026. Escribe 'exit' para terminar.\n")
    while True:
        try:
            pregunta = input("tú> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if pregunta.lower() in {"salir", "exit", "quit"}:
            break
        if pregunta:
            await responder(agente, pregunta)


if __name__ == "__main__":
    asyncio.run(main())
