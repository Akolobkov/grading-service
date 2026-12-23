import logging

logger = logging.getLogger(__name__)
from sqlalchemy import select, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.ngrams import build_ngrams
from app.ml.plagiarism import js_divergence
from app.models import PlagiarismPair, Submission
async def compute_plagiarism_pair(
    db: AsyncSession,
    submission_a_id: int,
    submission_b_id: int,
    ngram_size: int = 3,
) -> PlagiarismPair | None:
    """
    Форсированный расчёт JSD между двумя конкретными сабмитами.
    Идемпотентно: при повторном вызове обновляет value.
    """
    if submission_a_id == submission_b_id:
        raise ValueError("submission ids must differ")

    a = await db.get(Submission, submission_a_id)
    b = await db.get(Submission, submission_b_id)
    if a is None or b is None:
        return None
    if a.tokens is None or b.tokens is None:
        return None

    ngrams_a = build_ngrams(a.tokens, n=ngram_size)
    ngrams_b = build_ngrams(b.tokens, n=ngram_size)
    jsd = js_divergence(ngrams_a, ngrams_b)

    lo, hi = min(a.id, b.id), max(a.id, b.id)

    pair = (
        await db.execute(
            select(PlagiarismPair).where(
                PlagiarismPair.submission_a_id == lo,
                PlagiarismPair.submission_b_id == hi,
                PlagiarismPair.metric == "jsd",
                PlagiarismPair.ngram_size == ngram_size,
            )
        )
    ).scalar_one_or_none()

    if pair is None:
        pair = PlagiarismPair(
            submission_a_id=lo,
            submission_b_id=hi,
            metric="jsd",
            value=jsd,
            ngram_size=ngram_size,
        )
        db.add(pair)
    else:
        pair.value = jsd

    await db.commit()
    logger.info("Forced plagiarism pair %s<->%s: jsd=%.4f", lo, hi, jsd)
    return pair