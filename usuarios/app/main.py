"""Serviço de Usuários.

Faz o login (é o único que cria tokens) e cuida do cadastro de usuários.
Tem o seu próprio banco: nenhum outro serviço lê ou grava nele.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import dados_exemplo
from app.database import Base, SessionLocal, engine
from app.rotas import router as usuarios_router
from app.rotas_auth import router as auth_router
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
    title="HelpDesk TI · Serviço de Usuários", version="3.0.0", lifespan=ciclo_de_vida,
    docs_url="/docs" if DOCS_ATIVA else None, redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ATIVA else None,
)
app.add_middleware(CabecalhosDeSeguranca)
registrar_tratamentos(app)
app.include_router(auth_router)
app.include_router(usuarios_router)


@app.get("/saude", tags=["Saúde"])
def saude():
    return {"servico": "usuarios", "status": "ok"}
