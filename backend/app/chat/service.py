import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid5

from app.chat.errors import ChatError
from app.chat.followup import clean_query, make_query_prompt, rule_query
from app.chat.history import TurnLocks, request_hash
from app.chat.llm import NAMES, failure_label, other_name, provider_failure
from app.chat.prompt import INSUFFICIENT, MARKER, PromptTooLarge, make_prompt, no_results
from app.contracts import (
    ChatResponse,
    ChatTurn,
    Citation,
    ContextPassage,
    LlmAnswer,
    RetrievalQuery,
    citation_markers,
)

CONVERSATION_NAMESPACE = UUID("104a4d3e-049c-4cd1-bf39-7a94874b7650")
# A rewrite that failed with these errors means the answer would fail the same way.
BLOCKING_FAILURES = {"llm_unavailable", "llm_quota_exceeded"}
logger = logging.getLogger(__name__)


def validated_answer(raw, passages):
    raw = LlmAnswer.model_validate(raw)
    try:
        used = citation_markers(raw.answer)
    except ValueError:
        return INSUFFICIENT, [], "none", "invalid_citations"
    declared = set(raw.cited_sources)
    allowed = set(range(1, len(passages) + 1))
    if raw.status == "insufficient_evidence":
        return INSUFFICIENT, [], "none", None
    # Text is retained only if the complete citation structure is valid.
    if not used or used != declared or not used <= allowed:
        return INSUFFICIENT, [], "none", "invalid_citations"
    citations = []
    for marker in sorted(used):
        item = passages[marker - 1]
        doc = item.document
        patent_id = next(
            (
                getattr(i, "publication_id", None)
                for i in doc.identities
                if getattr(i, "publication_id", None)
            ),
            None,
        )
        citations.append(
            Citation(
                marker=marker,
                document_id=doc.document_id,
                passage_id=item.passage.passage_id,
                title=doc.title,
                document_type=doc.document_type,
                content_level=doc.content_level,
                source_url=doc.source_url,
                doi=doc.doi,
                publication_id=patent_id,
                publication_date=doc.publication_date,
            )
        )
    levels = {c.content_level for c in citations}
    level = (
        "mixed" if len(levels) > 1 else ("abstract" if "abstract" in levels else "metadata_only")
    )
    answer = MARKER.sub(lambda m: "".join(f"[{int(n)}]" for n in m[1].split(",")), raw.answer)
    return answer, citations, level, None


