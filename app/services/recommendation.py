import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.task_difficulty import eval_to_params, params_to_eval
from app.models import Submission

logger = logging.getLogger(__name__)

W_QUALITY = 0.5
W_LINT = 0.3
W_FUNCTIONAL = 0.2


def _normalize_aggregate(
    score_ratio: float,
    lint_score: float | None,
    functional_score: float | None,
) -> float:
    """0..1 — агрегат успеваемости по трём осям."""
    parts = [(score_ratio, W_QUALITY)]
    if lint_score is not None:
        parts.append((lint_score / 10.0, W_LINT))
    if functional_score is not None:
        parts.append((functional_score / 10.0, W_FUNCTIONAL))
    total_w = sum(w for _, w in parts)
    if total_w == 0:
        return 0.5
    return sum(v * w for v, w in parts) / total_w


async def compute_target_difficulty(
    db: AsyncSession,
    student_external_id: str,
    last_n: int = 10,
) -> tuple[float, dict]:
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

    aggregates = [
        _normalize_aggregate(
            r.score / r.max_score if r.max_score > 0 else 0.5,
            r.lint_score,
            r.functional_score,
        )
        for r in rows
    ]
    avg_aggregate = sum(aggregates) / len(aggregates)

    difficulties = [r.task_difficulty for r in rows if r.task_difficulty is not None]
    avg_difficulty = sum(difficulties) / len(difficulties) if difficulties else 0.5

    target = avg_difficulty + (avg_aggregate - 0.5) * 0.3
    target = max(0.1, min(0.9, target))

    # Для reason — средние по каждой оси (для прозрачности)
    scores = [r.score / r.max_score for r in rows if r.max_score > 0]
    lint_scores = [r.lint_score for r in rows if r.lint_score is not None]
    functional_scores = [r.functional_score for r in rows if r.functional_score is not None]

    return target, {
        "reason": "history_based",
        "n": len(rows),
        "avg_score": round(sum(scores) / len(scores), 3) if scores else None,
        "avg_lint_score": round(sum(lint_scores) / len(lint_scores), 3) if lint_scores else None,
        "avg_functional_score": round(sum(functional_scores) / len(functional_scores), 3) if functional_scores else None,
        "avg_aggregate": round(avg_aggregate, 3),
        "avg_difficulty": round(avg_difficulty, 3),
        "with_difficulty": len(difficulties),
        "with_lint": len(lint_scores),
        "with_functional": len(functional_scores),
        "weights": {"quality": W_QUALITY, "lint": W_LINT, "functional": W_FUNCTIONAL},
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