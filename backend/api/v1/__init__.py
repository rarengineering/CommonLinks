from fastapi import APIRouter

from backend.api.v1 import auth, health, links, logos

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(links.router)
router.include_router(logos.router)
