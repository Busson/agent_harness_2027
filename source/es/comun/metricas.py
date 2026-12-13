"""Medidas que el curso compara todo el tiempo: llamadas al modelo, tokens y tiempo.

uso:
    with Cronometro() as c:
        resultado = agente("pregunta")
    print(resumen(resultado, c.segundos))
"""

import time
from dataclasses import dataclass


class Cronometro:
    """Mide el tiempo de pared de un bloque `with`."""

    def __enter__(self) -> "Cronometro":
        self._inicio = time.perf_counter()
        self.segundos = 0.0
        return self

    def __exit__(self, *_exc: object) -> None:
        self.segundos = time.perf_counter() - self._inicio


@dataclass
class Medida:
    rotulo: str
    llamadas_al_modelo: int
    tokens_entrada: int
    tokens_salida: int
    segundos: float

    def linea(self) -> str:
        return (
            f"{self.rotulo:<28} llamadas={self.llamadas_al_modelo:<3} "
            f"entrada={self.tokens_entrada:<7} salida={self.tokens_salida:<6} tiempo={self.segundos:.1f}s"
        )


def medir(rotulo: str, resultado, segundos: float, llamadas: int | None = None) -> Medida:
    """Extrae las medidas de un AgentResult (o de un resultado multiagente).

    Para un AgentResult, usa invocation_context.usage: cuenta solo esta llamada al
    agente, incluidas las llamadas anidadas, como las de un subagente.

    Un resultado multiagente (Graph, Swarm) trae los tokens sumados, pero no el número de
    llamadas al modelo: pásalo en `llamadas`, por ejemplo con llamadas_al_modelo(agentes).
    """
    contexto = getattr(resultado, "invocation_context", None)
    if contexto is not None:
        uso = contexto.usage
        return Medida(
            rotulo=rotulo,
            llamadas_al_modelo=uso.get("turns_taken", 0),
            tokens_entrada=uso.get("inputTokens", 0),
            tokens_salida=uso.get("outputTokens", 0),
            segundos=segundos,
        )
    uso = getattr(resultado, "accumulated_usage", None)
    ciclos = 0
    metricas = getattr(resultado, "metrics", None)
    if metricas is not None and hasattr(metricas, "accumulated_usage"):
        uso = metricas.accumulated_usage
        ciclos = metricas.cycle_count
    uso = uso or {}
    return Medida(
        rotulo=rotulo,
        llamadas_al_modelo=llamadas if llamadas is not None else ciclos or getattr(resultado, "execution_count", 0),
        tokens_entrada=uso.get("inputTokens", 0),
        tokens_salida=uso.get("outputTokens", 0),
        segundos=segundos,
    )


def llamadas_al_modelo(agentes) -> int:
    """Suma las llamadas al modelo (ciclos del bucle) de agentes creados para una sola ejecución."""
    return sum(agente.event_loop_metrics.cycle_count for agente in agentes)


class ContadorDeLlamadas:
    """Cuenta las llamadas al modelo de varios agentes con un hook en cada uno.

    Sirve cuando el resultado no incluye este conteo, como en un Swarm reanudado después de un
    interrupt, en el que cada reanudación devuelve un resultado solo con su parte.
    """

    def __init__(self, agentes) -> None:
        from strands.hooks import AfterModelCallEvent

        self.llamadas = 0
        self.tokens_entrada = 0
        self.tokens_salida = 0
        for agente in agentes:
            agente.add_hook(self._contar, AfterModelCallEvent)

    def _contar(self, evento) -> None:
        self.llamadas += 1

    def sumar(self, resultado) -> None:
        """Suma los tokens de un resultado multiagente (llama una vez por ejecución o reanudación)."""
        uso = getattr(resultado, "accumulated_usage", None) or {}
        self.tokens_entrada += uso.get("inputTokens", 0)
        self.tokens_salida += uso.get("outputTokens", 0)

    def medida(self, rotulo: str, segundos: float) -> Medida:
        return Medida(rotulo, self.llamadas, self.tokens_entrada, self.tokens_salida, segundos)


def tabla(medidas: list[Medida]) -> str:
    """Una línea por medida, lista para imprimir."""
    return "\n".join(m.linea() for m in medidas)
