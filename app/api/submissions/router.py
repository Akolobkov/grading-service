from fastapi import APIRouter

from app.api.submissions.create import router as create_router
from app.api.submissions.get import router as get_router
from app.api.submissions.status import router as status_router
from app.api.submissions.code import router as code_router
from app.api.submissions.plagiarism import router as plagiarism_router
from app.api.submissions.details import router as details_router
router = APIRouter(prefix="/submissions", tags=["submissions"])
router.include_router(create_router)
router.include_router(get_router)
router.include_router(status_router)
router.include_router(code_router)
router.include_router(plagiarism_router)
router.include_router(details_router)