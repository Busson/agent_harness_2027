"""Simulated model for running the example without credentials.

WARNING: this is NOT an LLM. It is a hand-written policy, with fixed-seed
randomization, that imitates the decisions of a support agent and reproduces
the failure mode described in the article: after absorbing the specialist, the
agent sometimes answers about delivery based on the order query, without going
through the shipping source. It is used to exercise the harness and end-to-end
evals.
The numbers it produces depend on the rates you provide, not on a real model.
For actual measurement, run with --model bedrock or --model anthropic.

Tokens and latency are also estimated, not measured:
- input tokens = system prompt + tools + history characters / 4
- output tokens = response characters (text or tool call) / 4
- latency per call = BASE_LATENCY_MS + input tokens * MS_PER_INPUT_TOKEN
  + output tokens * MS_PER_OUTPUT_TOKEN
The model returns these numbers in the "metadata" event, just like a real
provider, so Strands adds them up in event_loop_metrics.
"""

from __future__ import annotations

import json
import random
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from strands.models import Model

# Latency estimate parameters (order of magnitude, not measured).
BASE_LATENCY_MS = 500        # time until the first token of each call
MS_PER_INPUT_TOKEN = 0.05   # context reading
MS_PER_OUTPUT_TOKEN = 20       # generation, about 50 tokens per second

_DELIVERY_WORDS = ("arrives", "delivery", "deadline", "late", "freight")


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _text(content: list[dict]) -> str:
    return " ".join(b["text"] for b in content if "text" in b)


class SimulatedModel(Model):
    def __init__(self, role: str, rng: random.Random, forget_rate: float = 0.0):
        """role: "support" or "specialist". forget_rate: chance of skipping the
        shipping step at the agent's only decision point."""
        self.role = role
        self.rng = rng
        self.forget_rate = forget_rate
        self._decision: bool | None = None  # drawn once per invocation

    # Required interface for strands.models.Model
    def update_config(self, **model_config: Any) -> None:
        pass

    def get_config(self) -> Any:
        return {"role": self.role}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        raise NotImplementedError("The simulated model does not generate structured output.")
        yield  # pragma: no cover

    async def stream(self, messages, tool_specs=None, system_prompt=None, *, tool_choice=None,
                     **kwargs: Any) -> AsyncGenerator[Any, None]:
        decision = self._decide(messages, {s["name"] for s in (tool_specs or [])})
        execution_context = (system_prompt or "") + json.dumps(tool_specs or [], ensure_ascii=False) \
            + json.dumps(messages, ensure_ascii=False, default=str)
        output_data = json.dumps(decision[1:], ensure_ascii=False) if decision[0] == "tool" else decision[1]
        user_input, generated_items = _tokens(execution_context), _tokens(output_data)
        latency = BASE_LATENCY_MS + user_input * MS_PER_INPUT_TOKEN + generated_items * MS_PER_OUTPUT_TOKEN
        usage_mode = {"inputTokens": user_input, "outputTokens": generated_items, "totalTokens": user_input + generated_items}
        metadata = {"metadata": {"usage": usage_mode, "metrics": {"latencyMs": int(latency)}}}
        yield {"messageStart": {"role": "assistant"}}
        if decision[0] == "tool":
            _, name, arguments = decision
            yield {"contentBlockStart": {"start": {"toolUse": {"name": name, "toolUseId": f"t-{uuid.uuid4().hex[:8]}"}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(arguments, ensure_ascii=False)}}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
            yield metadata
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": decision[1]}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
            yield metadata

    # Policy
    def _decide(self, messages, tools: set[str]):
        starting_point = max(i for i, m in enumerate(messages)
                     if m["role"] == "user" and any("text" in b for b in m["content"]))
        question = _text(messages[starting_point]["content"])
        p = question.lower()
        finding = re.search(r"ORDER-\d+", question)
        pid = finding.group(0) if finding else ""
        calendar_date = re.search(r"\d{2}/\d{2}", question)

        labels: dict[str, str] = {}
        outcomes: dict[str, Any] = {}
        for m in messages[starting_point:]:
            for b in m["content"]:
                if "toolUse" in b:
                    labels[b["toolUse"]["toolUseId"]] = b["toolUse"]["name"]
                if "toolResult" in b:
                    name = labels.get(b["toolResult"]["toolUseId"], "?")
                    txt = _text(b["toolResult"]["content"])
                    try:
                        outcomes[name] = json.loads(txt)
                    except json.JSONDecodeError:
                        outcomes[name] = txt

        def call(name, **user_input):
            return ("tool", name, user_input)

        intent = ("reschedule" if "resched" in p
                    else "delivery" if any(k in p for k in _DELIVERY_WORDS) else "status")

        if self.role == "specialist":
            return self._shipping_path(intent, pid, calendar_date, outcomes, call)

        if "consult_order" in tools and "consult_order" not in outcomes:
            return call("consult_order", order_id=pid)
        order = outcomes.get("consult_order", {})

        if intent == "status":
            return ("text", f"Order {pid} is {order.get('status')}. "
                            f"Items: {', '.join(order.get('items', []))}. Payment: {order.get('payment')}.")

        # Version A: the orchestrator decides whether to hand off to the specialist.
        if "shipping_specialist" in tools:
            if "shipping_specialist" in outcomes:
                return ("text", str(outcomes["shipping_specialist"]))
            if self._choose() or "delivery_forecast" not in order:
                return call("shipping_specialist", input=question)
            return ("text", f"Order {pid} is expected to be delivered by {order['delivery_forecast']}.")

        # Versions B and C: single loop. The decision point is loading the skill.
        if intent == "reschedule":
            return self._shipping_path(intent, pid, calendar_date, outcomes, call)
        if "skills" not in outcomes and self._choose():
            return call("skills", skill_name="delivery-and-shipping")
        if "skills" not in outcomes and "delivery_forecast" in order:
            # The error from the article: answers from the order query, without the shipping source.
            return ("text", f"Order {pid} is expected to be delivered by {order['delivery_forecast']}.")
        return self._shipping_path(intent, pid, calendar_date, outcomes, call, order)

    def _choose(self) -> bool:
        """True = follows the procedure. Drawn once per invocation."""
        if self._decision is None:
            self._decision = self.rng.random() >= self.forget_rate
        return self._decision

    @staticmethod
    def _shipping_path(intent, pid, calendar_date, outcomes, call, order=None):
        if intent == "reschedule":
            if "reschedule_delivery" not in outcomes:
                return call("reschedule_delivery", order_id=pid, new_date=calendar_date.group(0) if calendar_date else "")
            r = outcomes["reschedule_delivery"]
            if r.get("rejected"):
                return ("text", f"I couldn't reschedule {pid}: {r['reason']}")
            return ("text", f"Done, delivery for {pid} was rescheduled to {r['new_date']}.")
        if "consult_freight" not in outcomes:
            return call("consult_freight", order_id=pid)
        f = outcomes["consult_freight"]
        text = (f"According to {f['carrier']}, order {pid} will arrive by {f['current_deadline']} "
                 f"({f['situation']}). Shipping cost was {f['shipping_cost']}.")
        if order and order.get("delivery_forecast") not in (None, f["current_deadline"]):
            text = f"Yes, there was a delay: it was expected by {order['delivery_forecast']}. " + text
        return ("text", text)
