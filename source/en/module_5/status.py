"""Module 5: the store's status page, one Markdown file per incident in output_data/status/.

The same function serves the Swarm tool (team.py) and the MCP server (server_status.py).
"""

import re
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "output_data" / "status"
SKILL = Path(__file__).resolve().parent / "skills" / "incident-communication" / "SKILL.md"


def publish(incident: str, text: str) -> str:
    """Appends a note to the incident's status page and returns where it was saved."""
    if not re.fullmatch(r"INC-\d+", incident.strip()):
        raise ValueError(f"{incident!r} is not an incident identifier. Use the format INC-4127.")
    if not text.strip():
        raise ValueError("The note is empty. Write the text that customers will read.")
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / f"{incident.strip()}.md"
    with file.open("a", encoding="utf-8") as f:
        f.write(f"## {datetime.now():%Y-%m-%d %H:%M}\n\n{text.strip()}\n\n")
    return f"Note published at {file.relative_to(FOLDER.parents[2])}."


def skill_instructions() -> str:
    """The body of SKILL.md, without the YAML header: the communication specialist's instructions."""
    return SKILL.read_text(encoding="utf-8").split("---", 2)[2].strip()
