"""Real-model pilot and recovery drill. Writes only to the separate recovery Qdrant."""

import argparse
import json
import os
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import httpx
from app.catalog.generations import pin_generation
from app.contracts import Document, EmbeddingConfig
from app.core.config import ROOT, Settings
from app.core.files import atomic_json
from app.embeddings.local import LocalEncoder
from app.indexing.build import all_points, build_generation
from app.indexing.publish import publish_generation
from app.ingestion.patent_corpus import select_patents
from qdrant_client import QdrantClient


def points(client, collection):
    return {
        str(p.id): {"payload": p.payload, "vector": p.vector}
        for p in all_points(client, collection, vectors=True)
    }


def check_restored(api, pinned, patents):
    """The API serves the restored generation: manifest count, every patent by ID and search."""
    generation = pinned.generation_id
    corpus = api.get("/corpus").json()
    assert corpus["index_generation"] == generation
    assert corpus["document_count"] == pinned.manifest.document_count
    for patent in patents:
        response = api.get(
            f"/documents/{patent.document_id}", params={"index_generation": generation}
        )
        response.raise_for_status()
        assert Document.model_validate(response.json()["document"]) == patent
    if not patents:
        return []
    modes = ["semantic", "lexical", "hybrid"] if pinned.manifest.bm25 else ["semantic"]
    for mode in modes:
        response = api.get(
            "/documents",
            params={
                "q": patents[0].title[:300],
                "mode": mode,
                "document_type": "patent",
                "page_size": 100,
                "index_generation": generation,
            },
        )
        response.raise_for_status()
        body = response.json()
        assert body["filtered_document_count"] == len(patents)
        assert {hit["document"]["document_type"] for hit in body["results"]} == {"patent"}
        assert str(patents[0].document_id) in {
            hit["document"]["document_id"] for hit in body["results"]
        }
    return modes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--restored",
        type=Path,
        default=Path(os.getenv("RECOVERY_DIR") or "data/recovery/restored"),
        help="Carpeta creada por restore; por defecto, RECOVERY_DIR",
    )
    parser.add_argument("--output", type=Path, default=Path("docs/evidence/scrum-27-recovery.json"))
    args = parser.parse_args()
    restored = ROOT / args.restored
    # La API de recuperación monta este mismo archivo; los pesos restaurados son de esta revisión.
    config = EmbeddingConfig.model_validate_json(
        (restored / "config/embedding.json").read_text("utf-8")
    )
    settings = Settings(
        _env_file=None, ASISTENTE_DATA_DIR=restored / "data", qdrant_url="http://127.0.0.1:6335"
    )
    with (
        closing(QdrantClient(url="http://127.0.0.1:6333", timeout=60)) as original,
        closing(QdrantClient(url=settings.qdrant_url, timeout=60)) as recovered,
        httpx.Client(base_url="http://127.0.0.1:5174/api/v1", timeout=60) as api,
    ):
        old = pin_generation(recovered, settings.data_dir, config)
        original_aliases = original.get_aliases().model_dump()
        originals = {}
        for collection in (old.documents_collection, old.passages_collection):
            originals[collection] = points(original, collection)
            assert originals[collection] == points(recovered, collection)
        response = api.get("/ready")
        response.raise_for_status()
        assert response.json()["index_generation"] == old.generation_id
        patents = []
        if old.manifest.patent_selection_sha256:
            generation_dir = settings.data_dir / "generations" / old.generation_id
            patents = select_patents(settings.data_dir, generation_dir / "patent_selection.json")
        modes = check_restored(api, old, patents)
        encoder = LocalEncoder(settings, config)
        generation = "s14_pilot_" + datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        manifest = build_generation(
            recovered,
            settings,
            config,
            generation,
            settings.data_dir / "snapshots" / old.manifest.snapshot_id,
            ROOT / "corpus/revision_piloto.csv",
            lambda *_: encoder,
        )
        assert manifest["document_count"] == 20 and manifest["abstract_count"] == 18
        try:
            publish_generation(recovered, settings, config, generation)
            corpus = api.get("/corpus").json()
            assert corpus["index_generation"] == generation and corpus["document_count"] == 20
            queries = []
            for query in ("detección de caídas en el hogar", "wearable fall detection at home"):
                response = api.get("/documents", params={"q": query, "page_size": 100})
                response.raise_for_status()
                body = response.json()
                assert body["index_generation"] == generation
                ids = [r["document"]["document_id"] for r in body["results"]]
                assert len(ids) == len(set(ids)) == 20
                queries.append({"query": query, "unique_documents": len(ids)})
        finally:
            publish_generation(recovered, settings, config, old.generation_id, rollback=True)
        check_restored(api, old, patents)
        aliases = {a.alias_name: a.collection_name for a in recovered.get_aliases().aliases}
        assert (aliases.get("documents"), aliases.get("passages")) == (
            old.documents_collection,
            old.passages_collection,
        )
        assert original.get_aliases().model_dump() == original_aliases
        for collection, expected in originals.items():
            assert points(original, collection) == expected
        evidence = {
            "checked_at": datetime.now(UTC).isoformat(),
            "qdrant_version": recovered.info().version,
            "restored_generation": old.generation_id,
            "aliases": {name: aliases[name] for name in ("documents", "passages")},
            "expected_document_count": old.manifest.document_count,
            "all_payloads_and_vectors_equal": True,
            "original_unchanged": True,
            "patents_by_id": [p.identities[0].publication_id for p in patents],
            "patent_search_modes": modes,
            "pilot": manifest,
            "queries": queries,
            "rollback_restores_manifest_count": True,
            "quality_evaluated": False,
        }
        atomic_json(ROOT / args.output, evidence)
        print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
