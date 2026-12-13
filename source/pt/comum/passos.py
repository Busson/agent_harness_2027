"""Mostra os passos do laço do agente no terminal: raciocínio, chamadas de ferramenta e resposta."""

import json
import os
import sys
import time

if sys.platform == "win32":
    os.system("")  # liga as cores ANSI no terminal do Windows

CINZA, NEGRITO, FIM = "\033[90m", "\033[1m", "\033[0m"


class MostrarPassos:
    """Callback que imprime o raciocínio, as chamadas de ferramenta e a resposta enquanto chegam.

    O Strands chama o callback_handler a cada evento do laço. Os que interessam aqui:
      reasoningText  trecho do raciocínio (o resumo que o provedor devolve)
      data           trecho do texto da resposta
      message        mensagem completa; a do assistente traz os toolUse com a entrada inteira,
                     e a do usuário traz os toolResult
    """

    def __init__(self, limite_entrada: int = 300, mostrar_tempo: bool = False) -> None:
        self.limite_entrada = limite_entrada
        self.mostrar_tempo = mostrar_tempo  # prefixa ferramentas e resultados com os segundos desde o início
        self.inicio = time.monotonic()
        self.pensando = False
        self.mensagem_fechada = False  # a próxima resposta começa numa linha nova

    def _tempo(self) -> str:
        return f"[{time.monotonic() - self.inicio:5.1f}s] " if self.mostrar_tempo else ""

    def __call__(self, **evento) -> None:
        if texto := evento.get("reasoningText"):
            if not self.pensando:
                print(f"\n{CINZA}[raciocínio] ", end="")
                self.pensando = True
            print(texto, end="", flush=True)
        elif texto := evento.get("data"):
            self._fechar_raciocinio()
            if self.mensagem_fechada:
                print("\n")
                self.mensagem_fechada = False
            print(texto, end="", flush=True)
        elif mensagem := evento.get("message"):
            self._fechar_raciocinio()
            self.mensagem_fechada = True
            for bloco in mensagem["content"]:
                if uso := bloco.get("toolUse"):
                    entrada = json.dumps(uso["input"], ensure_ascii=False)
                    if len(entrada) > self.limite_entrada:
                        entrada = entrada[: self.limite_entrada] + "…"
                    print(f"\n{self._tempo()}{NEGRITO}[ferramenta] {uso['name']}{FIM} {entrada}")
                elif retorno := bloco.get("toolResult"):
                    print(f"{CINZA}{self._tempo()}[resultado: {retorno['status']}]{FIM}")

    def _fechar_raciocinio(self) -> None:
        if self.pensando:
            print(FIM)
            self.pensando = False


def pedir_resumo_do_raciocinio(agente) -> None:
    """Pede ao provedor que devolva o resumo do raciocínio, quando ele não vem por padrão.

    Claude: o harness já pede (thinking com display "summarized").
    OpenAI (Responses API): o resumo só vem com reasoning.summary.
    Gemini: os pensamentos só vêm com thinking_config.include_thoughts.
    O update_config troca params inteiro, por isso a cópia com o que já estava lá.
    """
    nome = type(agente.model).__name__
    params = dict(agente.model.get_config().get("params") or {})
    if nome == "OpenAIResponsesModel":
        params["reasoning"] = {**params.get("reasoning", {}), "summary": "auto"}
    elif nome == "GeminiModel":
        params["thinking_config"] = {**params.get("thinking_config", {}), "include_thoughts": True}
    else:
        return
    agente.model.update_config(params=params)
