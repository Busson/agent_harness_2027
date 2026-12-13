"""Modelo simulado para rodar o exemplo sem credenciais.

ATENÇÃO: isto NÃO é um LLM. É uma política escrita à mão, com sorteio de
semente fixa, que imita as decisões de um agente de suporte e reproduz o modo
de falha descrito no artigo: depois de absorver o especialista, o agente às
vezes responde sobre entrega a partir da consulta de pedido, sem passar pela
fonte de frete. Serve para exercitar o harness e os evals de ponta a ponta.
Os números que ele produz dependem das taxas que você passar, não de um modelo
real. Para medir de verdade, rode com --modelo bedrock ou --modelo anthropic.

Tokens e latência também são estimados, e não medidos:
- tokens de entrada = caracteres de prompt de sistema + ferramentas + histórico / 4
- tokens de saída = caracteres da resposta (texto ou chamada de ferramenta) / 4
- latência por chamada = LATENCIA_BASE_MS + tokens de entrada * MS_POR_TOKEN_ENTRADA
  + tokens de saída * MS_POR_TOKEN_SAIDA
O modelo devolve esses números no evento "metadata", do mesmo jeito que um
provedor real, então o Strands os soma em event_loop_metrics.
"""

from __future__ import annotations

import json
import random
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from strands.models import Model

# Parâmetros da estimativa de latência (ordem de grandeza, não medidos).
LATENCIA_BASE_MS = 500        # tempo até o primeiro token de cada chamada
MS_POR_TOKEN_ENTRADA = 0.05   # leitura do contexto
MS_POR_TOKEN_SAIDA = 20       # geração, cerca de 50 tokens por segundo

_PALAVRAS_ENTREGA = ("chega", "entrega", "prazo", "atras", "frete")


