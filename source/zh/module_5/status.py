"""模块 5：商店状态页面，每个事件对应 output_data/status/ 中的一个 Markdown 文件。

同一个函数供 Swarm 的工具（team.py）和 MCP 服务器（server_status.py）使用。
"""

import re
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "output_data" / "status"
SKILL = Path(__file__).resolve().parent / "skills" / "incident-communication" / "SKILL.md"


def publish(incident: str, text: str) -> str:
    """向事件状态页面追加一条说明，并返回其所在位置。"""
    if not re.fullmatch(r"INC-\d+", incident.strip()):
        raise ValueError(f"{incident!r} 不是事件标识符。请使用 INC-4127 格式。")
    if not text.strip():
        raise ValueError("说明为空。请写下客户将阅读的文本。")
    FOLDER.mkdir(parents=True, exist_ok=True)
    file = FOLDER / f"{incident.strip()}.md"
    with file.open("a", encoding="utf-8") as f:
        f.write(f"## {datetime.now():%Y-%m-%d %H:%M}\n\n{text.strip()}\n\n")
    return f"说明已发布到 {file.relative_to(FOLDER.parents[2])}。"


def skill_instructions() -> str:
    """SKILL.md 的正文，不含 YAML 标头：通信专家的说明。"""
    return SKILL.read_text(encoding="utf-8").split("---", 2)[2].strip()
