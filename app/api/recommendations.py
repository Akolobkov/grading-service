from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas import TaskRecommendation
from app.services.recommendation import recommend_for_student

router = APIRouter(prefix="/students", tags=["recommendations"])


@router.get("/{student_external_id}/recommended-task", response_model=TaskRecommendation)
async def get_recommended_task(
    student_external_id: str,
    db: AsyncSession = Depends(get_session),
) -> TaskRecommendation:
    """
    Рекомендует параметры задачи для студента.

    Платформа вызывает генератор задач с этими параметрами:
      POST generator { ntypes, size, weather, temp }
    """
    result = await recommend_for_student(db, student_external_id)
    return TaskRecommendation(**result)