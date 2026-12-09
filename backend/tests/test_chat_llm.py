import asyncio
import json
import subprocess
import sys

import httpx
import pytest
from app.chat.errors import ChatError
from app.chat.llm import GeminiAnswerer, OllamaAnswerer, provider_problem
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
