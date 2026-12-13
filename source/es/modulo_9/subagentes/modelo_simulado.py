"""Modelo simulado para ejecutar el ejemplo sin credenciales.

ATENCIÓN: esto NO es un LLM. Es una política escrita a mano, con sorteo de
semilla fija, que imita las decisiones de un agente de soporte y reproduce el modo
de falla descrito en el artículo: después de absorber al especialista, el agente a
veces responde sobre la entrega a partir de la consulta del pedido, sin pasar por
la fuente de flete. Sirve para ejercitar el harness y los evals de extremo a extremo.
Los números que produce dependen de las tasas que pases, no de un modelo
real. Para medir de verdad, ejecútalo con --modelo bedrock o --modelo anthropic.

Los tokens y la latencia también se estiman, no se miden:
- tokens de entrada = caracteres del prompt de sistema + herramientas + historial / 4
- tokens de salida = caracteres de la respuesta (texto o llamada a herramienta) / 4
- latencia por llamada = LATENCIA_BASE_MS + tokens de entrada * MS_POR_TOKEN_ENTRADA
  + tokens de salida * MS_POR_TOKEN_SALIDA
El modelo devuelve estos números en el evento "metadata", del mismo modo que un
proveedor real, por lo que Strands los suma en event_loop_metrics.
"""

from __future__ import annotations

import json
import random
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from strands.models import Model

# Parámetros de la estimación de latencia (orden de magnitud, no medidos).
LATENCIA_BASE_MS = 500        # tiempo hasta el primer token de cada llamada
MS_POR_TOKEN_ENTRADA = 0.05   # lectura del contexto
MS_POR_TOKEN_SALIDA = 20       # generación, cerca de 50 tokens por segundo

_PALABRAS_ENTREGA = ("llega", "entrega", "plazo", "atras", "flete")


