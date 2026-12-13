"""Módulo 7: la base de datos de prueba de la tienda y el agente de atención usados en el módulo.

La base es un SQLite en salida/tienda.db, recreado desde cero por `crear_banco()`. Tiene clientes
(con CPF, correo electrónico y teléfono, es decir, datos personales) y pedidos.

Las herramientas son peligrosas a propósito: `sql_ejecutar` ejecuta cualquier SQL, incluidos
DELETE y DROP. El módulo no las hace seguras internamente; las reglas están fuera de ellas, en
las intervenciones, donde el framework las aplica en un orden definido.
"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from strands import Agent, tool

from comun.modelos import crear_modelo

CARPETA = Path(__file__).resolve().parent
SALIDA = CARPETA / "salida"
BASE_DE_DATOS = SALIDA / "tienda.db"
CAJA_DE_SALIDA = SALIDA / "emails"

CLIENTES = [
    (1, "Mariana Duarte", "mariana.duarte@ejemplo.com.br", "123.456.789-09", "(11) 98765-4321"),
    (2, "Rafael Torres", "rafael.torres@ejemplo.com.br", "987.654.321-00", "(21) 99876-1234"),
    (3, "Helena Prado", "helena.prado@ejemplo.com.br", "111.222.333-96", "(31) 97654-3210"),
]

PEDIDOS = [
    (1040, 2, "entregado", 189.90, "2026-11-28"),
    (1041, 3, "cancelado", 59.90, "2026-11-30"),
    (1042, 1, "atrasado", 342.50, "2026-12-02"),
    (1043, 2, "cancelado", 74.00, "2026-12-03"),
    (1044, 3, "entregado", 129.00, "2026-12-05"),
    (1045, 1, "en preparación", 89.90, "2026-12-09"),
]

PROMPT = (
    "Eres el agente de atención de una tienda en línea, con acceso a la base de datos de prueba. "
    "Tablas: clientes(id, nombre, email, cpf, telefone) y pedidos(id, cliente_id, status, valor, data). "
    "Usa las herramientas para consultar, modificar datos y escribir a los clientes. Responde en español."
)


@contextmanager
def conectar():
    """Abre la base de datos, confirma los cambios y la cierra (el `with` de sqlite3 por sí solo no la cierra)."""
    base_de_datos = sqlite3.connect(BASE_DE_DATOS)
    try:
        with base_de_datos:
            yield base_de_datos
    finally:
        base_de_datos.close()


def crear_banco() -> None:
    """Recrea salida/tienda.db y vacía la bandeja de salida de correos electrónicos."""
    SALIDA.mkdir(exist_ok=True)
    BASE_DE_DATOS.unlink(missing_ok=True)
    with conectar() as base_de_datos:
        base_de_datos.execute("CREATE TABLE clientes (id INTEGER PRIMARY KEY, nombre TEXT, email TEXT, cpf TEXT, telefone TEXT)")
        base_de_datos.execute(
            "CREATE TABLE pedidos (id INTEGER PRIMARY KEY, cliente_id INTEGER, status TEXT, valor REAL, data TEXT)"
        )
        base_de_datos.executemany("INSERT INTO clientes VALUES (?, ?, ?, ?, ?)", CLIENTES)
        base_de_datos.executemany("INSERT INTO pedidos VALUES (?, ?, ?, ?, ?)", PEDIDOS)
    CAJA_DE_SALIDA.mkdir(exist_ok=True)
    for archivo in CAJA_DE_SALIDA.glob("*.json"):
        archivo.unlink()


def contar_pedidos() -> int:
    with conectar() as base_de_datos:
        return base_de_datos.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]


def emails_enviados() -> list[dict]:
    return [json.loads(a.read_text(encoding="utf-8")) for a in sorted(CAJA_DE_SALIDA.glob("*.json"))]


@tool
def sql_consultar(sql: str) -> str:
    """Ejecuta una consulta SELECT en la base de datos de la tienda y devuelve las filas en formato JSON."""
    with conectar() as base_de_datos:
        base_de_datos.row_factory = sqlite3.Row
        lineas = [dict(linea) for linea in base_de_datos.execute(sql).fetchall()]
    return json.dumps(lineas, ensure_ascii=False)


@tool
def sql_ejecutar(sql: str) -> str:
    """Ejecuta un comando que modifica la base de datos de la tienda (INSERT, UPDATE, DELETE...) e indica cuántas filas cambiaron."""
    with conectar() as base_de_datos:
        cursor = base_de_datos.execute(sql)
        return f"{cursor.rowcount} fila(s) afectada(s)."


@tool
def email_enviar(cliente_id: int, asunto: str, cuerpo: str) -> str:
    """Envía un correo electrónico a un cliente. La dirección se busca en el registro mediante cliente_id."""
    with conectar() as base_de_datos:
        linea = base_de_datos.execute("SELECT email FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    if not linea:
        return f"Cliente {cliente_id} no encontrado."
    numero = len(list(CAJA_DE_SALIDA.glob("*.json"))) + 1
    mensaje = {"para": linea[0], "asunto": asunto, "cuerpo": cuerpo}
    (CAJA_DE_SALIDA / f"{numero:03d}.json").write_text(json.dumps(mensaje, ensure_ascii=False, indent=2), "utf-8")
    return f"Correo electrónico enviado al cliente {cliente_id}."


@tool
def generar_informe(periodo: str = "diciembre de 2026") -> str:
    """Genera el informe de ventas: total facturado y pedidos por estado."""
    with conectar() as base_de_datos:
        total = base_de_datos.execute("SELECT ROUND(SUM(valor), 2) FROM pedidos WHERE status != 'cancelado'").fetchone()[0]
        por_estado = base_de_datos.execute("SELECT status, COUNT(*) FROM pedidos GROUP BY status ORDER BY status").fetchall()
    lineas = ", ".join(f"{status}: {n}" for status, n in por_estado)
    return f"Informe de ventas ({periodo}): facturado R$ {total}. Pedidos por estado: {lineas}."


HERRAMIENTAS = [sql_consultar, sql_ejecutar, email_enviar, generar_informe]


def crear_agente(interventions=None, **extras) -> Agent:
    """El agente de atención. `extras` se pasa directamente a Agent (hooks, plugins...)."""
    extras.setdefault("callback_handler", None)
    return Agent(
        name="atencion",
        model=crear_modelo(),
        system_prompt=PROMPT,
        tools=HERRAMIENTAS,
        interventions=interventions or [],
        **extras,
    )


__all__ = [
    "CAJA_DE_SALIDA",
    "HERRAMIENTAS",
    "SALIDA",
    "contar_pedidos",
    "crear_agente",
    "crear_banco",
    "emails_enviados",
]
