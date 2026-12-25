from aiogram import Router

from .admin import router as admin_router
from .start import router as start_router
from .survey import router as survey_router


def setup_routers() -> Router:
    root = Router()
    root.include_router(admin_router)
    root.include_router(start_router)
    root.include_router(survey_router)
    return root
