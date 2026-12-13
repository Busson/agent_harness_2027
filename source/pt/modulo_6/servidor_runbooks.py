"""Módulo 6, laboratório: os runbooks da equipe como servidor MCP, uma das fontes do Stash.

O Stash não lê uma pasta local diretamente: as fontes locais entram como servidor MCP (ou como
plugin). Este servidor expõe os runbooks de dados/runbooks/ com duas ferramentas.

Teste no Windows, Linux ou macOS (o agente que usa o servidor o inicia por stdio sozinho):
    python -m modulo_6.servidor_runbooks
No Stash, ele é iniciado pelo daemon; veja stash/stash.toml.
"""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

RUNBOOKS = Path(__file__).resolve().parent / "dados" / "runbooks"

servidor = MCPServer(name="runbooks", instructions="Runbooks de incidentes da loja online.")


@servidor.tool()
def runbooks_listar() -> list[str]:
    """Lista os runbooks disponíveis, com o título de cada um."""
    return [f"{p.stem}: {p.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}" for p in sorted(RUNBOOKS.glob("*.md"))]


@servidor.tool()
def runbook_ler(nome: str) -> str:
    """Lê um runbook inteiro.

    Args:
        nome: Nome do runbook como aparece em runbooks_listar, por exemplo banco-pool-de-conexoes.
    """
    caminho = RUNBOOKS / f"{Path(nome).stem}.md"
    if not caminho.exists():
        raise ValueError(f"Runbook {nome!r} não existe. Use runbooks_listar.")
    return caminho.read_text(encoding="utf-8")


if __name__ == "__main__":
    servidor.run()
