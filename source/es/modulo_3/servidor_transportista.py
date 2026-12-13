"""Módulo 3: servidor MCP de una transportadora ficticia, el "servicio externo" del laboratorio.

No sabe nada de la tienda: solo conoce códigos de rastreo. Es un proceso separado, que habla
el protocolo MCP y, por eso, podría estar escrito en otro lenguaje o ejecutarse en otra máquina.

Ejecútalo desde la carpeta source/es. Por stdio, el agente inicia el servidor por sí solo; no necesitas ejecutar nada.
Por HTTP, inicia el servidor en una terminal y déjalo abierto:
    python -m modulo_3.servidor_transportista --http
Queda disponible en http://127.0.0.1:8765/mcp
"""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer

REGISTROS = json.loads((Path(__file__).resolve().parent / "datos" / "transportadora.json").read_text(encoding="utf-8"))
HOY = date.fromisoformat(REGISTROS["hoy"])
RASTREOS = REGISTROS["rastreos"]
PLAZO_POR_ESTADO = {"SP": 2, "RJ": 3, "MG": 3, "PR": 3, "SC": 4, "RS": 4, "GO": 4, "BA": 5, "PE": 6, "CE": 6, "AM": 9}

servidor = MCPServer(
    name="transportadora",
    instructions="Rastreo de paquetes y estimación de plazo de la Transportadora Rápida.",
)


@servidor.tool()
async def consultar_rastreo(codigo: str, formato: Literal["resumido", "detallado"] = "resumido") -> dict:
    """Consulta la situación de un paquete mediante el código de rastreo.

    La situación es "entregado", "en_ruta" o "atrasado" (la previsión de entrega ya pasó).
    "resumido" incluye la situación, la previsión y la última ubicación; "detallado" incluye todos los eventos.

    Args:
        codigo: Código de rastreo, con el formato BR123456789LJ.
        formato: Cuánto detalle devolver.
    """
    await asyncio.sleep(0.3)  # simula la latencia de un servicio real
    codigo = codigo.strip().upper()
    if codigo not in RASTREOS:
        raise ValueError(f"Código {codigo!r} no encontrado. Verifica que tenga el formato BR123456789LJ.")
    rastreo = RASTREOS[codigo]
    ultimo = rastreo["eventos"][-1]
    respuesta = {
        "codigo": codigo,
        "situacion": rastreo["situacion"],
        "prevision_entrega": rastreo["prevision_entrega"],
        "ultimo_local": ultimo["local"],
        "ultimo_evento": f"{ultimo['fecha']}: {ultimo['descripcion']}",
    }
    if rastreo["situacion"] == "atrasado":
        respuesta["dias_de_retraso"] = (HOY - date.fromisoformat(rastreo["prevision_entrega"])).days
    if formato == "detallado":
        respuesta["eventos"] = rastreo["eventos"]
    return respuesta


@servidor.tool()
def estimar_plazo(uf_destino: str, peso_kg: float) -> dict:
    """Estima el plazo de entrega, en días hábiles, desde Cajamar (SP).

    Args:
        uf_destino: Sigla del estado de destino, como "BA".
        peso_kg: Peso del paquete en kilogramos. Por encima de 30 kg, el plazo aumenta 2 días.
    """
    uf = uf_destino.strip().upper()
    if uf not in PLAZO_POR_ESTADO:
        raise ValueError(f"No atendemos {uf!r}. Estados atendidos: {', '.join(sorted(PLAZO_POR_ESTADO))}.")
    dias = PLAZO_POR_ESTADO[uf] + (2 if peso_kg > 30 else 0)
    return {"uf_destino": uf, "dias_habiles": dias}


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--http", action="store_true", help="servir por HTTP en lugar de stdio")
    argumentos.add_argument("--puerto", type=int, default=8765)
    opciones = argumentos.parse_args()
    if opciones.http:
        servidor.run("streamable-http", host="127.0.0.1", port=opciones.puerto)
    else:
        servidor.run()
