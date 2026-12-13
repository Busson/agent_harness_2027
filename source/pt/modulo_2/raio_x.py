"""Módulo 2: o que o create_harness() monta, e como sobrescrever cada padrão.

Monta o harness de vários jeitos e mostra, para cada um, as ferramentas, o tamanho
do prompt de sistema e a memória. Nenhuma chamada ao modelo é feita.

A busca na web nativa do provedor (web_search) roda no servidor do modelo e não
aparece em tool_names; a web_fetch, sim.

Rode da pasta source/pt:
    python -m modulo_2.raio_x
"""

from strands import Agent
from strands.vended_plugins.todos import Todos
from strands_harness import create_harness

from comum.modelos import nome_do_modelo

MODELO = nome_do_modelo()

VARIANTES: dict[str, dict] = {
    # Tudo no padrão.
    "padrão": {},
    # Um mapa EDITA o conjunto padrão de ferramentas: False tira, True põe.
    "sem web e sem subagente": {
        "builtin_tools": {"web_fetch": False, "web_search": False, "subagent": False},
    },
    # Uma lista FIXA exatamente as ferramentas dadas.
    "só leitura de arquivos": {"builtin_tools": ["read"]},
    # A lista de tarefas é opcional: vem do SDK como plugin.
    "com lista de tarefas": {"plugins": [Todos()]},
    # instructions entra depois do contrato do harness, no fim do prompt de sistema.
    "com instruções do domínio": {
        "instructions": "Você revisa código Python de uma loja virtual. Responda em português.",
    },
    # Memória de longo prazo e sessões salvas em disco vêm ligadas; dá para desligar.
    "sem memória e sem sessão": {"memory": False, "session": False},
    # Qualquer argumento do Agent passa direto e ganha do atalho do harness.
    "prompt de sistema próprio": {"system_prompt": "Você é um assistente. Responda em uma frase."},
}


def descrever(nome: str, opcoes: dict) -> None:
    agente = create_harness(model=MODELO, **opcoes)
    assert isinstance(agente, Agent)  # o harness devolve um Agent comum do SDK
    memoria = "ligada" if agente.memory_manager is not None else "desligada"
    print(f"\n{nome}")
    print(f"  ferramentas: {', '.join(sorted(agente.tool_names))}")
    print(f"  prompt de sistema: {len(agente.system_prompt or '')} caracteres")
    print(f"  memória de longo prazo: {memoria}")


if __name__ == "__main__":
    print(f"Modelo: {MODELO}")
    for nome, opcoes in VARIANTES.items():
        descrever(nome, opcoes)
