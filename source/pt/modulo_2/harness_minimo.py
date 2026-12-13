"""Módulo 2: um agente completo em uma linha, com o Strands harness.

create_harness() devolve um strands.Agent comum, já montado com prompt de sistema,
shell, ferramentas de arquivo, acesso à web, gestão de contexto e cache, memória
de longo prazo, sessões, subagente e Agent Skills.

O modelo vai por nome, no formato "provedor/nome", o mesmo STRANDS_MODEL do .env.

Atenção: o shell e as ferramentas de arquivo agem na sua máquina, na pasta de onde
você rodou o script, sem isolamento. O módulo 8 trata de isolar a execução.

Rode da pasta source/pt:
    python -m modulo_2.harness_minimo

Perguntas para testar:
    O que tem nesta pasta? Resuma em três linhas.
    Qual é o maior arquivo Python daqui e o que ele faz?
    Lembre que eu prefiro respostas em tópicos.
"""

from strands_harness import create_harness

from comum.modelos import nome_do_modelo
from comum.passos import MostrarPassos, pedir_resumo_do_raciocinio

# MostrarPassos imprime o raciocínio, cada chamada de ferramenta e a resposta enquanto chegam.
agente = create_harness(model=nome_do_modelo(), callback_handler=MostrarPassos())
pedir_resumo_do_raciocinio(agente)


def conversar() -> None:
    print(f"Modelo: {nome_do_modelo()} | sessão: {agente.session_id}")
    print(f"Ferramentas: {', '.join(sorted(agente.tool_names))}")
    print("Pergunte o que quiser. Digite 'sair' para terminar.\n")
    try:
        while True:
            try:
                pergunta = input("você> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if pergunta.lower() in {"sair", "exit", "quit"}:
                break
            if pergunta:
                agente(pergunta)
                print("\n")
    finally:
        # A memória de longo prazo é extraída em segundo plano; shutdown() grava o que falta.
        agente.shutdown()
        print(f"Para retomar esta conversa, passe session={{'id': '{agente.session_id}'}} ao create_harness.")


if __name__ == "__main__":
    conversar()
