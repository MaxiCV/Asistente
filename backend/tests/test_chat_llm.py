import asyncio
import json
import subprocess
import sys

import httpx
import pytest
from app.chat.errors import ChatError
from app.chat.followup import make_query_prompt
from app.chat.llm import GeminiAnswerer, OllamaAnswerer, provider_failure, provider_problem
from app.chat.prompt import make_prompt
from app.contracts import ChatConfig
from app.core.config import Settings
from google.genai import errors, types
from test_chat_service import passages


def prompt_for(config):
    return make_prompt(
        "Pregunta",
        passages(),
        [],
        max_history_turns=4,
        max_prompt_chars=config.max_prompt_chars,
    )


@pytest.mark.parametrize("outcome", ["ok", "invalid", "quota", "forbidden", "timeout"])
def test_real_adapter_with_mock_transport(outcome):
    async def scenario():
        requests = []

        async def handle(request):
            requests.append(request)
            assert request.method == "POST" and "gemini-3.5-flash-lite" in str(request.url)
            body = json.loads(request.content)
            assert "additional_properties" not in request.content.decode()
            assert "additionalProperties" not in request.content.decode()
            assert body["generationConfig"]["maxOutputTokens"] == 2048
            assert body["generationConfig"]["responseMimeType"] == "application/json"
            assert (
                "responseSchema" in body["generationConfig"]
                or "responseJsonSchema" in body["generationConfig"]
            )
            if outcome == "timeout":
                raise httpx.ReadTimeout("synthetic private detail")
            if outcome in ("quota", "forbidden"):
                return httpx.Response(
                    429 if outcome == "quota" else 403,
                    json={
                        "error": {
                            "message": "synthetic private detail",
                            "code": 429 if outcome == "quota" else 403,
                        }
                    },
                )
            text = (
                "not json"
                if outcome == "invalid"
                else json.dumps(
                    {"status": "answered", "answer": "Resumen [1]", "cited_sources": [1]}
                )
            )
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {"role": "model", "parts": [{"text": text}]},
                            "finishReason": "STOP",
                        }
                    ]
                },
            )

        config = ChatConfig().gemini
        settings = Settings(_env_file=None, GEMINI_API_KEY="synthetic-key")
        transport = httpx.MockTransport(handle)
        client = httpx.AsyncClient(transport=transport)
        provider = GeminiAnswerer(
            settings,
            config,
            http_options={
                "httpx_async_client": client,
                "timeout": 30000,
                "retry_options": types.HttpRetryOptions(attempts=1),
            },
        )
        assert requests == []  # Constructor must not look up remote model metadata.
        assert provider.llm._client._api_client._http_options.timeout == 30000
        prompt, evidence = prompt_for(config)
        try:
            if outcome == "ok":
                response = await provider.answer(prompt, evidence)
                assert response.cited_sources == [1]
            else:
                with pytest.raises((errors.APIError, ValueError, httpx.TimeoutException)):
                    await provider.answer(prompt, evidence)
            assert len(requests) == 1  # No SDK retry consuming additional quota.
        finally:
            await provider.aclose()

    asyncio.run(scenario())


def ollama_handler(outcome, requests):
    async def handle(request):
        requests.append(request)
        if outcome == "down":
            raise httpx.ConnectError("synthetic private detail")
        if request.url.path == "/api/tags":
            models = [
                {
                    "name": "qwen2.5:7b",
                    "model": "qwen2.5:7b",
                    "digest": ("b" if outcome == "other_digest" else "a") * 64,
                    "size": 1,
                    "modified_at": "2026-12-09T00:00:00Z",
                }
            ]
            return httpx.Response(200, json={"models": [] if outcome == "missing" else models})
        assert request.url.path == "/api/chat"
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:7b" and body["stream"] is False
        assert body["think"] is False and body["keep_alive"] == "30m"
        assert body["format"]["properties"]["cited_sources"]["type"] == "array"
        assert body["options"] == {"temperature": 0, "num_ctx": 12288, "num_predict": 1024}
        assert [m["role"] for m in body["messages"]] == ["system", "user"]
        if outcome == "timeout":
            raise httpx.ReadTimeout("synthetic private detail")
        if outcome in ("server_error", "gone"):
            # "gone": the model was removed after the availability check.
            status = 500 if outcome == "server_error" else 404
            return httpx.Response(status, json={"error": "synthetic private detail"})
        content = (
            "not json"
            if outcome == "invalid"
            else json.dumps({"status": "answered", "answer": "Resumen [1]", "cited_sources": [1]})
        )
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:7b",
                "created_at": "2026-12-09T00:00:00Z",
                "message": {"role": "assistant", "content": content},
                "done": True,
            },
        )

    return handle