class ChatService:
    def __init__(self, settings, config, history, retrieve, llm_factory):
        self.settings, self.config, self.history = settings, config, history
        self.retrieve, self.llm_factory = retrieve, llm_factory
        self.locks = TurnLocks()

    async def answer(self, request):
        selected = request.provider or self.config.default_provider
        options = self.config.provider(selected)
        try:
            async with asyncio.timeout(options.operation_timeout_seconds):
                async with self.locks.hold(("request", request.request_id)):
                    saved = await self.history.lookup(request)
                    if saved:
                        return saved.response
                    conversation = request.conversation_id or uuid5(
                        CONVERSATION_NAMESPACE, str(request.request_id)
                    )
                    async with self.locks.hold(("conversation", conversation)):
                        return await self._answer(request, conversation, selected, options)
        except TimeoutError:
            # The deadline may expire while the turn is being saved: only the same
            # request_id can tell whether it was stored.
            raise ChatError(
                504,
                "chat_timeout",
                f"La operación superó el plazo de {options.operation_timeout_seconds:g} s. "
                "Reintenta el mismo envío: si la respuesta llegó a guardarse, se recupera "
                "sin generarla otra vez.",
            ) from None

    @asynccontextmanager
    async def provider(self, options):
        name = NAMES[options.provider]
        try:
            provider = self.llm_factory(self.settings, options)
        except ChatError:
            raise
        except Exception as exc:
            logger.warning("No se pudo iniciar %s: %s", options.provider, failure_label(exc))
            raise ChatError(503, "llm_unavailable", f"No se pudo iniciar {name}.") from None
        try:
            yield provider
        finally:
            try:
                await provider.aclose()
            except Exception as exc:
                logger.warning("No se pudo cerrar %s: %s", options.provider, failure_label(exc))
                raise ChatError(
                    502, "llm_failed", f"No se pudo cerrar la operación con {name}."
                ) from None

    async def retrieval_query(self, request, history, options):
        """Standalone query for a follow-up, plus the provider error that prevented it."""
        if not history or not self.config.max_history_turns:
            return RetrievalQuery(text=request.question, method="question"), None
        prompt, data = make_query_prompt(
            request.question,
            history,
            max_history_turns=self.config.max_history_turns,
            max_prompt_chars=options.max_prompt_chars,
        )
        try:
            async with self.provider(options) as provider:
                async with asyncio.timeout(options.rewrite_timeout_seconds):
                    text = await provider.query(prompt, data)
            return RetrievalQuery(text=clean_query(text), method="model"), None
        except Exception as exc:
            failure = provider_failure(exc, options)
            logger.warning(
                "Reformulación con %s fallida, se usa la regla: %s (%s)",
                options.provider,
                failure.code,
                failure_label(exc),
            )
            return RetrievalQuery(
                text=rule_query(request.question, history), method="rule"
            ), failure

    async def generate(self, request, query, passages, history, options):
        name = NAMES[options.provider]
        try:
            prompt, evidence = make_prompt(
                request.question,
                passages,
                history,
                max_history_turns=self.config.max_history_turns,
                max_prompt_chars=options.max_prompt_chars,
                retrieval_query=query.text,
            )
        except PromptTooLarge:
            limit = f"{options.max_prompt_chars:,}".replace(",", ".")
            other = next(
                o for o in (self.config.gemini, self.config.local) if o.provider != options.provider
            )
            advice = (
                f" o elige {other_name(options)}, que admite más texto"
                if other.max_prompt_chars > options.max_prompt_chars
                else ""
            )
            raise ChatError(
                422,
                "prompt_budget_exceeded",
                f"La pregunta y los fragmentos recuperados superan el límite de entrada de "
                f"{name} ({limit} caracteres). Acorta la pregunta{advice}.",
            ) from None
        try:
            async with self.provider(options) as provider:
                async with asyncio.timeout(options.timeout_seconds):
                    return await provider.answer(prompt, evidence)
        except Exception as exc:
            failure = provider_failure(exc, options)
            logger.warning(
                "Respuesta con %s fallida: %s (%s)",
                options.provider,
                failure.code,
                failure_label(exc),
            )
            raise failure from None

    async def _answer(self, request, conversation, selected, options):
        history = await self.history.read(
            conversation, limit=max(1, self.config.max_history_turns), descending=True
        )
        history.reverse()
        if request.conversation_id and not history:
            raise ChatError(
                404, "conversation_not_found", "La conversación no existe. Inicia una nueva."
            )
        generation = history[-1].response.index_generation if history else request.index_generation
        if history and request.index_generation and request.index_generation != generation:
            raise ChatError(
                409,
                "conversation_generation_mismatch",
                "La conversación conserva su versión del corpus. Inicia una nueva para cambiarla.",
            )
        query, failure = await self.retrieval_query(request, history, options)
        # The generation stays pinned by the first turn; filters and mode come from this send.
        params = request.retrieval(self.config.default_mode, query.text)
        params.index_generation = generation
        # Only this read-only corpus work runs in a thread. After cancellation it cannot
        # call the provider or persist a turn; the surrounding reader closes its client.
        ranking = await asyncio.to_thread(self.retrieve, params, self.config.top_k)
        passages = ranking.results
        answer, citations, level, reason = no_results(params), [], "none", None
        model = used = None
        if passages:
            if failure and failure.code in BLOCKING_FAILURES:
                raise failure
            raw = await self.generate(request, query, passages, history, options)
            model, used = options.model, selected
            answer, citations, level, reason = validated_answer(raw, passages)
        cited = {c.marker for c in citations}
        response = ChatResponse(
            conversation_id=conversation,
            turn_id=request.request_id,
            turn_index=history[-1].response.turn_index + 1 if history else 1,
            index_generation=ranking.generation_id,
            mode=params.mode,
            retrieval_query=query,
            status="answered" if citations else "insufficient_evidence",
            evidence_level=level,
            answer=answer,
            citations=citations,
            model=model,
            provider=used,
            created_at=datetime.now(UTC),
            context=[
                ContextPassage(
                    rank=i,
                    document_id=p.document.document_id,
                    passage_id=p.passage.passage_id,
                    text_sha256=p.passage.text_sha256,
                    score=p.score,
                    content_level=p.document.content_level,
                    cited=i in cited,
                )
                for i, p in enumerate(passages, 1)
            ],
        )
        await self.history.save(
            ChatTurn(
                request=request,
                request_sha256=request_hash(request),
                response=response,
                rejection_reason=reason,
            )
        )
        return response
