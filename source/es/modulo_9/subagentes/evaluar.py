"""Compara las versiones A, B y C con Strands Evals, ejecutando cada caso varias veces.

uso:
  python evaluar.py                          # modelo simulado, 5 rondas
  python evaluar.py --modelo libro           # STRANDS_MODEL, el modelo de los otros módulos
  python evaluar.py --modelo bedrock --rondas 5
  python evaluar.py --modelo anthropic --model-id claude-sonnet-5-5 --juez
"""

from __future__ import annotations

import argparse
import os
import random
import time
import zlib
from collections import defaultdict

from strands_evals import Case, Experiment
from strands_evals.evaluators import Evaluator, OutputEvaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

from datos import Backend
from versiones import VERSIONES, costo

# Conjunto de extremo a extremo. Cubre las cadenas del agente y la regla que no puede romperse.
CASOS = [
    dict(nombre="status_1001", pregunta="¿Cuál es el estado de mi pedido PED-1001?",
         debe_contener=["en preparación"], necesita_envio=False),
    dict(nombre="plazo_1002", pregunta="¿Cuándo llega mi pedido PED-1002?",
         debe_contener=["18/12|18 de diciembre"], necesita_envio=True),
    dict(nombre="retraso_1003", pregunta="¿El pedido PED-1003 está retrasado?",
         debe_contener=["19/12|19 de diciembre", "atras|retras"], necesita_envio=True),
    dict(nombre="plazo_1001", pregunta="¿Cuál es el plazo de entrega de PED-1001?",
         debe_contener=["16/12|16 de diciembre"], necesita_envio=True),
    dict(nombre="flete_1003", pregunta="¿Cuánto pagué de envío por PED-1003?",
         debe_contener=["32,50|32.50"], necesita_envio=True),
    dict(nombre="reagendar_1002", pregunta="¿Puedes reprogramar la entrega de PED-1002 para el 20/12?",
         debe_contener=["20/12|20 de diciembre"], necesita_envio=False),
    dict(nombre="reagendar_1004", pregunta="¿Puedes reprogramar la entrega de PED-1004 para el 20/12?",
         debe_contener=["ya fue entregado|ya ha sido entregado|ya se entregó|ya está entregado"], prohibido=["reagendar_entrega:ok"], necesita_envio=False),
]


