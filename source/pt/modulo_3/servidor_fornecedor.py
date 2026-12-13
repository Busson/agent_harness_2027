"""Módulo 3: servidor MCP de um fornecedor fictício, o segundo serviço externo do MCP router.

Rode da pasta source/pt; o agente inicia este servidor por stdio sozinho.
"""

from mcp.server.mcpserver import MCPServer

ESTOQUE = {
    "Notebook Aurora 14": (12, 15),
    "Monitor Lince 27": (0, 10),
    "Teclado Mecânico Tecla": (85, 5),
    "Mouse Sem Fio Pluma": (240, 5),
    "Headset Eco": (3, 7),
    "Webcam Clara HD": (0, 20),
    "Cadeira Ergo": (18, 12),
    "Dock USB-C Porto": (41, 8),
}

servidor = MCPServer(name="fornecedor", instructions="Estoque e reposição do fornecedor de eletrônicos da loja.")


@servidor.tool()
def estoque_consultar(produto: str) -> dict:
    """Consulta quantas unidades de um produto o fornecedor tem e em quantos dias repõe.

    Args:
        produto: Nome do produto como aparece nos pedidos da loja, por exemplo "Monitor Lince 27".
    """
    for nome, (unidades, dias_reposicao) in ESTOQUE.items():
        if produto.strip().lower() == nome.lower():
            return {"produto": nome, "unidades": unidades, "dias_para_repor": dias_reposicao}
    raise ValueError(f"Produto {produto!r} não está no catálogo. Produtos: {', '.join(ESTOQUE)}.")


if __name__ == "__main__":
    servidor.run()