@pytest.mark.parametrize("outcome", ["ok", "invalid", "timeout", "missing", "other_digest", "down"])
def test_ollama_adapter_with_mock_transport(outcome):
    async def scenario():
        requests = []
        config = ChatConfig().local.model_copy(update={"digest": "a" * 64})
        settings = Settings(_env_file=None, ollama_base_url="http://ollama.test:11434")
        provider = OllamaAnswerer(
            settings, config, transport=httpx.MockTransport(ollama_handler(outcome, requests))
        )
        assert requests == []  # Constructing the adapter must not contact Ollama.
        prompt, evidence = prompt_for(config)
        try:
            if outcome == "ok":
                assert (await provider.answer(prompt, evidence)).cited_sources == [1]
                assert [r.url.path for r in requests] == ["/api/tags", "/api/chat"]
                assert requests[0].url.host == "ollama.test"
            elif outcome in ("missing", "other_digest", "down"):
                with pytest.raises(ChatError) as failed:
                    await provider.answer(prompt, evidence)
                assert failed.value.code == "llm_unavailable"
                assert "synthetic" not in failed.value.message
                assert [r.url.path for r in requests] == ["/api/tags"]
            else:
                with pytest.raises((ValueError, httpx.TimeoutException)):
                    await provider.answer(prompt, evidence)
                assert len(requests) == 2  # One model check and one generation, no retries.
        finally:
            await provider.aclose()

    asyncio.run(scenario())


def gemini_with(handler, config):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return GeminiAnswerer(
        Settings(_env_file=None, GEMINI_API_KEY="synthetic-key"),
        config,
        http_options={
            "httpx_async_client": client,
            "timeout": 30000,
            "retry_options": types.HttpRetryOptions(attempts=1),
        },
    )


def gemini_text(text):
    return httpx.Response(
        200,
        json={
            "candidates": [
                {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": "STOP"}
            ]
        },
    )


def gemini_error(code, status, reason=None):
    error = {"code": code, "status": status, "message": "synthetic private detail"}
    if reason:
        error["details"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}]
    return httpx.Response(code, json={"error": error})


GEMINI_REPLIES = {
    "quota": (429, "RESOURCE_EXHAUSTED"),
    "forbidden": (403, "PERMISSION_DENIED"),
    "bad_key": (400, "INVALID_ARGUMENT", "API_KEY_INVALID"),
    "missing_model": (404, "NOT_FOUND"),
    "overloaded": (503, "UNAVAILABLE"),
}


@pytest.mark.parametrize(
    "outcome,status,code,text",
    [
        ("quota", 429, "llm_quota_exceeded", "Espera unos minutos o elige el modelo local"),
        ("forbidden", 503, "llm_unavailable", "rechazó la clave configurada"),
        ("bad_key", 503, "llm_unavailable", "rechazó la clave configurada"),
        ("missing_model", 503, "llm_unavailable", "no ofrece el modelo gemini-3.5-flash-lite"),
        ("overloaded", 502, "llm_failed", "no pudo completar la respuesta"),
        ("timeout", 502, "llm_failed", "no respondió dentro del plazo de 30 s"),
        ("offline", 503, "llm_unavailable", "No se pudo conectar con Gemini"),
        ("invalid", 502, "llm_failed", "respuesta con formato inválido"),
    ],
)
def test_gemini_failures_become_clear_api_errors(outcome, status, code, text, caplog):
    async def handle(request):
        if outcome == "timeout":
            raise httpx.ReadTimeout("synthetic private detail")
        if outcome == "offline":
            raise httpx.ConnectError("synthetic private detail")
        if outcome == "invalid":
            return gemini_text("not json")
        return gemini_error(*GEMINI_REPLIES[outcome])

    async def scenario():
        config = ChatConfig().gemini
        provider = gemini_with(handle, config)
        try:
            with pytest.raises(Exception) as raised:
                await provider.answer(*prompt_for(config))
        finally:
            await provider.aclose()
        return provider_failure(raised.value, config)

    failure = asyncio.run(scenario())
    assert (failure.status, failure.code) == (status, code)
    assert text in failure.message
    assert "synthetic" not in failure.message + caplog.text