def _tokens(texto: str) -> int:
    return max(1, len(texto) // 4)


def _texto(contenido: list[dict]) -> str:
    return " ".join(b["text"] for b in contenido if "text" in b)


class ModeloSimulado(Model):
    def __init__(self, rol: str, rng: random.Random, tasa_olvida: float = 0.0):
        """rol: "soporte" o "especialista". tasa_olvida: probabilidad de saltarse el
        paso del envío en el único punto de decisión del agente."""
        self.rol = rol
        self.rng = rng
        self.tasa_olvida = tasa_olvida
        self._decision: bool | None = None  # sorteada una vez por invocación

    # Interfaz obligatoria de strands.models.Model
    def update_config(self, **model_config: Any) -> None:
        pass

    def get_config(self) -> Any:
        return {"rol": self.rol}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        raise NotImplementedError("El modelo simulado no genera salida estructurada.")
        yield  # pragma: no cover

    async def stream(self, messages, tool_specs=None, system_prompt=None, *, tool_choice=None,
                     **kwargs: Any) -> AsyncGenerator[Any, None]:
        decision = self._decidir(messages, {s["name"] for s in (tool_specs or [])})
        contexto = (system_prompt or "") + json.dumps(tool_specs or [], ensure_ascii=False) \
            + json.dumps(messages, ensure_ascii=False, default=str)
        salida = json.dumps(decision[1:], ensure_ascii=False) if decision[0] == "tool" else decision[1]
        entrada, generados = _tokens(contexto), _tokens(salida)
        latencia = LATENCIA_BASE_MS + entrada * MS_POR_TOKEN_ENTRADA + generados * MS_POR_TOKEN_SALIDA
        uso = {"inputTokens": entrada, "outputTokens": generados, "totalTokens": entrada + generados}
        metadata = {"metadata": {"usage": uso, "metrics": {"latencyMs": int(latencia)}}}
        yield {"messageStart": {"role": "assistant"}}
        if decision[0] == "tool":
            _, nombre, argumentos = decision
            yield {"contentBlockStart": {"start": {"toolUse": {"name": nombre, "toolUseId": f"t-{uuid.uuid4().hex[:8]}"}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(argumentos, ensure_ascii=False)}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
            yield metadata
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": decision[1]}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
            yield metadata

    # Política
    def _decidir(self, messages, herramientas: set[str]):
        inicio = max(i for i, m in enumerate(messages)
                     if m["role"] == "user" and any("text" in b for b in m["content"]))
        pregunta = _texto(messages[inicio]["content"])
        p = pregunta.lower()
        hallazgo = re.search(r"PED-\d+", pregunta)
        pid = hallazgo.group(0) if hallazgo else ""
        fecha = re.search(r"\d{2}/\d{2}", pregunta)

        nombres: dict[str, str] = {}
        resultados: dict[str, Any] = {}
        for m in messages[inicio:]:
            for b in m["content"]:
                if "toolUse" in b:
                    nombres[b["toolUse"]["toolUseId"]] = b["toolUse"]["name"]
                if "toolResult" in b:
                    nombre = nombres.get(b["toolResult"]["toolUseId"], "?")
                    txt = _texto(b["toolResult"]["content"])
                    try:
                        resultados[nombre] = json.loads(txt)
                    except json.JSONDecodeError:
                        resultados[nombre] = txt

        def llamar(nombre, **entrada):
            return ("tool", nombre, entrada)

        intencion = ("reagendar" if "reagend" in p
                    else "entrega" if any(k in p for k in _PALABRAS_ENTREGA) else "status")

        if self.rol == "especialista":
            return self._ruta_envio(intencion, pid, fecha, resultados, llamar)

        if "consultar_pedido" in herramientas and "consultar_pedido" not in resultados:
            return llamar("consultar_pedido", pedido_id=pid)
        pedido = resultados.get("consultar_pedido", {})

        if intencion == "status":
            return ("text", f"El pedido {pid} está {pedido.get('status')}. "
                            f"Artículos: {', '.join(pedido.get('item_list', []))}. Pago: {pedido.get('pago')}.")

        # Versión A: el orquestador decide si deriva al especialista.
        if "especialista_flete" in herramientas:
            if "especialista_flete" in resultados:
                return ("text", str(resultados["especialista_flete"]))
            if self._elegir() or "prevision_entrega" not in pedido:
                return llamar("especialista_flete", input=pregunta)
            return ("text", f"El pedido {pid} tiene una entrega prevista para {pedido['prevision_entrega']}.")

        # Versiones B y C: bucle único. El punto de decisión es cargar la skill.
        if intencion == "reagendar":
            return self._ruta_envio(intencion, pid, fecha, resultados, llamar)
        if "skills" not in resultados and self._elegir():
            return llamar("skills", skill_name="entrega-y-flete")
        if "skills" not in resultados and "prevision_entrega" in pedido:
            # El error del artículo: responde a partir de la consulta del pedido, sin la fuente de flete.
            return ("text", f"El pedido {pid} tiene una entrega prevista para {pedido['prevision_entrega']}.")
        return self._ruta_envio(intencion, pid, fecha, resultados, llamar, pedido)

    def _elegir(self) -> bool:
        """True = sigue el procedimiento. Se sortea una vez por invocación."""
        if self._decision is None:
            self._decision = self.rng.random() >= self.tasa_olvida
        return self._decision

    @staticmethod
    def _ruta_envio(intencion, pid, fecha, resultados, llamar, pedido=None):
        if intencion == "reagendar":
            if "reagendar_entrega" not in resultados:
                return llamar("reagendar_entrega", pedido_id=pid, nueva_fecha=fecha.group(0) if fecha else "")
            r = resultados["reagendar_entrega"]
            if r.get("rechazado"):
                return ("text", f"No pude reprogramar el {pid}: {r['motivo']}")
            return ("text", f"Listo, la entrega del {pid} se reprogramó para {r['nueva_fecha']}.")
        if "consultar_flete" not in resultados:
            return llamar("consultar_flete", pedido_id=pid)
        f = resultados["consultar_flete"]
        texto = (f"Según la {f['transportadora']}, el pedido {pid} llega en {f['plazo_actual']} "
                 f"({f['situacion']}). El flete fue de {f['costo_envio']}.")
        if pedido and pedido.get("prevision_entrega") not in (None, f["plazo_actual"]):
            texto = f"Sí, hubo un retraso: la previsión era {pedido['prevision_entrega']}. " + texto
        return ("text", texto)
