"""Módulo 8, parte 1: o Strands Shell sem modelo, para ver o que ele isola e o que não isola.

Cada linha roda um comando num strands_shell.Shell e mostra a saída. Não há chamada a
modelo: é o mesmo shell que o agente vai usar na parte 2, testado à mão.

Um servidor HTTP local, que devolve os cabeçalhos que recebeu, faz o papel de uma API
interna. Ele mostra duas coisas sem depender da internet: endereços privados são
bloqueados até entrarem em allowed_urls, e a credencial é injetada na requisição sem
aparecer no ambiente do shell.

Uso:
    python -m modulo_8.shell_direto
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import strands_shell
from strands_shell import Bind, Cred, Limits

DADOS = Path(__file__).resolve().parents[1] / "modulo_3" / "dados"
TOKEN = "tok-demo-8f3a1c"  # credencial de mentira, só para a demonstração


class Eco(BaseHTTPRequestHandler):
    """Responde com os cabeçalhos da requisição, como uma API interna de teste."""

    def do_GET(self):
        corpo = json.dumps({"caminho": self.path, "authorization": self.headers.get("Authorization")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *_):
        pass


def mostrar(shell: strands_shell.Shell, comando: str, nota: str = "") -> None:
    saida = shell.run(comando)
    texto = (saida.stdout + saida.stderr).strip().replace("\n", " | ")
    print(f"  $ {comando}\n    status={saida.status}  {texto[:220]}" + (f"\n    ({nota})" if nota else ""))


def main() -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Eco)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    api = f"http://127.0.0.1:{servidor.server_port}/"

    print("1. O que o shell enxerga: só o que foi montado")
    shell = strands_shell.Shell(binds=[Bind(str(DADOS), "/workspace", mode="copy")])
    mostrar(shell, "ls /; pwd")
    mostrar(shell, "ls /workspace")
    mostrar(shell, "cat /etc/passwd", "o /etc do host não existe aqui")
    mostrar(shell, f"ls '{DADOS}'", "nem o caminho real da pasta no host")
    mostrar(shell, "env")
    mostrar(shell, "python3 -c 'print(1)'", "não há interpretadores: só os comandos do shell")
    mostrar(shell, "jq -c '[.pedidos[].status] | group_by(.) | map({(.[0]): length}) | add' /workspace/base_interna.json")

    print("\n2. Escrita: copy x direct somente leitura")
    mostrar(shell, "echo teste > /workspace/novo.txt && ls /workspace", "copy: escreve na cópia, o host não muda")
    print(f"    no host: {sorted(p.name for p in DADOS.iterdir())}")
    so_leitura = strands_shell.Shell(binds=[Bind(str(DADOS), "/workspace", mode="direct", readonly=True)])
    mostrar(so_leitura, "echo teste > /workspace/novo.txt", "direct + readonly: recusa")
    mostrar(so_leitura, "rm /workspace/base_interna.json")

    print("\n3. Rede: o padrão bloqueia endereços privados, não a internet")
    mostrar(shell, f"curl -s {api}status", "API interna em 127.0.0.1: bloqueada")
    mostrar(shell, "curl -s http://169.254.169.254/latest/meta-data/", "metadados da nuvem: bloqueados")
    mostrar(shell, "curl -s -o /dev/null -w '%{http_code}' https://example.com/", "internet pública: liberada")
    restrito = strands_shell.Shell(allowed_urls=[api, "https://strandsagents.com/"])
    mostrar(restrito, f"curl -s {api}status", "com a API em allowed_urls: liberada")
    mostrar(
        restrito,
        "curl -s -o /dev/null -w '%{http_code}' https://example.com/",
        "allowed_urls não fecha o resto da internet",
    )

    print("\n4. Credencial injetada pelo shell")
    com_token = strands_shell.Shell(allowed_urls=[api], credentials=[Cred(api, token=TOKEN)])
    mostrar(com_token, "env; echo \"token no ambiente: ${TOKEN:-nenhum}\"")
    mostrar(
        com_token,
        f"curl -s {api}pedidos",
        "a API recebeu o token sem ninguém digitá-lo; mas esta API devolve o cabeçalho, e aí o token aparece na saída",
    )
    print(f"    config.credentials: {com_token.config.credentials}")

    print("\n5. Limites")
    lento = strands_shell.Shell(timeout=2)
    mostrar(lento, "sleep 5; echo terminou", "timeout de 2 s")
    pequeno = strands_shell.Shell(binds=[Bind(str(DADOS), "/workspace", mode="copy")], limits=Limits(max_output=200))
    mostrar(pequeno, "head -c 150 /workspace/base_interna.json | wc -c", "max_output de 200 bytes: 150 cabem")
    mostrar(pequeno, "cat /workspace/base_interna.json", "47.599 bytes não cabem: a saída volta vazia, com status 0")
    servidor.shutdown()


if __name__ == "__main__":
    main()
