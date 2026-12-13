"""Displays the agent loop steps in the terminal: reasoning, tool calls, and response."""

import json
import os
import sys
import time

if sys.platform == "win32":
    os.system("")  # enables ANSI colors in the Windows terminal

GRAY, BOLD, END = "\033[90m", "\033[1m", "\033[0m"


class ShowSteps:
    """Callback that prints the reasoning, tool calls, and response as they arrive.

    Strands calls the callback_handler on every loop event. The ones relevant here:
      reasoningText  reasoning excerpt (the summary returned by the provider)
      data           response text excerpt
      message        complete message; the assistant's contains toolUse with the full input,
                     and the user's contains toolResult
    """

    def __init__(self, input_limit: int = 300, show_time: bool = False) -> None:
        self.input_limit = input_limit
        self.show_time = show_time  # prefixes tools and results with the seconds since the start
        self.starting_point = time.monotonic()
        self.thinking = False
        self.message_closed = False  # the next response starts on a new line

    def _time(self) -> str:
        return f"[{time.monotonic() - self.starting_point:5.1f}s] " if self.show_time else ""

    def __call__(self, **event_record) -> None:
        if text := event_record.get("reasoningText"):
            if not self.thinking:
                print(f"\n{GRAY}[reasoning] ", end="")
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
                    print(f"\n{self._time()}{BOLD}[tool] {usage_mode['name']}{END} {user_input}")
                elif returned_value := block.get("toolResult"):
                    print(f"{GRAY}{self._time()}[result: {returned_value['status']}]{END}")

    def _close_reasoning(self) -> None:
        if self.thinking:
            print(END)
            self.thinking = False


def request_reasoning_summary(agent) -> None:
    """Asks the provider to return the reasoning summary when it is not provided by default.

    Claude: the harness already requests it (thinking with display "summarized").
    OpenAI (Responses API): the summary only comes with reasoning.summary.
    Gemini: thoughts only come with thinking_config.include_thoughts.
    update_config replaces params entirely, so the copy includes what was already there.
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
