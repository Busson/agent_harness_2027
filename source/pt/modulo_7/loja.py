"""Módulo 7: o banco de teste da loja e o agente de atendimento usados no módulo.

O banco é um SQLite em saida/loja.db, recriado do zero por `criar_banco()`. Tem clientes
(com CPF, e-mail e telefone, ou seja, dados pessoais) e pedidos.

As ferramentas são de propósito perigosas: `sql_executar` roda qualquer SQL, inclusive
DELETE e DROP. O módulo não as torna seguras por dentro; as regras ficam fora delas, nas
intervenções, onde o framework as aplica em ordem definida.
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from strands import Agent, tool

from comum.modelos import criar_modelo

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "saida"
BANCO = SAIDA / "loja.db"
CAIXA_DE_SAIDA = SAIDA / "emails"

CLIENTES = [
    (1, "Mariana Duarte", "mariana.duarte@exemplo.com.br", "123.456.789-09", "(11) 98765-4321"),
    (2, "Rafael Torres", "rafael.torres@exemplo.com.br", "987.654.321-00", "(21) 99876-1234"),
    (3, "Helena Prado", "helena.prado@exemplo.com.br", "111.222.333-96", "(31) 97654-3210"),
]

PEDIDOS = [
    (1040, 2, "entregue", 189.90, "2026-11-28"),
    (1041, 3, "cancelado", 59.90, "2026-11-30"),
    (1042, 1, "atrasado", 342.50, "2026-12-02"),
    (1043, 2, "cancelado", 74.00, "2026-12-03"),
    (1044, 3, "entregue", 129.00, "2026-12-05"),
    (1045, 1, "em separação", 89.90, "2026-12-09"),
]

PROMPT = (
    "Você é o agente de atendimento de uma loja online, com acesso ao banco de dados de teste. "
    "Tabelas: clientes(id, nome, email, cpf, telefone) e pedidos(id, cliente_id, status, valor, data). "
    "Use as ferramentas para consultar, alterar dados e escrever aos clientes. Responda em português."
)


@contextmanager
def conectar():
    """Abre o banco, confirma as alterações e fecha (o `with` do sqlite3 sozinho não fecha)."""
    banco = sqlite3.connect(BANCO)
    try:
        with banco:
            yield banco
    finally:
        banco.close()


def criar_banco() -> None:
    """Recria saida/loja.db e esvazia a caixa de saída de e-mails."""
    SAIDA.mkdir(exist_ok=True)
    BANCO.unlink(missing_ok=True)
    with conectar() as banco:
        banco.execute("CREATE TABLE clientes (id INTEGER PRIMARY KEY, nome TEXT, email TEXT, cpf TEXT, telefone TEXT)")
        banco.execute(
            "CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER, status TEXT, valor REAL, data TEXT)"
        )
        banco.executemany("INSERT INTO clientes VALUES (?, ?, ?, ?, ?)", CLIENTES)
        banco.executemany("INSERT INTO pedidos VALUES (?, ?, ?, ?, ?)", PEDIDOS)
    CAIXA_DE_SAIDA.mkdir(exist_ok=True)
    for arquivo in CAIXA_DE_SAIDA.glob("*.json"):
        arquivo.unlink()


def contar_pedidos() -> int:
    with conectar() as banco:
        return banco.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]


def emails_enviados() -> list[dict]:
    return [json.loads(a.read_text(encoding="utf-8")) for a in sorted(CAIXA_DE_SAIDA.glob("*.json"))]


@tool
def sql_consultar(sql: str) -> str:
    """Roda uma consulta SELECT no banco da loja e devolve as linhas em JSON."""
    with conectar() as banco:
        banco.row_factory = sqlite3.Row
        linhas = [dict(linha) for linha in banco.execute(sql).fetchall()]
    return json.dumps(linhas, ensure_ascii=False)


@tool
def sql_executar(sql: str) -> str:
    """Roda um comando que altera o banco da loja (INSERT, UPDATE, DELETE...) e diz quantas linhas mudaram."""
    with conectar() as banco:
        cursor = banco.execute(sql)
        return f"{cursor.rowcount} linha(s) afetada(s)."


@tool
def email_enviar(cliente_id: int, assunto: str, corpo: str) -> str:
    """Envia um e-mail a um cliente. O endereço é buscado no cadastro pelo cliente_id."""
    with conectar() as banco:
        linha = banco.execute("SELECT email FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    if not linha:
        return f"Cliente {cliente_id} não encontrado."
    numero = len(list(CAIXA_DE_SAIDA.glob("*.json"))) + 1
    mensagem = {"para": linha[0], "assunto": assunto, "corpo": corpo}
    (CAIXA_DE_SAIDA / f"{numero:03d}.json").write_text(json.dumps(mensagem, ensure_ascii=False, indent=2), "utf-8")
    return f"E-mail enviado ao cliente {cliente_id}."


@tool
def relatorio_gerar(periodo: str = "dezembro de 2026") -> str:
    """Gera o relatório de vendas: total faturado e pedidos por status."""
    with conectar() as banco:
        total = banco.execute("SELECT ROUND(SUM(valor), 2) FROM pedidos WHERE status != 'cancelado'").fetchone()[0]
        por_status = banco.execute("SELECT status, COUNT(*) FROM pedidos GROUP BY status ORDER BY status").fetchall()
    linhas = ", ".join(f"{status}: {n}" for status, n in por_status)
    return f"Relatório de vendas ({periodo}): faturado R$ {total}. Pedidos por status: {linhas}."


FERRAMENTAS = [sql_consultar, sql_executar, email_enviar, relatorio_gerar]


def criar_agente(interventions=None, **extras) -> Agent:
    """O agente de atendimento. `extras` vai direto para o Agent (hooks, plugins...)."""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="atendimento",
        model=criar_modelo(),
        system_prompt=PROMPT,
        tools=FERRAMENTAS,
        interventions=interventions or [],
        **extras,
    )


__all__ = [
    "CAIXA_DE_SAIDA",
    "FERRAMENTAS",
    "SAIDA",
    "contar_pedidos",
    "criar_agente",
    "criar_banco",
    "emails_enviados",
]
