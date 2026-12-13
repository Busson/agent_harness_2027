"""Módulo 4: GoalLoop, la versión ligera de "quien construye no es quien juzga".

GoalLoop es un plugin: después de cada respuesta, verifica si cumple un objetivo. Si no
lo cumple, devuelve el motivo al agente como un nuevo mensaje y el agente lo intenta de nuevo, hasta
que lo apruebe, hasta max_attempts o hasta que se agote el timeout. El objetivo puede ser:
  - un texto, evaluado por un agente juez que el plugin crea con el modelo del propio agente;
  - una función propia, que devuelve True o {"passed": False, "feedback": "..."}.

Aquí el agente escribe la nota de la página de estado del incidente INC-4127.

Ejecuta desde la carpeta source/es:
    python -m modulo_4.goal_loop
"""

import re

from strands import Agent
from strands.vended_plugins.goal import GoalLoop

from comun.modelos import crear_modelo
from modulo_4.incidente import leer_alerta

PEDIDO = "Escribe la nota de la página de estado sobre el incidente INC-4127, para los clientes de la tienda."

# Objetivo en lenguaje natural: el juez es otro agente, con instrucciones de juez.
OBJETIVO = (
    "Como máximo 3 frases, sin jerga técnica (nada de pool, deploy, 503, SEV), indicando el impacto para "
    "el cliente, qué se está haciendo y la hora de la próxima actualización."
)


def validar(respuesta, agente) -> bool | dict:
    """Objetivo como función: verifica lo que se puede comprobar sin un modelo.

    El feedback vuelve al agente: necesita decir qué está mal y qué debe hacer.
    """
    texto = " ".join(bloque["text"] for bloque in respuesta["content"] if "text" in bloque)
    problemas = []
    frases = len(re.findall(r"[.!?](\s|$)", texto))
    if frases > 3:
        problemas.append(f"la nota tiene {frases} frases; reescríbela con un máximo de 3, sin título")
    # Una hora cerca de "actualización": cualquier hora dejaría pasar la del inicio del incidente.
    if not re.search(r"actualiza\w*\W+(\w+\W+){0,6}?(a las\s+)?\d{1,2}(h|:)\d{0,2}", texto, re.IGNORECASE):
        problemas.append("indica la hora de la próxima actualización, como 15h30")
    prohibidas = [p for p in ("pool", "deploy", "503", "sev", "rollback") if p in texto.lower()]
    if prohibidas:
        problemas.append(f"elimina los términos técnicos: {', '.join(prohibidas)}")
    return True if not problemas else {"passed": False, "feedback": "; ".join(problemas)}


def ejecutar(rotulo: str, objetivo) -> None:
    bucle = GoalLoop(goal=objetivo, max_attempts=3, timeout=120)
    agente = Agent(
        model=crear_modelo(),
        system_prompt="Escribes comunicados para los clientes de una tienda en línea.",
        tools=[leer_alerta],
        plugins=[bucle],
        callback_handler=None,
    )
    respuesta = agente(PEDIDO)
    resultado = bucle.last_result(agente)
    print(f"\n=== {rotulo}: {'aprobado' if resultado.passed else 'no aprobado'} "
          f"en {len(resultado.attempts)} intento(s), detención: {resultado.stop_reason}")
    for intento in resultado.attempts:
        situacion = "aprobado" if intento.passed else f"reprobado: {intento.feedback}"
        print(f"  intento {intento.attempt}: {situacion}")
    print(f"\n{respuesta}")


def main() -> None:
    ejecutar("objetivo en texto, con juez", OBJETIVO)
    ejecutar("objetivo en función", validar)


if __name__ == "__main__":
    main()
