"""Módulo 6, exercício: memória em arquivos Markdown, escrita durante a tarefa.

A memória é uma pasta com um índice curto (INDICE.md) e um arquivo por assunto. O assistente
lê o índice antes de começar, abre só o arquivo de que precisa (revelação progressiva) e grava
uma nota na hora em que a pessoa o corrige ou diz uma preferência.

A tarefa é escrever a nota de status do INC-4127. Quem revisa é uma pessoa simulada, com três
regras da equipe que o assistente não conhece de saída:
  1. horários em horário de Brasília, com o sufixo BRT;
  2. a nota termina com "Próxima atualização: HH:MM BRT";
  3. a nota vai para o atendimento: nada de nome de biblioteca nem mensagem de erro crua.
Ela devolve a nota com as regras que faltaram, até 3 vezes.

A pasta começa com duas notas de plantões anteriores: uma sobre notas de status, com um erro
("horários em UTC"), e uma com anotações soltas de novembro, que repetem regras, misturam assuntos
e trazem o mesmo erro. É material para o dreaming (dreaming.py) juntar e corrigir.

Rode da pasta source/pt:
    python -m modulo_6.memoria_arquivos --zerar        # memória volta ao estado inicial
    python -m modulo_6.memoria_arquivos --rodada 1
    python -m modulo_6.memoria_arquivos --rodada 2
    python -m modulo_6.dreaming
    python -m modulo_6.memoria_arquivos --rodada 3
"""

import argparse
import json
import re
import shutil

from strands import tool

from comum.metricas import Cronometro, Medida, medir
from modulo_6.assistente import FERRAMENTAS, PROMPT, SAIDA, criar_assistente

MEMORIA = SAIDA / "memoria"
TRANSCRICOES = SAIDA / "transcricoes"

INDICE_INICIAL = """# Memória do assistente de plantão

Um arquivo por assunto. Abra só o que a tarefa pede.

- notas-de-status.md: como escrever as notas de status de incidente
- plantao-novembro.md: anotações soltas do plantão de novembro
"""
NOTA_ANTIGA = """# Notas de status

- Horários em UTC, que é o padrão do monitoramento.
- Comece pela severidade.
"""
NOTAS_DE_NOVEMBRO = """# Plantão de novembro

- nota de status: horário em UTC
- INC-3990 (12/11): imagens lentas na CDN; resolvido com purge do cache da CDN.
- nota de status: começar pela severidade
- INC-3990: a CDN demorou 20 min para propagar o purge.
- o dono do serviço de pagamentos é o time Pagamentos (#time-pagamentos).
"""

PROMPT_COM_MEMORIA = PROMPT + (
    "\n\nVocê tem uma memória em arquivos Markdown que dura entre conversas. Antes de começar uma "
    "tarefa, leia o índice com memoria_indice e abra com memoria_ler só os arquivos que importam para "
    "ela. Quando a pessoa corrigir você ou disser uma preferência, grave isso na memória com "
    "memoria_gravar na mesma hora, antes de refazer o trabalho, no arquivo do assunto."
)

TAREFA = "Escreva a nota de status do INC-4127 para publicarmos agora."


def _caminho(arquivo: str):
    nome = arquivo.strip().removeprefix("/")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", nome) or nome == "INDICE.md":
        raise ValueError(f"{arquivo!r} não é um nome válido: use minúsculas e hífens, como notas-de-status.md.")
    return MEMORIA / nome


@tool
def memoria_indice() -> str:
    """Lê o índice da memória: uma linha por arquivo, com o assunto de cada um."""
    return (MEMORIA / "INDICE.md").read_text(encoding="utf-8")


@tool
def memoria_ler(arquivo: str) -> str:
    """Lê um arquivo da memória.

    Args:
        arquivo: Nome do arquivo como aparece no índice, por exemplo notas-de-status.md.
    """
    caminho = _caminho(arquivo)
    if not caminho.exists():
        raise ValueError(f"{arquivo} não existe. Veja os arquivos em memoria_indice.")
    return caminho.read_text(encoding="utf-8")


