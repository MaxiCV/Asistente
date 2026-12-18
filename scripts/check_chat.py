"""Functional live-provider check. Writes chat history, never corpus aliases or documents."""

import argparse
import json
import re
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import httpx
from app.core.files import atomic_json

ADAPTERS = {"gemini": "llama-index-llms-google-genai", "local": "llama-index-llms-ollama"}
OUTPUTS = {
    "gemini": "docs/evidence/scrum-21-chat-gemini.json",
    "local": "docs/evidence/scrum-21-chat-local.json",
}
SENSORS = "¿Qué sensores se utilizan para detectar caídas en personas mayores en el hogar?"
# name, question, conversation to continue, filters of this send
CASES = [
    ("sensors_es", SENSORS, None, {}),
    # SCRUM-21 closure: the elliptical follow-up keeps the topic, the generation and
    # applies the new document filter.
    (
        "followup_home",
        "¿Y cuáles se probaron en casa?",
        "sensors_es",
        {"document_type": "publication"},
    ),
    # No document meets these filters: the turn is saved without calling a model.
    (
        "followup_no_results",
        "¿Y hay patentes publicadas desde diciembre de 2026?",
        "sensors_es",
        {"document_type": "patent", "date_from": "2026-12-01"},
    ),
    (
        "limits_es",
        "¿Qué limitaciones reportan los resúmenes sobre detección de caídas en el hogar?",
        None,
        {},
    ),
    ("techniques_en", "What techniques are used for wearable fall detection at home?", None, {}),
    ("wand", "¿Qué describe la solicitud US.2016189026.A1 sobre consultas WAND?", None, {}),
    ("outside_domain", "¿Cuál es la receta de una torta de chocolate?", None, {}),
]
TOPIC = re.compile(r"sensor|ca[íi]d|fall", re.IGNORECASE)


def documents(client, generation, ids):
    found = {}
    for document_id in ids:
        response = client.get(f"documents/{document_id}", params={"index_generation": generation})
        response.raise_for_status()
        found[document_id] = response.json()["document"]
    return found


def followup_checks(client, generation, question, result, filters):
    """Topic carried by the retrieval query and the send's filter applied to the context."""
    query = result.get("retrieval_query") or {}
    ids = [p["document_id"] for p in result["context"]]
    found = documents(client, generation, ids)
    bare = client.get(
        "documents",
        params={
            "q": question,
            "mode": result["mode"],
            "document_type": filters["document_type"],
            "index_generation": generation,
            "page_size": len(ids) or 5,
        },
    )
    bare.raise_for_status()
    bare_titles = [hit["document"]["title"] for hit in bare.json()["results"]]
    detail = {
        "retrieval_query": query,
        "context_titles": [found[i]["title"] for i in ids],
        # Informative: what the follow-up alone would retrieve with the same filters.
        "question_alone_titles": bare_titles,
        "shared_with_question_alone": len(set(bare_titles) & {found[i]["title"] for i in ids}),
    }
    valid = (
        result["turn_index"] == 2
        and query.get("method") in ("model", "rule")
        and query.get("text") != question
        and bool(TOPIC.search(query.get("text", "")))
        and bool(ids)
        and all(d["document_type"] == filters["document_type"] for d in found.values())
    )
    return valid, detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000/api/v1")
    parser.add_argument("--provider", choices=sorted(ADAPTERS), default="gemini")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path(OUTPUTS[args.provider])
    report = {
        "checked_at": datetime.now(UTC).isoformat(),
        "quality_evaluated": False,
        "provider": args.provider,
        "adapter_version": version(ADAPTERS[args.provider]),
        "checks": [],
    }
    passed = True
    with httpx.Client(base_url=args.url.rstrip("/") + "/", timeout=30) as client:
        status = next(
            p for p in client.get("chat/providers").json()["providers"] if p["id"] == args.provider
        )
        report["model"] = status["model"]
        if not status["available"]:
            raise SystemExit(f"{args.provider} no disponible: {status['reason']}")
        client.timeout = httpx.Timeout(status["operation_timeout_seconds"] + 15)
        response = client.get("corpus")
        response.raise_for_status()
        generation = response.json()["index_generation"]
        report["index_generation"] = generation
        conversations = {}
        for name, question, continues, filters in CASES:
            body = {
                "request_id": str(uuid4()),
                "question": question,
                "index_generation": generation,
                "mode": "hybrid",
                "document_type": "all",
                "provider": args.provider,
                **filters,
            }
            if continues:
                body["conversation_id"] = conversations.get(continues)
            response = client.post("chat", json=body)
            item = {
                "case": name,
                "question": question,
                "filters": filters,
                "http_status": response.status_code,
                # Follow-ups include the rewrite; it is not timed apart.
                "elapsed_seconds": round(response.elapsed.total_seconds(), 2),
            }
            if response.status_code != 200:
                item["error_code"] = (
                    response.json().get("detail", {}).get("code", "unexpected_error")
                )
                passed = False
            else:
                result = response.json()
                conversations[name] = result["conversation_id"]
                context = {(p["document_id"], p["passage_id"]): p for p in result["context"]}
                valid = all(
                    (c["document_id"], c["passage_id"]) in context
                    and context[(c["document_id"], c["passage_id"])]["cited"]
                    for c in result["citations"]
                )
                valid = valid and result["index_generation"] == generation
                if name == "wand":
                    valid = valid and any(
                        c["publication_id"] == "US.2016189026.A1" for c in result["citations"]
                    )
                if name == "outside_domain":
                    valid = valid and result["status"] == "insufficient_evidence"
                if name == "followup_home":
                    retrieved, detail = followup_checks(
                        client, generation, question, result, filters
                    )
                    item.update(detail)
                    valid = valid and retrieved
                if name == "followup_no_results":
                    valid = (
                        valid
                        and result["turn_index"] == 3
                        and result["status"] == "insufficient_evidence"
                        and not result["context"]
                        and result["model"] is None
                        and "filtros" in result["answer"]
                    )
                item.update(valid=valid, response=result)
                passed = passed and valid
            report["checks"].append(item)
            atomic_json(output, report)
            print(
                json.dumps(
                    {
                        "case": name,
                        "http_status": response.status_code,
                        "valid": item.get("valid", False),
                    }
                )
            )
        report["active_generation_unchanged"] = (
            client.get("corpus").json()["index_generation"] == generation
        )
    report["passed"] = passed and report["active_generation_unchanged"]
    atomic_json(output, report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
