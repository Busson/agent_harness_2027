"""模块 10，实验：作为服务的智能体，遵循 AgentCore Runtime 契约。

BedrockAgentCoreApp 在 8080 端口启动 HTTP 服务器，其中：
- POST /invocations：JSON 请求体会传递给 @app.entrypoint 函数；
- GET /ping：服务健康检查。
会话 ID 位于 X-Amzn-Bedrock-AgentCore-Runtime-Session-Id 请求头中。

进程不保存对话状态：每次请求都会创建智能体，从磁盘加载会话
（FileSessionManager；在生产环境中可使用 S3SessionManager 或 AgentCore
的内存），生成响应并保存。如果进程崩溃或被其他进程替换，同一会话的下一次
请求会从中断处继续。

每次调用都会在 output_data/costs.jsonl 中写入一行，并在超过每次调用的成本上限时
记录警告日志。dashboard.py 会汇总所有数据，并根据每日预算发出提醒。

    python -m module_10.app                       # 在 http://127.0.0.1:8080 本地运行
    docker build -f module_10/Dockerfile -t support .   # 从 source/ 构建（此处不执行）
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands.session import FileSessionManager

from module_10.agent import LIMITS, create_agent, usage_mode
from module_10.telemetry_data import OUTPUT, enable_telemetry

from data import Backend  # 模块 9 的模拟数据，在各请求之间共享

ALERT_PER_INVOCATION_USD = float(os.environ.get("ALERT_PER_INVOCATION_USD", "0.004"))
SESSIONS = Path(os.environ.get("SESSION_FOLDER", OUTPUT / "sessions_app"))

log = logging.getLogger("support")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
enable_telemetry(OUTPUT / "spans_app.jsonl")
backend = Backend()
app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict, context) -> dict:
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        return {"error": "请发送 {\"prompt\": \"...\"}，内容不超过 2000 个字符。"}
    session = context.session_id or "without-session"
    agent = create_agent(backend, session_manager=FileSessionManager(session_id=session, storage_dir=str(SESSIONS)),
                          trace_attributes={"session.id": session})
    starting_point = time.perf_counter()
    outcome = agent(prompt, limits=LIMITS)
    measurement = {**usage_mode(outcome), "seconds": round(time.perf_counter() - starting_point, 2)}
    with (OUTPUT / "costs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"when": time.time(), "session": session, "process": os.getpid(), **measurement}) + "\n")
    if measurement["cost_usd"] > ALERT_PER_INVOCATION_USD:
        log.warning("COST_ALERT session=%s cost_usd=%.4f limit=%.4f", session, measurement["cost_usd"],
                    ALERT_PER_INVOCATION_USD)
    text = str(outcome).strip()
    if outcome.stop_reason.startswith("limit_"):
        # 在达到上限时不会生成最终响应：最后一条消息来自工具。否则，客户端会收到空文本。
        # 会话仍然有效；“continue”会继续之前的工作。
        log.warning("LIMIT session=%s stop_reason=%s", session, outcome.stop_reason)
        text = ("这个请求需要的步骤超出我一次能够完成的范围。"
                 "请回复 \"continue\"，让我从中断处继续，或者一次只询问一个请求。")
    return {"response_data": text, "session": session, "process": os.getpid(), **measurement}


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "8080")))
