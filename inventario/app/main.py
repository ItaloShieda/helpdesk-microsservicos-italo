"""Serviço de Inventário.

Cuida dos equipamentos de TI. Não depende de nenhum outro serviço e tem o
seu próprio banco.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import dados_exemplo
from app.database import Base, SessionLocal, engine
from app.rotas import router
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
    title="HelpDesk TI · Serviço de Inventário", version="3.0.0", lifespan=ciclo_de_vida,
    docs_url="/docs" if DOCS_ATIVA else None, redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ATIVA else None,
)
app.add_middleware(CabecalhosDeSeguranca)
registrar_tratamentos(app)
app.include_router(router)


@app.get("/saude", tags=["Saúde"])
def saude():
    return {"servico": "inventario", "status": "ok"}
