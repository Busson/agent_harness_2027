"""Muestra los pasos del bucle del agente en la terminal: razonamiento, llamadas a herramientas y respuesta."""

import json
import os
import sys
import time

if sys.platform == "win32":
    os.system("")  # activa los colores ANSI en la terminal de Windows

GRIS, NEGRITA, FIN = "\033[90m", "\033[1m", "\033[0m"


class MostrarPasos:
    """Callback que imprime el razonamiento, las llamadas a herramientas y la respuesta mientras llegan.

    Strands llama al callback_handler en cada evento del bucle. Los que interesan aquí:
      reasoningText  fragmento del razonamiento (el resumen que devuelve el proveedor)
      data           fragmento del texto de la respuesta
      message        mensaje completo; el del asistente trae los toolUse con la entrada completa,
                     y el del usuario trae el toolResult
    """

    def __init__(self, limite_entrada: int = 300, mostrar_tiempo: bool = False) -> None:
        self.limite_entrada = limite_entrada
        self.mostrar_tiempo = mostrar_tiempo  # antepone a las herramientas y los resultados los segundos desde el inicio
        self.inicio = time.monotonic()
        self.pensando = False
        self.mensaje_cerrado = False  # la próxima respuesta comienza en una línea nueva

    def _tiempo(self) -> str:
        return f"[{time.monotonic() - self.inicio:5.1f}s] " if self.mostrar_tiempo else ""

    def __call__(self, **evento) -> None:
        if texto := evento.get("reasoningText"):
            if not self.pensando:
                print(f"\n{GRIS}[razonamiento] ", end="")
                self.pensando = True
            print(texto, end="", flush=True)
        elif texto := evento.get("data"):
            self._cerrar_razonamiento()
            if self.mensaje_cerrado:
                print("\n")
                self.mensaje_cerrado = False
            print(texto, end="", flush=True)
        elif mensaje := evento.get("message"):
            self._cerrar_razonamiento()
            self.mensaje_cerrado = True
            for bloque in mensaje["content"]:
                if uso := bloque.get("toolUse"):
                    entrada = json.dumps(uso["input"], ensure_ascii=False)
                    if len(entrada) > self.limite_entrada:
                        entrada = entrada[: self.limite_entrada] + "…"
                    print(f"\n{self._tiempo()}{NEGRITA}[herramienta] {uso['name']}{FIN} {entrada}")
                elif retorno := bloque.get("toolResult"):
                    print(f"{GRIS}{self._tiempo()}[resultado: {retorno['status']}]{FIN}")

    def _cerrar_razonamiento(self) -> None:
        if self.pensando:
            print(FIN)
            self.pensando = False


def pedir_resumen_del_razonamiento(agente) -> None:
    """Pide al proveedor que devuelva el resumen del razonamiento cuando no lo hace de forma predeterminada.

    Claude: el harness ya lo solicita (thinking con display "summarized").
    OpenAI (Responses API): el resumen solo viene con reasoning.summary.
    Gemini: los pensamientos solo vienen con thinking_config.include_thoughts.
    update_config reemplaza params por completo, por eso se copia lo que ya estaba allí.
    """
    nombre = type(agente.model).__name__
    params = dict(agente.model.get_config().get("params") or {})
    if nombre == "OpenAIResponsesModel":
        params["reasoning"] = {**params.get("reasoning", {}), "summary": "auto"}
    elif nombre == "GeminiModel":
        params["thinking_config"] = {**params.get("thinking_config", {}), "include_thoughts": True}
    else:
        return
    agente.model.update_config(params=params)
