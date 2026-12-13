"""在终端中显示智能体循环的步骤：推理、工具调用和响应。"""

import json
import os
import sys
import time

if sys.platform == "win32":
    os.system("")  # 在 Windows 终端中启用 ANSI 颜色

GRAY, BOLD, END = "\033[90m", "\033[1m", "\033[0m"


class ShowSteps:
    """在推理、工具调用和响应到达时打印它们的回调。

    Strands 会在循环的每个事件中调用 callback_handler。这里关注的事件包括：
      reasoningText  推理片段（提供商返回的摘要）
      data           响应文本片段
      message        完整消息；助手的消息包含带有完整输入的 toolUse，
                     用户的消息包含 toolResult
    """

    def __init__(self, input_limit: int = 300, show_time: bool = False) -> None:
        self.input_limit = input_limit
        self.show_time = show_time  # 在工具和结果前加上从开始计算的秒数
        self.starting_point = time.monotonic()
        self.thinking = False
        self.message_closed = False  # 下一条响应从新行开始

    def _time(self) -> str:
        return f"[{time.monotonic() - self.starting_point:5.1f}s] " if self.show_time else ""

    def __call__(self, **event_record) -> None:
        if text := event_record.get("reasoningText"):
            if not self.thinking:
                print(f"\n{GRAY}[推理] ", end="")
                self.thinking = True
            print(text, end="", flush=True)
        elif text := event_record.get("data"):
            self._close_reasoning()
            if self.message_closed:
                print("\n")
                self.message_closed = False
            print(text, end="", flush=True)
        elif message := event_record.get("message"):
            self._close_reasoning()
            self.message_closed = True
            for block in message["content"]:
                if usage_mode := block.get("toolUse"):
                    user_input = json.dumps(usage_mode["input"], ensure_ascii=False)
                    if len(user_input) > self.input_limit:
                        user_input = user_input[: self.input_limit] + "…"
                    print(f"\n{self._time()}{BOLD}[工具] {usage_mode['name']}{END} {user_input}")
                elif returned_value := block.get("toolResult"):
                    print(f"{GRAY}{self._time()}[结果： {returned_value['status']}]{END}")

    def _close_reasoning(self) -> None:
        if self.thinking:
            print(END)
            self.thinking = False


def request_reasoning_summary(agent) -> None:
    """要求提供商返回推理摘要（如果默认不会返回）。

    Claude：harness 已经请求了该内容（thinking，display 为 "summarized"）。
    OpenAI（Responses API）：只有设置 reasoning.summary 后才会返回摘要。
    Gemini：只有设置 thinking_config.include_thoughts 后才会返回思考内容。
    update_config 会完整替换 params，因此需要复制其中已有的内容。
    """
    name = type(agent.model).__name__
    params = dict(agent.model.get_config().get("params") or {})
    if name == "OpenAIResponsesModel":
        params["reasoning"] = {**params.get("reasoning", {}), "summary": "auto"}
    elif name == "GeminiModel":
        params["thinking_config"] = {**params.get("thinking_config", {}), "include_thoughts": True}
    else:
        return
    agent.model.update_config(params=params)
