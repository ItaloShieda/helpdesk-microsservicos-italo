"""Serviço de Chamados.

Tem o seu próprio banco (chamados, comentários e notificações) e conversa
com os serviços de Usuários e de Inventário por HTTP.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import dados_exemplo
from app.database import Base, SessionLocal, engine
from app.notificacoes import router as notificacoes_router
from app.rotas import router as chamados_router
from comum.config import DOCS_ATIVA
from comum.erros import registrar_tratamentos
from comum.seguranca_http import CabecalhosDeSeguranca


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    Base.metadata.create_all(engine)
    if os.getenv("DADOS_EXEMPLO", "1") == "1":
        with SessionLocal() as db:
            dados_exemplo.carregar(db)
    yield


app = FastAPI(
    title="HelpDesk TI · Serviço de Chamados", version="3.0.0", lifespan=ciclo_de_vida,
    docs_url="/docs" if DOCS_ATIVA else None, redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ATIVA else None,
)
app.add_middleware(CabecalhosDeSeguranca)
registrar_tratamentos(app)
app.include_router(chamados_router)
app.include_router(notificacoes_router)


@app.get("/saude", tags=["Saúde"])
def saude():
    return {"servico": "chamados", "status": "ok"}
