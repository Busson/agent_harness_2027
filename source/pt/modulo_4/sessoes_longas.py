"""Módulo 4, exercício: agentes de longa duração entre sessões.

Cada sessão começa sem lembrar das anteriores. O que liga uma à outra são arquivos na pasta
do projeto: a lista de funcionalidades em JSON, a nota de progresso e o git.

  iniciar  o agente inicializador, com prompt próprio, prepara o projeto: copia o app do
           trio_app.py, escreve funcionalidades.json (todas reprovadas), progresso.md, o script
           de inicialização e faz o primeiro commit.
  sessao   o agente de código faz UMA funcionalidade: se orienta pelos arquivos, implementa,
           testa, marca "passes": true e deixa commit e nota. Um GoalLoop confere o resultado
           lendo os arquivos, e devolve o motivo se a sessão não cumpriu o combinado.

São duas configurações do mesmo create_harness, sem memória nem sessão salva: de propósito,
o único elo entre as sessões é o que ficou escrito no projeto.

Rode da pasta source/pt, depois do trio_app.py:
    python -m modulo_4.sessoes_longas iniciar
    python -m modulo_4.sessoes_longas sessao
    python -m modulo_4.sessoes_longas sessao
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from strands.vended_plugins.goal import GoalLoop
from strands_harness import create_harness

from comum.metricas import Cronometro, medir
from comum.modelos import nome_do_modelo
from comum.passos import MostrarPassos

SAIDA = Path(__file__).resolve().parent / "saida"
PROJETO = SAIDA / "projeto"
LISTA = PROJETO / "funcionalidades.json"

OBJETIVO = (
    "Evoluir o app de lista de tarefas que está nesta pasta. Além de adicionar, concluir e filtrar, "
    "ele deve permitir editar o texto de uma tarefa, mostrar quantas tarefas estão abertas e "
    "limpar de uma vez as concluídas."
)

INICIALIZADOR = """Você prepara um projeto para ser feito em várias sessões por outro agente, que não vai
lembrar de nada entre uma sessão e outra. Prepare a pasta atual:
1. funcionalidades.json: uma lista de objetos {"id", "descricao", "passos_de_teste", "passes"}, cobrindo
   as funcionalidades que já existem e as novas do objetivo, uma por item, com "passes": false em todas.
2. progresso.md: o estado do projeto e como continuar.
3. Um script de inicialização que roda os testes (init.ps1 no Windows, init.sh nos outros sistemas).
4. git init e um primeiro commit com tudo.
Não implemente funcionalidades novas."""

CODIFICADOR = """Você trabalha num projeto feito em várias sessões, e não lembra das anteriores.
Comece se orientando: leia o git log, o progresso.md e o funcionalidades.json, e rode o script de inicialização.
Depois faça UMA funcionalidade só, a primeira com "passes": false: implemente, escreva ou ajuste os testes
dela e teste de ponta a ponta. Só então mude o "passes" dela para true.
No funcionalidades.json, você só pode mudar o campo "passes": nunca apague, reescreva ou reordene itens.
Termine com uma nota curta em progresso.md e um commit."""


def harness(instrucoes: str, plugins: list | None = None):
    return create_harness(
        model=nome_do_modelo(),
        instructions=instrucoes,  # acrescenta ao contrato do harness, em vez de substituí-lo
        builtin_tools=["shell", "read", "write", "edit"],
        memory=False,
        session=False,
        skills=False,
        plugins=plugins or [],
        callback_handler=MostrarPassos(limite_entrada=120, mostrar_tempo=True),
    )


def ler_lista() -> list[dict]:
    return json.loads(LISTA.read_text(encoding="utf-8")) if LISTA.exists() else []


def commits() -> int:
    saida = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=PROJETO, capture_output=True, text=True)
    return int(saida.stdout.strip() or 0) if saida.returncode == 0 else 0


def criar_validador(antes: list[dict], commits_antes: int):
    """Monta a validação do GoalLoop: confere nos arquivos o combinado com o agente de código."""

    def sem_passes(lista: list[dict]) -> list[dict]:
        return [{k: v for k, v in item.items() if k != "passes"} for item in lista]

    def validar(resposta, agente) -> bool | dict:
        try:
            depois = ler_lista()
        except json.JSONDecodeError as erro:
            return {"passed": False, "feedback": f"funcionalidades.json não é JSON válido: {erro}. Conserte o arquivo."}
        problemas = []
        if sem_passes(depois) != sem_passes(antes):
            problemas.append("funcionalidades.json mudou além do campo passes; restaure os itens como estavam")
        novas = sum(i["passes"] for i in depois) - sum(i["passes"] for i in antes)
        if novas != 1:
            problemas.append(f"{novas} funcionalidades passaram a true nesta sessão; o combinado é exatamente 1")
        if commits() <= commits_antes:
            problemas.append("não há commit novo; faça o commit do trabalho da sessão")
        return True if not problemas else {"passed": False, "feedback": "; ".join(problemas)}

    return validar


def iniciar() -> None:
    if PROJETO.exists():
        shutil.rmtree(PROJETO, onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))  # o .git tem arquivos só de leitura
    app = SAIDA / "app"
    if app.exists():
        shutil.copytree(app, PROJETO)
    else:
        PROJETO.mkdir(parents=True)
        print("Aviso: modulo_4/saida/app não existe; o projeto começa vazio. Rode antes o trio_app.py.")
    os.chdir(PROJETO)  # as ferramentas do harness agem na pasta atual
    agente = harness(INICIALIZADOR)
    with Cronometro() as tempo:
        resultado = agente(f"Objetivo do projeto: {OBJETIVO}")
    print("\n\n" + medir("inicializador", resultado, tempo.segundos).linha())
    resumo()


def sessao() -> None:
    if not LISTA.exists():
        sys.exit("Rode antes: python -m modulo_4.sessoes_longas iniciar")
    os.chdir(PROJETO)
    validador = GoalLoop(goal=criar_validador(ler_lista(), commits()), max_attempts=3, timeout=900)
    agente = harness(CODIFICADOR, plugins=[validador])
    with Cronometro() as tempo:
        resultado = agente("Continue o projeto.")
    final = validador.last_result(agente)
    print(f"\n\nGoalLoop: {'passou' if final.passed else 'não passou'} em {len(final.attempts)} tentativa(s)")
    for tentativa in final.attempts:
        if not tentativa.passed:
            print(f"  tentativa {tentativa.attempt} reprovada: {tentativa.feedback}")
    print(medir("sessão", resultado, tempo.segundos).linha())
    resumo()


def resumo() -> None:
    lista = ler_lista()
    print(f"\nfuncionalidades: {sum(i['passes'] for i in lista)} de {len(lista)} passando")
    for item in lista:
        print(f"  [{'x' if item['passes'] else ' '}] {item['id']}: {item['descricao']}")
    log = subprocess.run(["git", "log", "--oneline"], cwd=PROJETO, capture_output=True, text=True, encoding="utf-8")
    print("\ngit log:\n" + log.stdout)


if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else ""
    if comando == "iniciar":
        iniciar()
    elif comando == "sessao":
        sessao()
    else:
        sys.exit("Use: python -m modulo_4.sessoes_longas iniciar | sessao")
