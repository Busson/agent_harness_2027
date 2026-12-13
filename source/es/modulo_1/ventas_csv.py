"""Módulo 1, laboratorio: preguntas sobre un CSV de ventas.

El agente tiene una herramienta propia que consulta el CSV, devuelve la respuesta
en un esquema fijo (salida estructurada) y funciona con dos proveedores diferentes,
sin cambiar nada más que el modelo.

Ejecuta desde la carpeta source/es:
    python -m modulo_1.ventas_csv
    python -m modulo_1.ventas_csv "¿Qué región vendió más notebooks en marzo?"

El segundo proveedor proviene de STRANDS_MODEL_ALT (por ejemplo openai/gpt-5.6-luna).
Sin él, el script se ejecuta solo con STRANDS_MODEL.
"""

import csv
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from strands import Agent, tool

from comun.metricas import Cronometro, medir, tabla
from comun.modelos import crear_modelo, nombre_del_modelo

CSV = Path(__file__).parent / "datos" / "ventas.csv"


def _lineas() -> list[dict]:
    with CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@tool
def resumir_ventas(
    agrupar_por: Literal["region", "producto", "mes"],
    mes: int | None = None,
    producto: str | None = None,
) -> dict:
    """Suma la facturación (cantidad x precio) de las ventas de 2026, agrupada por un campo.

    Úsala para cualquier pregunta sobre facturación, ranking o comparación entre
    regiones, productos o meses. Devuelve el total por grupo, de mayor a menor.

    Args:
        agrupar_por: Campo de agrupación.
        mes: Filtra un mes de 2026, de 1 a 6. Omítelo para todo el semestre.
        producto: Filtra un producto: Notebook, Monitor, Teclado, Mouse o Headset.
    """
    totales: dict[str, float] = defaultdict(float)
    for linea in _lineas():
        linea_mes = int(linea["fecha"][5:7])
        if mes and linea_mes != mes:
            continue
        if producto and linea["producto"].lower() != producto.lower():
            continue
        clave = str(linea_mes) if agrupar_por == "mes" else linea[agrupar_por]
        totales[clave] += int(linea["cantidad"]) * float(linea["precio_unitario"])
    ordenado = sorted(totales.items(), key=lambda kv: kv[1], reverse=True)
    return {"total_por_grupo": [{"grupo": g, "facturacion": round(v, 2)} for g, v in ordenado]}


class RespuestaVentas(BaseModel):
    """Respuesta fija que el agente devuelve, independientemente del modelo."""

    respuesta: str = Field(description="Respuesta en una frase, en español.")
    valor_principal: float | None = Field(description="El número que responde a la pregunta, en reales.")
    grupos_citados: list[str] = Field(description="Regiones, productos o meses citados en la respuesta.")


def preguntar(spec: str, pregunta: str):
    agente = Agent(
        model=crear_modelo(spec),
        system_prompt="Analizas ventas. Usa la herramienta antes de responder; nunca inventes números.",
        tools=[resumir_ventas],
        callback_handler=None,  # sin streaming en la terminal: solo el resultado final
    )
    with Cronometro() as c:
        resultado = agente(pregunta, structured_output_model=RespuestaVentas)
    return resultado, c.segundos


if __name__ == "__main__":
    pregunta = sys.argv[1] if len(sys.argv) > 1 else "¿Qué región facturó más en el semestre y cuánto?"
    modelos = [nombre_del_modelo()]
    if os.environ.get("STRANDS_MODEL_ALT"):
        modelos.append(os.environ["STRANDS_MODEL_ALT"])

    medidas = []
    for spec in modelos:
        resultado, segundos = preguntar(spec, pregunta)
        salida: RespuestaVentas = resultado.structured_output
        print(f"\n[{spec}]\n{salida.model_dump_json(indent=2)}")
        medidas.append(medir(spec, resultado, segundos))

    print("\n" + tabla(medidas))
