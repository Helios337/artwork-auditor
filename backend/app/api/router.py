from fastapi import APIRouter

from app.api import analysis, artwork, chat, findings, health, reports, rulebooks

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(artwork.router)
api_router.include_router(rulebooks.router)
api_router.include_router(analysis.router)
api_router.include_router(findings.router)
api_router.include_router(reports.router)
api_router.include_router(chat.router)
