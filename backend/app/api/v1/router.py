"""Agregador das rotas v1."""

from fastapi import APIRouter

from app.api.v1 import auth, documents, evaluation, financial, organizations, platform, research

api_router = APIRouter()
for module in (auth, organizations, documents, research, financial, platform, evaluation):
    api_router.include_router(module.router)
