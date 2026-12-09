import asyncio
import os
from typing import Literal

from pydantic import BaseModel

from app.chat.errors import ChatError
from app.contracts import LlmAnswer

NAMES = {"google-genai": "Gemini", "ollama": "el modelo local"}
PROBE_TIMEOUT_SECONDS = 3


class ProviderAnswer(BaseModel):
    """Respuesta estructurada con estado, texto y números de fuentes citadas."""

    # The SDK's Schema transport rejects additionalProperties from extra='forbid'.
    # Keep strict domain validation in LlmAnswer, after provider parsing.

    status: Literal["answered", "insufficient_evidence"]
    answer: str
    cited_sources: list[int]


class LocalAnswer(BaseModel):
    """Mismos campos que ProviderAnswer, con el estado al final."""

    # Ollama's grammar emits keys in schema order. With status first, qwen2.5:7b committed
    # to insufficient_evidence before drafting, even for answers it then cited correctly.

    answer: str
    cited_sources: list[int]
    status: Literal["answered", "insufficient_evidence"]


def unavailable(message):
    return ChatError(503, "llm_unavailable", message)


def gemini_problem(settings):
    if not settings.gemini_api_key:
        return "Configura la clave Gemini para generar respuestas."
    if os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "false":
        return "Este chat utiliza Gemini API con clave de proyecto."
    return None


class GeminiAnswerer:
    def __init__(self, settings, config, *, http_options=None):
        from google.genai import types
        from llama_index.llms.google_genai import GoogleGenAI

        if problem := gemini_problem(settings):
            raise unavailable(problem)
        self.config = config
        self.llm = GoogleGenAI(
            model=config.model,
            api_key=settings.gemini_api_key.get_secret_value(),
            temperature=config.temperature,
            max_tokens=config.max_output_tokens,
            context_window=1_048_576,
            max_retries=0,
            file_mode="inline",
            http_options=http_options
            or types.HttpOptions(
                timeout=int(config.timeout_seconds * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    async def answer(self, prompt, evidence):
        async with asyncio.timeout(self.config.timeout_seconds):
            raw = await self.llm.astructured_predict(ProviderAnswer, prompt, evidence=evidence)
            return LlmAnswer.model_validate(raw.model_dump())

    async def aclose(self):
        # The pinned adapter exposes no close method; close the underlying SDK clients.
        await self.llm._client.aio.aclose()
        self.llm._client.close()


async def ollama_problem(client, config):
    """Describe why the pinned local model cannot answer, or None when it can."""
    try:
        listed = await client.list()
    except Exception:
        return "Ollama no responde en el servidor. Inícialo y reintenta."
    digests = {item.model: item.digest for item in listed.models}
    if config.model not in digests:
        return f"Falta descargar {config.model} en Ollama."
    if config.digest and digests[config.model] != config.digest:
        return f"{config.model} no coincide con la versión fijada en config/chat.json."
    return None


class OllamaAnswerer:
    """Modelo local servido por Ollama, con salida restringida al esquema de LocalAnswer."""

    def __init__(self, settings, config, **client_options):
        from llama_index.llms.ollama import Ollama
        from ollama import AsyncClient

        self.config = config
        # Owning the client lets aclose() release it; the base URL never comes from OLLAMA_HOST.
        self.client = AsyncClient(
            host=settings.ollama_base_url, timeout=config.timeout_seconds, **client_options
        )
        self.llm = Ollama(
            model=config.model,
            base_url=settings.ollama_base_url,
            async_client=self.client,
            temperature=config.temperature,
            context_window=config.context_window,
            request_timeout=config.timeout_seconds,
            keep_alive=config.keep_alive,
            thinking=config.think,
            additional_kwargs={"num_predict": config.max_output_tokens},
        )

    async def answer(self, prompt, evidence):
        async with asyncio.timeout(self.config.timeout_seconds):
            if problem := await ollama_problem(self.client, self.config):
                raise unavailable(problem)
            raw = await self.llm.astructured_predict(LocalAnswer, prompt, evidence=evidence)
            return LlmAnswer.model_validate(raw.model_dump())

    async def aclose(self):
        await self.client.close()


def answerer(settings, config):
    if config.provider == "ollama":
        return OllamaAnswerer(settings, config)
    return GeminiAnswerer(settings, config)


async def provider_problem(settings, config, **client_options):
    """Availability check without generating: key for Gemini, server and model for Ollama."""
    if config.provider != "ollama":
        return gemini_problem(settings)
    from ollama import AsyncClient

    client = AsyncClient(
        host=settings.ollama_base_url, timeout=PROBE_TIMEOUT_SECONDS, **client_options
    )
    try:
        return await ollama_problem(client, config)
    finally:
        await client.close()
