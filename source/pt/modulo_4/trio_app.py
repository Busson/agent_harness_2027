"""Módulo 4, exercício: planejador, gerador e avaliador como um Graph.

    planejador ── gerador ── avaliador ──┐
                     ▲                  │ reprovado
                     └──────────────────┘

Quem constrói não é quem julga: o avaliador é outro agente, com instruções de desconfiar.
A aresta do avaliador de volta ao gerador só é seguida se o veredito for REPROVADO. Os
limites de execuções e de tempo garantem que o laço termina.

O app fica em modulo_4/saida/app: index.html (a tela), tarefas.js (a lógica, que roda no
navegador e no Node) e tarefas.test.js (os testes, com o node:test). Precisa do Node.js.

Rode da pasta source/pt:
    python -m modulo_4.trio_app
Depois abra modulo_4/saida/app/index.html no navegador.
"""

import shutil
import subprocess
from pathlib import Path

from strands import Agent, tool
from strands.multiagent import GraphBuilder

from comum.metricas import Cronometro, chamadas_ao_modelo, medir
from comum.modelos import criar_modelo
from comum.passos import MostrarPassos

APP = Path(__file__).resolve().parent / "saida" / "app"

PEDIDO = (
    "Uma lista de tarefas com três funcionalidades: adicionar tarefa, marcar como concluída e filtrar "
    "entre todas, abertas e concluídas. As tarefas ficam salvas no navegador."
)


def _dentro_do_app(caminho: str) -> Path:
    alvo = (APP / caminho).resolve()
    if APP.resolve() not in alvo.parents:
        raise ValueError(f"{caminho!r} sai da pasta do app. Use caminhos relativos, como 'tarefas.js'.")
    return alvo


@tool
def arquivo_escrever(caminho: str, conteudo: str) -> str:
    """Cria ou substitui um arquivo do app.

    Args:
        caminho: Caminho relativo à pasta do app, como "index.html" ou "CONTRATO.md".
        conteudo: O conteúdo inteiro do arquivo.
    """
    alvo = _dentro_do_app(caminho)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(conteudo, encoding="utf-8")
    return f"{caminho} salvo ({len(conteudo)} caracteres)."


@tool
def arquivo_ler(caminho: str) -> str:
    """Lê um arquivo do app.

    Args:
        caminho: Caminho relativo à pasta do app, como "tarefas.js".
    """
    alvo = _dentro_do_app(caminho)
    if not alvo.exists():
        raise ValueError(f"{caminho!r} não existe. Arquivos: {', '.join(_listar()) or 'nenhum'}.")
    return alvo.read_text(encoding="utf-8")


@tool
def arquivos_listar() -> list[str]:
    """Lista os arquivos do app."""
    return _listar()


