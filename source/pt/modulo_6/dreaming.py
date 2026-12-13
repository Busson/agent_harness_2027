"""Módulo 6, exercício: dreaming, a arrumação da memória fora da sessão.

Um agente separado, sem as ferramentas de observabilidade, lê as transcrições das rodadas e a
pasta de memória e a reorganiza: junta notas repetidas, corrige as que a pessoa desmentiu, separa
assuntos misturados e deixa o índice curto. Não vem pronto no Strands: é um agente comum, com
ferramentas de arquivo, rodado em lote depois das sessões.

Rode da pasta source/pt, depois das rodadas 1 e 2 de memoria_arquivos.py:
    python -m modulo_6.dreaming
"""

import json

from strands import Agent, tool

from comum.metricas import Cronometro, medir
from comum.modelos import criar_modelo
from modulo_6.memoria_arquivos import (
    MEMORIA,
    TRANSCRICOES,
    memoria_apagar,
    memoria_gravar,
    memoria_indice,
    memoria_ler,
    mostrar_memoria,
)

PROMPT = """Você cuida da memória do assistente de plantão, entre um plantão e outro.

A memória é uma pasta de arquivos Markdown com um índice. Ela é lida pelo assistente no começo de
cada tarefa, então precisa ser curta, correta e fácil de achar. Seu trabalho:

1. Leia o índice, todos os arquivos da memória e as transcrições das conversas recentes.
2. Corrija o que as transcrições desmentem. Uma correção da pessoa vale mais que uma nota antiga.
3. Junte as notas repetidas num arquivo só, por assunto, e apague os arquivos que ficarem vazios.
4. Separe assuntos misturados: cada arquivo trata de um assunto, com um nome que diga qual.
5. Guarde só o que serve para trabalhos futuros: regras da equipe, preferências, contatos e
   lições de incidentes. Não guarde o passo a passo de uma investigação.
6. Mantenha o índice com uma linha curta por arquivo.

No fim, diga em poucas linhas o que mudou e por quê."""


@tool
def transcricoes_listar() -> list[str]:
    """Lista as transcrições disponíveis, da mais antiga para a mais nova."""
    return sorted(p.stem for p in TRANSCRICOES.glob("*.json"))


@tool
def transcricao_ler(nome: str) -> str:
    """Lê uma transcrição: as falas da pessoa e do assistente e as ferramentas que ele chamou.

    Os resultados das ferramentas de observabilidade ficam de fora, para a leitura ser curta.

    Args:
        nome: Nome da transcrição, como devolvido por transcricoes_listar, por exemplo rodada-1.
    """
    mensagens = json.loads((TRANSCRICOES / f"{nome}.json").read_text(encoding="utf-8"))
    linhas = []
    for mensagem in mensagens:
        for bloco in mensagem["content"]:
            if "text" in bloco and bloco["text"].strip():
                linhas.append(f"[{mensagem['role']}] {bloco['text'].strip()}")
            elif "toolUse" in bloco:
                uso = bloco["toolUse"]
                linhas.append(f"[ferramenta] {uso['name']} {json.dumps(uso.get('input', {}), ensure_ascii=False)[:300]}")
    return "\n".join(linhas)


def main() -> None:
    print("Memória antes:")
    mostrar_memoria()
    agente = Agent(
        name="dreaming",
        model=criar_modelo(),
        system_prompt=PROMPT,
        tools=[memoria_indice, memoria_ler, memoria_gravar, memoria_apagar, transcricoes_listar, transcricao_ler],
        callback_handler=None,
    )
    with Cronometro() as c:
        resultado = agente("Arrume a memória com base nas transcrições recentes.")
    print(f"\n{str(resultado).strip()}\n")
    print(medir("dreaming", resultado, c.segundos).linha())
    print("\nMemória depois:")
    mostrar_memoria()
    for caminho in sorted(MEMORIA.glob("*.md")):
        print(f"\n===== {caminho.name}\n{caminho.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()
