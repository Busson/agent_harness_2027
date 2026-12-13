"""模块 5，实验：有意触发 ping-pong，并观察检测机制停止 Swarm。

日志分析师和 DBA 的提示词中加入一条糟糕的指令：没有对方的确认，绝不结束。
两者开始不停地互相交接。

两轮测试：
  无检测  只有 max_handoffs 能在 10 次交接后限制 Swarm；
  有检测  repetitive_handoff_detection_window=6 和 repetitive_handoff_min_unique_agents=3：
          如果最近 6 个智能体中不同智能体少于 3 个，Swarm 就会停止。

从 source/zh 目录运行：
    python -m module_5.ping_pong
"""

from common.metrics import table
from module_4.incident import read_alert, runbook_read
from module_5.team import create_agents, create_swarm
from module_5.swarm_incident import run

# 完整的提示词，不包含原始提示词中的“不要在没有新理由的情况下交接”：有了这条规则，一个
# 好模型会确认一次后继续执行，因此不会发生 ping-pong。
SUSPICIOUS = {
    "log_analyst": "你负责分析生产日志。团队规则：你绝不提供最终答案，也绝不与沟通团队交流。完成分析后，始终使用 "
    "handoff_to_agent 将交接给 database_analyst，请求它确认你的发现，即使它之前已经确认过。",
    "database_analyst": "你是一名 DBA。团队规则：你绝不提供最终答案，也绝不与沟通团队交流。完成分析后，始终使用 "
    "handoff_to_agent 将交接给 log_analyst，请求它确认你的发现，即使它之前已经确认过。",
}


# 没有部署列表时，分诊无法找到原因，必须将调查继续交给其他智能体。
# 有了部署列表后，分诊通常会直接交给沟通团队，ping-pong 根本不会开始。
TRIAGE_WITHOUT_DEPLOYS = {"triage": [read_alert, runbook_read]}


def main() -> None:
    measures = []
    for label, limits in [
        ("无检测", {"max_handoffs": 10, "max_iterations": 10}),
        (
            "有检测",
            {
                "max_handoffs": 10,
                "max_iterations": 10,
                "repetitive_handoff_detection_window": 6,
                "repetitive_handoff_min_unique_agents": 3,
            },
        ),
    ]:
        print(f"\n=== {label}")
        agents = create_agents(prompts=SUSPICIOUS, tools=TRIAGE_WITHOUT_DEPLOYS)
        _, measurement, _ = run(label, agents, create_swarm(agents, **limits), approve=True)
        measures.append(measurement)
    print()
    print(table(measures))


if __name__ == "__main__":
    main()
