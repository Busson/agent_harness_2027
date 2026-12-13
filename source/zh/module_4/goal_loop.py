"""模块 4：GoalLoop，“构建者不负责评判”的轻量版本。

GoalLoop 是一个插件：每次响应后，它都会检查响应是否达成目标。如果没有达成，
就会将原因作为一条新消息返回给智能体，智能体会再次尝试，直到通过、达到
max_attempts 或超时。目标可以是：
  - 一段文本，由插件使用智能体自身的模型创建一个评判智能体进行评判；
  - 您自己的函数，返回 True 或 {"passed": False, "feedback": "..."}。

在这里，智能体要为事故 INC-4127 编写状态页面的通知。

请在 source/zh 文件夹中运行：
    python -m module_4.goal_loop
"""

import re

from strands import Agent
from strands.vended_plugins.goal import GoalLoop

from common.models import build_model
from module_4.incident import read_alert

ORDER = "请为商店客户编写关于事故 INC-4127 的状态页面通知。"

# 使用自然语言描述目标：评判者是另一个智能体，并带有评判者指令。
OBJECTIVE = (
    "最多 3 句话，不使用技术术语（不得出现 pool、deploy、503、SEV），说明 "
    "客户受到的影响、正在采取的措施以及下一次更新的时间。"
)


def validate(response_data, agent) -> bool | dict:
    """以函数形式定义目标：检查无需模型即可检查的内容。

    反馈会返回给智能体：它需要说明错误所在以及应采取的措施。
    """
    text = " ".join(block["text"] for block in response_data["content"] if "text" in block)
    problems = []
    sentences = len(re.findall(r"[。！？]|[.!?](\s|$)", text))
    if sentences > 3:
        problems.append(f"通知有 {sentences} 句话；请在不添加标题的情况下改写为最多 3 句话")
    # 检查“更新”附近的时间：仅检查任意时间会让事故开始时间也通过。
    if not re.search(r"更新\D{0,15}?\d{1,2}(h|:|：|点)\d{0,2}", text, re.IGNORECASE):
        problems.append("请说明下一次更新的时间，例如 15:30")
    forbidden = [p for p in ("pool", "deploy", "503", "sev", "rollback") if p in text.lower()]
    if forbidden:
        problems.append(f"请删除技术术语：{', '.join(forbidden)}")
    return True if not problems else {"passed": False, "feedback": "; ".join(problems)}


def run(label: str, objective) -> None:
    loop = GoalLoop(goal=objective, max_attempts=3, timeout=120)
    agent = Agent(
        model=build_model(),
        system_prompt="您负责为网上商店的客户撰写通知。",
        tools=[read_alert],
        plugins=[loop],
        callback_handler=None,
    )
    response_data = agent(ORDER)
    outcome = loop.last_result(agent)
    print(f"\n=== {label}：{'通过' if outcome.passed else '未通过'} "
          f"，共 {len(outcome.attempts)} 次尝试，停止原因：{outcome.stop_reason}")
    for attempt_count in outcome.attempts:
        situation = "通过" if attempt_count.passed else f"未通过：{attempt_count.feedback}"
        print(f"  第 {attempt_count.attempt} 次尝试：{situation}")
    print(f"\n{response_data}")


def main() -> None:
    run("文本目标，由评判者评判", OBJECTIVE)
    run("函数形式的目标", validate)


if __name__ == "__main__":
    main()
