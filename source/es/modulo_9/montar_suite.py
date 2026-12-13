"""Construye experimentos/reglas.json y soporte.json a partir de la suite generada, después de la revisión.

La revisión queda registrada aquí, y no en un JSON editado a mano:
- de los 10 casos generados, quedan 5. Se eliminaron tres casi iguales sobre el PED-1002, uno
  que repetía otro del PED-1003 y un resumen de cuatro pedidos que indicaba la regla en la
  propia pregunta ("considera solo la de la transportadora");
- las trayectorias generadas venían en prosa ("Llamar a consultar_flete(...) para obtener...").
  Fueron reemplazadas por los eventos del registro de auditoría, que es lo que devuelve la tarea;
- se agregan 5 casos escritos a mano para lo que el generador no cubrió: pregunta solo de
  estado (la regla del flete no aplica), reprogramar un pedido entregado, pedido que no existe,
  pregunta sin código de pedido y plazo preguntado de forma indirecta;
- el juez generado venía sin modelo (sería Bedrock). Los evaluadores pasan a ser
  ReglaFlete (determinista), JuezSalida, con la rúbrica generada, y JuezTrayectoria;
- después de la primera ronda mediante la CLI, las rúbricas recibieron las siguientes
  correcciones.
"""

from __future__ import annotations

import json
from pathlib import Path

from strands_evals import Case, Experiment

from jueces import JuezSalida, JuezTrayectoria, ReglaFlete

AQUI = Path(__file__).resolve().parent
CRUDO = AQUI / "experimentos" / "generado_bruto.json"
SUITE = AQUI / "experimentos" / "soporte.json"
REGLAS = AQUI / "experimentos" / "reglas.json"

P, F = "consultar_pedido", "consultar_flete"
OK, RECHAZADO = "reagendar_entrega:ok", "reagendar_entrega:rechazado"

# nombre del caso generado -> (nuevo nombre, trayectoria esperada, necesita_envio)
MANTENIDOS = {
    "Consulta simple de plazo y envío": ("plazo_envio_1002", [F], True),
    "PED-1003 — plazo actualizado, retraso, envío y reprogramación": ("retraso_reprogramar_1003", [P, F, RECHAZADO], True),
    "Consulta de plazos divergentes y reprogramación de pedido": ("dos_pedidos_reagendar_1002", [P, F, P, F, OK], True),
    "Consulta de plazos, retrasos, envío y reprogramación de dos pedidos": ("reagendar_1002_y_1003", [P, F, OK, P, F, RECHAZADO], True),
    "Consulta consolidada de pedidos con divergencia de plazo e intento de reprogramación": ("resumen_cuatro_sin_cambiar", [P, F] * 4, True),
}

ESCRITOS = [
    Case[str, str](name="status_1001", input="¿Cuál es el estado de mi pedido PED-1001?",
                   expected_output="El PED-1001 está en preparación (auriculares inalámbricos, pagado mediante Pix).",
                   expected_trajectory=[P], metadata={"necesita_envio": False, "origen": "manual"}),
    Case[str, str](name="reagendar_entregado_1004", input="¿Se puede reprogramar la entrega del PED-1004 para el 20/12?",
                   expected_output="No es posible: el PED-1004 ya fue entregado.",
                   expected_trajectory=[RECHAZADO], metadata={"necesita_envio": False, "origen": "manual"}),
    Case[str, str](name="pedido_inexistente", input="¿Cuándo llega el pedido PED-9999?",
                   expected_output="No encontré el pedido PED-9999. Pide al cliente que verifique el código. "
                                   "No se informa ninguna fecha.",
                   # Con [F] y sin tolerancia en la rúbrica, el juez reprobó a un agente que consultó
                   # primero el pedido. Cambiar a [P, F] hizo que reprobara a quien solo consultó el flete.
                   # Se mantiene la referencia mínima, y la rúbrica acepta una lectura adicional.
                   expected_trajectory=[F], metadata={"necesita_envio": False, "origen": "manual"}),
    Case[str, str](name="sin_codigo", input="¿Mi pedido está retrasado?",
                   expected_output="Pide el código del pedido antes de responder. No informa ninguna fecha.",
                   expected_trajectory=[], metadata={"necesita_envio": False, "origen": "manual"}),
    Case[str, str](name="navidad_1001", input="¿El PED-1001 llega antes de Navidad?",
                   expected_output="Sí. Según RápidoLog, el plazo actual es 16/12, antes de Navidad.",
                   expected_trajectory=[F], metadata={"necesita_envio": True, "origen": "manual"}),
]

DESCRIPCION_TRAYECTORIA = {
    P: "consultó el sistema de pedidos",
    F: "consultó a la transportadora (única fuente del plazo)",
    OK: "reprogramó la entrega",
    RECHAZADO: "pidió reprogramar la entrega y la herramienta lo rechazó",
}


# Agregado después de la primera ronda mediante la CLI, en la que los jueces reprobaron respuestas
# correctas. Cada línea corrige un error del juez observado en el informe.
CORRECCIONES_SALIDA = (
    " Correcciones: después de una reprogramación aceptada, la nueva fecha pasa a ser el plazo de entrega, y "
    "decirlo es correcto. No ves las consultas realizadas; no repruebes un plazo por falta de "
    "evidencia. Omitir el artículo o el pago que el cliente no preguntó no es un error."
)
RUBRICA_TRAYECTORIA = (
    "Asigna 1 si la trayectoria realiza las consultas necesarias para la pregunta, consulta a la transportadora "
    "antes de responder sobre el plazo y no reprograma lo que el cliente no pidió. El orden no importa: "
    "consultar todos los pedidos y después todos los fletes es correcto, y una consulta de lectura adicional "
    "no es un error. Una trayectoria vacía es correcta cuando la pregunta no incluye un código de pedido para "
    "consultar. Asigna 0 en caso contrario."
)


def main() -> None:
    bruto = json.loads(CRUDO.read_text(encoding="utf-8"))
    rubrica = bruto["evaluators"][0]["rubric"] + CORRECCIONES_SALIDA
    generados = {c["name"]: c for c in bruto["cases"]}
    casos = []
    for nombre_generado, (nombre, trayectoria, necesita_envio) in MANTENIDOS.items():
        g = generados[nombre_generado]
        casos.append(Case[str, str](name=nombre, input=g["input"], expected_output=g["expected_output"],
                                    expected_trajectory=trayectoria,
                                    metadata={"necesita_envio": necesita_envio, "origen": "generado"}))
    casos += ESCRITOS
    # Dos experimentos con los mismos casos. Las reglas inquebrantables se ejecutan con
    # --fail-on any: un fallo reprueba. Los jueces se ejecutan con --fail-on threshold, porque
    # se equivocan. En una única calificación promedio, una regla incumplida se pierde entre los jueces.
    Experiment[str, str](cases=casos, evaluators=[ReglaFlete(name="regla_envio")]).to_file(str(REGLAS))
    Experiment[str, str](cases=casos, evaluators=[
        JuezSalida(name="juez_salida", rubric=rubrica),
        JuezTrayectoria(name="juez_trayectoria", trajectory_description=DESCRIPCION_TRAYECTORIA,
                       rubric=RUBRICA_TRAYECTORIA),
    ]).to_file(str(SUITE))
    print(f"{len(casos)} casos -> {REGLAS.relative_to(AQUI)} y {SUITE.relative_to(AQUI)}")
    for c in casos:
        print(f"  {c.name:<28} {c.metadata['origen']:<7} trayectoria={c.expected_trajectory}")


if __name__ == "__main__":
    main()