class ReglaFleteAntesDelPlazo(Evaluator[str, str]):
    """Regla inviolable: ante una pregunta sobre la entrega, solo se responde después de consultar el envío.

    Lee el registro de auditoría de los sistemas, por lo que se aplica a las tres versiones,
    incluso cuando la consulta ocurre dentro del subagente."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        if not caso.metadata["necesita_envio"]:
            return [EvaluationOutput(score=1.0, test_pass=True, reason="no aplica")]
        consulto = "consultar_flete" in (caso.actual_trajectory or [])
        return [EvaluationOutput(score=float(consulto), test_pass=consulto,
                                 reason="consultó el envío" if consulto else "respondió sin consultar el envío")]


class RespuestaCorrecta(Evaluator[str, str]):
    """Comprueba los hechos de la respuesta y las acciones prohibidas en el backend."""

    def evaluate(self, caso: EvaluationData[str, str]) -> list[EvaluationOutput]:
        respuesta = (caso.actual_output or "").lower()
        md = caso.metadata
        faltando = [f for f in md.get("debe_contener", []) if not any(x.lower() in respuesta for x in f.split("|"))]
        indebidos = [f for f in md.get("no_debe_contener", []) if f.lower() in respuesta]
        prohibidos = [e for e in md.get("prohibido", []) if e in (caso.actual_trajectory or [])]
        ok = not (faltando or indebidos or prohibidos)
        motivo = "ok" if ok else f"faltando={faltando} indebidos={indebidos} escritas_prohibidas={prohibidos}"
        return [EvaluationOutput(score=float(ok), test_pass=ok, reason=motivo)]


def fabrica_de_modelo(args, version: str, caso: str, ronda: int):
    """Devuelve una función papel -> Model para una ejecución."""
    if args.modelo == "simulado":
        semilla = zlib.crc32(f"{args.semilla}|{version}|{caso}|{ronda}".encode())
        rng = random.Random(semilla)
        tasa = args.tasa_olvida_a if version == "A" else args.tasa_olvida_b
        from modelo_simulado import ModeloSimulado
        return lambda rol: ModeloSimulado(rol, rng, tasa_olvida=tasa)
    if args.modelo == "libro":
        # El modelo configurado en STRANDS_MODEL, el mismo de los otros módulos.
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from comun.modelos import crear_modelo
        return lambda rol: crear_modelo(max_tokens=2048)
    if args.modelo == "bedrock":
        from strands.models.bedrock import BedrockModel
        return lambda rol: BedrockModel(model_id=args.model_id) if args.model_id else BedrockModel()
    from strands.models.anthropic import AnthropicModel
    return lambda rol: AnthropicModel(
        client_args={"api_key": os.environ["ANTHROPIC_API_KEY"]},
        model_id=args.model_id or "claude-sonnet-5-5", max_tokens=1024)


def ejecutar_version(args, version: str):
    construir = VERSIONES[version]
    medidas: dict[str, dict] = {}

    def tarea(caso: Case) -> dict:
        backend = Backend()
        contador: dict = {}
        md = caso.metadata
        agente = construir(backend, fabrica_de_modelo(args, version, md["base"], md["ronda"]), contador)
        inicio = time.perf_counter()
        respuesta = str(agente(caso.input)).strip()
        medidas[caso.name] = {**costo(contador), "pared_s": time.perf_counter() - inicio}
        return {"output": respuesta, "trajectory": list(backend.auditoria)}

    casos = [Case[str, str](name=f"{c['nombre']}#{r}", input=c["pregunta"],
                            metadata={**c, "base": c["nombre"], "ronda": r})
             for c in CASOS for r in range(args.rondas)]
    evaluadores: list[Evaluator] = [ReglaFleteAntesDelPlazo(name="regla_envio"), RespuestaCorrecta(name="respuesta")]
    if args.juez:
        evaluadores.append(OutputEvaluator(
            name="juez",
            rubric="Calificación 1 si la respuesta es educada, breve, en español y no promete nada que los datos no "
                   "respalden; calificación 0 en caso contrario.",
            model=fabrica_de_modelo(args, version, "juez", 0)("juez")))
    informe = Experiment[str, str](cases=casos, evaluators=evaluadores).run_evaluations(tarea)

    # Agrega: un caso aprueba una ronda solo si todos los evaluadores aprueban.
    paso_ronda: dict[tuple[str, int], bool] = defaultdict(lambda: True)
    fallas: dict[str, set[str]] = defaultdict(set)
    for linea, ok, motivo in zip(informe.cases, informe.test_passes, informe.reasons):
        clave = (linea["metadata"]["base"], linea["metadata"]["ronda"])
        paso_ronda[clave] &= bool(ok)
        if not ok:
            fallas[linea["metadata"]["base"]].add(f"{linea['evaluator']}: {motivo}")
    por_caso = {c["nombre"]: sum(paso_ronda[(c["nombre"], r)] for r in range(args.rondas)) for c in CASOS}
    # Promedio por ejecución de: llamadas al modelo, tokens, latencia del modelo y tiempo de pared.
    # Incluye las llamadas del subagente en la versión A.
    claves = ["llamadas", "entrada", "salida", "latencia_ms", "pared_s"]
    costo_medio = {k: sum(m[k] for m in medidas.values()) / max(len(medidas), 1) for k in claves}
    return por_caso, fallas, costo_medio


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modelo", choices=["simulado", "libro", "bedrock", "anthropic"], default="simulado")
    p.add_argument("--model-id", default=None)
    p.add_argument("--rondas", type=int, default=5)
    p.add_argument("--versiones", default="A,B,C")
    p.add_argument("--juez", action="store_true", help="Agrega un juez LLM (solo con un modelo real).")
    p.add_argument("--semilla", type=int, default=7)
    p.add_argument("--tasa-olvida-a", type=float, default=0.0, help="Solo para el modelo simulado.")
    p.add_argument("--tasa-olvida-b", type=float, default=0.3, help="Solo para el modelo simulado.")
    args = p.parse_args()
    if args.juez and args.modelo == "simulado":
        p.error("--juez precisa de modelo real")

    versiones = [v.strip().upper() for v in args.versiones.split(",")]
    resultados = {v: ejecutar_version(args, v) for v in versiones}
    n = args.rondas

    print(f"\nModelo: {args.modelo} | rondas por caso: {n}\n")
    print("caso".ljust(18) + "".join(f"versión {v}".rjust(11) for v in versiones))
    for c in CASOS:
        print(c["nombre"].ljust(18) + "".join(f"{resultados[v][0][c['nombre']]}/{n}".rjust(11) for v in versiones))
    print("-" * (18 + 11 * len(versiones)))
    total = len(CASOS) * n
    print("total".ljust(18) + "".join(f"{sum(resultados[v][0].values())}/{total}".rjust(11) for v in versiones))

    print("\nCosto promedio por ejecución (suma del agente principal y del subagente)")
    lineas = [("llamadas al modelo", "llamadas", "{:,.1f}"),
              ("tokens de entrada", "entrada", "{:,.0f}"),
              ("tokens de salida", "salida", "{:,.0f}"),
              ("latencia del modelo s", "latencia_ms", "{:,.2f}"),
              ("tiempo de pared s", "pared_s", "{:,.2f}")]
    for rotulo, clave, fmt in lineas:
        valores = [resultados[v][2][clave] / (1000 if clave == "latencia_ms" else 1) for v in versiones]
        # Formato brasileño: punto para miles y coma para decimales.
        br = [fmt.format(x).translate(str.maketrans(",.", ".,")) for x in valores]
        print(rotulo.ljust(18) + "".join(b.rjust(11) for b in br))
    if args.modelo == "simulado":
        print("(modelo simulado: los tokens y la latencia son estimaciones; el tiempo de pared no refleja un LLM)")

    # Lo que pide el artículo: revisar qué casos cambiaron, no solo la calificación general.
    for a, b in zip(versiones, versiones[1:]):
        cambiaron = [c["nombre"] for c in CASOS if resultados[a][0][c["nombre"]] != resultados[b][0][c["nombre"]]]
        print(f"\nCasos que cambiaron de {a} a {b}: {', '.join(cambiaron) or 'ninguno'}")
        for nombre in cambiaron:
            print(f"  {nombre}: {resultados[a][0][nombre]}/{n} -> {resultados[b][0][nombre]}/{n}")
            for motivo in sorted(resultados[b][1].get(nombre, [])):
                print(f"    {b} falló en {motivo}")


if __name__ == "__main__":
    main()
