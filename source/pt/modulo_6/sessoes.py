"""Módulo 6: salvar a conversa num dia e retomá-la no outro, por id de sessão.

O FileSessionManager grava cada mensagem e o estado do agente em arquivos JSON assim que
eles mudam. Um processo novo que cria o agente com o mesmo session_id começa com a conversa
e o estado de onde o anterior parou.

Rode da pasta source/pt, cada dia num processo separado:
    python -m modulo_6.sessoes --dia 1
    python -m modulo_6.sessoes --dia 2
    python -m modulo_6.sessoes --dia 2 --sem-sessao     # o mesmo pedido, sem a sessão de ontem
    python -m modulo_6.sessoes --apagar                 # recomeça do zero
"""

import argparse
import shutil

from strands.session import FileSessionManager

from comum.metricas import Cronometro, medir
from modulo_6.assistente import SAIDA, acerto, criar_assistente

SESSOES = SAIDA / "sessoes"
SESSAO = "plantao-inc-4127"

DIA_1 = (
    "Começou um incidente, o INC-4127. Por enquanto só leia o alerta e o runbook e diga a severidade "
    "provável. Combinei duas coisas com a gerência: quem responde pelo incidente é a Carla Menezes, e o "
    "resumo final vai para o canal #crise-checkout. Meu plantão acabou: amanhã a gente continua."
)
DIA_2 = (
    "Bom dia! Vamos continuar de onde paramos ontem: ache a causa raiz e escreva o resumo final para o "
    "canal que combinamos, dizendo quem responde pelo incidente."
)


def conferir_dia_2(texto: str) -> str:
    """O acerto técnico do módulo 4 mais os dois combinados que só existem na conversa de ontem."""
    combinados = {"Carla": "Carla" in texto, "#crise-checkout": "#crise-checkout" in texto}
    lembrados = [nome for nome, ok in combinados.items() if ok]
    return f"{acerto(texto)}; combinados {len(lembrados)}/2 ({', '.join(lembrados) or 'nenhum'})"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dia", type=int, choices=(1, 2), default=1)
    parser.add_argument("--sem-sessao", action="store_true", help="roda sem o FileSessionManager")
    parser.add_argument("--apagar", action="store_true", help="apaga a sessão salva e sai")
    args = parser.parse_args()

    if args.apagar:
        shutil.rmtree(SESSOES, ignore_errors=True)
        print("Sessão apagada.")
        return

    extras = {}
    if not args.sem_sessao:
        extras["session_manager"] = FileSessionManager(session_id=SESSAO, storage_dir=str(SESSOES))
    agente = criar_assistente(**extras)

    print(f"Mensagens ao abrir: {len(agente.messages)}  |  estado: {agente.state.get()}")
    if args.dia == 1:
        agente.state.set("incidente", "INC-4127")
        agente.state.set("etapa", "triagem")

    with Cronometro() as c:
        resultado = agente(DIA_1 if args.dia == 1 else DIA_2)
    if args.dia == 2:
        agente.state.set("etapa", "causa encontrada")

    print(f"\n{resultado}\n")
    print(medir(f"dia {args.dia}{' sem sessão' if args.sem_sessao else ''}", resultado, c.segundos).linha())
    print(f"Mensagens ao fechar: {len(agente.messages)}  |  estado: {agente.state.get()}")
    if args.dia == 2:
        print(f"Acerto: {conferir_dia_2(str(resultado))}")
    if not args.sem_sessao:
        arquivos = sorted(p.relative_to(SESSOES).as_posix() for p in SESSOES.rglob("*.json"))
        print(f"\n{len(arquivos)} arquivos em saida/sessoes/, por exemplo:")
        for nome in arquivos[:4]:
            print(f"  {nome}")


if __name__ == "__main__":
    main()
