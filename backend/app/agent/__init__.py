"""Platform agent runtime. This package is unrelated to Codex developer skills."""
from fastapi import APIRouter
from .models import router as models_router
from .loop import router as loop_router
from .platform import router as platform_router

router = APIRouter()
router.include_router(platform_router)
router.include_router(models_router)
router.include_router(loop_router)
