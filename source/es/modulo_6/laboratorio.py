"""Módulo 6, laboratorio: el asistente de guardia que retoma la sesión y respeta un presupuesto.

Parte 1. La conversación queda en una sesión en archivos (FileSessionManager): cierra el programa, ábrelo de
nuevo con el mismo --sesion y continúa desde donde te quedaste. Cada pregunta tiene un presupuesto de tokens; si
se termina en medio de la investigación, el asistente se detiene y responde con lo que ya averiguó. Los resultados
grandes de las herramientas van a archivos (ContextOffloader).

Parte 2. Con --stash, el asistente obtiene acceso a un directorio montado por Stash: herramientas
genéricas de lectura (listar, leer, buscar) y una para llamar a las herramientas de las fuentes MCP de Stash.
Ninguna herramienta pertenece a una fuente específica; cada fuente nueva aparece como archivos. Stash funciona
en Linux y macOS; consulta stash/stash.toml y stash/preparar.sh.

Ejecútalo desde la carpeta source/es:
    python -m modulo_6.laboratorio
    python -m modulo_6.laboratorio --sesion ayer --presupuesto 6000
    python -m modulo_6.laboratorio --stash /tmp/guardia-contexto
    python -m modulo_6.laboratorio --pregunta "..."      # una sola pregunta, sin conversación
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from strands import tool
from strands.session import FileSessionManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from comun.metricas import Cronometro, medir
from comun.pasos import MostrarPasos
from modulo_6.asistente import HERRAMIENTAS, PROMPT, SALIDA, crear_asistente
from modulo_6.presupuesto import cerrar_con_lo_que_hay

PROMPT_STASH = (
    "\n\nTambién tienes un directorio de contexto montado por Stash. Empieza leyendo los archivos de "
    "_sources/, que indican qué contiene cada fuente y cómo leerla. Las notas del equipo están en "
    "local/memories/. Lee solo lo que pide la pregunta."
)


def herramientas_del_stash(raiz: Path, mount: str):
    """Herramientas genéricas para el directorio montado. Funcionan con cualquier fuente."""

    def dentro(camino: str) -> Path:
        objetivo = (raiz / camino.lstrip("/")).resolve()
        if objetivo != raiz.resolve() and raiz.resolve() not in objetivo.parents:
            raise ValueError("Usa rutas relativas al directorio de contexto.")
        return objetivo

    @tool
    def contexto_listar(camino: str = "") -> list[str]:
        """Lista archivos y carpetas de una ruta del directorio de contexto (las carpetas terminan en /).

        Args:
            ruta: Ruta relativa a la raíz del directorio de contexto; vacía para la raíz.
        """
        carpeta = dentro(camino)
        return sorted(f"{p.name}/" if p.is_dir() else p.name for p in carpeta.iterdir())

    @tool
    def contexto_leer(camino: str, inicio: int = 1, lineas: int = 200) -> str:
        """Lee un archivo del directorio de contexto a partir de una línea.

        Args:
            ruta: Ruta relativa a la raíz, por ejemplo _sources/runbooks.md.
            inicio: Primera línea que se leerá, contando desde 1.
            lineas: Cantidad de líneas que se leerán.
        """
        texto = dentro(camino).read_text(encoding="utf-8").splitlines()
        segmento = texto[inicio - 1 : inicio - 1 + lineas]
        resto = len(texto) - (inicio - 1 + len(segmento))
        return "\n".join(segmento) + (f"\n[... {resto} líneas más]" if resto > 0 else "")

    @tool
    def contexto_buscar(texto: str, camino: str = "") -> list[str]:
        """Busca un texto, sin distinguir mayúsculas y minúsculas, en los archivos de una ruta del directorio de contexto.

        Args:
            texto: Qué se debe buscar.
            ruta: Carpeta donde se buscará, relativa a la raíz; vacía para todo.
        """
        patron = re.compile(re.escape(texto), re.IGNORECASE)
        hallazgos = []
        for archivo in sorted(dentro(camino).rglob("*")):
            if archivo.is_file() and archivo.suffix in {".md", ".json", ".txt"}:
                for numero, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
                    if patron.search(linea):
                        hallazgos.append(f"{archivo.relative_to(raiz).as_posix()}:{numero}: {linea.strip()[:200]}")
        return hallazgos[:50] or ["nada encontrado"]

    @tool
    def contexto_llamar(fuente: str, herramienta: str, entrada: dict) -> str:
        """Llama a una herramienta de una fuente MCP de Stash. El esquema de cada herramienta está en mcp/<fuente>/_tools/.

        El resultado también se guarda en mcp/<fuente>/_tools_results/.

        Args:
            fuente: Nombre de la fuente, como en _sources/.
            herramienta: Nombre de la herramienta, como en mcp/<fuente>/_tools/.
            entrada: Argumentos de la herramienta.
        """
        if not shutil.which("stash"):
            raise RuntimeError("El comando stash no está en el PATH de esta máquina.")
        salida = subprocess.run(
            ["stash", "tool", "call", mount, f"{fuente}/{herramienta}", "--input", json.dumps(entrada)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if salida.returncode != 0:
            raise RuntimeError(salida.stderr.strip() or f"stash terminó con el código {salida.returncode}")
        return salida.stdout

    return [contexto_listar, contexto_leer, contexto_buscar, contexto_llamar]


def preguntar(agente, pregunta: str, presupuesto: int) -> None:
    with Cronometro() as c:
        resultado = agente(pregunta, limits={"total_tokens": presupuesto})
    medida = medir("pregunta", resultado, c.segundos)
    if resultado.stop_reason.startswith("limit_"):
        print(f"\n[se agotó el presupuesto de {presupuesto} tokens ({resultado.stop_reason}); responderé con lo que ya averigüé]")
        final = cerrar_con_lo_que_hay(agente)
        print(f"\n{str(final).strip()}")
        # La respuesta de cierre entra en la sesión para que la conversación continúe desde ella.
        agente.messages.append({"role": "user", "content": [{"text": "(presupuesto agotado: resume lo que ya se averiguó)"}]})
        agente.messages.append(final.message)
    print(f"\n[{medida.linea().strip()}  detenida={resultado.stop_reason}]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sesion", default="guardia", help="id de la sesión; el mismo id retoma la conversación")
    parser.add_argument("--presupuesto", type=int, default=20000, help="tokens (entrada + salida) por pregunta")
    parser.add_argument("--stash", help="directorio montado por Stash, como /tmp/guardia-contexto")
    parser.add_argument("--mount", default="guardia", help="nombre del mount en Stash, para llamar a herramientas")
    parser.add_argument("--pregunta", help="hace una sola pregunta y termina")
    args = parser.parse_args()

    herramientas = list(HERRAMIENTAS)
    prompt = PROMPT
    if args.stash:
        herramientas += herramientas_del_stash(Path(args.stash), args.mount)
        prompt += PROMPT_STASH

    agente = crear_asistente(
        herramientas=herramientas,
        prompt=prompt,
        session_manager=FileSessionManager(session_id=args.sesion, storage_dir=str(SALIDA / "lab_sesiones")),
        plugins=[ContextOffloader(storage=FileStorage(str(SALIDA / "lab_artefactos")))],
        callback_handler=MostrarPasos(),
    )
    print(f"Sesión {args.sesion!r}: {len(agente.messages)} mensajes anteriores. Presupuesto: {args.presupuesto} tokens por pregunta.")

    if args.pregunta:
        preguntar(agente, args.pregunta, args.presupuesto)
        return
    print("Escribe tu pregunta (o 'exit').")
    while True:
        try:
            pregunta = input("\ntú> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pregunta.lower() in {"salir", "exit", "quit"}:
            break
        if pregunta:
            preguntar(agente, pregunta, args.presupuesto)


if __name__ == "__main__":
    main()
