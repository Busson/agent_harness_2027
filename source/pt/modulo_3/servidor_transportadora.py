"""Módulo 3: servidor MCP de uma transportadora fictícia, o "serviço externo" do laboratório.

Ele não sabe nada da loja: só conhece códigos de rastreio. É um processo separado, que fala
o protocolo MCP, e por isso poderia estar escrito em outra linguagem ou rodar em outra máquina.

Rode da pasta source/pt. Por stdio, o agente inicia o servidor sozinho; você não precisa rodar nada.
Por HTTP, inicie o servidor num terminal e deixe aberto:
    python -m modulo_3.servidor_transportadora --http
Ele fica em http://127.0.0.1:8765/mcp
"""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer

DADOS = json.loads((Path(__file__).resolve().parent / "dados" / "transportadora.json").read_text(encoding="utf-8"))
HOJE = date.fromisoformat(DADOS["hoje"])
RASTREIOS = DADOS["rastreios"]
PRAZO_POR_UF = {"SP": 2, "RJ": 3, "MG": 3, "PR": 3, "SC": 4, "RS": 4, "GO": 4, "BA": 5, "PE": 6, "CE": 6, "AM": 9}

servidor = MCPServer(
    name="transportadora",
    instructions="Rastreio de encomendas e estimativa de prazo da Transportadora Rápida.",
)


@servidor.tool()
async def rastreio_consultar(codigo: str, formato: Literal["resumido", "detalhado"] = "resumido") -> dict:
    """Consulta a situação de uma encomenda pelo código de rastreio.

    A situação é "entregue", "em_rota" ou "atrasado" (a previsão de entrega já passou).
    "resumido" traz situação, previsão e último local; "detalhado" traz todos os eventos.

    Args:
        codigo: Código de rastreio, no formato BR123456789LJ.
        formato: Quanto detalhe devolver.
    """
    await asyncio.sleep(0.3)  # simula a latência de um serviço de verdade
    codigo = codigo.strip().upper()
    if codigo not in RASTREIOS:
        raise ValueError(f"Código {codigo!r} não encontrado. Confira se ele tem o formato BR123456789LJ.")
    rastreio = RASTREIOS[codigo]
    ultimo = rastreio["eventos"][-1]
    resposta = {
        "codigo": codigo,
        "situacao": rastreio["situacao"],
        "previsao_entrega": rastreio["previsao_entrega"],
        "ultimo_local": ultimo["local"],
        "ultimo_evento": f"{ultimo['data']}: {ultimo['descricao']}",
    }
    if rastreio["situacao"] == "atrasado":
        resposta["dias_de_atraso"] = (HOJE - date.fromisoformat(rastreio["previsao_entrega"])).days
    if formato == "detalhado":
        resposta["eventos"] = rastreio["eventos"]
    return resposta


@servidor.tool()
def prazo_estimar(uf_destino: str, peso_kg: float) -> dict:
    """Estima o prazo de entrega, em dias úteis, saindo de Cajamar (SP).

    Args:
        uf_destino: Sigla do estado de destino, como "BA".
        peso_kg: Peso da encomenda em quilos. Acima de 30 kg o prazo ganha 2 dias.
    """
    uf = uf_destino.strip().upper()
    if uf not in PRAZO_POR_UF:
        raise ValueError(f"Não atendemos {uf!r}. Estados atendidos: {', '.join(sorted(PRAZO_POR_UF))}.")
    dias = PRAZO_POR_UF[uf] + (2 if peso_kg > 30 else 0)
    return {"uf_destino": uf, "dias_uteis": dias}


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--http", action="store_true", help="servir por HTTP em vez de stdio")
    argumentos.add_argument("--porta", type=int, default=8765)
    opcoes = argumentos.parse_args()
    if opcoes.http:
        servidor.run("streamable-http", host="127.0.0.1", port=opcoes.porta)
    else:
        servidor.run()
