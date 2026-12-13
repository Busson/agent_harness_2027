"""Medidas que o curso compara o tempo todo: chamadas ao modelo, tokens e tempo.

Uso:
    with Cronometro() as c:
        resultado = agente("pergunta")
    print(resumo(resultado, c.segundos))
"""

import time
from dataclasses import dataclass


class Cronometro:
    """Mede o tempo de parede de um bloco `with`."""

    def __enter__(self) -> "Cronometro":
        self._inicio = time.perf_counter()
        self.segundos = 0.0
        return self

    def __exit__(self, *_exc: object) -> None:
        self.segundos = time.perf_counter() - self._inicio


@dataclass
class Medida:
    rotulo: str
    chamadas_ao_modelo: int
    tokens_entrada: int
    tokens_saida: int
    segundos: float

    def linha(self) -> str:
        return (
            f"{self.rotulo:<28} chamadas={self.chamadas_ao_modelo:<3} "
            f"entrada={self.tokens_entrada:<7} saida={self.tokens_saida:<6} tempo={self.segundos:.1f}s"
        )


def medir(rotulo: str, resultado, segundos: float, chamadas: int | None = None) -> Medida:
    """Extrai as medidas de um AgentResult (ou de um resultado multiagente).

    Para um AgentResult, usa invocation_context.usage: conta só esta chamada ao
    agente, inclusive as chamadas aninhadas, como as de um subagente.

    Um resultado multiagente (Graph, Swarm) traz os tokens somados, mas não o número de
    chamadas ao modelo: passe-o em `chamadas`, por exemplo com chamadas_ao_modelo(agentes).
    """
    contexto = getattr(resultado, "invocation_context", None)
    if contexto is not None:
        uso = contexto.usage
        return Medida(
            rotulo=rotulo,
            chamadas_ao_modelo=uso.get("turns_taken", 0),
            tokens_entrada=uso.get("inputTokens", 0),
            tokens_saida=uso.get("outputTokens", 0),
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
        chamadas_ao_modelo=chamadas if chamadas is not None else ciclos or getattr(resultado, "execution_count", 0),
        tokens_entrada=uso.get("inputTokens", 0),
        tokens_saida=uso.get("outputTokens", 0),
        segundos=segundos,
    )


def chamadas_ao_modelo(agentes) -> int:
    """Soma as chamadas ao modelo (ciclos do laço) de agentes criados para uma só execução."""
    return sum(agente.event_loop_metrics.cycle_count for agente in agentes)


class ContadorDeChamadas:
    """Conta as chamadas ao modelo de vários agentes com um hook em cada um.

    Serve quando o resultado não traz essa conta, como num Swarm retomado depois de um
    interrupt, em que cada retomada devolve um resultado só com a parte dela.
    """

    def __init__(self, agentes) -> None:
        from strands.hooks import AfterModelCallEvent

        self.chamadas = 0
        self.tokens_entrada = 0
        self.tokens_saida = 0
        for agente in agentes:
            agente.add_hook(self._contar, AfterModelCallEvent)

    def _contar(self, evento) -> None:
        self.chamadas += 1

    def somar(self, resultado) -> None:
        """Soma os tokens de um resultado multiagente (chame uma vez por execução ou retomada)."""
        uso = getattr(resultado, "accumulated_usage", None) or {}
        self.tokens_entrada += uso.get("inputTokens", 0)
        self.tokens_saida += uso.get("outputTokens", 0)

    def medida(self, rotulo: str, segundos: float) -> Medida:
        return Medida(rotulo, self.chamadas, self.tokens_entrada, self.tokens_saida, segundos)


def tabela(medidas: list[Medida]) -> str:
    """Uma linha por medida, pronta para imprimir."""
    return "\n".join(m.linha() for m in medidas)
