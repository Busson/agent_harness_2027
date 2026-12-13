"""Elección del modelo utilizado en todos los scripts del curso.

El modelo proviene de la variable de entorno STRANDS_MODEL, en el formato "proveedor/nombre",
el mismo que Strands harness acepta en create_harness(model=...). Ejemplos:

    bedrock/global.anthropic.claude-opus-5
    anthropic/claude-sonnet-5-5
    openai/gpt-5.6-luna
    google/gemini-3.5-flash
    ollama/llama3.2
    litellm/<cualquier modelo de LiteLLM>

Sin proveedor (solo el id), Strands entiende que es un id de Amazon Bedrock.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from strands.models.model import Model

# Lee source/.env (uno solo para los cuatro idiomas), si existe. El .env siempre gana: una variable con el mismo nombre
# ya definida en la terminal (por ejemplo, una OPENAI_API_KEY antigua guardada en Windows)
# se reemplaza por el valor del .env.
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=True)

MODELO_PREDETERMINADO = "anthropic/claude-sonnet-5-5"


def nombre_del_modelo(variable: str = "STRANDS_MODEL") -> str:
    """Devuelve el "proveedor/nombre" configurado en el entorno."""
    return os.environ.get(variable) or MODELO_PREDETERMINADO


def crear_modelo(spec: str | None = None, max_tokens: int = 4096) -> Model:
    """Crea el modelo a partir de "proveedor/nombre".

    Cada proveedor tiene su clase en el SDK; el resto del agente no cambia cuando
    cambia el modelo. Ese es el objetivo del módulo 1.
    """
    spec = spec or nombre_del_modelo()
    proveedor, _, nombre = spec.partition("/")
    if not nombre:
        proveedor, nombre = "bedrock", spec

    if proveedor == "bedrock":
        from strands.models.bedrock import BedrockModel

        return BedrockModel(model_id=nombre, max_tokens=max_tokens)
    if proveedor == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(model_id=nombre, max_tokens=max_tokens)
    if proveedor == "openai":
        # API Responses: con ella, los modelos de razonamiento de OpenAI (GPT-5 en adelante)
        # usan herramientas sin desactivar el razonamiento. En la API de Chat Completions
        # (OpenAIModel), Strands desactiva el razonamiento para poder usar herramientas.
        from strands.models.openai_responses import OpenAIResponsesModel

        return OpenAIResponsesModel(model_id=nombre, params={"max_output_tokens": max_tokens})
    if proveedor == "google":
        from strands.models.gemini import GeminiModel

        return GeminiModel(model_id=nombre, params={"max_output_tokens": max_tokens})
    if proveedor == "ollama":
        from strands.models.ollama import OllamaModel

        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        return OllamaModel(host=host, model_id=nombre, max_tokens=max_tokens)
    if proveedor == "litellm":
        from strands.models.litellm import LiteLLMModel

        return LiteLLMModel(model_id=nombre, params={"max_tokens": max_tokens})
    raise ValueError(
        f"Proveedor desconocido: {proveedor!r}. Usa bedrock, anthropic, openai, google, ollama o litellm."
    )
