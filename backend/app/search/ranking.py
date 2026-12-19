"""Ranking de los documentos de la Generación fijada para una consulta.

La búsqueda pagina el Ranking, el chat toma sus primeros documentos como contexto y la
evaluación lee sus IDs: los tres llaman a `rank`. Los tipos del SDK de Qdrant no salen
de este módulo.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, time

from pydantic import ValidationError
from qdrant_client import models

from app.catalog.generations import GenerationUnavailable, PinnedGeneration
from app.contracts import Document, Passage, RetrievalParams
from app.embeddings.bm25 import bm25_document, validate_bm25_collection

# La agrupación exacta pide todos los documentos filtrados en una sola consulta.
MAX_RANKED = 10000


class ModelUnavailable(Exception):
    """El modo pedido necesita el codificador local y no está cargado."""


class SearchModeUnavailable(ValueError):
    """La Generación no admite el modo pedido."""


class QueryNotEncodable(ValueError):
    """El codificador no puede vectorizar la consulta."""


@dataclass(frozen=True)
class RankedDocument:
    """Documento del Ranking con su Fragmento ganador ya verificado."""

    document: Document
    passage: Passage
    score: float


@dataclass(frozen=True)
class Ranking:
    """Ventana del Ranking de una consulta sobre la Generación fijada."""

    generation_id: str
    filtered_count: int  # Documentos que pasan los filtros.
    matched_count: int  # Documentos con algún fragmento que coincide; menos solo en léxico.
    results: list[RankedDocument]


def rank(
    client,
    pinned: PinnedGeneration,
    encoder,
    query: RetrievalParams,
    *,
    limit: int,
    offset: int = 0,
) -> Ranking:
    """Ordena los documentos de `pinned` para `query` y devuelve la ventana pedida.

    Cada documento aparece una vez, con su Fragmento ganador; el orden es por score
    descendente y, a igual score, por ID de documento. Solo se leen y verifican los
    documentos y fragmentos de la ventana. `query.index_generation` no se usa: la
    Generación la fija quien abre `pinned`. En modo léxico `encoder` puede ser None.

    Lanza ValueError si la ventana no es válida; SearchModeUnavailable si la Generación
    no tiene BM25 para el modo; ModelUnavailable si falta el codificador;
    QueryNotEncodable si no puede vectorizar la consulta, y GenerationUnavailable si la
    Generación es incoherente o supera los límites. Los fallos de Qdrant pasan tal cual.
    """
    if limit < 1 or offset < 0:
        raise ValueError("La ventana requiere limit >= 1 y offset >= 0")
    # Antes de tocar Qdrant: una Generación incompatible precede a la falta de modelo.
    if query.mode != "semantic" and pinned.manifest.bm25 is None:
        raise SearchModeUnavailable("La generación no contiene BM25")
    if query.mode != "lexical" and encoder is None:
        raise ModelUnavailable("El modo requiere el codificador local")
    if query.mode != "semantic":
        try:
            validate_bm25_collection(client, pinned.passages_collection)
        except ValueError as exc:
            raise GenerationUnavailable(str(exc)) from exc
    filtered_count, ordered = _ranked_hits(client, pinned, encoder, query)
    return Ranking(
        generation_id=pinned.generation_id,
        filtered_count=filtered_count,
        matched_count=len(ordered),
        results=_read_window(client, pinned, ordered[offset : offset + limit]),
    )


def read_document(point) -> Document:
    """Documento validado de un punto de la colección de documentos."""
    try:
        document = Document.model_validate((point.payload or {}).get("document"))
    except ValidationError as exc:
        raise GenerationUnavailable("Documento indexado inválido") from exc
    if str(document.document_id) != str(point.id):
        raise GenerationUnavailable("Identidad documental incoherente")
    return document


@dataclass(frozen=True)
class _Hit:
    document_id: str
    passage_id: str
    score: float


def _filter(query) -> models.Filter:
    conditions = (
        []
        if query.document_type == "all"
        else [
            models.FieldCondition(
                key="document_type",
                match=models.MatchValue(value=query.document_type),
            )
        ]
    )
    if query.publication_type:
        conditions.append(
            models.FieldCondition(
                key="publication_type",
                match=models.MatchValue(value=query.publication_type),
            )
        )
    if query.date_from or query.date_to:
        conditions.append(
            models.FieldCondition(
                key="publication_date",
                range=models.DatetimeRange(
                    gte=datetime.combine(query.date_from, time.min, UTC)
                    if query.date_from
                    else None,
                    lte=datetime.combine(query.date_to, time.max, UTC) if query.date_to else None,
                ),
            )
        )
    return models.Filter(must=conditions)


def _mode_query(pinned, encoder, query, filters) -> dict:
    if query.mode == "lexical":
        return {"query": bm25_document(query.q, pinned.manifest.bm25), "using": "bm25"}
    try:
        vector = list(encoder.query_vector(query.q))
    except ValueError as exc:
        raise QueryNotEncodable from exc
    if query.mode == "semantic":
        return {"query": vector, "using": "dense"}
    # Recuperar todos los fragmentos de la generación: no truncar grupos antes de paginar.
    limit = pinned.manifest.passage_count
    if limit > MAX_RANKED:
        raise GenerationUnavailable("La fusión exacta admite hasta 10000 fragmentos")
    return {
        "prefetch": [
            models.Prefetch(
                query=vector,
                using="dense",
                filter=filters,
                limit=limit,
                params=models.SearchParams(exact=True),
            ),
            models.Prefetch(
                query=bm25_document(query.q, pinned.manifest.bm25),
                using="bm25",
                filter=filters,
                limit=limit,
            ),
        ],
        "query": models.FusionQuery(fusion=models.Fusion.RRF),
    }


def _ranked_hits(client, pinned, encoder, query) -> tuple[int, list[_Hit]]:
    """Conteo filtrado y orden completo: un fragmento ganador por documento."""
    filters = _filter(query)
    count = client.count(pinned.documents_collection, count_filter=filters, exact=True).count
    if count > MAX_RANKED:
        raise GenerationUnavailable("La colección excede el límite de paginación de esta versión")
    if not count:
        return 0, []
    groups = client.query_points_groups(
        collection_name=pinned.passages_collection,
        **_mode_query(pinned, encoder, query, filters),
        query_filter=filters,
        group_by="document_id",
        group_size=1,
        limit=count,
        search_params=models.SearchParams(exact=True),
        with_payload=False,
        with_vectors=False,
    ).groups
    matched_count = len(groups)
    if (
        (query.mode != "lexical" and matched_count != count)
        or matched_count > count
        or len({str(group.id) for group in groups}) != matched_count
    ):
        raise GenerationUnavailable("Grupos documentales incompletos o duplicados")
    if any(not group.hits for group in groups):
        raise GenerationUnavailable("Grupo sin fragmentos")
    hits = [_Hit(str(group.id), str(group.hits[0].id), group.hits[0].score) for group in groups]
    return count, sorted(hits, key=lambda hit: (-hit.score, hit.document_id))


def _read_window(client, pinned, window) -> list[RankedDocument]:
    """Lee y verifica los documentos y fragmentos ganadores de la ventana."""
    if not window:
        return []
    records = client.retrieve(
        pinned.documents_collection, ids=[hit.document_id for hit in window], with_payload=True
    )
    documents = {str(record.id): read_document(record) for record in records}
    if set(documents) != {hit.document_id for hit in window}:
        raise GenerationUnavailable("Catálogo y fragmentos inconsistentes")
    records = client.retrieve(
        pinned.passages_collection, ids=[hit.passage_id for hit in window], with_payload=True
    )
    points = {str(record.id): record for record in records}
    if set(points) != {hit.passage_id for hit in window}:
        raise GenerationUnavailable("Fragmentos recuperados incompletos")
    results = []
    for hit in window:
        document = documents[hit.document_id]
        passage = _read_passage(points[hit.passage_id], document, pinned)
        results.append(RankedDocument(document, passage, hit.score))
    return results


def _read_passage(point, document, pinned) -> Passage:
    try:
        passage = Passage.model_validate((point.payload or {}).get("passage"))
    except ValidationError as exc:
        raise GenerationUnavailable("Fragmento indexado inválido") from exc
    if (
        str(passage.passage_id) != str(point.id)
        or passage.document_id != document.document_id
        or passage.document_type != document.document_type
        or passage.publication_type != document.publication_type
        or passage.publication_date != document.publication_date
        or passage.token_count > pinned.manifest.embedding.max_tokens
        or hashlib.sha256(passage.text.encode()).hexdigest() != passage.text_sha256
    ):
        raise GenerationUnavailable("Identidad o contenido del fragmento incoherente")
    return passage