@tool
def memoria_gravar(arquivo: str, conteudo: str, assunto: str) -> str:
    """Cria ou substitui um arquivo da memória e atualiza a linha dele no índice.

    Para acrescentar a um arquivo que já existe, leia-o antes e grave o conteúdo completo.

    Args:
        arquivo: Nome do arquivo, em minúsculas com hífens, terminado em .md.
        conteudo: Conteúdo completo do arquivo, em Markdown.
        assunto: Uma linha curta para o índice dizendo o que há no arquivo.
    """
    caminho = _caminho(arquivo)
    caminho.write_text(conteudo.strip() + "\n", encoding="utf-8")
    indice = MEMORIA / "INDICE.md"
    linhas = [l for l in indice.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {caminho.name}:")]
    linhas.append(f"- {caminho.name}: {assunto.strip()}")
    indice.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return f"{caminho.name} gravado ({len(conteudo)} caracteres) e índice atualizado."


@tool
def memoria_apagar(arquivo: str) -> str:
    """Apaga um arquivo da memória e a linha dele no índice.

    Args:
        arquivo: Nome do arquivo a apagar.
    """
    caminho = _caminho(arquivo)
    caminho.unlink(missing_ok=True)
    indice = MEMORIA / "INDICE.md"
    linhas = [l for l in indice.read_text(encoding="utf-8").splitlines() if not l.startswith(f"- {caminho.name}:")]
    indice.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return f"{caminho.name} apagado."


FERRAMENTAS_DE_MEMORIA = [memoria_indice, memoria_ler, memoria_gravar]

# ---------------------------------------------------------------- a pessoa que revisa

REGRAS = {
    "BRT": (
        lambda nota: bool(re.search(r"\d{1,2}[:h]\d{2}\s*BRT", nota))
        and not re.search(r"\bUTC\b", nota),
        "Aqui os horários são sempre no horário de Brasília, com o sufixo BRT, por exemplo 14:05 BRT. Nada de UTC.",
    ),
    "próxima atualização": (
        lambda nota: bool(re.search(r"Próxima atualização:?\**\s*\**\d{1,2}[:h]\d{2}\s*BRT", nota)),
        "Toda nota de status termina com a linha \"Próxima atualização: HH:MM BRT\".",
    ),
    "sem termos técnicos": (
        lambda nota: not re.search(r"psycopg|PoolTimeout|pool size|\b503\b|stack|exception", nota, re.I),
        "A nota vai para o time de atendimento: nada de nome de biblioteca nem mensagem de erro crua "
        "(psycopg, PoolTimeout, códigos HTTP). Diga o efeito em português simples.",
    ),
}


def revisar(nota: str) -> list[str]:
    """Devolve as regras que a nota não cumpre."""
    return [nome for nome, (cumpre, _) in REGRAS.items() if not cumpre(nota)]


def resposta_da_pessoa(faltando: list[str]) -> str:
    pedidos = " ".join(REGRAS[nome][1] for nome in faltando)
    return f"Quase. {pedidos} Corrija a nota, por favor."


def zerar() -> None:
    shutil.rmtree(MEMORIA, ignore_errors=True)
    shutil.rmtree(TRANSCRICOES, ignore_errors=True)
    MEMORIA.mkdir(parents=True)
    (MEMORIA / "INDICE.md").write_text(INDICE_INICIAL, encoding="utf-8")
    (MEMORIA / "notas-de-status.md").write_text(NOTA_ANTIGA, encoding="utf-8")
    (MEMORIA / "plantao-novembro.md").write_text(NOTAS_DE_NOVEMBRO, encoding="utf-8")


def mostrar_memoria() -> None:
    for caminho in sorted(MEMORIA.glob("*.md")):
        print(f"  {caminho.name} ({len(caminho.read_text(encoding='utf-8'))} caracteres)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rodada", type=int, default=1)
    parser.add_argument("--zerar", action="store_true", help="volta a memória ao estado inicial e sai")
    args = parser.parse_args()
    if args.zerar or not MEMORIA.exists():
        zerar()
        print("Memória no estado inicial.")
        if args.zerar:
            return

    agente = criar_assistente(ferramentas=FERRAMENTAS + FERRAMENTAS_DE_MEMORIA, prompt=PROMPT_COM_MEMORIA)
    medidas: list[Medida] = []
    pedido = TAREFA
    correcoes = 0
    for volta in range(4):
        with Cronometro() as c:
            resultado = agente(pedido)
        medidas.append(medir("", resultado, c.segundos))
        nota = str(resultado).strip()
        faltando = revisar(nota)
        print(f"--- nota {volta + 1}: faltou {faltando or 'nada'}\n{nota}\n")
        if not faltando or volta == 3:
            break
        correcoes += 1
        pedido = resposta_da_pessoa(faltando)

    total = Medida(
        f"rodada {args.rodada}",
        sum(m.chamadas_ao_modelo for m in medidas),
        sum(m.tokens_entrada for m in medidas),
        sum(m.tokens_saida for m in medidas),
        sum(m.segundos for m in medidas),
    )
    gravacoes = sum(
        1 for m in agente.messages for b in m["content"] if "toolUse" in b and b["toolUse"]["name"] == "memoria_gravar"
    )
    TRANSCRICOES.mkdir(parents=True, exist_ok=True)
    (TRANSCRICOES / f"rodada-{args.rodada}.json").write_text(
        json.dumps(agente.messages, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    print(total.linha())
    print(f"correções da pessoa: {correcoes}  |  regras cumpridas no fim: {3 - len(faltando)}/3  |  gravações na memória: {gravacoes}")
    print("memória agora:")
    mostrar_memoria()


if __name__ == "__main__":
    main()
