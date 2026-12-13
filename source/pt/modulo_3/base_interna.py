"""Módulo 3: ferramentas próprias sobre a base interna da loja (clientes e pedidos).

Estas são as ferramentas "boas", escritas com os critérios de "Escrever ferramentas para agentes":
  - poucas e certeiras: pedidos_buscar resolve cliente, filtros e totais numa chamada só;
  - nomes com prefixo de recurso (clientes_, pedidos_, relatorio_);
  - retorno com sinal: nome do cliente em vez de só o id, e formato resumido ou detalhado;
  - economia de tokens: limite com bom padrão e aviso quando a lista foi cortada;
  - erros que dizem o que fazer em seguida.

A versão "ruim", para comparar, está em comparar_ferramentas.py.
"""

import asyncio
import csv
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from strands import tool

PASTA = Path(__file__).resolve().parent
BASE = json.loads((PASTA / "dados" / "base_interna.json").read_text(encoding="utf-8"))
CLIENTES = {c["id"]: c for c in BASE["clientes"]}
PEDIDOS = BASE["pedidos"]
STATUS = Literal["aguardando_envio", "em_transito", "entregue", "cancelado"]


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _achar_clientes(nome_ou_id: str) -> list[dict]:
    if nome_ou_id.upper() in CLIENTES:
        return [CLIENTES[nome_ou_id.upper()]]
    alvo = _sem_acento(nome_ou_id)
    return [c for c in CLIENTES.values() if alvo in _sem_acento(c["nome"])]


def _data(texto: str, campo: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ValueError(f"{campo}={texto!r} não é uma data. Use o formato AAAA-MM-DD, por exemplo 2026-11-01.")


@tool
def clientes_buscar(nome: str) -> list[dict]:
    """Busca clientes da loja pelo nome, ou parte dele. Ignora maiúsculas e acentos.

    Use antes de pedidos_buscar só quando precisar dos dados de contato ou de desfazer
    uma ambiguidade; pedidos_buscar já aceita o nome do cliente direto.

    Args:
        nome: Nome ou parte do nome, por exemplo "marina" ou "Souza". Também aceita o id, como "C001".
    """
    achados = _achar_clientes(nome)
    if not achados:
        raise ValueError(f"Nenhum cliente com {nome!r} no nome. Tente só o sobrenome ou só o primeiro nome.")
    return achados


@tool
def pedidos_buscar(
    cliente: str | None = None,
    status: STATUS | None = None,
    desde: str | None = None,
    ate: str | None = None,
    limite: int = 20,
    formato: Literal["resumido", "detalhado"] = "resumido",
) -> dict:
    """Busca pedidos da loja com filtros e devolve a lista e os totais.

    Todos os filtros são opcionais e se somam. O retorno traz a quantidade e o valor total
    de TODOS os pedidos encontrados, mesmo quando a lista vem cortada pelo limite.
    Pedidos em trânsito e entregues têm codigo_rastreio, que a transportadora consulta.

    Args:
        cliente: Nome, parte do nome ou id do cliente, por exemplo "Marina Souza" ou "C001".
        status: Situação do pedido na loja.
        desde: Data inicial do pedido, inclusive, no formato AAAA-MM-DD.
        ate: Data final do pedido, inclusive, no formato AAAA-MM-DD.
        limite: Quantos pedidos listar, de 1 a 100. Os totais não dependem dele.
        formato: "resumido" traz id, data, cliente, status, valor e rastreio;
            "detalhado" acrescenta os itens de cada pedido.
    """
    pedidos = PEDIDOS
    if cliente:
        achados = _achar_clientes(cliente)
        if not achados:
            raise ValueError(f"Nenhum cliente com {cliente!r} no nome. Use clientes_buscar para conferir a grafia.")
        if len(achados) > 1:
            nomes = ", ".join(f"{c['nome']} ({c['id']})" for c in achados)
            raise ValueError(f"{cliente!r} corresponde a mais de um cliente: {nomes}. Repita com o id.")
        pedidos = [p for p in pedidos if p["cliente_id"] == achados[0]["id"]]
    if status:
        pedidos = [p for p in pedidos if p["status"] == status]
    if desde:
        inicio = _data(desde, "desde")
        pedidos = [p for p in pedidos if date.fromisoformat(p["data"]) >= inicio]
    if ate:
        fim = _data(ate, "ate")
        pedidos = [p for p in pedidos if date.fromisoformat(p["data"]) <= fim]

    limite = max(1, min(limite, 100))
    lista = []
    for p in pedidos[:limite]:
        linha = {
            "id": p["id"],
            "data": p["data"],
            "cliente": CLIENTES[p["cliente_id"]]["nome"],
            "status": p["status"],
            "valor": p["valor"],
        }
        if "codigo_rastreio" in p:
            linha["codigo_rastreio"] = p["codigo_rastreio"]
        if formato == "detalhado":
            linha["itens"] = p["itens"]
        lista.append(linha)

    resposta = {
        "encontrados": len(pedidos),
        "valor_total": round(sum(p["valor"] for p in pedidos), 2),
        "pedidos": lista,
    }
    if len(pedidos) > limite:
        resposta["aviso"] = f"Lista cortada em {limite} de {len(pedidos)}. Refine os filtros ou aumente o limite."
    return resposta


@tool
async def relatorio_entregas_gerar(mes: str) -> str:
    """Gera o relatório de entregas de um mês em CSV, a partir de todos os pedidos da base.

    Demora cerca de 20 segundos. Devolve o caminho do arquivo e um resumo por status.

    Args:
        mes: Mês no formato AAAA-MM, por exemplo "2026-11".
    """
    try:
        ano, numero = (int(parte) for parte in mes.split("-"))
        date(ano, numero, 1)
    except ValueError:
        raise ValueError(f"mes={mes!r} não é um mês. Use o formato AAAA-MM, por exemplo 2026-11.")
    await asyncio.sleep(20)  # simula uma consulta lenta ao sistema da loja
    do_mes = [p for p in PEDIDOS if p["data"].startswith(f"{ano}-{numero:02d}")]
    saida = PASTA / "saida"
    saida.mkdir(exist_ok=True)
    arquivo = saida / f"entregas-{ano}-{numero:02d}.csv"
    with arquivo.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["pedido", "data", "cliente", "uf", "status", "valor"])
        for p in do_mes:
            c = CLIENTES[p["cliente_id"]]
            escritor.writerow([p["id"], p["data"], c["nome"], c["uf"], p["status"], p["valor"]])
    contagem: dict[str, int] = {}
    for p in do_mes:
        contagem[p["status"]] = contagem.get(p["status"], 0) + 1
    resumo = ", ".join(f"{n} {s}" for s, n in sorted(contagem.items()))
    return f"Relatório salvo em {arquivo.relative_to(PASTA.parent)}: {len(do_mes)} pedidos ({resumo})."


FERRAMENTAS = [clientes_buscar, pedidos_buscar, relatorio_entregas_gerar]
