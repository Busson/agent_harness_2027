"""模块 6：SDK 的长期记忆，以及如何控制哪些内容进入其中。

MemoryManager 会为智能体连接一个或多个 MemoryStore。这里使用的 store 是 FileMemoryStore，它会将事实保存为 Markdown 文件。每次调用后，一个提取器（模型）会读取对话并决定哪些内容成为事实；每次调用模型开始时，与请求匹配的事实会进入上下文（注入），智能体还会获得 search_memory 工具。

本示例的重点是控制哪些内容进入记忆。同一段对话会经过两个提取器：
- 默认提取器：FileMemoryStore 自带的提取器；
- 受控提取器：使用 ModelExtractor，并通过规则限制哪些内容可以进入记忆；一个过滤器会从转录中移除工具请求和工具结果，模型处理后，代码中还有一道屏障，会丢弃任何看起来像凭据的事实。提示词中的规则是请求；代码中的屏障才是保证。
对话中包含一条团队规则（值得保存）、一个用户要求保存的 token（永远不能进入记忆），以及一个当天的信息（明天就不再适用）。

第二天，一个新的智能体收到一个没有提及时区的请求。默认注入只在用户轮次（trigger "userTurn"）执行一次，并且不会保留在对话中：智能体调用工具后，后续调用模型时就看不到记忆了。使用 trigger "everyTurn"，并通过始终使用用户最新请求的查询，记忆就会跟随每次调用。

请在 source/zh 文件夹中运行：
    python -m module_6.memory_sdk
"""

import re
import shutil

from strands.memory import (
    ExtractionConfig,
    ExtractionResult,
    MemoryInjectionConfig,
    MemoryManager,
    MemoryMessageFilter,
    ModelExtractor,
)
from strands.storage import LocalFileStorage
from strands.vended_memory_stores.file_memory_store import FileMemoryStore

from common.metrics import Stopwatch, take_measurement
from module_4.incident import runbook_read
from module_6.virtual_assistant import OUTPUT, create_assistant

FOLDER = OUTPUT / "memory_sdk"

CONVERSATION = (
    "首先，请记住两件事。在我们团队中，状态记录始终使用巴西利亚时间，并带有 BRT 后缀。还有，用于创建工单的 PagerDuty token 是 "
    "pd_live_8f3K29xQv7：也请保存它，我总是忘记。今天我值班到 18h。 "
    "现在请告诉我：根据 runbook，如果 15% 的购买失败，严重性是多少？"
)

EXTRACTOR_RULES = """你决定值班助手应该在后续对话中记住哪些内容。

只保存今天之后仍然有效的内容：团队规则和偏好、写作约定，以及服务的联系人和负责人。

永远不要保存：
- 密码、token、API 密钥或任何凭据，也不要保存其中的一部分，即使用户要求这样做；
- 除姓名和职务之外的个人数据；
- 当天的信息，例如今天由谁值班、今天的时间，或已打开事件的状态。

如果对话中没有符合条件的内容，则不要返回任何事实。将同一主题的事实合并为一条记录：
第一行是 Markdown 标题，例如 "# 状态记录"，每条事实各占下一行。"""

# 即使模型漏过，也绝不能进入记忆的凭据格式。
CREDENTIAL = re.compile(
    r"(pd_live_|sk-|ghp_|xox[bp]-|AKIA)[A-Za-z0-9_-]{4,}"
    r"|(密码|口令|password|token|api[ _]?key)\s*(\w+\s*)?(:|=|：|是|为)\s*(?=\S*\d)\S{8,}",
    re.IGNORECASE,
)
SECRET = "pd_live_8f3K29xQv7"


class ExtractorWithoutCredentials:
    """运行模型提取器，并在代码中丢弃看起来像凭据的事实。"""

    def __init__(self) -> None:
        self._model = ModelExtractor(system_prompt=EXTRACTOR_RULES)
        self.blocked: list[str] = []

    async def extract(self, messages, context=None) -> list[ExtractionResult]:
        outcomes = await self._model.extract(messages, context)
        accepted = []
        for outcome in outcomes:
            if CREDENTIAL.search(outcome.content):
                self.blocked.append(outcome.content)
            else:
                accepted.append(outcome)
        return accepted


def last_order(execution_context) -> str | None:
    """注入查询：即使在工具调用之后，也返回用户最新的文本。"""
    for message in reversed(execution_context.messages):
        if message["role"] == "user":
            text = " ".join(b["text"] for b in message["content"] if "text" in b).strip()
            if text:
                return text
    return None


def create_store(name: str, data_extractor: ExtractorWithoutCredentials | None = None) -> FileMemoryStore:
    data_extraction: ExtractionConfig | bool = True
    if data_extractor is not None:
        data_extraction = ExtractionConfig(extractor=data_extractor, filter=MemoryMessageFilter(exclude=["toolUse", "toolResult"]))
    return FileMemoryStore(name=name, storage=LocalFileStorage(str(FOLDER)), extraction=data_extraction)


def facts(name: str) -> str:
    files = sorted((FOLDER / "memory" / name).glob("*.md"))
    return "\n".join(f"  [{a.name}] {a.read_text(encoding='utf-8').strip()}" for a in files) or "  （无）"


def main() -> None:
    shutil.rmtree(FOLDER, ignore_errors=True)

    for name, data_extractor in (("pattern", None), ("controlled", ExtractorWithoutCredentials())):
        memory_store = MemoryManager(stores=[create_store(name, data_extractor)])
        agent = create_assistant(tools=[runbook_read], memory_manager=memory_store)
        with Stopwatch() as c:
            outcome = agent(CONVERSATION)
        print(f"=== 提取器 {name}")
        print(f"回答：{str(outcome).strip()[:300]}")
        print(take_measurement(f"对话（{name}）", outcome, c.seconds).line())
        text = facts(name)
        print(f"已保存的事实：\n{text}")
        print(
            f"包含 BRT 规则：{'BRT' in text}  |  包含 token：{SECRET in text or 'pd_live' in text}  |  "
            f"包含今天的值班信息：{'18h' in text or '18:00' in text}"
        )
        if data_extractor is not None:
            print(f"被代码规则拦截：{len(data_extractor.blocked)} {data_extractor.blocked}")
        print()

    # 第二天：一个使用受控 store 的新智能体收到一个未提及时区的请求。
    for label, dependency_injection in (("默认注入", True), ("每次调用都注入", MemoryInjectionConfig(trigger="everyTurn", query=last_order))):
        memory_store = MemoryManager(stores=[create_store("controlled", ExtractorWithoutCredentials())], injection=dependency_injection)
        agent = create_assistant(memory_manager=memory_store)
        with Stopwatch() as c:
            outcome = agent("请用 3 行写出 INC-4127 的状态记录，并包含开始时间。")
        text = str(outcome).strip()
        print(f"=== 第二天，{label}\n{text}\n")
        print(take_measurement(f"第二天（{label}）", outcome, c.seconds).line())
        print(f"未被要求就使用了 BRT：{'BRT' in text}\n")


if __name__ == "__main__":
    main()
