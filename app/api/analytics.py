from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Submission
from app.schemas import DynamicsPoint, StudentDynamics

router = APIRouter(prefix="/students", tags=["analytics"])


@router.get("/{student_external_id}/dynamics", response_model=StudentDynamics)
async def get_student_dynamics(
    student_external_id: str,
    task_external_id: str | None = Query(None, description="Фильтр по заданию"),
    limit: int = Query(200, ge=1, le=1000, description="Максимум точек"),
    db: AsyncSession = Depends(get_session),
) -> StudentDynamics:
    """
    Возвращает временной ряд оценок студента.
    Точки отсортированы по времени (старые → новые).
    """
    stmt = (
        select(Submission)
        .where(
            Submission.student_external_id == student_external_id,
            Submission.status == "graded",
            Submission.score.isnot(None),
        )
        .order_by(Submission.submitted_at.asc())
        .limit(limit)
    )
    if task_external_id:
        stmt = stmt.where(Submission.task_external_id == task_external_id)

    rows = (await db.execute(stmt)).scalars().all()

    points = [
        DynamicsPoint(
            submission_id=s.id,
            task_external_id=s.task_external_id,
            score=s.score,
            max_score=s.max_score,
            submitted_at=s.submitted_at,
        )
        for s in rows
    ]

    if points:
        scores = [p.score for p in points]
        average = sum(scores) / len(scores)
        trend = scores[-1] - scores[0] if len(scores) > 1 else None
    else:
        average = 0.0
        trend = None

    return StudentDynamics(
        student_external_id=student_external_id,
        points=points,
        average_score=round(average, 2),
        trend_delta=round(trend, 2) if trend is not None else None,
        submissions_count=len(points),
    )