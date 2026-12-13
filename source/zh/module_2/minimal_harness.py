"""模块 2：使用 Strands harness，一行代码创建完整智能体。

create_harness() 返回一个普通的 strands.Agent，并已配置系统提示词、
shell、文件工具、Web 访问、上下文管理和缓存、
长期记忆、会话、子智能体以及 Agent Skills。

模型按 "提供商/名称" 的格式指定，与 .env 中的 STRANDS_MODEL 相同。

注意：shell 和文件工具会直接作用于你的计算机，即你运行脚本的目录，且没有隔离。
模块 8 将介绍如何隔离执行环境。

请在 source/zh 目录下运行：
    python -m module_2.minimal_harness

测试问题：
    这个目录中有什么？请用三行总结。
    这里最大的 Python 文件是什么？它的作用是什么？
    记住，我更喜欢条目式回答。
"""

from strands_harness import create_harness

from common.models import model_label
from common.steps import ShowSteps, request_reasoning_summary

# ShowSteps 会在推理、每次工具调用及响应到达时将其打印出来。
agent = create_harness(model=model_label(), callback_handler=ShowSteps())
request_reasoning_summary(agent)


def converse() -> None:
    print(f"模型：{model_label()} | 会话：{agent.session_id}")
    print(f"工具：{', '.join(sorted(agent.tool_names))}")
    print("可以随意提问。输入 'exit' 退出。\n")
    try:
        while True:
            try:
                question = input("你> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if question.lower() in {"退出", "exit", "quit"}:
                break
            if question:
                agent(question)
                print("\n")
    finally:
        # 长期记忆会在后台提取；shutdown() 会保存剩余内容。
        agent.shutdown()
        print(f"要恢复此对话，请将 session={{'id': '{agent.session_id}'}} 传递给 create_harness。")


if __name__ == "__main__":
    converse()
