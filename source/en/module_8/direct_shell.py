"""Module 8, part 1: Strands Shell without a model, to see what it isolates and what it does not.

Each line runs a command in a strands_shell.Shell and displays the output. There is no
model call: it is the same shell the agent will use in part 2, tested manually.

A local HTTP server that returns the headers it received acts as an internal API.
It demonstrates two things without depending on the internet: private addresses are
blocked until they are added to allowed_urls, and the credential is injected into the
request without appearing in the shell environment.

Usage:
    python -m module_8.direct_shell
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import strands_shell
from strands_shell import Bind, Cred, Limits

RECORDS = Path(__file__).resolve().parents[1] / "module_3" / "data"
TOKEN = "tok-demo-8f3a1c"  # fake credential, for demonstration only


class Eco(BaseHTTPRequestHandler):
    """Responds with the request headers, like a test internal API."""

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
    print(f"  $ {shell_command}\n    status={output_data.status}  {text[:220]}" + (f"\n    ({note})" if note else ""))


def main() -> None:
    host_server = ThreadingHTTPServer(("127.0.0.1", 0), Eco)
    threading.Thread(target=host_server.serve_forever, daemon=True).start()
    api = f"http://127.0.0.1:{host_server.server_port}/"

    print("1. What the shell can see: only what was mounted")
    shell = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="copy")])
    show(shell, "ls /; pwd")
    show(shell, "ls /workspace")
    show(shell, "cat /etc/passwd", "the host's /etc does not exist here")
    show(shell, f"ls '{RECORDS}'", "not even the folder's actual path on the host")
    show(shell, "env")
    show(shell, "python3 -c 'print(1)'", "there are no interpreters: only the shell commands")
    show(shell, "jq -c '[.orders[].status] | group_by(.) | map({(.[0]): length}) | add' /workspace/internal_base.json")

    print("\n2. Writing: copy x direct read-only")
    show(shell, "echo test > /workspace/new.txt && ls /workspace", "copy: writes to the copy, the host does not change")
    print(f"    on the host: {sorted(p.name for p in RECORDS.iterdir())}")
    read_only = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="direct", readonly=True)])
    show(read_only, "echo test > /workspace/new.txt", "direct + readonly: refused")
    show(read_only, "rm /workspace/internal_base.json")

    print("\n3. Network: by default, private addresses are blocked, not the internet")
    show(shell, f"curl -s {api}status", "internal API at 127.0.0.1: blocked")
    show(shell, "curl -s http://169.254.169.254/latest/meta-data/", "cloud metadata: blocked")
    show(shell, "curl -s -o /dev/null -w '%{http_code}' https://example.com/", "public internet: allowed")
    restricted = strands_shell.Shell(allowed_urls=[api, "https://strandsagents.com/"])
    show(restricted, f"curl -s {api}status", "with the API in allowed_urls: allowed")
    show(
        restricted,
        "curl -s -o /dev/null -w '%{http_code}' https://example.com/",
        "allowed_urls does not block the rest of the internet",
    )

    print("\n4. Credential injected by the shell")
    with_token = strands_shell.Shell(allowed_urls=[api], credentials=[Cred(api, token=TOKEN)])
    show(with_token, "env; echo \"token in environment: ${TOKEN:-none}\"")
    show(
        with_token,
        f"curl -s {api}orders",
        "the API received the token without anyone typing it; but this API returns the header, so the token appears in the output",
    )
    print(f"    config.credentials: {with_token.config.credentials}")

    print("\n5. Limits")
    slow = strands_shell.Shell(timeout=2)
    show(slow, "sleep 5; echo finished", "2 s timeout")
    small = strands_shell.Shell(binds=[Bind(str(RECORDS), "/workspace", mode="copy")], limits=Limits(max_output=200))
    show(small, "head -c 150 /workspace/internal_base.json | wc -c", "max_output of 200 bytes: 150 fit")
    show(small, "cat /workspace/internal_base.json", "47.599 bytes do not fit: the output comes back empty, with status 0")
    host_server.shutdown()


if __name__ == "__main__":
    main()
