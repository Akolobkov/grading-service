import logging
import math

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Submission

logger = logging.getLogger(__name__)

FUNCTIONAL_VERSION = "functional-v0.1"
MAX_FUNCTIONAL_SCORE = 10.0
MIN_GROUP_SIZE = 10          # меньше — insufficient_data
# Пороги: на p50 — 10 баллов, на p90 — 0. Между — линейно.
P50_QUANTILE = 0.5
P90_QUANTILE = 0.9


def _aggregate(measurements: list[dict]) -> tuple[float, float, int | None]:
    """
    Возвращает (max_time_ms, max_memory_kb, input_size).
    input_size — только если он одинаковый во всех замерах, иначе None.
    """
    max_time = max(m["time_ms"] for m in measurements)
    max_mem = max(m["memory_kb"] for m in measurements)
    sizes = {m.get("input_size") for m in measurements if m.get("input_size")}
    input_size = sizes.pop() if len(sizes) == 1 else None
    return max_time, max_mem, input_size


def _complexity_hint(measurements: list[dict]) -> str:
    """
    Грубая оценка асимптотики: наклон log(time) ~ log(input_size).
    < 1.3 — linear, < 2.3 — quadratic, иначе unknown.
    Не влияет на скор, только информационное поле.
    """
    pts = [
        (m["input_size"], m["time_ms"])
        for m in measurements
        if m.get("input_size") and m.get("time_ms", 0) > 0
    ]
    if len(pts) < 2 or len({p[0] for p in pts}) < 2:
        return "unknown"

    xs = [math.log(p[0]) for p in pts]
    ys = [math.log(p[1]) for p in pts]
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return "unknown"

    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    if slope < 1.3:
        return "linear"
    if slope < 2.3:
        return "quadratic"
    return "unknown"


async def _get_thresholds(
    db: AsyncSession, task_external_id: str, task_size: int | None
) -> tuple[float, float, int] | None:
    """
    Возвращает (p50, p90, n) для группы (task_external_id, task_size),
    или None, если данных мало.
    Использует материализованную колонку functional_max_time_ms.
    """
    if task_size is None:
        return None

    stmt = select(
        func.percentile_cont(P50_QUANTILE).within_group(Submission.functional_max_time_ms),
        func.percentile_cont(P90_QUANTILE).within_group(Submission.functional_max_time_ms),
        func.count(Submission.functional_max_time_ms),
    ).where(
        Submission.task_external_id == task_external_id,
        Submission.task_size == task_size,
        Submission.status == "graded",
        Submission.functional_max_time_ms.isnot(None),
    )
    row = (await db.execute(stmt)).one()
    p50, p90, n = row

    if p50 is None or p90 is None or n < MIN_GROUP_SIZE:
        return None
    if p90 <= p50:
        # Вырожденная группа (все замеры одинаковы) — не делим на ноль
        return None

    return float(p50), float(p90), int(n)


def _score_from_thresholds(value: float, p50: float, p90: float) -> float:
    """
    Линейная интерполяция: value <= p50 -> 10, value >= p90 -> 0.
    """
    if value <= p50:
        return MAX_FUNCTIONAL_SCORE
    if value >= p90:
        return 0.0
    ratio = (value - p50) / (p90 - p50)
    return round(MAX_FUNCTIONAL_SCORE * (1.0 - ratio), 2)


async def grade_functional(db: AsyncSession, submission: Submission) -> None:
    """
    Считает functional_score по замерам и пишет в submission.
    Не делает commit — это ответственность вызывающего (grade_submission).
    """
    raw = submission.measurements

    if not raw:
        submission.functional_score = None
        submission.functional_error = "no_measurements"
        submission.functional_version = FUNCTIONAL_VERSION
        return

    try:
        max_time, max_mem, input_size = _aggregate(raw)
    except (KeyError, ValueError, TypeError) as exc:
        logger.warning(
            "Invalid measurements for submission %s: %s", submission.id, exc
        )
        submission.functional_score = None
        submission.functional_metrics = None
        submission.functional_error = "invalid_measurements"
        submission.functional_version = FUNCTIONAL_VERSION
        return

    hint = _complexity_hint(raw)

    # Всегда пишем metrics и материализованные колонки — даже если порогов нет.
    # Это сырые данные для калибровки на альфе.
    submission.functional_metrics = {
        "max_time_ms": max_time,
        "max_memory_kb": max_mem,
        "measurements_count": len(raw),
        "input_size": input_size,
        "complexity_hint": hint,
    }
    submission.functional_max_time_ms = max_time
    submission.functional_max_memory_kb = max_mem

    thresholds = await _get_thresholds(
        db, submission.task_external_id, submission.task_size
    )
    if thresholds is None:
        submission.functional_score = None
        submission.functional_error = "insufficient_data"
        submission.functional_version = FUNCTIONAL_VERSION
        return

    p50, p90, n = thresholds
    submission.functional_score = _score_from_thresholds(max_time, p50, p90)
    submission.functional_error = None
    submission.functional_version = FUNCTIONAL_VERSION