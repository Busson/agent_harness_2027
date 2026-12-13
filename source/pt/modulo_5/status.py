"""Módulo 5: a página de status da loja, um arquivo Markdown por incidente em saida/status/.

A mesma função serve à ferramenta do Swarm (equipe.py) e ao servidor MCP (servidor_status.py).
"""

import re
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "saida" / "status"
SKILL = Path(__file__).resolve().parent / "skills" / "comunicacao-de-incidente" / "SKILL.md"


def publicar(incidente: str, texto: str) -> str:
    """Acrescenta uma nota à página de status do incidente e devolve onde ela ficou."""
    if not re.fullmatch(r"INC-\d+", incidente.strip()):
        raise ValueError(f"{incidente!r} não é um identificador de incidente. Use o formato INC-4127.")
    if not texto.strip():
        raise ValueError("A nota está vazia. Escreva o texto que os clientes vão ler.")
    PASTA.mkdir(parents=True, exist_ok=True)
    arquivo = PASTA / f"{incidente.strip()}.md"
    with arquivo.open("a", encoding="utf-8") as f:
        f.write(f"## {datetime.now():%Y-%m-%d %H:%M}\n\n{texto.strip()}\n\n")
    return f"Nota publicada em {arquivo.relative_to(PASTA.parents[2])}."


def instrucoes_da_skill() -> str:
    """O corpo do SKILL.md, sem o cabeçalho YAML: as instruções do especialista de comunicação."""
    return SKILL.read_text(encoding="utf-8").split("---", 2)[2].strip()
