"""Follow-up rewriting, its deterministic fallback and the errors around it (SCRUM-21)."""

import asyncio
import json
from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.chat.errors import ChatError
from app.chat.followup import (
    MAX_MODEL_QUERY_CHARS,
    MAX_QUERY_CHARS,
    RULE_PREFIX_CHARS,
    clean_query,
    make_query_prompt,
    rule_query,
)
from app.chat.history import ChatHistoryStore
from app.chat.prompt import SYSTEM, no_results
from app.chat.service import ChatService
from app.contracts import ChatConfig, ChatRequest, RetrievalParams
from app.core.config import Settings
from qdrant_client import AsyncQdrantClient
from test_chat_api import Answers
from test_chat_service import passages

FIRST = "¿Qué sensores se utilizan para detectar caídas en el hogar?"
FOLLOWUP = "¿Y cuáles se probaron en casa?"


def turn(question, answer="Resumen [1]", query=None, status="answered"):
    return SimpleNamespace(
        request=SimpleNamespace(question=question),
        response=SimpleNamespace(
            retrieval_query=SimpleNamespace(text=query) if query else None,
            answer=answer,
            status=status,
        ),
    )


def test_rule_query_keeps_the_previous_topic_within_limits():
    assert rule_query(FOLLOWUP, []) == FOLLOWUP
    assert rule_query(FOLLOWUP, [turn(FIRST)]) == f"{FIRST} {FOLLOWUP}"
    # A saved standalone query is preferred over the previous (maybe elliptical) question.
    assert rule_query("¿Y en patentes?", [turn(FOLLOWUP, query="sensores probados en casa")]) == (
        "sensores probados en casa ¿Y en patentes?"
    )
    assert rule_query(FIRST, [turn(FIRST)]) == FIRST
    long = rule_query(FOLLOWUP, [turn("palabra " * 100)])
    prefix = long.removesuffix(f" {FOLLOWUP}")
    assert len(prefix) <= RULE_PREFIX_CHARS and prefix.split() == ["palabra"] * len(prefix.split())
    question = "x" * (MAX_QUERY_CHARS - 5)
    assert len(rule_query(question, [turn(FIRST)])) <= MAX_QUERY_CHARS


def test_clean_query_rejects_answers_and_empty_output():
    assert clean_query("  «sensores   de caídas\nen el hogar» ") == "sensores de caídas en el hogar"
    for text in ("", ' " ', "x" * (MAX_MODEL_QUERY_CHARS + 1)):
        with pytest.raises(ValueError):
            clean_query(text)


def test_query_prompt_bounds_history_and_treats_it_as_data():
    history = [turn(f"Pregunta {n}", answer="Texto [1] " + "palabra " * 120) for n in range(5)]
    history.append(
        turn("Sin evidencia", answer="No hay evidencia…", status="insufficient_evidence")
    )
    prompt, data = make_query_prompt(
        "¿Y {untrusted}?", history, max_history_turns=4, max_prompt_chars=40000
    )
    value = json.loads(data)
    assert [h["question"] for h in value["history"]] == [
        "Pregunta 2",
        "Pregunta 3",
        "Pregunta 4",
        "Sin evidencia",
    ]
    assert "answer" not in value["history"][-1]  # Boilerplate adds no topic to resolve.
    assert all("[1]" not in h["answer"] and len(h["answer"]) <= 501 for h in value["history"][:3])
    assert "{untrusted}" in prompt.format(data=data)
    _, small = make_query_prompt("¿Y?", history, max_history_turns=4, max_prompt_chars=2000)
    assert len(json.loads(small)["history"]) < 4


def test_no_results_suggests_what_to_change():
    base = {"q": "sensores", "document_type": "all"}
    filtered = no_results(RetrievalParams(**base, date_from=date(2030, 1, 1)))
    assert "Amplía o quita los filtros" in filtered
    assert "Amplía" in no_results(RetrievalParams(q="x", document_type="patent"))
    assert "otras palabras" in no_results(RetrievalParams(**base, mode="lexical"))
    assert "filtros" not in no_results(RetrievalParams(**base, mode="hybrid"))


class Retrieve:
    """Records retrieval parameters; patents return nothing, like the synthetic corpus."""

    def __init__(self):
        self.params = []

    def __call__(self, params, top_k):
        self.params.append(params)
        found = [] if params.document_type == "patent" else passages()
        return SimpleNamespace(generation_id="fixture"), found


def run(scenario, **config):
    async def wrapper():
        settings = Settings(_env_file=None)
        store = ChatHistoryStore(settings, AsyncQdrantClient(":memory:"))
        answers, retrieve = Answers(), Retrieve()
        service = ChatService(
            settings, ChatConfig(default_mode="semantic", **config), store, retrieve, answers
        )
        try:
            await scenario(service, answers, retrieve, store)
        finally:
            await store.aclose()

    asyncio.run(wrapper())


def ask(service, question=FIRST, **kwargs):
    return service.answer(ChatRequest(request_id=uuid4(), question=question, **kwargs))


