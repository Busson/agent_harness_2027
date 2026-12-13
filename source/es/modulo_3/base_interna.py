"""Módulo 3: herramientas propias sobre la base interna de la tienda (clientes y pedidos).

Estas son las herramientas "buenas", escritas según los criterios de "Escribir herramientas para agentes":
  - pocas y precisas: buscar_pedidos resuelve el cliente, los filtros y los totales en una sola llamada;
  - nombres con prefijo de recurso (clientes_, pedidos_, informe_);
  - retorno con contexto: nombre del cliente en lugar de solo el id, y formato resumido o detallado;
  - ahorro de tokens: límite con un buen valor predeterminado y aviso cuando la lista fue truncada;
  - errores que indican qué hacer a continuación.

La versión "mala", para comparar, está en comparar_herramientas.py.
"""

import asyncio
import csv
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from strands import tool

CARPETA = Path(__file__).resolve().parent
BASE = json.loads((CARPETA / "datos" / "base_interna.json").read_text(encoding="utf-8"))
CLIENTES = {c["id"]: c for c in BASE["clientes"]}
PEDIDOS = BASE["pedidos"]
STATUS = Literal["pendiente_envio", "en_transito", "entregado", "cancelado"]


def _sin_acentos(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _buscar_clientes(nombre_o_id: str) -> list[dict]:
    if nombre_o_id.upper() in CLIENTES:
        return [CLIENTES[nombre_o_id.upper()]]
    objetivo = _sin_acentos(nombre_o_id)
    return [c for c in CLIENTES.values() if objetivo in _sin_acentos(c["nombre"])]


def _parse_fecha(texto: str, campo: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ValueError(f"{campo}={texto!r} no es una fecha. Usa el formato AAAA-MM-DD, por ejemplo 2026-11-01.")


@tool
def buscar_clientes(nombre: str) -> list[dict]:
    """Busca clientes de la tienda por nombre o parte del nombre. Ignora mayúsculas y acentos.

    Úsala antes de buscar_pedidos solo cuando necesites los datos de contacto o resolver
    una ambigüedad; buscar_pedidos ya acepta directamente el nombre del cliente.

    Args:
        nombre: Nombre o parte del nombre, por ejemplo "marina" o "Souza". También acepta el id, como "C001".
    """
    hallazgos = _buscar_clientes(nombre)
    if not hallazgos:
        raise ValueError(f"No hay ningún cliente con {nombre!r} en el nombre. Intenta solo con el apellido o solo con el nombre.")
    return hallazgos


@tool
def buscar_pedidos(
    cliente: str | None = None,
    status: STATUS | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    limite: int = 20,
    formato: Literal["resumido", "detallado"] = "resumido",
) -> dict:
    """Busca pedidos de la tienda con filtros y devuelve la lista y los totales.

    Todos los filtros son opcionales y se combinan. El retorno incluye la cantidad y el valor total
    de TODOS los pedidos encontrados, incluso cuando la lista se trunca por el límite.
    Los pedidos en tránsito y entregados tienen codigo_seguimiento, que consulta la empresa transportista.

    Args:
        cliente: Nombre, parte del nombre o id del cliente, por ejemplo "Marina Souza" o "C001".
        status: Estado del pedido en la tienda.
        desde: Fecha inicial del pedido, inclusive, en el formato AAAA-MM-DD.
        hasta: Fecha final del pedido, inclusive, en el formato AAAA-MM-DD.
        limite: Cuántos pedidos listar, de 1 a 100. Los totales no dependen de este valor.
        formato: "resumido" incluye id, fecha, cliente, estado, valor y rastreo;
            "detallado" agrega los artículos de cada pedido.
    """
    pedidos = PEDIDOS
    if cliente:
        hallazgos = _buscar_clientes(cliente)
        if not hallazgos:
            raise ValueError(f"No hay ningún cliente con {cliente!r} en el nombre. Usa buscar_clientes para comprobar la escritura.")
        if len(hallazgos) > 1:
            nombres = ", ".join(f"{c['nombre']} ({c['id']})" for c in hallazgos)
            raise ValueError(f"{cliente!r} corresponde a más de un cliente: {nombres}. Repite la búsqueda con el id.")
        pedidos = [p for p in pedidos if p["cliente_id"] == hallazgos[0]["id"]]
    if status:
        pedidos = [p for p in pedidos if p["status"] == status]
    if desde:
        inicio = _parse_fecha(desde, "desde")
        pedidos = [p for p in pedidos if date.fromisoformat(p["fecha"]) >= inicio]
    if hasta:
        fin = _parse_fecha(hasta, "hasta")
        pedidos = [p for p in pedidos if date.fromisoformat(p["fecha"]) <= fin]

    limite = max(1, min(limite, 100))
    lista = []
    for p in pedidos[:limite]:
        linea = {
            "id": p["id"],
            "fecha": p["fecha"],
            "cliente": CLIENTES[p["cliente_id"]]["nombre"],
            "status": p["status"],
            "valor": p["valor"],
        }
        if "codigo_seguimiento" in p:
            linea["codigo_seguimiento"] = p["codigo_seguimiento"]
        if formato == "detallado":
            linea["item_list"] = p["item_list"]
        lista.append(linea)

    respuesta = {
        "encontrados": len(pedidos),
        "valor_total": round(sum(p["valor"] for p in pedidos), 2),
        "pedidos": lista,
    }
    if len(pedidos) > limite:
        respuesta["aviso"] = f"Lista truncada en {limite} de {len(pedidos)}. Refina los filtros o aumenta el límite."
    return respuesta


@tool
async def generar_informe_entregas(mes: str) -> str:
    """Genera el informe de entregas de un mes en CSV, a partir de todos los pedidos de la base.

    Tarda aproximadamente 20 segundos. Devuelve la ruta del archivo y un resumen por estado.

    Args:
        mes: Mes en el formato AAAA-MM, por ejemplo "2026-11".
    """
    try:
        ano, numero = (int(parte) for parte in mes.split("-"))
        date(ano, numero, 1)
    except ValueError:
        raise ValueError(f"mes={mes!r} no es un mes. Usa el formato AAAA-MM, por ejemplo 2026-11.")
    await asyncio.sleep(20)  # simula una consulta lenta al sistema de la tienda
    del_mes = [p for p in PEDIDOS if p["fecha"].startswith(f"{ano}-{numero:02d}")]
    salida = CARPETA / "salida"
    salida.mkdir(exist_ok=True)
    archivo = salida / f"entregas-{ano}-{numero:02d}.csv"
    with archivo.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["pedido", "fecha", "cliente", "uf", "status", "valor"])
        for p in del_mes:
            c = CLIENTES[p["cliente_id"]]
            escritor.writerow([p["id"], p["fecha"], c["nombre"], c["uf"], p["status"], p["valor"]])
    recuento: dict[str, int] = {}
    for p in del_mes:
        recuento[p["status"]] = recuento.get(p["status"], 0) + 1
    resumen = ", ".join(f"{n} {s}" for s, n in sorted(recuento.items()))
    return f"Informe guardado en {archivo.relative_to(CARPETA.parent)}: {len(del_mes)} pedidos ({resumen})."


HERRAMIENTAS = [buscar_clientes, buscar_pedidos, generar_informe_entregas]
