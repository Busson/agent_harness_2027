"""Choice of the model used in all course scripts.

The model comes from the STRANDS_MODEL environment variable, in the "provider/name"
format, the same format accepted by the Strands harness in create_harness(model=...). Examples:

    bedrock/global.anthropic.claude-opus-5
    anthropic/claude-sonnet-5-5
    openai/gpt-5.6-luna
    google/gemini-3.5-flash
    ollama/llama3.2
    litellm/<any LiteLLM model>

Without a provider (just the id), Strands assumes it is an Amazon Bedrock id.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from strands.models.model import Model

# Reads source/.env (one file for all four languages), if it exists. The .env file always takes precedence: a variable with the same name
# already defined in the terminal (for example, an old OPENAI_API_KEY saved on Windows)
# is replaced by the value from .env.
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)

DEFAULT_MODEL = "anthropic/claude-sonnet-5-5"


def model_label(variable: str = "STRANDS_MODEL") -> str:
    """Returns the "provider/name" configured in the environment."""
    return os.environ.get(variable) or DEFAULT_MODEL


def build_model(spec: str | None = None, max_tokens: int = 4096) -> Model:
    """Creates the model from "provider/name".

    Each provider has its own class in the SDK; the rest of the agent does not change
    when the model changes. This is the point of Module 1.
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
        # API Responses: with it, OpenAI's reasoning models (GPT-5 onward)
        # use tools without disabling reasoning. In the Chat Completions API
        # (OpenAIModel), Strands disables reasoning so it can use tools.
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
        f"Unknown provider: {provider!r}. Use bedrock, anthropic, openai, google, ollama, or litellm."
    )
