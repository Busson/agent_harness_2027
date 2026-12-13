"""用于在没有凭据的情况下运行示例的模拟模型。

注意：这不是 LLM，而是一套手写策略，使用固定种子进行抽样，模拟支持智能体的决策，并复现文章中描述的故障模式：吸收专家之后，智能体有时会根据订单查询回答配送问题，而不会经过运费来源。用于端到端练习 harness 和 evals。
它生成的数字取决于你传入的概率，而不是真实模型。要进行真正的测量，请使用 --model bedrock 或 --model anthropic 运行。

token 和延迟也是估算值，而不是测量值：
- 输入 token = 系统提示词字符数 + 工具字符数 + 历史记录字符数 / 4
- 输出 token = 响应字符数（文本或工具调用）/ 4
- 每次调用的延迟 = BASE_LATENCY_MS + 输入 token * MS_PER_INPUT_TOKEN
  + 输出 token * MS_PER_OUTPUT_TOKEN
模型会在 "metadata" 事件中返回这些数字，就像真实提供商一样，因此 Strands 会将它们累加到 event_loop_metrics 中。
"""

from __future__ import annotations

import json
import random
import re
import uuid
from collections.abc import AsyncGenerator
from typing import Any

from strands.models import Model

# 延迟估算参数（数量级估算，而非测量值）。
BASE_LATENCY_MS = 500        # 每次调用直到第一个 token 的时间
MS_PER_INPUT_TOKEN = 0.05   # 上下文读取
MS_PER_OUTPUT_TOKEN = 20       # 生成速度，约为每秒 50 个 token

_DELIVERY_WORDS = ("arrives", "delivery", "deadline", "late", "freight")


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _text(content: list[dict]) -> str:
    return " ".join(b["text"] for b in content if "text" in b)


class SimulatedModel(Model):
    def __init__(self, role: str, rng: random.Random, forget_rate: float = 0.0):
        """role: "support" 或 "specialist"。forget_rate：在智能体唯一的决策点跳过运费步骤的概率。"""
        self.role = role
        self.rng = rng
        self.forget_rate = forget_rate
        self._decision: bool | None = None  # 每次调用只抽样一次

    # strands.models.Model 的必需接口
    def update_config(self, **model_config: Any) -> None:
        pass

    def get_config(self) -> Any:
        return {"role": self.role}

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        raise NotImplementedError("模拟模型不生成结构化输出。")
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

    # 策略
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
            return ("text", f"订单 {pid} 的状态为 {order.get('status')}。"
                            f"商品：{', '.join(order.get('items', []))}。付款：{order.get('payment')}。")

        # 版本 A：编排器决定是否将请求转交给专家。
        if "shipping_specialist" in tools:
            if "shipping_specialist" in outcomes:
                return ("text", str(outcomes["shipping_specialist"]))
            if self._choose() or "delivery_forecast" not in order:
                return call("shipping_specialist", input=question)
            return ("text", f"订单 {pid} 预计于 {order['delivery_forecast']} 配送。")

        # 版本 B 和 C：单一循环。决策点是加载 skill。
        if intent == "reschedule":
            return self._shipping_path(intent, pid, calendar_date, outcomes, call)
        if "skills" not in outcomes and self._choose():
            return call("skills", skill_name="delivery-and-shipping")
        if "skills" not in outcomes and "delivery_forecast" in order:
            # 文章中的错误：根据订单查询回答，而没有经过运费来源。
            return ("text", f"订单 {pid} 预计于 {order['delivery_forecast']} 配送。")
        return self._shipping_path(intent, pid, calendar_date, outcomes, call, order)

    def _choose(self) -> bool:
        """True = 遵循流程。每次调用只抽样一次。"""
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
                return ("text", f"无法为订单 {pid} 重新安排配送：{r['reason']}")
            return ("text", f"好了，订单 {pid} 的配送已重新安排至 {r['new_date']}。")
        if "consult_freight" not in outcomes:
            return call("consult_freight", order_id=pid)
        f = outcomes["consult_freight"]
        text = (f"根据 {f['carrier']} 的信息，订单 {pid} 将于 {f['current_deadline']} 送达 "
                 f"（{f['situation']}）。运费为 {f['shipping_cost']}。")
        if order and order.get("delivery_forecast") not in (None, f["current_deadline"]):
            text = f"是的，发生了延迟：原预计日期为 {order['delivery_forecast']}。 " + text
        return ("text", text)
