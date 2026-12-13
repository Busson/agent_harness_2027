"""Módulo 8, parte 1: Strands Shell sin modelo, para ver qué aísla y qué no aísla.

Cada línea ejecuta un comando en un strands_shell.Shell y muestra la salida. No hay ninguna llamada a
modelo: es el mismo shell que el agente usará en la parte 2, probado manualmente.

Un servidor HTTP local, que devuelve los encabezados que recibió, representa una API
interna. Muestra dos cosas sin depender de internet: las direcciones privadas se
bloquean hasta que se incluyen en allowed_urls, y la credencial se inyecta en la solicitud sin
aparecer en el entorno del shell.

uso:
    python -m modulo_8.shell_directo
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import strands_shell
from strands_shell import Bind, Cred, Limits

REGISTROS = Path(__file__).resolve().parents[1] / "modulo_3" / "datos"
TOKEN = "tok-demo-8f3a1c"  # credencial falsa, solo para la demostración


class Eco(BaseHTTPRequestHandler):
    """Responde con los encabezados de la solicitud, como una API interna de prueba."""

    def do_GET(self):
        cuerpo = json.dumps({"camino": self.path, "authorization": self.headers.get("Authorization")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_):
        pass


def mostrar(shell: strands_shell.Shell, comando: str, nota: str = "") -> None:
    salida = shell.run(comando)
    texto = (salida.stdout + salida.stderr).strip().replace("\n", " | ")
    print(f"  $ {comando}\n    status={salida.status}  {texto[:220]}" + (f"\n    ({nota})" if nota else ""))


def main() -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Eco)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    api = f"http://127.0.0.1:{servidor.server_port}/"

    print("1. Lo que el shell ve: solo lo que se montó")
    shell = strands_shell.Shell(binds=[Bind(str(REGISTROS), "/workspace", mode="copy")])
    mostrar(shell, "ls /; pwd")
    mostrar(shell, "ls /workspace")
    mostrar(shell, "cat /etc/passwd", "el /etc del host no existe aquí")
    mostrar(shell, f"ls '{REGISTROS}'", "ni siquiera la ruta real de la carpeta en el host")
    mostrar(shell, "env")
    mostrar(shell, "python3 -c 'print(1)'", "no hay intérpretes: solo los comandos del shell")
    mostrar(shell, "jq -c '[.pedidos[].status] | group_by(.) | map({(.[0]): length}) | add' /workspace/base_interna.json")

    print("\n2. Escritura: copy frente a direct de solo lectura")
    mostrar(shell, "echo prueba > /workspace/nuevo.txt && ls /workspace", "copy: escribe en la copia, el host no cambia")
    print(f"    en el host: {sorted(p.name for p in REGISTROS.iterdir())}")
    solo_lectura = strands_shell.Shell(binds=[Bind(str(REGISTROS), "/workspace", mode="direct", readonly=True)])
    mostrar(solo_lectura, "echo prueba > /workspace/nuevo.txt", "direct + readonly: rechaza la operación")
    mostrar(solo_lectura, "rm /workspace/base_interna.json")

    print("\n3. Red: de forma predeterminada bloquea las direcciones privadas, no internet")
    mostrar(shell, f"curl -s {api}status", "API interna en 127.0.0.1: bloqueada")
    mostrar(shell, "curl -s http://169.254.169.254/latest/meta-data/", "metadatos de la nube: bloqueados")
    mostrar(shell, "curl -s -o /dev/null -w '%{http_code}' https://example.com/", "internet pública: permitida")
    restringido = strands_shell.Shell(allowed_urls=[api, "https://strandsagents.com/"])
    mostrar(restringido, f"curl -s {api}status", "con la API en allowed_urls: permitida")
    mostrar(
        restringido,
        "curl -s -o /dev/null -w '%{http_code}' https://example.com/",
        "allowed_urls no bloquea el resto de internet",
    )

    print("\n4. Credencial inyectada por el shell")
    con_token = strands_shell.Shell(allowed_urls=[api], credentials=[Cred(api, token=TOKEN)])
    mostrar(con_token, "env; echo \"token en el entorno: ${TOKEN:-ninguno}\"")
    mostrar(
        con_token,
        f"curl -s {api}pedidos",
        "la API recibió el token sin que nadie lo escribiera; pero esta API devuelve el encabezado, por lo que el token aparece en la salida",
    )
    print(f"    config.credentials: {con_token.config.credentials}")

    print("\n5. Límites")
    lento = strands_shell.Shell(timeout=2)
    mostrar(lento, "sleep 5; echo terminou", "tiempo de espera de 2 s")
    pequeno = strands_shell.Shell(binds=[Bind(str(REGISTROS), "/workspace", mode="copy")], limits=Limits(max_output=200))
    mostrar(pequeno, "head -c 150 /workspace/base_interna.json | wc -c", "max_output de 200 bytes: 150 caben")
    mostrar(pequeno, "cat /workspace/base_interna.json", "47.599 bytes no caben: la salida vuelve vacía, con status 0")
    servidor.shutdown()


if __name__ == "__main__":
    main()
