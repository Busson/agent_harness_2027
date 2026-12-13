"""Módulo 5: la página de estado de la tienda, un archivo Markdown por incidente en salida/status/.

La misma función sirve para la herramienta de Swarm (equipo.py) y el servidor MCP (servidor_status.py).
"""

import re
from datetime import datetime
from pathlib import Path

CARPETA = Path(__file__).resolve().parent / "salida" / "status"
SKILL = Path(__file__).resolve().parent / "skills" / "comunicacion-de-incidente" / "SKILL.md"


def publicar(incidente: str, texto: str) -> str:
    """Agrega una nota a la página de estado del incidente y devuelve dónde quedó."""
    if not re.fullmatch(r"INC-\d+", incidente.strip()):
        raise ValueError(f"{incidente!r} no es un identificador de incidente. Usa el formato INC-4127.")
    if not texto.strip():
        raise ValueError("La nota está vacía. Escribe el texto que leerán los clientes.")
    CARPETA.mkdir(parents=True, exist_ok=True)
    archivo = CARPETA / f"{incidente.strip()}.md"
    with archivo.open("a", encoding="utf-8") as f:
        f.write(f"## {datetime.now():%Y-%m-%d %H:%M}\n\n{texto.strip()}\n\n")
    return f"Nota publicada en {archivo.relative_to(CARPETA.parents[2])}."


def instrucciones_de_skill() -> str:
    """El contenido de SKILL.md, sin el encabezado YAML: las instrucciones del especialista en comunicación."""
    return SKILL.read_text(encoding="utf-8").split("---", 2)[2].strip()
