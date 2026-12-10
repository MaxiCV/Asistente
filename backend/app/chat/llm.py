import asyncio
import logging
import os
import traceback
from typing import Literal

import httpx
from pydantic import BaseModel

from app.chat.errors import ChatError
from app.contracts import LlmAnswer

NAMES = {"google-genai": "Gemini", "ollama": "el modelo local"}
PROBE_TIMEOUT_SECONDS = 3
logger = logging.getLogger(__name__)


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


class ProviderQuery(BaseModel):
    """Consulta de búsqueda autónoma para recuperar fragmentos."""

    query: str


def unavailable(message):
    return ChatError(503, "llm_unavailable", message)


def title(name):
    return name[:1].upper() + name[1:]


def other_name(config):
    return NAMES["google-genai" if config.provider == "ollama" else "ollama"]


def failure_label(exc):
    """Exception type and HTTP status for the log, without the provider's message."""
    status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    return f"{type(exc).__name__} {status}" if isinstance(status, int) else type(exc).__name__


def provider_failure(exc, config):
    """API error for an exception raised while a provider generated text.

    Provider messages may echo request details, so neither the response nor the log
    includes them: unexpected failures are logged with their type and frames only.
    """
    if isinstance(exc, ChatError):
        return exc
    from google.genai import errors
    from ollama import ResponseError

    name, other = NAMES[config.provider], other_name(config)
    if isinstance(exc, ConnectionError | httpx.ConnectError | httpx.ConnectTimeout):
        return unavailable(f"No se pudo conectar con {name}. Comprueba el servicio y reintenta.")
    if isinstance(exc, TimeoutError | httpx.TimeoutException):
        return ChatError(
            502,
            "llm_failed",
            f"{title(name)} no respondió dentro del plazo de {config.timeout_seconds:g} s. "
            f"Reintenta el mismo envío o elige {other}.",
        )
    if isinstance(exc, errors.APIError):
        if exc.code == 429:
            return ChatError(
                429,
                "llm_quota_exceeded",
                f"{title(name)} alcanzó su cuota o su límite de solicitudes. "
                f"Espera unos minutos o elige {other}.",
            )
        if exc.code in (401, 403) or "API_KEY_INVALID" in str(exc.details):
            return unavailable(
                f"{title(name)} rechazó la clave configurada o el acceso a {config.model}. "
                "Revisa GEMINI_API_KEY."
            )
        if exc.code == 404:
            return unavailable(f"{title(name)} no ofrece el modelo {config.model}.")
    if isinstance(exc, ResponseError) and exc.status_code == 404:
        return unavailable(f"Falta descargar {config.model} en Ollama.")
    if isinstance(exc, ValueError):
        # Malformed JSON, a schema mismatch or an output outside LlmAnswer's limits.
        return ChatError(
            502,
            "llm_failed",
            f"{title(name)} devolvió una respuesta con formato inválido. Reintenta el mismo envío.",
        )
    if not isinstance(exc, errors.APIError | ResponseError | httpx.HTTPError):
        logger.warning(
            "Fallo no clasificado de %s: %s\n%s",
            config.provider,
            type(exc).__name__,
            "".join(traceback.format_tb(exc.__traceback__, limit=-8)).rstrip(),
        )
    return ChatError(
        502,
        "llm_failed",
        f"{title(name)} no pudo completar la respuesta. Reintenta el mismo envío o elige {other}.",
    )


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

    async def query(self, prompt, data):
        raw = await self.llm.astructured_predict(ProviderQuery, prompt, data=data)
        return raw.query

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

    async def query(self, prompt, data):
        if problem := await ollama_problem(self.client, self.config):
            raise unavailable(problem)
        raw = await self.llm.astructured_predict(ProviderQuery, prompt, data=data)
        return raw.query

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
