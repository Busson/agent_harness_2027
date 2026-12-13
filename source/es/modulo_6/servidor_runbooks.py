"""Módulo 6, laboratorio: los runbooks del equipo como servidor MCP, una de las fuentes de Stash.

Stash no lee una carpeta local directamente: las fuentes locales se incorporan como servidor MCP (o como
plugin). Este servidor expone los runbooks de datos/runbooks/ con dos herramientas.

Pruébalo en Windows, Linux o macOS (el agente que usa el servidor lo inicia por stdio por sí solo):
    python -m modulo_6.servidor_runbooks
En Stash, el daemon lo inicia; consulta stash/stash.toml.
"""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

RUNBOOKS = Path(__file__).resolve().parent / "datos" / "runbooks"

servidor = MCPServer(name="runbooks", instructions="Runbooks de incidentes de la tienda en línea.")


@servidor.tool()
def runbooks_listar() -> list[str]:
    """Lista los runbooks disponibles, con el título de cada uno."""
    return [f"{p.stem}: {p.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}" for p in sorted(RUNBOOKS.glob("*.md"))]


@servidor.tool()
def runbook_leer(nombre: str) -> str:
    """Lee un runbook completo.

    Args:
        nombre: Nombre del runbook tal como aparece en runbooks_listar, por ejemplo pool-de-conexiones-bd.
    """
    camino = RUNBOOKS / f"{Path(nombre).stem}.md"
    if not camino.exists():
        raise ValueError(f"El runbook {nombre!r} no existe. Usa runbooks_listar.")
    return camino.read_text(encoding="utf-8")


if __name__ == "__main__":
    servidor.run()
