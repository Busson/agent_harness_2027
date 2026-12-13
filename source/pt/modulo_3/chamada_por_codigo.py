"""Módulo 3: chamada de ferramentas por código (programmatic tool calling).

Sem ela, cada rastreio é uma chamada de ferramenta, e cada resultado entra no contexto.
A pergunta abaixo precisa dos eventos detalhados de 43 encomendas.
Com ela, o modelo escreve um script Python que chama as ferramentas, filtra e imprime só o
que importa: só o que o script imprime volta ao contexto.

O programmatic_tool_caller vem do Strands harness, e serve também num Agent do SDK. O código
roda no Monty, um interpretador Python sem disco, rede nem processos: ele só alcança as
ferramentas do próprio agente.

Rode da pasta source/pt:
    python -m modulo_3.chamada_por_codigo
"""

import re

from strands import Agent
from strands.tools.mcp import MCPClient
from strands_harness.tools import make_programmatic_tool_caller

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos
from modulo_3.base_interna import pedidos_buscar
from modulo_3.servidores import SERVIDORES

PERGUNTA = (
    "Considere os pedidos entregues feitos em outubro de 2026. Segundo os eventos da transportadora, "
    "qual foi o tempo médio, em dias, entre a postagem e a entrega? Liste os pedidos que levaram mais tempo."
)
# Conferido direto nos dados: 43 pedidos, média de 5,19 dias, cinco empatados em 8 dias.
MEDIAS_CERTAS = ("5,19", "5,2")
MAIS_DEMORADOS = {"P1010", "P1015", "P1017", "P1112", "P1132"}


def conferir(texto: str) -> str:
    media = "sim" if any(m in texto.replace(".", ",") for m in MEDIAS_CERTAS) else "não"
    citados = set(re.findall(r"P\d{4}", texto))
    return f"média certa: {media} | mais demorados: {len(citados & MAIS_DEMORADOS)} de {len(MAIS_DEMORADOS)}"


def rodar(rotulo: str, com_codigo: bool):
    transportadora = MCPClient.load_servers({"transportadora": SERVIDORES["transportadora"]})
    ferramentas = [pedidos_buscar, *transportadora]
    if com_codigo:
        ferramentas.append(make_programmatic_tool_caller())
    agente = Agent(
        model=criar_modelo(),
        tools=ferramentas,
        system_prompt="Você responde perguntas sobre os pedidos da loja usando as ferramentas. Responda em português.",
        callback_handler=MostrarPassos(limite_entrada=400),
    )
    print(f"\n=== {rotulo}")
    with Cronometro() as tempo:
        resultado = agente(PERGUNTA)
    print(f"\n  conferência: {conferir(str(resultado))}")
    return medir(rotulo, resultado, tempo.segundos)


def main() -> None:
    medidas = [rodar("uma chamada por rastreio", False), rodar("chamada por código", True)]
    print()
    print(tabela(medidas))


if __name__ == "__main__":
    main()