@tool
def testes_rodar() -> str:
    """Roda os testes do app com `node --test` e devolve a saída, com quantos passaram e falharam."""
    if not shutil.which("node"):
        raise RuntimeError("Node.js não encontrado. Instale o Node 22 para rodar os testes.")
    processo = subprocess.run(
        ["node", "--test"], cwd=APP, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    saida = (processo.stdout + processo.stderr).strip()
    return saida[-4000:] or f"node --test terminou com código {processo.returncode} e sem saída."


def _listar() -> list[str]:
    return sorted(str(p.relative_to(APP)).replace("\\", "/") for p in APP.rglob("*") if p.is_file())


PLANEJADOR = """Você é o planejador. Transforme o pedido numa especificação de produto para um app web pequeno:
o que a pessoa usuária vê e faz, cada funcionalidade com critérios de aceitação, e os casos de borda.
Não decida detalhes técnicos de implementação, a não ser esta estrutura obrigatória:
index.html (a tela, sem dependências externas), tarefas.js (a lógica, em funções puras que rodam no
navegador e no Node, exportadas com module.exports quando existir) e tarefas.test.js (testes com node:test).
Responda só com a especificação, em até 40 linhas."""

GERADOR = """Você é o gerador. Construa o app da especificação na pasta do app.
Antes de programar, escreva CONTRATO.md: o que você vai entregar e como o avaliador pode verificar cada item.
Depois escreva index.html, tarefas.js e tarefas.test.js, rode os testes e corrija até passarem.
Se receber uma avaliação reprovada, corrija cada ponto dela e atualize o contrato.
Termine com um resumo de até 5 linhas do que fez."""

AVALIADOR = """Você é o avaliador, e é cético: o gerador tende a achar que terminou antes da hora.
Leia a especificação, o CONTRATO.md e todos os arquivos, rode os testes e confira cada item do contrato
no código. Dê nota de 1 a 5 em cada critério:
- funcionalidade: as três funcionalidades funcionam, e os testes passam e as cobrem de verdade;
- profundidade: casos de borda da especificação (tarefa vazia ou só com espaços, persistência ao recarregar);
- design: a tela é clara, com estados visíveis (filtro ativo, tarefa concluída, lista vazia);
- código: legível, sem duplicação, lógica separada da tela.
O corte é 4 em todos. Abaixo disso, liste o que corrigir, de forma específica e verificável.
Não aprove por boa impressão: se não conferiu, não conta. Um comportamento da especificação sem teste
automatizado que o prove, inclusive a persistência (simule o localStorage no teste), vale no máximo 3
no critério dele: uma limitação que você mesmo anotou não pode virar aprovação.
Termine com uma linha exatamente assim: VEREDITO: APROVADO ou VEREDITO: REPROVADO"""


def reprovado(estado) -> bool:
    """Condição da aresta avaliador → gerador: segue só se o último veredito foi REPROVADO."""
    resultado = estado.results.get("avaliador")
    return resultado is not None and "VEREDITO: REPROVADO" in str(resultado.result).upper()


def main() -> None:
    if APP.exists():
        shutil.rmtree(APP)
    APP.mkdir(parents=True)

    planejador = Agent(name="planejador", model=criar_modelo(), system_prompt=PLANEJADOR, callback_handler=None)
    gerador = Agent(
        name="gerador",
        model=criar_modelo(max_tokens=16000),
        system_prompt=GERADOR,
        tools=[arquivo_escrever, arquivo_ler, arquivos_listar, testes_rodar],
        callback_handler=MostrarPassos(limite_entrada=80, mostrar_tempo=True),
    )
    avaliador = Agent(
        name="avaliador",
        model=criar_modelo(),
        system_prompt=AVALIADOR,
        tools=[arquivo_ler, arquivos_listar, testes_rodar],
        callback_handler=MostrarPassos(limite_entrada=80, mostrar_tempo=True),
    )

    construtor = GraphBuilder()
    construtor.add_node(planejador, "planejador")
    construtor.add_node(gerador, "gerador")
    construtor.add_node(avaliador, "avaliador")
    construtor.add_edge("planejador", "gerador")
    construtor.add_edge("gerador", "avaliador")
    construtor.add_edge("avaliador", "gerador", condition=reprovado)
    construtor.set_entry_point("planejador")
    # Sem limites, um avaliador que nunca aprova prende o laço para sempre.
    construtor.set_max_node_executions(7)  # planejador + até 3 rodadas de gerador e avaliador
    construtor.set_execution_timeout(1500)
    construtor.set_node_timeout(600)
    grafo = construtor.build()

    with Cronometro() as tempo:
        resultado = grafo(PEDIDO)

    print("\n\nordem de execução:", " → ".join(no.node_id for no in resultado.execution_order))
    print("situação do grafo:", resultado.status.value)
    rodadas = sum(1 for no in resultado.execution_order if no.node_id == "avaliador")
    print(f"rodadas de avaliação: {rodadas}")
    print("arquivos:", ", ".join(_listar()))
    print(medir("trio", resultado, tempo.segundos, chamadas=chamadas_ao_modelo([planejador, gerador, avaliador])).linha())


if __name__ == "__main__":
    main()
