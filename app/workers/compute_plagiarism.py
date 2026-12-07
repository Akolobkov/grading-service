import logging

from app.database import SessionFactory
from app.models import Submission
from app.services.plagiatarizm import compute_plagiarism_for_submission

logger = logging.getLogger(__name__)
async def compute_plagiarism(ctx: dict, submission_id: int) -> dict:
    """Запускает сравнение сабмита на плагиат."""
    async with SessionFactory() as db:
        submission = await db.get(Submission, submission_id)
        if submission is None:
            return {"submission_id": submission_id, "status": "not_found"}

        try:
            compared = await compute_plagiarism_for_submission(db, submission)
            return {
                "submission_id": submission_id,
                "status": "ok",
                "compared": compared,
            }
        except Exception as exc:
            logger.exception(
                "Plagiarism computation failed for submission %s",
                submission_id,
            )
            return {
                "submission_id": submission_id,
                "status": "error",
                "error": str(exc),
            }