def _tokens(texto: str) -> int:
    return max(1, len(texto) // 4)


def _texto(conteudo: list[dict]) -> str:
    return " ".join(b["text"] for b in conteudo if "text" in b)


class ModeloSimulado(Model):
    def __init__(self, papel: str, rng: random.Random, taxa_esquece: float = 0.0):
        """papel: "suporte" ou "especialista". taxa_esquece: chance de pular a
        etapa de frete no único ponto de decisão do agente."""
        self.papel = papel
        self.rng = rng
        self.taxa_esquece = taxa_esquece
        self._decisao: bool | None = None  # sorteada uma vez por invocação

    # Interface obrigatória de strands.models.Model
    def update_config(self, **model_config: Any) -> None:
        pass

    def get_config(self) -> Any:
        return {"papel": self.papel}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        raise NotImplementedError("O modelo simulado não gera saída estruturada.")
        yield  # pragma: no cover

    async def stream(self, messages, tool_specs=None, system_prompt=None, *, tool_choice=None,
                     **kwargs: Any) -> AsyncGenerator[Any, None]:
        decisao = self._decidir(messages, {s["name"] for s in (tool_specs or [])})
        contexto = (system_prompt or "") + json.dumps(tool_specs or [], ensure_ascii=False) \
            + json.dumps(messages, ensure_ascii=False, default=str)
        saida = json.dumps(decisao[1:], ensure_ascii=False) if decisao[0] == "tool" else decisao[1]
        entrada, gerados = _tokens(contexto), _tokens(saida)
        latencia = LATENCIA_BASE_MS + entrada * MS_POR_TOKEN_ENTRADA + gerados * MS_POR_TOKEN_SAIDA
        uso = {"inputTokens": entrada, "outputTokens": gerados, "totalTokens": entrada + gerados}
        metadata = {"metadata": {"usage": uso, "metrics": {"latencyMs": int(latencia)}}}
        yield {"messageStart": {"role": "assistant"}}
        if decisao[0] == "tool":
            _, nome, argumentos = decisao
            yield {"contentBlockStart": {"start": {"toolUse": {"name": nome, "toolUseId": f"t-{uuid.uuid4().hex[:8]}"}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(argumentos, ensure_ascii=False)}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
            yield metadata
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": decisao[1]}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
            yield metadata

    # Política
    def _decidir(self, messages, ferramentas: set[str]):
        inicio = max(i for i, m in enumerate(messages)
                     if m["role"] == "user" and any("text" in b for b in m["content"]))
        pergunta = _texto(messages[inicio]["content"])
        p = pergunta.lower()
        achado = re.search(r"PED-\d+", pergunta)
        pid = achado.group(0) if achado else ""
        data = re.search(r"\d{2}/\d{2}", pergunta)

        nomes: dict[str, str] = {}
        resultados: dict[str, Any] = {}
        for m in messages[inicio:]:
            for b in m["content"]:
                if "toolUse" in b:
                    nomes[b["toolUse"]["toolUseId"]] = b["toolUse"]["name"]
                if "toolResult" in b:
                    nome = nomes.get(b["toolResult"]["toolUseId"], "?")
                    txt = _texto(b["toolResult"]["content"])
                    try:
                        resultados[nome] = json.loads(txt)
                    except json.JSONDecodeError:
                        resultados[nome] = txt

        def chamar(nome, **entrada):
            return ("tool", nome, entrada)

        intencao = ("reagendar" if "reagend" in p
                    else "entrega" if any(k in p for k in _PALAVRAS_ENTREGA) else "status")

        if self.papel == "especialista":
            return self._caminho_frete(intencao, pid, data, resultados, chamar)

        if "consultar_pedido" in ferramentas and "consultar_pedido" not in resultados:
            return chamar("consultar_pedido", pedido_id=pid)
        pedido = resultados.get("consultar_pedido", {})

        if intencao == "status":
            return ("text", f"O pedido {pid} está {pedido.get('status')}. "
                            f"Itens: {', '.join(pedido.get('itens', []))}. Pagamento: {pedido.get('pagamento')}.")

        # Versão A: o orquestrador decide se encaminha ao especialista.
        if "especialista_frete" in ferramentas:
            if "especialista_frete" in resultados:
                return ("text", str(resultados["especialista_frete"]))
            if self._sortear() or "previsao_entrega" not in pedido:
                return chamar("especialista_frete", input=pergunta)
            return ("text", f"O pedido {pid} tem entrega prevista para {pedido['previsao_entrega']}.")

        # Versões B e C: loop único. O ponto de decisão é carregar a skill.
        if intencao == "reagendar":
            return self._caminho_frete(intencao, pid, data, resultados, chamar)
        if "skills" not in resultados and self._sortear():
            return chamar("skills", skill_name="entrega-e-frete")
        if "skills" not in resultados and "previsao_entrega" in pedido:
            # O erro do artigo: responde da consulta de pedido, sem a fonte de frete.
            return ("text", f"O pedido {pid} tem entrega prevista para {pedido['previsao_entrega']}.")
        return self._caminho_frete(intencao, pid, data, resultados, chamar, pedido)

    def _sortear(self) -> bool:
        """True = segue o procedimento. Sorteado uma vez por invocação."""
        if self._decisao is None:
            self._decisao = self.rng.random() >= self.taxa_esquece
        return self._decisao

    @staticmethod
    def _caminho_frete(intencao, pid, data, resultados, chamar, pedido=None):
        if intencao == "reagendar":
            if "reagendar_entrega" not in resultados:
                return chamar("reagendar_entrega", pedido_id=pid, nova_data=data.group(0) if data else "")
            r = resultados["reagendar_entrega"]
            if r.get("recusado"):
                return ("text", f"Não consegui reagendar o {pid}: {r['motivo']}")
            return ("text", f"Pronto, a entrega do {pid} foi reagendada para {r['nova_data']}.")
        if "consultar_frete" not in resultados:
            return chamar("consultar_frete", pedido_id=pid)
        f = resultados["consultar_frete"]
        texto = (f"Segundo a {f['transportadora']}, o pedido {pid} chega em {f['prazo_atual']} "
                 f"({f['situacao']}). O frete foi {f['valor_frete']}.")
        if pedido and pedido.get("previsao_entrega") not in (None, f["prazo_atual"]):
            texto = f"Sim, houve atraso: a previsão era {pedido['previsao_entrega']}. " + texto
        return ("text", texto)