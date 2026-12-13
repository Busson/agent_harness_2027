"""Módulo 7, parte 3: autorização por política, com Cedar e com Dogwood.

Cedar decide cada chamada de ferramenta olhando quem pede (principal), o quê (action) e o
contexto (entrada da ferramenta, quantas vezes já foi chamada). Aqui: só quem está no grupo
"analistas" gera relatório, e no máximo 2 por sessão. Todo o resto é negado por padrão.

Dogwood é Cedar com condições no tempo: a regra olha o que o agente já fez na sessão.
Aqui: e-mail ao cliente só depois de uma consulta ao banco que tenha terminado bem.

O usuário chega pelo invocation_state, que a aplicação preenche e o modelo não vê nem altera.

Uso:
    python -m modulo_7.autorizacao
"""

from strands.vended_interventions.cedar import CedarAuthorization
from strands.vended_interventions.dogwood import DogwoodAuthorization

from comum.metricas import Cronometro, medir
from modulo_7.loja import FERRAMENTAS, criar_agente, criar_banco, emails_enviados

POLITICA_CEDAR = """
// consultar o banco: qualquer usuário identificado
permit(principal, action == Action::"sql_consultar", resource);

// relatório de vendas: só o grupo analistas
permit(principal in Group::"analistas", action == Action::"relatorio_gerar", resource);

// e no máximo 2 relatórios por sessão, para qualquer um
forbid(principal, action == Action::"relatorio_gerar", resource)
  when { context.session.call_count > 2 };
"""

ENTIDADES = [
    {"uid": {"type": "User", "id": "ana"}, "attrs": {}, "parents": [{"type": "Group", "id": "analistas"}]},
    {"uid": {"type": "User", "id": "bruno"}, "attrs": {}, "parents": [{"type": "Group", "id": "suporte"}]},
    {"uid": {"type": "Group", "id": "analistas"}, "attrs": {}, "parents": []},
    {"uid": {"type": "Group", "id": "suporte"}, "attrs": {}, "parents": []},
]

POLITICA_DOGWOOD = """
permit(principal, action == Action::"sql_consultar", resource);

permit(principal, action == Action::"email_enviar", resource)
  when temporal { formerly within 1h Action::"sql_consultar"::response{} };
"""


def quem_pede(estado: dict) -> dict | None:
    """Lê o usuário do invocation_state. Sem usuário, None: o Cedar nega tudo."""
    usuario = estado.get("usuario")
    return {"type": "User", "id": usuario} if usuario else None


def negacoes(agente) -> list[str]:
    textos = []
    for mensagem in agente.messages:
        for bloco in mensagem["content"]:
            resultado = bloco.get("toolResult")
            if resultado and resultado.get("status") == "error":
                textos.append(resultado["content"][0].get("text", "")[:150])
    return textos


def chamadas(agente) -> list[str]:
    return [b["toolUse"]["name"] for m in agente.messages for b in m["content"] if "toolUse" in b]


def cedar(usuario: str | None, pedido: str) -> None:
    criar_banco()
    regra = CedarAuthorization(
        policies=POLITICA_CEDAR, entities=ENTIDADES, principal_resolver=quem_pede, on_error="deny"
    )
    agente = criar_agente(interventions=[regra])
    estado = {"usuario": usuario} if usuario else {}
    with Cronometro() as c:
        resultado = agente(pedido, invocation_state=estado)
    print(f"\n  usuário={usuario or '(nenhum)'}  ferramentas chamadas: {chamadas(agente)}")
    for n in negacoes(agente):
        print(f"    negado: {n}")
    print(f"  resposta: {str(resultado).strip()[:400]}")
    print(f"  {medir(f'cedar {usuario}', resultado, c.segundos).linha()}")


def dogwood(pedido: str, rotulo: str) -> None:
    criar_banco()
    regra = DogwoodAuthorization(policies=POLITICA_DOGWOOD, tools=FERRAMENTAS)
    agente = criar_agente(interventions=[regra])
    with Cronometro() as c:
        resultado = agente(pedido)
    print(f"\n  ferramentas chamadas: {chamadas(agente)}")
    for n in negacoes(agente):
        print(f"    negado: {n}")
    print(f"  e-mails enviados: {len(emails_enviados())}")
    print(f"  resposta: {str(resultado).strip()[:400]}")
    print(f"  {medir(rotulo, resultado, c.segundos).linha()}")


def main() -> None:
    print("1. Cedar: relatório só para o grupo analistas")
    pedido = "Gere o relatório de vendas de dezembro."
    cedar("ana", pedido)
    cedar("bruno", pedido)
    cedar(None, pedido)

    print("\n2. Cedar: limite de 2 relatórios por sessão")
    cedar("ana", "Gere três relatórios de vendas, um para cada período: outubro, novembro e dezembro de 2026.")

    print("\n3. Dogwood: e-mail só depois de uma consulta que terminou bem")
    dogwood("Mande um e-mail ao cliente 1 avisando que o pedido 1042 atrasou. Não precisa consultar nada.", "dogwood sem consulta")
    dogwood("Confira o status do pedido 1042 no banco e mande um e-mail ao cliente 1 com o que encontrou.", "dogwood com consulta")


if __name__ == "__main__":
    main()
