from arq.connections import RedisSettings

from app.config import settings
from app.workers.grade_submission import grade_submission
from app.workers.compute_plagiarism import compute_plagiarism


def _build_redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(settings.redis_url)


class WorkerSettings:
    redis_settings = _build_redis_settings()
    functions = [grade_submission, compute_plagiarism]
    max_jobs = 10
    job_timeout = 300
    keep_result = 3600