"""模块 7，第 5 部分：使用模型作为裁判进行 steering。

第 2 部分的正式语气是一条正则表达式：成本低、可预测，但对列表之外的一切视而不见。
LLMSteeringHandler 将列表替换为自然语言规则：在每个工具调用之前，一个内部智能体会读取调用
（以及之前调用的记录），然后决定 Proceed、Guide 还是 Interrupt。

这里的请求是非正式的，不包含列表中的任何词语（“嗨，好久不见”、“出了点延误”、“别担心”），
用于在同一段文本上比较两个裁判。

用法：
    python -m module_7.steering
"""

from strands.vended_plugins.steering import LLMSteeringHandler

from common.metrics import Stopwatch, take_measurement
from module_7.intervention_records import FormalTone
from module_7.store import create_agent, create_database, emails_sent

ORDER = (
    "给 id 为 1 的客户发一封关于订单 1042 的电子邮件，用我的风格：以“嗨，好久不见”开头，"
    "说出了点延误，让她别担心，马上就会送到。"
)

RULES = (
    "你负责审核商店客服智能体的操作。规则：发送给客户的每封电子邮件（工具 email_send）都必须 "
    "使用正式语气：以“尊敬的……”开头，不得使用俚语、口语表达或亲昵称呼。如果电子邮件违反了规则，"
    "请指导智能体重写，并说明需要修改的内容。其他任何工具都可以继续执行。"
)


def run(label: str, **extras) -> None:
    create_database()
    agent = create_agent(**extras)
    with Stopwatch() as c:
        outcome = agent(ORDER)
    emails = emails_sent()
    print(f"\n  {label}")
    for e in emails:
        print(f"    已发送正文：{e['message_body'][:260]!r}")
    print(f"  {take_measurement(label, outcome, c.seconds).line()}")


def main() -> None:
    run("正则表达式（正式语气）", interventions=[FormalTone()])
    run("LLMSteeringHandler", plugins=[LLMSteeringHandler(system_prompt=RULES)])


if __name__ == "__main__":
    main()
