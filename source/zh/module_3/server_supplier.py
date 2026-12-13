"""模块 3：虚构供应商的 MCP 服务器，MCP router 的第二个外部服务。

请从 source/zh 文件夹运行；智能体会自行通过 stdio 启动此服务器。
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

host_server = MCPServer(name="supplier", instructions="店铺电子产品供应商的库存与补货信息。")


@host_server.tool()
def inventory_query(product: str) -> dict:
    """查询供应商拥有的某个产品的数量，以及补货所需的天数。

    Args:
        product: 产品名称，格式与店铺订单中的名称一致，例如 "Monitor Lince 27"。
    """
    for name, (units, restock_days) in INVENTORY.items():
        if product.strip().lower() == name.lower():
            return {"product": name, "units": units, "days_to_restock": restock_days}
    raise ValueError(f"产品 {product!r} 不在目录中。产品：{', '.join(INVENTORY)}。")


if __name__ == "__main__":
    host_server.run()
