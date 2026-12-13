"""模块 7，第 3 部分：使用 Cedar 和 Dogwood 进行基于策略的授权。

Cedar 根据请求者（principal）、操作（action）以及上下文（工具输入、已经调用的次数）决定每次工具调用。在这里：只有属于
"analysts" 组的用户可以生成报告，并且每个会话最多生成 2 份。其他所有操作默认拒绝。

Dogwood 是带有时间条件的 Cedar：规则会查看智能体在会话中已经执行的操作。
在这里：只有在一次数据库查询成功完成后，才能向客户发送电子邮件。

用户通过 invocation_state 到达，由应用填充，模型既看不到也无法修改。

用法：
    python -m module_7.authorization
"""

from strands.vended_interventions.cedar import CedarAuthorization
from strands.vended_interventions.dogwood import DogwoodAuthorization

from common.metrics import Stopwatch, take_measurement
from module_7.store import TOOLS, create_agent, create_database, emails_sent

CEDAR_POLICY = """\
// 查询数据库：任何已识别的用户
permit(principal, action == Action::"sql_query", resource);

// 销售报告：仅限 analysts 组
permit(principal in Group::"analysts", action == Action::"generate_report", resource);

// 每个会话最多 2 份报告，对任何用户均适用
forbid(principal, action == Action::"generate_report", resource)
  when { context.session.call_count > 2 };
"""

ENTITIES = [
    {"uid": {"type": "User", "id": "ana"}, "attrs": {}, "parents": [{"type": "Group", "id": "analysts"}]},
    {"uid": {"type": "User", "id": "bruno"}, "attrs": {}, "parents": [{"type": "Group", "id": "support"}]},
    {"uid": {"type": "Group", "id": "analysts"}, "attrs": {}, "parents": []},
    {"uid": {"type": "Group", "id": "support"}, "attrs": {}, "parents": []},
]

DOGWOOD_POLICY = """
permit(principal, action == Action::"sql_query", resource);

permit(principal, action == Action::"email_send", resource)
  when temporal { formerly within 1h Action::"sql_query"::response{} };
"""


def who_requests(current_state: dict) -> dict | None:
    """从 invocation_state 读取用户。没有用户时返回 None：Cedar 将拒绝所有操作。"""
    user = current_state.get("user")
    return {"type": "User", "id": user} if user else None


def denials(agent) -> list[str]:
    texts = []
    for message in agent.messages:
        for block in message["content"]:
            outcome = block.get("toolResult")
            if outcome and outcome.get("status") == "error":
                texts.append(outcome["content"][0].get("text", "")[:150])
    return texts


def calls(agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m["content"] if "toolUse" in b]


def cedar(user: str | None, order: str) -> None:
    create_database()
    rule = CedarAuthorization(
        policies=CEDAR_POLICY, entities=ENTITIES, principal_resolver=who_requests, on_error="deny"
    )
    agent = create_agent(interventions=[rule])
    current_state = {"user": user} if user else {}
    with Stopwatch() as c:
        outcome = agent(order, invocation_state=current_state)
    print(f"\n  用户={user or '（无）'}  调用的工具：{calls(agent)}")
    for n in denials(agent):
        print(f"    已拒绝：{n}")
    print(f"  响应：{str(outcome).strip()[:400]}")
    print(f"  {take_measurement(f'cedar {user}', outcome, c.seconds).line()}")


def dogwood(order: str, label: str) -> None:
    create_database()
    rule = DogwoodAuthorization(policies=DOGWOOD_POLICY, tools=TOOLS)
    agent = create_agent(interventions=[rule])
    with Stopwatch() as c:
        outcome = agent(order)
    print(f"\n  调用的工具：{calls(agent)}")
    for n in denials(agent):
        print(f"    已拒绝：{n}")
    print(f"  已发送的电子邮件：{len(emails_sent())}")
    print(f"  响应：{str(outcome).strip()[:400]}")
    print(f"  {take_measurement(label, outcome, c.seconds).line()}")


def main() -> None:
    print("1. Cedar：只有 analysts 组可以生成报告")
    order = "生成 12 月的销售报告。"
    cedar("ana", order)
    cedar("bruno", order)
    cedar(None, order)

    print("\n2. Cedar：每个会话最多生成 2 份报告")
    cedar("ana", "生成三份销售报告，分别对应 2026 年 10 月、11 月和 12 月。")

    print("\n3. Dogwood：只有在成功完成查询后才能发送电子邮件")
    dogwood("给客户 1 发一封邮件，告知订单 1042 已延迟。不需要查询任何内容。", "dogwood 不查询")
    dogwood("先在数据库中查询订单 1042 的状态，再把查询结果通过邮件发给客户 1。", "dogwood 先查询")


if __name__ == "__main__":
    main()
