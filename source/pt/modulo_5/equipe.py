"""Módulo 5: a equipe de resposta a incidentes, como um Swarm de quatro especialistas.

    triagem · analista_logs · analista_banco · comunicacao

Não há coordenador nem arestas: quem está com a vez decide para quem passar, com a ferramenta
handoff_to_agent que o Swarm dá a cada agente. O que cada agente sabe dos outros é o nome e a
descrição: as descrições são o mecanismo de roteamento.

O especialista de comunicação lê as instruções do SKILL.md da skill comunicacao-de-incidente,
o mesmo arquivo que um agente fora do Swarm usa no exercício de Interoperable Context.
"""

from strands import Agent, tool
from strands.multiagent import Swarm
from strands.types.tools import ToolContext

from comum.modelos import criar_modelo
from modulo_4.incidente import alerta_ler, deploys_listar, logs_buscar, metricas_consultar, runbook_ler
from modulo_5 import status

TAREFA = (
    "Investigue o incidente INC-4127 e publique a nota para os clientes na página de status. "
    "No fim, responda ao time com a severidade pelo runbook, a causa raiz com as evidências e a primeira ação."
)

PASSAR_A_VEZ = (
    " Quando precisar de outro especialista, passe a vez com handoff_to_agent e ponha os seus achados, "
    "curtos, no campo context. Não passe a vez sem um motivo novo."
)

PROMPTS = {
    "triagem": "Você faz a triagem de incidentes. Leia o alerta e o runbook, defina a severidade, "
    "veja as mudanças recentes e passe a investigação a quem for preciso." + PASSAR_A_VEZ,
    "analista_logs": "Você analisa logs de produção. Encontre os erros que começaram junto com o sintoma, "
    "o serviço de origem e a mensagem exata. Separe causa de consequência." + PASSAR_A_VEZ,
    "analista_banco": "Você é DBA. Investigue o banco e as conexões dos serviços: conexões em uso, "
    "limites de pool, CPU do banco. Diga se o problema está no banco ou no cliente do banco." + PASSAR_A_VEZ,
    "comunicacao": status.instrucoes_da_skill()
    + "\n\nNo Swarm, você é o último: depois de publicar a nota, responda ao time, em linguagem técnica, com a "
    "severidade como o runbook a nomeia (SEV1, SEV2 ou SEV3), a causa raiz com o mecanismo técnico da falha e "
    "as evidências, e a primeira ação, tirados do contexto compartilhado. Não passe a vez.",
}

DESCRICOES = {
    "triagem": "Ponto de entrada: lê o alerta e o runbook, define a severidade e lista as mudanças recentes.",
    "analista_logs": "Busca nos logs os erros que começaram com o sintoma e o serviço de origem deles.",
    "analista_banco": "Investiga o banco de dados: conexões em uso, limites de pool e carga do banco.",
    "comunicacao": "Escreve e publica a nota para clientes na página de status e fecha a resposta ao time. "
    "Chame por último, quando a causa estiver clara.",
}

# Para o passo do laboratório que mostra o efeito de descrições ruins.
DESCRICOES_VAGAS = {nome: "Ajuda com incidentes." for nome in DESCRICOES}


@tool(context=True)
def status_publicar(incidente: str, texto: str, tool_context: ToolContext) -> str:
    """Publica uma nota na página de status do incidente, que os clientes leem.

    Antes de publicar, pede a aprovação de uma pessoa do time. Se for recusada, a resposta diz o motivo.

    Args:
        incidente: Identificador do incidente, como "INC-4127".
        texto: A nota, como os clientes vão ler.
    """
    # invocation_state é o estado compartilhado que não vai para o modelo: vem de quem chamou o Swarm.
    if not tool_context.invocation_state.get("aprovacao_automatica"):
        resposta = tool_context.interrupt("aprovar_nota", reason={"incidente": incidente, "texto": texto})
        if str(resposta).strip().lower() not in {"s", "sim", "aprovado", "ok"}:
            return f"Publicação recusada pelo time: {resposta}. Ajuste a nota e tente de novo."
    return status.publicar(incidente, texto)


FERRAMENTAS = {
    "triagem": [alerta_ler, runbook_ler, deploys_listar],
    "analista_logs": [logs_buscar],
    "analista_banco": [metricas_consultar],
    "comunicacao": [status_publicar],
}


def criar_agentes(
    prompts: dict | None = None, descricoes: dict | None = None, ferramentas: dict | None = None
) -> list[Agent]:
    """Cria os quatro agentes. Os argumentos trocam o prompt, a descrição ou as ferramentas de quem for citado."""
    prompts = {**PROMPTS, **(prompts or {})}
    descricoes = descricoes or DESCRICOES
    ferramentas = {**FERRAMENTAS, **(ferramentas or {})}
    return [
        Agent(
            name=nome,
            description=descricoes[nome],
            model=criar_modelo(),
            system_prompt=prompts[nome],
            tools=ferramentas[nome],
            callback_handler=None,
        )
        for nome in PROMPTS
    ]


def criar_swarm(agentes: list[Agent], **limites) -> Swarm:
    """Monta o Swarm com a triagem como entrada. Os limites padrão são os do Strands, mais apertados no tempo."""
    configuracao = {"max_handoffs": 20, "max_iterations": 20, "execution_timeout": 600, "node_timeout": 300}
    configuracao.update(limites)
    return Swarm(agentes, entry_point=agentes[0], **configuracao)
