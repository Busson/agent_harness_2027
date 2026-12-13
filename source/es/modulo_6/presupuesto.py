"""Módulo 6: límites de turnos y de tokens, cancelación y una respuesta útil cuando se acaba el presupuesto.

Los límites se incluyen en cada llamada, en `limits`. Cuando se alcanza uno de ellos, el bucle se detiene en el cambio
del turno siguiente, sin excepción, y el motivo queda en `resultado.stop_reason`: limit_turns,
limit_total_tokens o limit_output_tokens. La cancelación viene de fuera, mediante un threading.Event
pasado en `cancel_signal`, y termina con stop_reason "cancelled".

Detenerse no basta: el último mensaje suele ser una solicitud de herramienta, sin texto para la persona.
La función cerrar_con_lo_que_hay() hace una llamada más, sin herramientas, con la conversación hasta ese momento,
y solicita la mejor respuesta posible con lo que ya se averiguó y lo que faltó verificar.

Ejecuta desde la carpeta source/es:
    python -m modulo_6.presupuesto
"""

import threading

from strands import Agent

from comun.metricas import Cronometro, Medida, medir
from modulo_6.asistente import PROMPT, TAREA, acierto, crear_asistente

CIERRE = (
    "El presupuesto de esta investigación se terminó y ya no se pueden usar más herramientas. Con lo que ya se ha "
    "averiguado arriba, responde a la persona de guardia: qué se sabe hasta ahora (con las evidencias), la mejor "
    "hipótesis de la causa y qué falta verificar."
)


def cerrar_con_lo_que_hay(agente: Agent):
    """Hace una llamada más al modelo, sin herramientas, sobre la conversación que se detuvo al alcanzar el límite."""
    mensajes = [dict(m) for m in agente.messages]
    # La conversación puede terminar en una solicitud de herramienta sin resultado (el bucle se detuvo antes de
    # ejecutarla). El modelo exige un resultado para cada solicitud, así que se elimina esa solicitud.
    if mensajes and mensajes[-1]["role"] == "assistant":
        sin_pedido = [b for b in mensajes[-1]["content"] if "toolUse" not in b]
        mensajes[-1] = {**mensajes[-1], "content": sin_pedido}
        if not sin_pedido:
            mensajes.pop()
    redactor = Agent(
        model=agente.model,
        system_prompt=PROMPT,
        messages=mensajes,
        callback_handler=None,
    )
    return redactor(CIERRE)


def sumar(*medidas: Medida, rotulo: str) -> Medida:
    return Medida(
        rotulo,
        sum(m.llamadas_al_modelo for m in medidas),
        sum(m.tokens_entrada for m in medidas),
        sum(m.tokens_salida for m in medidas),
        sum(m.segundos for m in medidas),
    )


def ejecutar(rotulo: str, limits=None, cancelar_despues: float | None = None) -> None:
    agente = crear_asistente()
    senal = threading.Event()
    if cancelar_despues is not None:
        threading.Timer(cancelar_despues, senal.set).start()
    with Cronometro() as c:
        resultado = agente(TAREA, limits=limits, cancel_signal=senal)
    medida = medir(rotulo, resultado, c.segundos)
    texto = str(resultado).strip()
    linea = f"{medida.linea()} detenida={resultado.stop_reason:<19}"

    if resultado.stop_reason != "end_turn":
        print(f"--- {rotulo}: se detuvo por {resultado.stop_reason}; texto al detenerse: {len(texto)} caracteres")
        with Cronometro() as c2:
            final = cerrar_con_lo_que_hay(agente)
        cierre = medir("cierre", final, c2.segundos)
        texto = str(final).strip()
        total = sumar(medida, cierre, rotulo=f"{rotulo} + cierre")
        linea += f"\n{total.linea()} detenida=end_turn"
    print(f"--- {rotulo}\n{texto}\n")
    RESUMEN.append(f"{linea}  acierto {acierto(texto)}")


RESUMEN: list[str] = []


def main() -> None:
    ejecutar("sin límite")
    ejecutar("límite de 3 turnos", limits={"turns": 3})
    ejecutar("límite de 8 mil tokens", limits={"total_tokens": 8000})
    ejecutar("límite de 5 mil tokens", limits={"total_tokens": 5000})
    ejecutar("cancelado después de 4 s", cancelar_despues=4.0)
    print("\n".join(RESUMEN))


if __name__ == "__main__":
    main()
