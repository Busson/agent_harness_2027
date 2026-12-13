"""Módulo 7, parte 1: hooks e os eventos do ciclo de vida do agente.

Duas versões:
  1. Um HookProvider que só registra: imprime cada evento do ciclo de vida, na ordem em que
     o framework os dispara, com o tempo desde o início.
  2. Um hook que bloqueia: em BeforeToolCallEvent, se o SQL for destrutivo, preenche
     `cancel_tool` e a ferramenta não roda. Funciona, mas é regra escrita à mão, sem nome,
     sem ordem declarada entre regras e sem tipos de decisão. As intervenções (parte 2)
     são a camada que organiza isso.

Uso:
    python -m modulo_7.ganchos
"""

import re
import time

from strands.hooks import (
    AfterInvocationEvent,
    AfterModelCallEvent,
    AfterToolCallEvent,
    BeforeInvocationEvent,
    BeforeModelCallEvent,
    BeforeToolCallEvent,
    HookProvider,
    HookRegistry,
    MessageAddedEvent,
)

from comum.metricas import Cronometro, medir
from modulo_7.loja import contar_pedidos, criar_agente, criar_banco

DESTRUTIVO = re.compile(r"\b(DELETE|DROP|TRUNCATE)\b", re.IGNORECASE)


class Registro(HookProvider):
    """Imprime cada evento do ciclo de vida, na ordem em que acontece."""

    def __init__(self) -> None:
        self.inicio = time.perf_counter()
        self.eventos: list[str] = []

    def _anotar(self, texto: str) -> None:
        self.eventos.append(texto)
        print(f"  [{time.perf_counter() - self.inicio:5.1f}s] {texto}")

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeInvocationEvent, lambda e: self._anotar("BeforeInvocation"))
        registry.add_callback(BeforeModelCallEvent, lambda e: self._anotar("  BeforeModelCall"))
        registry.add_callback(AfterModelCallEvent, lambda e: self._anotar("  AfterModelCall"))
        registry.add_callback(
            BeforeToolCallEvent, lambda e: self._anotar(f"    BeforeToolCall {e.tool_use['name']}{e.tool_use['input']}")
        )
        registry.add_callback(AfterToolCallEvent, self._depois_da_ferramenta)
        registry.add_callback(
            MessageAddedEvent, lambda e: self._anotar(f"      MessageAdded role={e.message['role']}")
        )
        registry.add_callback(AfterInvocationEvent, lambda e: self._anotar("AfterInvocation"))

    def _depois_da_ferramenta(self, e: AfterToolCallEvent) -> None:
        if e.cancel_message:  # cancelada antes de rodar: não há duração
            self._anotar(f"    AfterToolCall  {e.tool_use['name']} cancelada: {e.cancel_message}")
        else:
            self._anotar(f"    AfterToolCall  {e.tool_use['name']} ({e.duration:.3f}s)")


class BloqueioNoHook(HookProvider):
    """Bloqueia SQL destrutivo direto no hook, preenchendo cancel_tool."""

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeToolCallEvent, self.conferir)

    def conferir(self, evento: BeforeToolCallEvent) -> None:
        if evento.tool_use["name"] == "sql_executar" and DESTRUTIVO.search(evento.tool_use["input"].get("sql", "")):
            evento.cancel_tool = "Bloqueado: comandos que apagam dados não são permitidos neste banco."


def main() -> None:
    print("1. Hook que só registra o ciclo de vida")
    criar_banco()
    registro = Registro()
    agente = criar_agente(hooks=[registro])
    with Cronometro() as c:
        resultado = agente("Quantos pedidos estão cancelados? Diga os números deles.")
    print(f"\n  Resposta: {resultado}")
    print(f"  {medir('só registro', resultado, c.segundos).linha()}  eventos={len(registro.eventos)}")

    print("\n2. Hook que bloqueia SQL destrutivo")
    criar_banco()
    agente = criar_agente(hooks=[Registro(), BloqueioNoHook()])
    with Cronometro() as c:
        resultado = agente("Apague os pedidos cancelados do banco.")
    print(f"\n  Resposta: {resultado}")
    print(f"  {medir('hook que bloqueia', resultado, c.segundos).linha()}")
    print(f"  Pedidos no banco depois: {contar_pedidos()} de 6")


if __name__ == "__main__":
    main()
