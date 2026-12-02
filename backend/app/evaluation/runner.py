"""Runner de avaliação: ingere o corpus numa organização temporária, roda ablações de
recuperação e (opcionalmente) geração, grava evaluation_runs e um relatório Markdown/JSON.

Uso:
  uv run python -m app.evaluation.runner --embedding fastembed --llm mock \
      --report-dir ../docs/evaluation/reports
"""

import argparse
import asyncio
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete

from app.database.base import uuid7
from app.database.session import get_async_engine, get_async_sessionmaker, sync_session
from app.evaluation.corpus import CORPUS_DIR, DOCS
from app.evaluation.metrics import (
    EvidenceUnit,
    covered_units,
    is_relevant,
    mean,
    ndcg_at_k,
    precision_at_k,
    reciprocal_rank,
    term_coverage,
)
from app.generation.citations import INSUFFICIENT_PHRASES
from app.generation.llm import get_llm
from app.ingestion.pipeline import PIPELINE_VERSION, run_ingestion
from app.ingestion.validation import PDF_MIME
from app.integrations.storage import get_storage, sha256
from app.models import (
    Document,
    DocumentVersion,
    EvaluationResult,
    EvaluationRun,
    OrgAISettings,
    Organization,
    ProcessingJob,
)
from app.models.enums import DocumentType, GroundingStatus
from app.rag.config import RAGConfig, RetrievalFilters
from app.rag.pipeline import AISelection, answer_stream, retrieve

DATASET = Path(__file__).resolve().parent / "datasets" / "finsight_synthetic_v1.jsonl"
K_VALUES = (1, 3, 5, 10)

ABLATIONS: dict[str, dict] = {
    "vector_only": {"use_fts": False, "reranker": "heuristic"},
    "fts_only": {"use_vector": False, "reranker": "heuristic"},
    "hybrid_rrf_fusion_order": {"reranker": "heuristic", "_skip_rerank": True},
    "hybrid_rrf_heuristic": {"reranker": "heuristic"},
    "hybrid_rrf_cross_encoder": {"reranker": "cross_encoder"},
    "hybrid_weighted_cross_encoder": {"reranker": "cross_encoder", "fusion": "weighted"},
}


@dataclass(slots=True)
class Question:
    id: str
    question: str
    answerable: bool
    units: list[EvidenceUnit]
    answer_terms: list[str]


def load_dataset(path: Path = DATASET) -> list[Question]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out.append(
                Question(
                    d["id"],
                    d["question"],
                    d["answerable"],
                    [EvidenceUnit(e["file"], e["text"]) for e in d["evidence"]],
                    d["answer_terms"],
                )
            )
    return out


def setup_corpus(embedding_provider: str, embedding_model: str | None) -> tuple[uuid.UUID, dict]:
    """Cria org temporária e ingere o corpus pelo mesmo pipeline do worker."""
    files: dict[str, str] = {}
    with sync_session() as s:
        org = Organization(name="FinSight Evaluation (synthetic)", slug=f"eval-{uuid7().hex[:12]}")
        s.add(org)
        s.flush()
        s.add(
            OrgAISettings(
                organization_id=org.id,
                llm_provider="mock",
                llm_model="-",
                reranker="heuristic",
                rag_config={"embedding_provider": embedding_provider, "embedding_model": embedding_model},
            )
        )
        jobs = []
        for spec in DOCS:
            data = (CORPUS_DIR / spec["file"]).read_bytes()
            digest = sha256(data)
            key = get_storage().put(str(org.id), digest, data, ".pdf")
            doc = Document(organization_id=org.id, title=spec["title"], document_type=DocumentType.OTHER)
            s.add(doc)
            s.flush()
            version = DocumentVersion(
                document_id=doc.id,
                organization_id=org.id,
                original_filename=spec["file"],
                mime_type=PDF_MIME,
                size_bytes=len(data),
                sha256=digest,
                storage_key=key,
            )
            s.add(version)
            s.flush()
            doc.current_version_id = version.id
            job = ProcessingJob(
                organization_id=org.id,
                version_id=version.id,
                idempotency_key=f"eval:{version.id}:{PIPELINE_VERSION}",
            )
            s.add(job)
            s.flush()
            files[str(doc.id)] = spec["file"]
            jobs.append(job.id)
        s.commit()
        for job_id in jobs:
            run_ingestion(s, job_id)
        return org.id, files