@pytest.mark.parametrize(
    "outcome,status,code,text",
    [
        ("server_error", 502, "llm_failed", "no pudo completar la respuesta. Reintenta"),
        ("gone", 503, "llm_unavailable", "Falta descargar qwen2.5:7b en Ollama"),
        ("timeout", 502, "llm_failed", "no respondió dentro del plazo de 120 s"),
        ("invalid", 502, "llm_failed", "respuesta con formato inválido"),
        ("down", 503, "llm_unavailable", "Ollama no responde en el servidor"),
    ],
)
def test_ollama_failures_become_clear_api_errors(outcome, status, code, text, caplog):
    async def scenario():
        config = ChatConfig().local.model_copy(update={"digest": "a" * 64})
        settings = Settings(_env_file=None, ollama_base_url="http://ollama.test:11434")
        provider = OllamaAnswerer(
            settings, config, transport=httpx.MockTransport(ollama_handler(outcome, []))
        )
        try:
            with pytest.raises(Exception) as raised:
                await provider.answer(*prompt_for(config))
        finally:
            await provider.aclose()
        return provider_failure(raised.value, config)

    failure = asyncio.run(scenario())
    assert (failure.status, failure.code) == (status, code)
    assert text in failure.message
    if code == "llm_failed":
        assert "elige Gemini" in failure.message or "Reintenta el mismo envío" in failure.message
    assert "synthetic" not in failure.message + caplog.text


def test_adapters_write_standalone_queries_with_structured_output():
    standalone = "sensores para detectar caídas probados en el hogar"
    prompt, data = make_query_prompt(
        "¿Y cuáles se probaron en casa?", [], max_history_turns=4, max_prompt_chars=40000
    )

    async def scenario():
        bodies = []

        async def gemini(request):
            bodies.append(json.loads(request.content))
            return gemini_text(json.dumps({"query": standalone}))

        provider = gemini_with(gemini, ChatConfig().gemini)
        try:
            assert await provider.query(prompt, data) == standalone
        finally:
            await provider.aclose()
        generation = bodies[0]["generationConfig"]
        assert generation["responseMimeType"] == "application/json"
        schema = generation.get("responseSchema") or generation.get("responseJsonSchema")
        assert "query" in json.dumps(schema) and "cited_sources" not in json.dumps(schema)

        requests = []

        async def local(request):
            requests.append(request)
            if request.url.path == "/api/tags":
                return await ollama_handler("ok", [])(request)
            body = json.loads(request.content)
            assert list(body["format"]["properties"]) == ["query"]
            # Rewriting rules travel as the system message; question and history as data.
            assert [m["role"] for m in body["messages"]] == ["system", "user"]
            assert body["messages"][0]["content"].startswith("Preparas búsquedas")
            assert json.loads(body["messages"][1]["content"])["question"].startswith("¿Y")
            return httpx.Response(
                200,
                json={
                    "model": "qwen2.5:7b",
                    "created_at": "2026-12-09T00:00:00Z",
                    "message": {"role": "assistant", "content": json.dumps({"query": standalone})},
                    "done": True,
                },
            )

        config = ChatConfig().local.model_copy(update={"digest": "a" * 64})
        settings = Settings(_env_file=None, ollama_base_url="http://ollama.test:11434")
        local_provider = OllamaAnswerer(settings, config, transport=httpx.MockTransport(local))
        try:
            assert await local_provider.query(prompt, data) == standalone
        finally:
            await local_provider.aclose()
        # The pinned model and digest are checked before rewriting, as before answering.
        assert [r.url.path for r in requests] == ["/api/tags", "/api/chat"]

    asyncio.run(scenario())


def test_provider_probe_reports_reasons_without_generating():
    async def scenario():
        config = ChatConfig()
        assert await provider_problem(Settings(_env_file=None, GEMINI_API_KEY=None), config.gemini)
        keyed = Settings(_env_file=None, GEMINI_API_KEY="synthetic-key")
        assert await provider_problem(keyed, config.gemini) is None
        for outcome, expected in (("ok", None), ("missing", "Falta descargar")):
            requests = []
            transport = httpx.MockTransport(ollama_handler(outcome, requests))
            pinned = config.local.model_copy(update={"digest": "a" * 64})
            problem = await provider_problem(keyed, pinned, transport=transport)
            assert problem is None if expected is None else problem.startswith(expected)
            assert [r.url.path for r in requests] == ["/api/tags"]

    asyncio.run(scenario())


def test_api_import_and_openapi_are_offline():
    script = """import socket
attempts = []
def blocked(*args, **kwargs):
    attempts.append(True)
    raise RuntimeError("External network forbidden in offline import")
socket.socket.connect = blocked
from app.main import create_app
from app.core.config import Settings
assert "/api/v1/chat" in create_app(Settings(_env_file=None)).openapi()["paths"]
assert not attempts
print("offline-ok")
"""
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=40
    )
    assert result.returncode == 0, result.stderr
    assert "offline-ok" in result.stdout