def test_followup_searches_with_standalone_query_pinned_generation_and_new_filters():
    async def scenario(service, answers, retrieve, store):
        first = await ask(service)
        assert retrieve.params[0].q == FIRST and answers.queries == []
        assert (first.retrieval_query.text, first.retrieval_query.method) == (FIRST, "question")
        second = await ask(
            service,
            FOLLOWUP,
            conversation_id=first.conversation_id,
            document_type="publication",
            date_from=date(2024, 1, 1),
        )
        sent = answers.queries[0]
        assert sent["question"] == FOLLOWUP and sent["history"][0]["question"] == FIRST
        params = retrieve.params[1]
        assert params.q == answers.query_result
        assert (params.document_type, params.date_from) == ("publication", date(2024, 1, 1))
        assert params.index_generation == first.index_generation == second.index_generation
        assert (second.retrieval_query.text, second.retrieval_query.method) == (
            answers.query_result,
            "model",
        )
        evidence = answers.calls[-1]
        assert evidence["question"] == FOLLOWUP
        assert evidence["retrieval_query"] == answers.query_result
        assert "retrieval_query" not in answers.calls[0]
        # The answer prompt names the key it explains.
        assert "retrieval_query" in SYSTEM
        saved = (await store.conversation(first.conversation_id)).turns[-1]
        assert saved.response.retrieval_query == second.retrieval_query

    run(scenario)


@pytest.mark.parametrize("failure", ["timeout", "long_output", "crash"])
def test_failed_rewrite_falls_back_to_rule_and_still_answers(failure, caplog):
    # Built apart from the raise: logged frames show source lines, never exception messages.
    secret = RuntimeError("synthetic-secret-must-not-appear")

    async def scenario(service, answers, retrieve, store):
        first = await ask(service)

        async def query(prompt, data):
            if failure == "timeout":
                await asyncio.sleep(1)
            if failure == "crash":
                raise secret
            return "x" * (MAX_MODEL_QUERY_CHARS + 1)

        answers.query = query
        second = await ask(service, FOLLOWUP, conversation_id=first.conversation_id)
        assert second.retrieval_query.method == "rule"
        assert second.retrieval_query.text == f"{FIRST} {FOLLOWUP}"
        assert retrieve.params[1].q == second.retrieval_query.text
        assert second.status == "answered" and len(answers.calls) == 2
        assert "synthetic-secret" not in caplog.text

    run(scenario, gemini={"rewrite_timeout_seconds": 0.05})


@pytest.mark.parametrize("code,status", [("llm_quota_exceeded", 429), ("llm_unavailable", 503)])
def test_blocking_rewrite_failure_is_reported_once_and_saves_nothing(code, status):
    async def scenario(service, answers, retrieve, store):
        first = await ask(service)

        async def blocked(prompt, data):
            raise ChatError(status, code, "Mensaje del proveedor")

        answers.query = blocked
        request = ChatRequest(
            request_id=uuid4(), question=FOLLOWUP, conversation_id=first.conversation_id
        )
        with pytest.raises(ChatError) as failed:
            await service.answer(request)
        assert failed.value.code == code and len(answers.calls) == 1
        assert len((await store.conversation(first.conversation_id)).turns) == 1
        del answers.query  # The provider recovers: the same send is accepted.
        retried = await service.answer(request)
        assert retried.turn_index == 2 and retried.retrieval_query.method == "model"

    run(scenario)


def test_unavailable_provider_still_saves_a_followup_without_results():
    async def scenario(service, answers, retrieve, store):
        first = await ask(service)
        down = ChatError(503, "llm_unavailable", "Ollama no responde en el servidor.")

        def factory(*_):
            raise down

        service.llm_factory = factory
        empty = await ask(
            service, FOLLOWUP, conversation_id=first.conversation_id, document_type="patent"
        )
        assert empty.status == "insufficient_evidence" and empty.context == []
        assert empty.model is None and empty.retrieval_query.method == "rule"
        assert "Amplía o quita los filtros" in empty.answer
        assert empty.turn_index == 2

    run(scenario)


def test_prompt_budget_is_its_own_error_and_the_same_send_can_be_retried():
    async def scenario(service, answers, retrieve, store):
        request = ChatRequest(request_id=uuid4(), question=FIRST)
        with pytest.raises(ChatError) as failed:
            await service.answer(request)
        error = failed.value
        assert (error.status, error.code) == (422, "prompt_budget_exceeded")
        assert "2.000 caracteres" in error.message and "elige el modelo local" in error.message
        assert answers.calls == [] and answers.closed == 0
        assert not await store.client.collection_exists(store.collection)
        service.config.gemini.max_prompt_chars = 40000
        assert (await service.answer(request)).status == "answered"

    run(scenario, gemini={"max_prompt_chars": 2000})


def test_history_disabled_searches_with_the_question():
    async def scenario(service, answers, retrieve, store):
        first = await ask(service)
        second = await ask(service, FOLLOWUP, conversation_id=first.conversation_id)
        assert (second.retrieval_query.text, second.retrieval_query.method) == (
            FOLLOWUP,
            "question",
        )
        assert answers.queries == [] and retrieve.params[1].q == FOLLOWUP

    run(scenario, max_history_turns=0)
