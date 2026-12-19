from pathlib import Path

from pydantic import ValidationError

from app.contracts import RunRecord, SearchHit, SearchResponse
from app.search.ranking import rank, read_document


def get_document(client, pinned, document_id):
    records = client.retrieve(
        pinned.documents_collection, ids=[str(document_id)], with_payload=True
    )
    return read_document(records[0]) if records else None


def search_documents(client, pinned, encoder, params):
    """Página del Ranking en el contrato de la búsqueda."""
    ranking = rank(
        client,
        pinned,
        encoder,
        params,
        offset=(params.page - 1) * params.page_size,
        limit=params.page_size,
    )
    return SearchResponse(
        mode=params.mode,
        matched_document_count=ranking.matched_count,
        index_generation=ranking.generation_id,
        results=[SearchHit(document=item.document, score=item.score) for item in ranking.results],
        page=params.page,
        page_size=params.page_size,
        has_more=params.page * params.page_size < ranking.matched_count,
        filtered_document_count=ranking.filtered_count,
    )


def latest_run(data_dir: Path):
    records = []
    invalid = False
    for path in (data_dir / "runs").glob("*.json"):
        try:
            records.append(RunRecord.model_validate_json(path.read_text("utf-8")))
        except (OSError, ValidationError):
            invalid = True
    return max(records, key=lambda run: (run.started_at, run.run_id), default=None), invalid
