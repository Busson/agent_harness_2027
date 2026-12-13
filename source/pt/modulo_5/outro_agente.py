"""Módulo 5, exercício de Interoperable Context: o contexto do especialista de comunicação num agente fora do Swarm.

O especialista de comunicação do Swarm tem duas peças: as instruções, no SKILL.md da skill
comunicacao-de-incidente, e a ferramenta status_publicar. Aqui, as duas vão para um agente
diferente, montado pelo Strands harness, sem reescrever nada:
  - a skill entra pelos padrões de Agent Skills (skills=);
  - a ferramenta entra por MCP (mcp_servers=), no servidor_status.py.

São dois dos padrões que a carta do Interoperable Context promete adotar e estender.

O incidente é outro: o agente nunca viu o INC-4127 nem o Swarm.

Rode da pasta source/pt:
    python -m modulo_5.outro_agente
"""

import sys
from pathlib import Path

from strands_harness import create_harness

from comum.modelos import nome_do_modelo
from comum.passos import MostrarPassos

PASTA = Path(__file__).resolve().parent

INCIDENTE = """INC-4190, aberto em 2026-12-11 09:20. Desde 09:12 a busca de produtos não retorna resultados para
cerca de metade das pesquisas. O time de busca está reconstruindo o índice; a previsão é de 40 minutos.
O catálogo e o checkout funcionam normalmente."""

agente = create_harness(
    model=nome_do_modelo(),
    skills=str(PASTA / "skills"),
    mcp_servers={"status": {"command": sys.executable, "args": ["-m", "modulo_5.servidor_status"], "cwd": str(PASTA.parent)}},
    builtin_tools=[],  # só a skill e o MCP: nada de shell nem arquivos
    memory=False,
    session=False,
    callback_handler=MostrarPassos(),
)


if __name__ == "__main__":
    print(f"Ferramentas: {', '.join(sorted(agente.tool_names))}\n")
    agente(f"Avise os clientes sobre este incidente:\n{INCIDENTE}")
    print()
