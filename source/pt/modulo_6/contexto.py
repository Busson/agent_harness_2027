"""Módulo 6: um resultado de ferramenta grande demais e três formas de lidar com ele.

A ferramenta logs_exportar devolve as linhas cruas de um serviço: 387 linhas do pagamentos,
cerca de 66 mil caracteres. Sem gestão, esse texto entra inteiro na conversa e é reenviado ao
modelo a cada chamada seguinte. As outras duas versões tiram o texto da conversa:

- context_manager: o ContextManager com o preset large_tool_offloading troca o resultado por um
  trecho de 1.000 tokens e guarda o original num arquivo; a ferramenta retrieve_context busca nele.
- offloader: o plugin ContextOffloader faz o mesmo no momento em que a ferramenta termina e grava
  o original em arquivos de saida/artefatos/.

Rode da pasta source/pt:
    python -m modulo_6.contexto
"""

import json
import re

from strands import tool
from strands.context_manager import ContextManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from comum.metricas import Cronometro, medir, tabela
from modulo_4.incidente import LOGS, SERVICOS
from modulo_6.assistente import SAIDA, criar_assistente


@tool
def logs_exportar(servico: SERVICOS) -> str:
    """Exporta todas as linhas de log de um serviço em 2026-12-09, das 13:00 às 14:45, uma por linha.

    Args:
        servico: O serviço cujos logs exportar.
    """
    linhas = [linha for linha in LOGS if linha["servico"] == servico]
    return "\n".join(f"{l['ts']} {l['nivel']} {l['mensagem']}" for l in linhas)


PERGUNTA = (
    "Exporte os logs do pagamentos e responda: quantas linhas de PoolTimeout houve, em que horário "
    "(com segundos) apareceu a primeira e em que horário apareceu a última?"
)

_POOL = [l for l in LOGS if l["servico"] == "pagamentos" and "PoolTimeout" in l["mensagem"]]
ESPERADO = {"total": str(len(_POOL)), "primeira": _POOL[0]["ts"][11:19], "ultima": _POOL[-1]["ts"][11:19]}


def conferir(texto: str) -> str:
    achados = [nome for nome, valor in ESPERADO.items() if re.search(rf"(?<!\d){re.escape(valor)}(?!\d)", texto)]
    return f"{len(achados)}/3 ({', '.join(achados) or 'nada'})"


def versoes():
    yield "sem gestão", {}
    yield "context_manager", {
        "context_manager": ContextManager(strategies=["large_tool_offloading"], archive=True),
    }
    yield "offloader", {
        "plugins": [ContextOffloader(storage=FileStorage(str(SAIDA / "artefatos")))],
    }


def main() -> None:
    print(f"Esperado: {json.dumps(ESPERADO)}\n")
    medidas, acertos = [], []
    for rotulo, extras in versoes():
        agente = criar_assistente(ferramentas=[logs_exportar], **extras)
        with Cronometro() as c:
            resultado = agente(PERGUNTA)
        ferramentas = [
            bloco["toolUse"]["name"]
            for mensagem in agente.messages
            for bloco in mensagem["content"]
            if "toolUse" in bloco
        ]
        medidas.append(medir(rotulo, resultado, c.segundos))
        acertos.append(f"{rotulo:<16} acerto {conferir(str(resultado))}  ferramentas: {', '.join(ferramentas)}")
        print(f"--- {rotulo}\n{str(resultado).strip()}\n")
    print(tabela(medidas))
    print("\n".join(acertos))


if __name__ == "__main__":
    main()
