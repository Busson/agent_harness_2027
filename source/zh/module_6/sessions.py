"""模块 6：按会话 ID 保存某天的对话，并在另一天继续对话。

FileSessionManager 会在每条消息和智能体状态发生变化时，立即将其写入 JSON 文件。使用相同 session_id 创建智能体的新进程，会从上一个进程停止的位置继续使用对话和状态。

请在 source/zh 文件夹中运行，每天使用一个单独的进程：
    python -m module_6.sessions --day 1
    python -m module_6.sessions --day 2
    python -m module_6.sessions --day 2 --without-session     # 同一请求，但不使用昨天的会话
    python -m module_6.sessions --delete                 # 从头开始
"""

import argparse
import shutil

from strands.session import FileSessionManager

from common.metrics import Stopwatch, take_measurement
from module_6.virtual_assistant import OUTPUT, accuracy, create_assistant

SESSIONS = OUTPUT / "sessions"
SESSION = "on-call-inc-4127"

DAY_1 = (
    "发生了一起事故，即 INC-4127。目前请只阅读告警和 runbook，并说明可能的严重性。我已经和管理层约定了两件事：由 Carla Menezes 负责响应此事故，最终摘要将发送到 #crisis-checkout 频道。我的值班结束了：我们明天继续。"
)
DAY_2 = (
    "早上好！让我们从昨天停止的地方继续：找出根因，并将最终摘要写入我们约定的频道，同时说明由谁负责响应此事故。"
)


def verify_day_2(text: str) -> str:
    """模块 4 的技术正确性，以及昨天的对话中才存在的两项约定。"""
    combined = {"Carla": "Carla" in text, "#crisis-checkout": "#crisis-checkout" in text}
    remembered = [name for name, ok in combined.items() if ok]
    return f"{accuracy(text)}；约定 {len(remembered)}/2（{', '.join(remembered) or '无'}）"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--day", type=int, choices=(1, 2), default=1)
    parser.add_argument("--without-session", action="store_true", help="不使用 FileSessionManager 运行")
    parser.add_argument("--delete", action="store_true", help="删除已保存的会话并退出")
    args = parser.parse_args()

    if args.delete:
        shutil.rmtree(SESSIONS, ignore_errors=True)
        print("会话已删除。")
        return

    extras = {}
    if not args.without_session:
        extras["session_manager"] = FileSessionManager(session_id=SESSION, storage_dir=str(SESSIONS))
    agent = create_assistant(**extras)

    print(f"打开时的消息数：{len(agent.messages)}  |  状态：{agent.state.get()}")
    if args.day == 1:
        agent.state.set("incident", "INC-4127")
        agent.state.set("stage", "分诊")

    with Stopwatch() as c:
        outcome = agent(DAY_1 if args.day == 1 else DAY_2)
    if args.day == 2:
        agent.state.set("stage", "已找到根因")

    print(f"\n{outcome}\n")
    print(take_measurement(f"第 {args.day} 天{'，无会话' if args.without_session else ''}", outcome, c.seconds).line())
    print(f"关闭时的消息数：{len(agent.messages)}  |  状态：{agent.state.get()}")
    if args.day == 2:
        print(f"正确性：{verify_day_2(str(outcome))}")
    if not args.without_session:
        files = sorted(p.relative_to(SESSIONS).as_posix() for p in SESSIONS.rglob("*.json"))
        print(f"\nsaida/sessions/ 中有 {len(files)} 个文件，例如：")
        for name in files[:4]:
            print(f"  {name}")


if __name__ == "__main__":
    main()
