"""模块 8，第 1 部分：不使用模型的 Strands Shell，用于了解它隔离了什么，以及没有隔离什么。

每一行都会在 strands_shell.Shell 中运行一个命令并显示输出。这里不会调用
模型：这是第 2 部分中智能体将使用的同一个 shell，只不过现在手动进行测试。

一个返回所接收请求头的本地 HTTP 服务器，充当内部 API。它无需依赖互联网即可展示两件事：
私有地址在加入 allowed_urls 之前会被阻止，而凭据会注入请求中，不会出现在 shell 的环境中。

用法：
    python -m module_8.direct_shell
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import strands_shell
from strands_shell import Bind, Cred, Limits

RECORDS = Path(__file__).resolve().parents[1] / "module_3" / "data"
TOKEN = "tok-demo-8f3a1c"  # 虚假的凭据，仅用于演示


class Eco(BaseHTTPRequestHandler):
    """返回请求头，就像一个用于测试的内部 API。"""

    def do_GET(self):
        message_body = json.dumps({"file_path": self.path, "authorization": self.headers.get("Authorization")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(message_body)

    def log_message(self, *_):
        pass


def show(shell: strands_shell.Shell, shell_command: str, note: str = "") -> None:
    output_data = shell.run(shell_command)
    text = (output_data.stdout + output_data.stderr).strip().replace("\n", " | ")
    print(f"  $ {shell_command}\n    状态={output_data.status}  {text[:220]}" + (f"\n    ({note})" if note else ""))


def main() -> None:
    host_server = ThreadingHTTPServer(("127.0.0.1", 0), Eco)
    threading.Thread(target=host_server.serve_forever, daemon=True).start()
    api = f"http://127.0.0.1:{host_server.server_port}/"

    print("1. shell 能看到什么：只有挂载的内容")
    shell = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="copy")])
    show(shell, "ls /; pwd")
    show(shell, "ls /workspace")
    show(shell, "cat /etc/passwd", "这里不存在主机的 /etc")
    show(shell, f"ls '{RECORDS}'", "主机上该目录的真实路径也不可见")
    show(shell, "env")
    show(shell, "python3 -c 'print(1)'", "没有解释器：只有 shell 命令")
    show(shell, "jq -c '[.orders[].status] | group_by(.) | map({(.[0]): length}) | add' /workspace/internal_base.json")

    print("\n2. 写入：copy 与 direct 只读模式")
    show(shell, "echo test > /workspace/new.txt && ls /workspace", "copy：写入副本，主机不会改变")
    print(f"    主机中：{sorted(p.name for p in RECORDS.iterdir())}")
    read_only = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="direct", readonly=True)])
    show(read_only, "echo test > /workspace/new.txt", "direct + readonly：拒绝")
    show(read_only, "rm /workspace/internal_base.json")

    print("\n3. 网络：默认会阻止私有地址，但不会阻止互联网")
    show(shell, f"curl -s {api}status", "127.0.0.1 上的内部 API：已阻止")
    show(shell, "curl -s http://169.254.169.254/latest/meta-data/", "云元数据：已阻止")
    show(shell, "curl -s -o /dev/null -w '%{http_code}' https://example.com/", "公共互联网：已放行")
    restricted = strands_shell.Shell(allowed_urls=[api, "https://strandsagents.com/"])
    show(restricted, f"curl -s {api}status", "API 加入 allowed_urls 后：已放行")
    show(
        restricted,
        "curl -s -o /dev/null -w '%{http_code}' https://example.com/",
        "allowed_urls 不会关闭互联网的其他部分",
    )

    print("\n4. 由 shell 注入凭据")
    with_token = strands_shell.Shell(allowed_urls=[api], credentials=[Cred(api, token=TOKEN)])
    show(with_token, "env; echo \"环境中的 token：${TOKEN:-无}\"")
    show(
        with_token,
        f"curl -s {api}orders",
        "API 收到了 token，无需任何人输入；但此 API 会返回请求头，因此 token 会出现在输出中",
    )
    print(f"    config.credentials：{with_token.config.credentials}")

    print("\n5. 限制")
    slow = strands_shell.Shell(timeout=2)
    show(slow, "sleep 5; echo terminou", "超时为 2 s")
    small = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="copy")], limits=Limits(max_output=200))
    show(small, "head -c 150 /workspace/internal_base.json | wc -c", "max_output 为 200 bytes：150 可以容纳")
    show(small, "cat /workspace/internal_base.json", "47.599 bytes 无法容纳：输出为空，但状态为 0")
    host_server.shutdown()


if __name__ == "__main__":
    main()
