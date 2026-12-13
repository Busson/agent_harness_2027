"""所有课程脚本使用的模型选择。

模型来自环境变量 STRANDS_MODEL，格式为“提供商/名称”，
与 Strands harness 在 create_harness(model=...) 中接受的格式相同。示例：

    bedrock/global.anthropic.claude-opus-5
    anthropic/claude-sonnet-5-5
    openai/gpt-5.6-luna
    google/gemini-3.5-flash
    ollama/llama3.2
    litellm/<LiteLLM 的任意模型>

如果没有提供提供商（只有 id），Strands 会将其理解为 Amazon Bedrock 的 id。
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from strands.models.model import Model

# 如果存在，则读取 source/.env（四种语言共用一个）。.env 始终优先：终端中已经定义的同名变量
# （例如保存在 Windows 中的旧 OPENAI_API_KEY）会被 .env 中的值替换。
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)

DEFAULT_MODEL = "anthropic/claude-sonnet-5-5"


def model_label(variable: str = "STRANDS_MODEL") -> str:
    """返回环境中配置的“提供商/名称”."""
    return os.environ.get(variable) or DEFAULT_MODEL


def build_model(spec: str | None = None, max_tokens: int = 4096) -> Model:
    """根据“提供商/名称”创建模型。

    每个提供商在 SDK 中都有自己的类；模型更换时，智能体的其余部分无需改变。
    这就是模块 1 的重点。
    """
    spec = spec or model_label()
    provider, _, name = spec.partition("/")
    if not name:
        provider, name = "bedrock", spec

    if provider == "bedrock":
        from strands.models.bedrock import BedrockModel

        return BedrockModel(model_id=name, max_tokens=max_tokens)
    if provider == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(model_id=name, max_tokens=max_tokens)
    if provider == "openai":
        # API Responses：借助它，OpenAI 的推理模型（从 GPT-5 开始）可以在不关闭推理的情况下使用工具。
        # 在 Chat Completions API（OpenAIModel）中，Strands 会关闭推理，以便使用工具。
        from strands.models.openai_responses import OpenAIResponsesModel

        return OpenAIResponsesModel(model_id=name, params={"max_output_tokens": max_tokens})
    if provider == "google":
        from strands.models.gemini import GeminiModel

        return GeminiModel(model_id=name, params={"max_output_tokens": max_tokens})
    if provider == "ollama":
        from strands.models.ollama import OllamaModel

        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return OllamaModel(host=host, model_id=name, max_tokens=max_tokens)
    if provider == "litellm":
        from strands.models.litellm import LiteLLMModel

        return LiteLLMModel(model_id=name, params={"max_tokens": max_tokens})
    raise ValueError(
        f"未知提供商：{provider!r}。请使用 bedrock、anthropic、openai、google、ollama 或 litellm。"
    )