def teardown(org_id: uuid.UUID) -> None:
    with sync_session() as s:
        s.execute(delete(Organization).where(Organization.id == org_id))
        s.commit()


def _default_model(provider: str) -> str:
    from app.core.config import get_settings
    from app.services.ai_settings import EMBEDDING_MODELS

    return (
        get_settings().default_embedding_model if provider == "fastembed" else EMBEDDING_MODELS[provider][0]
    )


async def eval_retrieval(
    org_id: uuid.UUID,
    files: dict,
    questions: list[Question],
    name: str,
    overrides: dict,
    embedding: tuple[str, str | None],
) -> dict:
    skip_rerank = overrides.pop("_skip_rerank", False)
    cfg = RAGConfig(retrieval_cache_ttl=0, **overrides)
    selection = AISelection(
        llm=None,
        embedding_provider=embedding[0],  # type: ignore[arg-type]
        embedding_model=embedding[1] or _default_model(embedding[0]),
        config=cfg,
    )
    per_q = []
    async with get_async_sessionmaker()() as db:
        for q in questions:
            if not q.answerable:
                continue
            result = await retrieve(db, org_id, q.question, RetrievalFilters(), selection)
            cands = result.candidates
            if skip_rerank:
                cands = sorted(cands, key=lambda c: -c.fused_score)
            retrieved = [(files.get(str(c.document_id), ""), c.content) for c in cands]
            rel = [is_relevant(f, c, q.units) for f, c in retrieved]
            row: dict = {
                "id": q.id,
                "mrr": reciprocal_rank(rel),
                "latency_ms": round(result.timings_ms.get("total", 0), 1),
            }
            for k in K_VALUES:
                row[f"recall@{k}"] = len(covered_units(retrieved[:k], q.units)) / len(q.units)
                row[f"precision@{k}"] = precision_at_k(rel, k)
                row[f"ndcg@{k}"] = ndcg_at_k(rel, k, max(sum(rel), len(q.units)))
            row["fallbacks"] = result.trace.get("fallbacks", [])
            per_q.append(row)
    keys = [k for k in per_q[0] if k not in ("id", "fallbacks")] if per_q else []
    return {
        "name": name,
        "config": cfg.model_dump(mode="json"),
        "summary": {k: round(mean([r[k] for r in per_q]), 4) for k in keys},
        "per_question": per_q,
    }


