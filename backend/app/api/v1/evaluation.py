"""Execuções de avaliação (corpus sintético, visíveis a todas as organizações)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import DbSession, Org, require_role
from app.core.errors import NotFoundError
from app.models import EvaluationResult, EvaluationRun
from app.models.enums import Role

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


def _run_out(r: EvaluationRun) -> dict:
    return {
        "id": r.id,
        "dataset_name": r.dataset_name,
        "dataset_version": r.dataset_version,
        "status": r.status,
        "providers": r.providers,
        "rag_config": r.rag_config,
        "summary_metrics": r.summary_metrics,
        "created_at": r.created_at,
        "finished_at": r.finished_at,
    }


@router.get("/runs")
async def list_runs(_: Org, db: DbSession):
    rows = await db.scalars(
        select(EvaluationRun)
        .where(EvaluationRun.organization_id.is_(None))
        .order_by(EvaluationRun.created_at.desc())
        .limit(20)
    )
    return [_run_out(r) for r in rows]


@router.get("/runs/{run_id}")
async def get_run(run_id: uuid.UUID, _: Org, db: DbSession):
    run = await db.get(EvaluationRun, run_id)
    if run is None or run.organization_id is not None:
        raise NotFoundError("Evaluation run not found")
    results = await db.scalars(
        select(EvaluationResult)
        .where(EvaluationResult.run_id == run_id)
        .order_by(EvaluationResult.question_id)
    )
    return {
        **_run_out(run),
        "results": [
            {"question_id": r.question_id, "question": r.question, "answer": r.answer, "metrics": r.metrics}
            for r in results
        ],
    }


class RunRequest(BaseModel):
    embedding: str = "fastembed"
    llm: str = "mock"


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
async def start_run(body: RunRequest, _: Annotated[Org, require_role(Role.ADMIN)]):
    from app.workers.tasks import run_evaluation

    run_evaluation.delay(body.embedding, body.llm)
    return {"status": "queued"}
