from datetime import UTC, datetime

from app.catalog.generations import (
    collection_names,
    pin_generation,
    read_generation,
)
from app.contracts import GenerationManifest, RunRecord
from app.core.files import atomic_json
from app.core.maintenance import offline_maintenance
from app.indexing.build import validate_collections, writer_lock


def _previous_generation(data_dir, active):
    # Las ejecuciones anteriores a SCRUM-26 solo guardaban el destino.
    runs = sorted(
        (
            RunRecord.model_validate_json(p.read_bytes())
            for p in (data_dir / "runs").glob("publish_*.json")
        ),
        key=lambda run: run.started_at,
        reverse=True,
    )
    if not runs or runs[0].generation_id != active:
        raise ValueError("El historial de publicación no acredita la pareja de rollback")
    for run in runs:
        if run.status != "succeeded":
            break
        if run.generation_id != active:
            return run.generation_id
        if run.previous_generation_id and run.previous_generation_id != active:
            return run.previous_generation_id
    raise ValueError("Falta una generación anterior publicada para rollback")


def retire_generation(client, settings, embedding, generation, *, apply=False):
    names = collection_names(generation)
    root = settings.data_dir
    with writer_lock(root):
        active = pin_generation(client, root, embedding)
        if generation == active.generation_id:
            raise ValueError("No se puede retirar la generación activa")
        previous = _previous_generation(root, active.generation_id)
        if previous == generation:
            raise ValueError("Generación reservada para rollback")
        aliases = client.get_aliases().aliases
        if any(a.collection_name in names or a.alias_name in names for a in aliases):
            raise ValueError("Un alias protege las colecciones solicitadas")
        folder = root / "generations" / generation
        manifest = GenerationManifest.model_validate_json((folder / "manifest.json").read_bytes())
        if manifest.generation_id != generation:
            raise ValueError("El manifiesto no corresponde a la generación solicitada")
        rollback = read_generation(root, embedding, previous, require_publication=True)
        validate_collections(client, rollback.manifest)
        pending = [name for name in names if client.collection_exists(name)]
        result = {
            "generation": generation,
            "active": active.generation_id,
            "rollback": previous,
            "collections": pending,
            "applied": apply,
        }
        if apply:
            with offline_maintenance(root):
                marker = folder / "retired.json"
                if not marker.exists():
                    atomic_json(
                        marker,
                        {"generation": generation, "started_at": datetime.now(UTC).isoformat()},
                    )
                for name in pending:
                    client.delete_collection(collection_name=name)
                    if client.collection_exists(name):
                        raise ValueError(f"Retiro sin confirmar: {name}")
        return result
