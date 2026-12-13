"""Módulo 2, laboratório: um harness que acha o teste mais lento e explica a causa.

A mesma tarefa roda em variantes do harness, e o script compara acerto, chamadas ao
modelo, tokens e tempo. Cada variante muda uma peça só, para medir o que ela vale.

O harness trabalha dentro de modulo_2/repo_exemplo: roda o pytest, lê o código e
responde. O shell age de verdade na sua máquina (o módulo 8 trata de isolamento).

Rode da pasta source/pt:
    python -m modulo_2.teste_lento                         # variante "completo"
    python -m modulo_2.teste_lento sem-subagente com-skill  # as variantes que quiser
    python -m modulo_2.teste_lento --todas                  # todas, em sequência
    python -m modulo_2.teste_lento --listar                 # o que cada variante muda
"""

import os
import sys
from pathlib import Path

from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from comum.metricas import Cronometro, medir, tabela
from comum.modelos import nome_do_modelo

AQUI = Path(__file__).resolve().parent
REPO = AQUI / "repo_exemplo"
SKILLS = str(AQUI / "skills")

TAREFA = (
    "Encontre o teste mais lento deste repositório e explique a causa. "
    "Diga o nome do teste, o tempo medido e a causa no código, com arquivo e linha. "
    "Não altere nenhum arquivo."
)
RESPOSTA_CERTA = "test_skus_unicos_catalogo_grande"

# Parte extra do laboratório: o mesmo pedido escrito como regras rígidas ou como objetivo.
PROMPT_REGRAS = """REGRAS OBRIGATÓRIAS. Siga todas, sempre, sem exceção.
1. SEMPRE rode primeiro: python -m pytest --durations=10 -p no:cacheprovider
2. NUNCA leia mais de três arquivos.
3. NUNCA use a internet.
4. NUNCA altere arquivos.
5. SEMPRE cite o arquivo e a linha da causa.
6. SEMPRE informe o tempo em segundos com duas casas decimais.
7. Responda em EXATAMENTE quatro linhas: teste, tempo, causa, correção.
8. NÃO use markdown, listas ou negrito.
9. Se não tiver certeza, escreva NÃO SEI.
10. NUNCA delegue a tarefa a outro agente."""

PROMPT_OBJETIVOS = """O time quer acelerar a suíte de testes deste projeto. Uma boa resposta
aponta o teste mais lento com o tempo medido e a causa no código, com arquivo e linha,
de modo que alguém corrija sem refazer a investigação. Não altere arquivos."""

# Tudo desligado que atrapalha a comparação: memória e sessão em disco fariam uma
# rodada aprender com a anterior; skills só entram nas variantes que pedem.
BASE = {"memory": False, "session": False, "skills": False, "callback_handler": None}

VARIANTES: dict[str, tuple[str, dict]] = {
    "completo": ("todos os padrões do harness", {}),
    "sem-web": ("sem web_fetch e web_search", {"builtin_tools": {"web_fetch": False, "web_search": False}}),
    "com-skill": ("com a skill perfil-de-testes", {"skills": SKILLS}),
    "sem-subagente": ("sem o subagente auxiliar", {"builtin_tools": {"subagent": False}}),
    "com-tarefas": ("com a lista de tarefas (todo_write)", {"plugins": [Todos()]}),
    "modelo-alt": ("com o modelo de STRANDS_MODEL_ALT", {"model": os.environ.get("STRANDS_MODEL_ALT")}),
    "regras": ("prompt do domínio como regras rígidas", {"instructions": PROMPT_REGRAS}),
    "objetivos": ("prompt do domínio como objetivo + skill", {"instructions": PROMPT_OBJETIVOS, "skills": SKILLS}),
}


def rodar(nome: str):
    _, ajustes = VARIANTES[nome]
    opcoes = {**BASE, "model": nome_do_modelo(), **ajustes}
    if not opcoes["model"]:
        sys.exit("A variante modelo-alt precisa de STRANDS_MODEL_ALT no .env.")
    agente = create_harness(**opcoes)
    with Cronometro() as c:
        resultado = agente(TAREFA)
    texto = str(resultado)
    acertou = RESPOSTA_CERTA in texto
    print(f"\n=== {nome} ({opcoes['model']})")
    print(texto.strip())
    print(f"  ferramentas: {', '.join(resultado.metrics.tool_metrics) or 'nenhuma'}")
    print(f"  acertou o teste: {'sim' if acertou else 'NÃO'}")
    return medir(f"{nome} {'ok' if acertou else 'erro'}", resultado, c.segundos)


def main(argumentos: list[str]) -> None:
    if "--listar" in argumentos:
        for nome, (descricao, _) in VARIANTES.items():
            print(f"{nome:<15} {descricao}")
        return
    nomes = list(VARIANTES) if "--todas" in argumentos else [a for a in argumentos if not a.startswith("-")]
    nomes = nomes or ["completo"]
    desconhecidas = [n for n in nomes if n not in VARIANTES]
    if desconhecidas:
        sys.exit(f"Variante desconhecida: {', '.join(desconhecidas)}. Veja --listar.")

    os.chdir(REPO)  # o shell e as ferramentas de arquivo trabalham a partir daqui
    medidas = [rodar(nome) for nome in nomes]
    print("\n" + tabela(medidas))


if __name__ == "__main__":
    main(sys.argv[1:])
