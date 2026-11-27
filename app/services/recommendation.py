import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.task_difficulty import eval_to_params, params_to_eval
from app.models import Submission

logger = logging.getLogger(__name__)


async def compute_target_difficulty(
    db: AsyncSession,
    student_external_id: str,
    last_n: int = 10,
) -> tuple[float, dict]:
    """
    Логика:
    - Если нет сабмитов → 0.5 (не знаем студента).
    - Иначе: средняя сложность решённых задач + корректировка по успеваемости.
    """
    stmt = (
        select(Submission)
        .where(
            Submission.student_external_id == student_external_id,
            Submission.status == "graded",
            Submission.score.isnot(None),
        )
        .order_by(Submission.submitted_at.desc())
        .limit(last_n)
    )
    rows = (await db.execute(stmt)).scalars().all()

    if len(rows) < 1:
        return 0.5, {"reason": "insufficient_data", "n": len(rows)}

    scores = [r.score / r.max_score for r in rows if r.max_score > 0]
    avg_score = sum(scores) / len(scores) if scores else 0.5

    difficulties = [r.task_difficulty for r in rows if r.task_difficulty is not None]

    if difficulties:
        avg_difficulty = sum(difficulties) / len(difficulties)
    else:
        avg_difficulty = 0.5

    target = avg_difficulty + (avg_score - 0.5) * 0.3

    target = max(0.1, min(0.9, target))

    return target, {
        "reason": "history_based",
        "n": len(rows),
        "avg_score": round(avg_score, 3),
        "avg_difficulty": round(avg_difficulty, 3),
        "with_difficulty": len(difficulties),
    }


async def recommend_for_student(
    db: AsyncSession,
    student_external_id: str,
) -> dict:
    target, reason = await compute_target_difficulty(db, student_external_id)
    params = eval_to_params(target)
    actual = params_to_eval(params)

    return {
        "student_external_id": student_external_id,
        "params": params,
        "target_difficulty": round(target, 4),
        "actual_difficulty": round(actual, 4),
        "reason": reason,
    }