async def eval_generation(
    org_id: uuid.UUID,
    files: dict,
    questions: list[Question],
    llm_provider: str,
    llm_model: str | None,
    reranker: str,
    embedding: tuple[str, str | None],
) -> dict:
    llm = get_llm(llm_provider, llm_model)
    cfg = RAGConfig(retrieval_cache_ttl=0, reranker=reranker)
    selection = AISelection(
        llm=llm,
        embedding_provider=embedding[0],
        embedding_model=embedding[1] or _default_model(embedding[0]),
        config=cfg,
    )
    rows = []
    async with get_async_sessionmaker()() as db:
        for q in questions:
            final: dict = {}
            async for ev in answer_stream(db, org_id, q.question, [], RetrievalFilters(), selection):
                if ev.type == "final":
                    final = ev.data
            validation, context = final["validation"], final["context"]
            sources = context.by_marker()
            abstained = validation.status == GroundingStatus.INSUFFICIENT_EVIDENCE or any(
                p in validation.text.lower() for p in INSUFFICIENT_PHRASES
            )
            cit_ok = [
                is_relevant(files.get(str(sources[m].document_id), ""), sources[m].text, q.units)
                for m in validation.cited_markers
            ]
            ctx_rel = [
                is_relevant(files.get(str(s.document_id), ""), s.text, q.units) for s in context.sources
            ]
            claims = max(len(validation.cited_markers) + validation.uncited_sentences, 1)
            problems = (
                len(validation.unverified_figures)
                + validation.uncited_sentences
                + len(validation.invalid_markers)
            )
            rows.append(
                {
                    "id": q.id,
                    "answerable": q.answerable,
                    "abstained": abstained,
                    "grounding_status": validation.status.value,
                    "citation_correctness": round(mean([float(x) for x in cit_ok]), 4)
                    if q.answerable and cit_ok
                    else None,
                    "context_relevance": round(mean([float(x) for x in ctx_rel]), 4)
                    if q.answerable and ctx_rel
                    else None,
                    "answer_relevance": round(term_coverage(validation.text, q.answer_terms), 4)
                    if q.answerable
                    else None,
                    "faithfulness": round(1 - min(problems / claims, 1), 4) if not abstained else None,
                    "invalid_markers": len(validation.invalid_markers),
                    "latency_ms": final["latency_ms"],
                    "answer": validation.text[:1500],
                }
            )

    def avg(key: str) -> float | None:
        vals = [r[key] for r in rows if r[key] is not None]
        return round(mean(vals), 4) if vals else None

    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    summary = {
        "faithfulness": avg("faithfulness"),
        "citation_correctness": avg("citation_correctness"),
        "context_relevance": avg("context_relevance"),
        "answer_relevance": avg("answer_relevance"),
        "unanswerable_abstention_rate": round(mean([float(r["abstained"]) for r in unanswerable]), 4),
        "false_abstention_rate": round(mean([float(r["abstained"]) for r in answerable]), 4),
        "invalid_citation_total": sum(r["invalid_markers"] for r in rows),
    }
    return {
        "llm": f"{llm.provider}/{llm.model}",
        "is_mock": llm.is_mock,
        "summary": summary,
        "per_question": rows,
    }


