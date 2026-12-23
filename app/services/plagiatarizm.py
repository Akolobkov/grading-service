import logging

from sqlalchemy import select, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.ngrams import build_ngrams
from app.ml.plagiarism import js_divergence
from app.models import PlagiarismPair, Submission

logger = logging.getLogger(__name__)


async def compute_plagiarism_for_submission(
    db: AsyncSession,
    submission: Submission,
    ngram_size: int = 3,
) -> int:
    if submission.tokens is None:
        logger.warning(
            "Submission %s has no tokens, skipping plagiarism",
            submission.id,
        )
        return 0

    candidates = await _rank_candidates(db, submission)

    ngrams_a = build_ngrams(submission.tokens, n=ngram_size)

    written = 0
    for candidate in candidates:
        ngrams_b = build_ngrams(candidate.tokens, n=ngram_size)
        jsd = js_divergence(ngrams_a, ngrams_b)

        pair = PlagiarismPair(
            submission_a_id=min(submission.id, candidate.id),
            submission_b_id=max(submission.id, candidate.id),
            metric="jsd",
            value=jsd,
            ngram_size=ngram_size,
        )
        db.add(pair)
        written += 1

    await db.commit()
    logger.info(
        "Plagiarism computed for submission %s: %d pairs",
        submission.id, written,
    )
    return written


async def _rank_candidates(
    db: AsyncSession,
    submission: Submission,
) -> list[Submission]:
    """
    Кандидаты, отсортированные лексикографически:
      1) совпадение task_external_id (0 — совпало, 1 — нет)
      2) совпадение task_weather
      3) совпадение task_temp
    Без жёсткого отсечения, кроме технического tokens IS NOT NULL.
    """
    same_lab = case(
        (Submission.task_external_id == submission.task_external_id, 0), else_=1
    )
    same_weather = case(
        (Submission.task_weather == submission.task_weather, 0), else_=1
    )
    same_temp = case(
        (Submission.task_temp == submission.task_temp, 0), else_=1
    )

    stmt = (
        select(Submission)
        .where(
            Submission.id != submission.id,
            Submission.tokens.isnot(None),
        )
        .order_by(same_lab, same_weather, same_temp, Submission.id)
    )
    return list((await db.execute(stmt)).scalars().all())