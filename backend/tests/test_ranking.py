"""Ranking a través de su interfaz; vectores sintéticos, sin evaluar relevancia."""

import hashlib

import pytest
from app.catalog.generations import GenerationUnavailable, pin_generation
from app.contracts import RetrievalParams
from app.core.config import embedding_config
from app.search.ranking import ModelUnavailable, QueryNotEncodable, SearchModeUnavailable, rank
from test_search_flow import Encoder, indexed  # noqa: F401


def active(env):
    return pin_generation(env.client, env.settings.data_dir, embedding_config())


def documents_and_scores(ranking):
    return [(item.document.document_id.int, item.score) for item in ranking.results]


def test_window_counts_and_valid_results(indexed):  # noqa: F811
    pinned = active(indexed)
    query = RetrievalParams(q="caída", document_type="all")
    full = rank(indexed.client, pinned, Encoder(), query, limit=3)
    assert full.generation_id == pinned.generation_id
    assert (full.filtered_count, full.matched_count) == (3, 3)
    # Los vectores sintéticos empatan los fragmentos del documento 1: se comparan documentos.
    assert [document for document, _ in documents_and_scores(full)] == [1, 3, 2]
    head = rank(indexed.client, pinned, Encoder(), query, limit=2)
    second = rank(indexed.client, pinned, Encoder(), query, offset=1, limit=1)
    assert documents_and_scores(head) == documents_and_scores(full)[:2]
    assert documents_and_scores(second) == documents_and_scores(full)[1:2]
    beyond = rank(indexed.client, pinned, Encoder(), query, offset=3, limit=5)
    assert beyond.results == [] and (beyond.filtered_count, beyond.matched_count) == (3, 3)
    for item in full.results:
        assert item.passage.document_id == item.document.document_id
        assert hashlib.sha256(item.passage.text.encode()).hexdigest() == item.passage.text_sha256
    review = rank(
        indexed.client,
        pinned,
        Encoder(),
        RetrievalParams(q="fall", publication_type="review"),
        limit=5,
    )
    assert review.filtered_count == 1 and len(review.results) == 1
    assert review.results[0].document.content_level == "metadata"


def test_corrupt_winning_passage_is_rejected_inside_the_window(indexed):  # noqa: F811
    pinned = active(indexed)
    review = RetrievalParams(q="fall", publication_type="review")
    item = rank(indexed.client, pinned, Encoder(), review, limit=1).results[0]
    changed = item.passage.model_dump(mode="json") | {"text": "Tampered"}
    indexed.client.set_payload(
        pinned.passages_collection,
        {"passage": changed},
        points=[str(item.passage.passage_id)],
        wait=True,
    )
    every = RetrievalParams(q="fall", document_type="all")
    # Como el chat (primeros k) y como una página de la búsqueda que lo contiene.
    for query, window in ((review, {"limit": 1}), (every, {"offset": 2, "limit": 1})):
        with pytest.raises(GenerationUnavailable, match="incoherente"):
            rank(indexed.client, pinned, Encoder(), query, **window)
    # Solo se verifica la ventana: la página anterior sigue disponible.
    assert len(rank(indexed.client, pinned, Encoder(), every, limit=2).results) == 2


def test_preconditions_and_error_precedence(indexed):  # noqa: F811
    pinned = active(indexed)
    assert pinned.manifest.bm25 is None
    # Una Generación sin BM25 se rechaza sin mirar el codificador ni tocar Qdrant.
    for mode in ("lexical", "hybrid"):
        with pytest.raises(SearchModeUnavailable):
            rank(None, pinned, None, RetrievalParams(q="fall", mode=mode), limit=1)
    # Sin codificador el modo semántico falla aunque los filtros no dejen documentos.
    empty = RetrievalParams(q="fall", date_from="2099-01-01")
    with pytest.raises(ModelUnavailable):
        rank(indexed.client, pinned, None, empty, limit=1)
    nothing = rank(indexed.client, pinned, Encoder(), empty, limit=1)
    assert (nothing.filtered_count, nothing.matched_count, nothing.results) == (0, 0, [])
    for window in ({"limit": 0}, {"limit": 1, "offset": -1}):
        with pytest.raises(ValueError, match="ventana"):
            rank(indexed.client, pinned, Encoder(), RetrievalParams(q="fall"), **window)

    class Unencodable(Encoder):
        def query_vector(self, text):
            raise ValueError("Texto excede el presupuesto")

    with pytest.raises(QueryNotEncodable):
        rank(indexed.client, pinned, Unencodable(), RetrievalParams(q="fall"), limit=1)