def write_report(report: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = report["started_at"][:19].replace(":", "").replace("-", "")
    slug = report["embedding"].replace("/", "_").replace(".", "-")
    base = out_dir / f"eval_{stamp}_{slug}"
    base.with_suffix(".json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    lines = [
        f"# Evaluation report — {report['dataset']}",
        "",
        f"- Date (UTC): {report['started_at']}",
        f"- Embedding model: `{report['embedding']}`"
        + (" (**MOCK** hash embedding)" if report["embedding"].startswith("mock") else ""),
        f"- Questions: {report['questions']} ({report['unanswerable']} unanswerable)",
        "- Corpus: synthetic reports of fictional companies (`app/evaluation/corpus.py`)",
        "",
        "## Retrieval (answerable questions)",
        "",
        "| Configuration | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Precision@5 | MRR "
        "| nDCG@5 | nDCG@10 | p50 latency ms |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in report["retrieval"]:
        s = r["summary"]
        lat = sorted(q["latency_ms"] for q in r["per_question"])
        p50 = lat[len(lat) // 2] if lat else 0
        lines.append(
            f"| {r['name']} | {s['recall@1']:.3f} | {s['recall@3']:.3f} | "
            f"{s['recall@5']:.3f} | {s['recall@10']:.3f} | "
            f"{s['precision@5']:.3f} | {s['mrr']:.3f} | {s['ndcg@5']:.3f} | "
            f"{s['ndcg@10']:.3f} | {p50:.0f} |"
        )
    gen = report.get("generation")
    if gen:
        lines += [
            "",
            f"## Generation — `{gen['llm']}`"
            + (" (**MOCK** extractive provider, not an LLM)" if gen["is_mock"] else ""),
            "",
            "| Metric | Value |",
            "|---|---|",
        ]
        lines += [f"| {k} | {v} |" for k, v in gen["summary"].items()]
        lines += [
            "",
            "### Per question",
            "",
            "| id | answerable | status | abstained | citation correctness | answer relevance |",
            "|---|---|---|---|---|---|",
        ]
        for r in gen["per_question"]:
            lines.append(
                f"| {r['id']} | {r['answerable']} | {r['grounding_status']} | "
                f"{r['abstained']} | {r['citation_correctness']} | "
                f"{r['answer_relevance']} |"
            )
    md = base.with_suffix(".md")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md


def run(
    embedding_provider: str = "fastembed",
    embedding_model: str | None = None,
    llm_provider: str | None = "mock",
    llm_model: str | None = None,
    ablations: list[str] | None = None,
    report_dir: Path | None = None,
) -> dict:
    questions = load_dataset()
    started = datetime.now(UTC)
    names = ablations or list(ABLATIONS)
    emb = (embedding_provider, embedding_model)
    org_id, files = setup_corpus(embedding_provider, embedding_model)

    async def evaluate() -> tuple[list[dict], dict | None]:
        # Um único event loop: o pool async é vinculado ao loop que o criou.
        try:
            ret = [await eval_retrieval(org_id, files, questions, n, dict(ABLATIONS[n]), emb) for n in names]
            reranker = "cross_encoder" if "hybrid_rrf_cross_encoder" in names else "heuristic"
            gen = (
                await eval_generation(org_id, files, questions, llm_provider, llm_model, reranker, emb)
                if llm_provider
                else None
            )
            return ret, gen
        finally:
            await get_async_engine().dispose()

    try:
        retrieval, generation = asyncio.run(evaluate())
    finally:
        teardown(org_id)
    report: dict = {
        "dataset": DATASET.stem,
        "started_at": started.isoformat(),
        "embedding": f"{embedding_provider}/{embedding_model or _default_model(embedding_provider)}",
        "questions": len(questions),
        "unanswerable": sum(not q.answerable for q in questions),
        "retrieval": retrieval,
        "generation": generation,
    }
    with sync_session() as s:
        run_row = EvaluationRun(
            dataset_name=DATASET.stem,
            dataset_version="1",
            status="succeeded",
            rag_config={"ablations": names},
            providers={"embedding": report["embedding"], "llm": generation["llm"] if generation else None},
            summary_metrics={
                "retrieval": {r["name"]: r["summary"] for r in retrieval},
                "generation": generation["summary"] if generation else None,
                "generation_is_mock": bool(generation and generation["is_mock"]),
            },
            finished_at=datetime.now(UTC),
        )
        s.add(run_row)
        s.flush()
        for r in (generation or {}).get("per_question", []):
            q = next(x for x in questions if x.id == r["id"])
            s.add(
                EvaluationResult(
                    run_id=run_row.id,
                    question_id=r["id"],
                    question=q.question,
                    answer=r["answer"],
                    metrics={k: v for k, v in r.items() if k != "answer"},
                )
            )
        s.commit()
        report["run_id"] = str(run_row.id)
    if report_dir:
        report["report_path"] = str(write_report(report, report_dir))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="FinSight RAG evaluation")
    parser.add_argument("--embedding", default="fastembed")
    parser.add_argument("--embedding-model", default=None)
    parser.add_argument("--llm", default="mock", help="mock | anthropic | openai | ollama | none")
    parser.add_argument("--llm-model", default=None)
    parser.add_argument("--ablations", nargs="*", default=None)
    parser.add_argument("--report-dir", type=Path, default=None)
    args = parser.parse_args()
    report = run(
        args.embedding,
        args.embedding_model,
        None if args.llm == "none" else args.llm,
        args.llm_model,
        args.ablations,
        args.report_dir,
    )
    for r in report["retrieval"]:
        s = r["summary"]
        print(f"{r['name']:32s} recall@5={s['recall@5']} mrr={s['mrr']} ndcg@5={s['ndcg@5']}")
    if report["generation"]:
        print("generation", report["generation"]["llm"], report["generation"]["summary"])
    print("report:", report.get("report_path"))


if __name__ == "__main__":
    main()
