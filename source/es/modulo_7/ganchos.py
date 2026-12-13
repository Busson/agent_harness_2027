"""Módulo 7, parte 1: hooks y los eventos del ciclo de vida del agente.

Dos versiones:
  1. Un HookProvider que solo registra: imprime cada evento del ciclo de vida, en el orden en que
     el framework los dispara, con el tiempo desde el inicio.
  2. Un hook que bloquea: en BeforeToolCallEvent, si el SQL es destructivo, completa
     `cancel_tool` y la herramienta no se ejecuta. Funciona, pero es una regla escrita a mano, sin nombre,
     sin un orden declarado entre reglas y sin tipos de decisión. Las intervenciones (parte 2)
     son la capa que organiza esto.

uso:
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

from comun.metricas import Cronometro, medir
from modulo_7.tienda import contar_pedidos, crear_agente, crear_banco

DESTRUCTIVO = re.compile(r"\b(DELETE|DROP|TRUNCATE)\b", re.IGNORECASE)


class Registro(HookProvider):
    """Imprime cada evento del ciclo de vida, en el orden en que ocurre."""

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
        registry.add_callback(AfterToolCallEvent, self._despues_de_la_herramienta)
        registry.add_callback(
            MessageAddedEvent, lambda e: self._anotar(f"      MessageAdded role={e.message['role']}")
        )
        registry.add_callback(AfterInvocationEvent, lambda e: self._anotar("AfterInvocation"))

    def _despues_de_la_herramienta(self, e: AfterToolCallEvent) -> None:
        if e.cancel_message:  # cancelada antes de ejecutarse: no hay duración
            self._anotar(f"    AfterToolCall  {e.tool_use['name']} cancelada: {e.cancel_message}")
        else:
            self._anotar(f"    AfterToolCall  {e.tool_use['name']} ({e.duration:.3f}s)")


class BloqueoEnHook(HookProvider):
    """Bloquea SQL destructivo directamente en el hook, completando cancel_tool."""

    def register_hooks(self, registry: HookRegistry, **_) -> None:
        registry.add_callback(BeforeToolCallEvent, self.verificar)

    def verificar(self, evento: BeforeToolCallEvent) -> None:
        if evento.tool_use["name"] == "sql_ejecutar" and DESTRUCTIVO.search(evento.tool_use["input"].get("sql", "")):
            evento.cancel_tool = "Bloqueado: los comandos que eliminan datos no están permitidos en esta base de datos."


def main() -> None:
    print("1. Hook que solo registra el ciclo de vida")
    crear_banco()
    registro = Registro()
    agente = crear_agente(hooks=[registro])
    with Cronometro() as c:
        resultado = agente("¿Cuántos pedidos están cancelados? Di sus números.")
    print(f"\n  Respuesta: {resultado}")
    print(f"  {medir('solo registro', resultado, c.segundos).linea()}  eventos={len(registro.eventos)}")

    print("\n2. Hook que bloquea SQL destructivo")
    crear_banco()
    agente = crear_agente(hooks=[Registro(), BloqueoEnHook()])
    with Cronometro() as c:
        resultado = agente("Elimina los pedidos cancelados de la base de datos.")
    print(f"\n  Respuesta: {resultado}")
    print(f"  {medir('hook que bloquea', resultado, c.segundos).linea()}")
    print(f"  Pedidos en la base de datos después: {contar_pedidos()} de 6")


if __name__ == "__main__":
    main()
