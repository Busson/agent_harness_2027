"""Escolha do modelo usado em todos os scripts do curso.

O modelo vem da variável de ambiente STRANDS_MODEL, no formato "provedor/nome",
o mesmo que o Strands harness aceita em create_harness(model=...). Exemplos:

    bedrock/global.anthropic.claude-opus-5
    anthropic/claude-sonnet-5-5
    openai/gpt-5.6-luna
    google/gemini-3.5-flash
    ollama/llama3.2
    litellm/<qualquer modelo do LiteLLM>

Sem provedor (só o id), o Strands entende que é um id do Amazon Bedrock.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from strands.models.model import Model

# Lê source/.env (um só para as quatro línguas), se existir. O .env sempre ganha: uma variável com o mesmo nome
# já definida no terminal (por exemplo, uma OPENAI_API_KEY antiga salva no Windows)
# é substituída pelo valor do .env.
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)

MODELO_PADRAO = "anthropic/claude-sonnet-5-5"


def nome_do_modelo(variavel: str = "STRANDS_MODEL") -> str:
    """Devolve o "provedor/nome" configurado no ambiente."""
    return os.environ.get(variavel) or MODELO_PADRAO


def criar_modelo(spec: str | None = None, max_tokens: int = 4096) -> Model:
    """Cria o modelo a partir de "provedor/nome".

    Cada provedor tem a sua classe no SDK; o resto do agente não muda quando
    o modelo muda. Esse é o ponto do módulo 1.
    """
    spec = spec or nome_do_modelo()
    provedor, _, nome = spec.partition("/")
    if not nome:
        provedor, nome = "bedrock", spec

    if provedor == "bedrock":
        from strands.models.bedrock import BedrockModel

        return BedrockModel(model_id=nome, max_tokens=max_tokens)
    if provedor == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(model_id=nome, max_tokens=max_tokens)
    if provedor == "openai":
        # API Responses: com ela, os modelos de raciocínio da OpenAI (GPT-5 em diante)
        # usam ferramentas sem desligar o raciocínio. Na API de Chat Completions
        # (OpenAIModel), o Strands desliga o raciocínio para poder usar ferramentas.
        from strands.models.openai_responses import OpenAIResponsesModel

        return OpenAIResponsesModel(model_id=nome, params={"max_output_tokens": max_tokens})
    if provedor == "google":
        from strands.models.gemini import GeminiModel

        return GeminiModel(model_id=nome, params={"max_output_tokens": max_tokens})
    if provedor == "ollama":
        from strands.models.ollama import OllamaModel

        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return OllamaModel(host=host, model_id=nome, max_tokens=max_tokens)
    if provedor == "litellm":
        from strands.models.litellm import LiteLLMModel

        return LiteLLMModel(model_id=nome, params={"max_tokens": max_tokens})
    raise ValueError(
        f"Provedor desconhecido: {provedor!r}. Use bedrock, anthropic, openai, google, ollama ou litellm."
    )
