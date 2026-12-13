"""模块 10，实验：与 app.py 对话，并在对话中途更换进程。

1. 启动 app.py 并等待 /ping；
2. 会话 "client-marina" 中的第 1 轮；
3. 停止服务器并启动另一个进程；
4. 同一会话中的第 2 轮，依赖第 1 轮（“它的运费呢？”）；
5. 在没有第 1 轮的新会话中提出相同的问题；
6. 提出一个超出请求轮数限制的问题，然后发送“继续”。

    python -m module_10.client
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8080"
SESSION_HEADER = "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id"


def launch() -> subprocess.Popen:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONWARNINGS": "ignore"}
    host_server = subprocess.Popen([sys.executable, "-m", "module_10.app"], cwd=HERE.parent, env=env,
                                stdout=open(HERE / "output_data" / "host_server.log", "a", encoding="utf-8"),
                                stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{URL}/ping", timeout=1) as r:
                print(f"服务器已启动（进程 {host_server.pid}）：/ping -> {json.loads(r.read())}")
                return host_server
        except OSError:
            time.sleep(0.5)
    host_server.kill()
    sys.exit("服务器未响应 /ping")


def ask(session: str, prompt: str) -> dict:
    order = urllib.request.Request(f"{URL}/invocations", data=json.dumps({"prompt": prompt}).encode(),
                                    headers={"Content-Type": "application/json", SESSION_HEADER: session})
    with urllib.request.urlopen(order, timeout=180) as r:
        response_data = json.loads(r.read())
    print(f"\n[{session}] > {prompt}\n  {response_data.get('response_data', response_data)[:220]}")
    print(f"  进程={response_data.get('process')} 调用次数={response_data.get('calls')} "
          f"输入={response_data.get('input_tokens')} 输出={response_data.get('output_tokens')} "
          f"成本=US$ {response_data.get('cost_usd')} {response_data.get('seconds')} 秒 stop={response_data.get('stop_reason')}")
    return response_data


if __name__ == "__main__":
    import shutil
    (HERE / "output_data").mkdir(exist_ok=True)
    shutil.rmtree(HERE / "output_data" / "sessions_app", ignore_errors=True)
    host_server = launch()
    try:
        ask("client-marina", "我的订单 ORDER-1002 什么时候送达？")
        host_server.kill()
        host_server.wait()
        print(f"\n服务器 {host_server.pid} 已停止")
        host_server = launch()
        ask("client-marina", "我为它支付了多少运费？")
        ask("new-client", "我为它支付了多少运费？")
        ask("client-rafael", "请分别告知以下每个订单的送达期限、状态、运费，以及是否可以改约到 22/12：ORDER-1001、ORDER-1002、ORDER-1003 和 ORDER-1004。请一次查询一个订单。")
        ask("client-rafael", "继续")
    finally:
        host_server.kill()
