from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Submission
from app.schemas import DynamicsPoint, StudentDynamics

router = APIRouter(prefix="/students", tags=["analytics"])


def _trend(values: list[float]) -> float | None:
    """Разница среднего второй половины и первой. None, если < 2 точек."""
    if len(values) < 2:
        return None
    mid = len(values) // 2
    first = sum(values[:mid]) / len(values[:mid])
    second = sum(values[mid:]) / len(values[mid:])
    return round(second - first, 2)


@router.get("/{student_external_id}/dynamics", response_model=StudentDynamics)
async def get_student_dynamics(
    student_external_id: str,
    task_external_id: str | None = Query(None, description="Фильтр по заданию"),
    limit: int = Query(200, ge=1, le=1000, description="Максимум точек"),
    db: AsyncSession = Depends(get_session),
) -> StudentDynamics:
    """
    Временной ряд оценок студента по трём осям: quality, lint, functional.
    Точки отсортированы по времени (старые → новые).
    """
    stmt = (
        select(Submission)
        .where(
            Submission.student_external_id == student_external_id,
            Submission.status == "graded",
            Submission.score.isnot(None),
        )
    )
    if task_external_id:
        stmt = stmt.where(Submission.task_external_id == task_external_id)
    stmt = stmt.order_by(Submission.submitted_at.asc()).limit(limit)

    rows = (await db.execute(stmt)).scalars().all()

    points = [
        DynamicsPoint(
            submission_id=s.id,
            task_external_id=s.task_external_id,
            score=s.score,
            lint_score=s.lint_score,              # ← добавить
            functional_score=s.functional_score,  # ← добавить
            max_score=s.max_score,
            submitted_at=s.submitted_at,
        )
        for s in rows
    ]

    # Нормализованный score (score / max_score) — для среднего/тренда
    scores_norm = [
        (p.score / p.max_score if p.max_score > 0 else None) for p in points
    ]
    scores_norm = [v for v in scores_norm if v is not None]
    lint_scores = [p.lint_score for p in points if p.lint_score is not None]
    functional_scores = [p.functional_score for p in points if p.functional_score is not None]

    average_score = round(sum(scores_norm) / len(scores_norm), 2) if scores_norm else 0.0
    average_lint = round(sum(lint_scores) / len(lint_scores), 2) if lint_scores else None
    average_functional = round(sum(functional_scores) / len(functional_scores), 2) if functional_scores else None

    return StudentDynamics(
        student_external_id=student_external_id,
        points=points,
        average_score=average_score,
        average_lint_score=average_lint,              # ← добавить
        average_functional_score=average_functional,  # ← добавить
        trend_delta=_trend(scores_norm) if scores_norm else None,
        trend_delta_lint=_trend(lint_scores) if lint_scores else None,          # ← добавить
        trend_delta_functional=_trend(functional_scores) if functional_scores else None,  # ← добавить
        submissions_count=len(points),
    )