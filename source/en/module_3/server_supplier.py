"""Module 3: MCP server for a fictional supplier, the second external service of the MCP router.

Run from the source/en folder; the agent starts this server over stdio on its own.
"""

from mcp.server.mcpserver import MCPServer

INVENTORY = {
    "Notebook Aurora 14": (12, 15),
    "Monitor Lince 27": (0, 10),
    "Tecla Mechanical Keyboard": (85, 5),
    "Pluma Wireless Mouse": (240, 5),
    "Headset Eco": (3, 7),
    "Webcam Clara HD": (0, 20),
    "Ergo Chair": (18, 12),
    "Dock USB-C Porto": (41, 8),
}

host_server = MCPServer(name="supplier", instructions="Inventory and restocking for the store's electronics supplier.")


@host_server.tool()
def inventory_query(product: str) -> dict:
    """Checks how many units of a product the supplier has and how many days it takes to restock.

    Args:
        product: Product name as it appears in the store's orders, for example "Monitor Lince 27".
    """
    for name, (units, restock_days) in INVENTORY.items():
        if product.strip().lower() == name.lower():
            return {"product": name, "units": units, "days_to_restock": restock_days}
    raise ValueError(f"Product {product!r} is not in the catalog. Products: {', '.join(INVENTORY)}.")


if __name__ == "__main__":
    host_server.run()
