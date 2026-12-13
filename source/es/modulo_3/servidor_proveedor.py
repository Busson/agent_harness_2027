"""Módulo 3: servidor MCP de un proveedor ficticio, el segundo servicio externo del MCP router.

Ejecútalo desde la carpeta source/es; el agente inicia este servidor por stdio por sí solo.
"""

from mcp.server.mcpserver import MCPServer

INVENTARIO = {
    "Notebook Aurora 14": (12, 15),
    "Monitor Lince 27": (0, 10),
    "Teclado Mecánico Tecla": (85, 5),
    "Mouse Inalambrico Pluma": (240, 5),
    "Headset Eco": (3, 7),
    "Webcam Clara HD": (0, 20),
    "Silla Ergo": (18, 12),
    "Dock USB-C Porto": (41, 8),
}

servidor = MCPServer(name="proveedor", instructions="Inventario y reposición del proveedor de electrónicos de la tienda.")


@servidor.tool()
def consultar_inventario(producto: str) -> dict:
    """Consulta cuántas unidades de un producto tiene el proveedor y en cuántos días repone.

    Args:
        producto: Nombre del producto tal como aparece en los pedidos de la tienda, por ejemplo "Monitor Lince 27".
    """
    for nombre, (unidades, dias_reposicion) in INVENTARIO.items():
        if producto.strip().lower() == nombre.lower():
            return {"producto": nombre, "unidades": unidades, "dias_para_reponer": dias_reposicion}
    raise ValueError(f"El producto {producto!r} no está en el catálogo. Productos: {', '.join(INVENTARIO)}.")


if __name__ == "__main__":
    servidor.run()
