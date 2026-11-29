"""Serviço de Notificações.

Tem o seu próprio banco (os avisos). Não é chamado pelo serviço de Chamados: lê os
eventos que ele publica na fila, numa thread que roda junto com a API.
"""
import threading
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI

from app import consumidor
from app.config import FILA_URL
from app.database import Base, engine
from app.rotas import router
from comum.config import DOCS_ATIVA
from comum.erros import registrar_tratamentos
from comum.seguranca_http import CabecalhosDeSeguranca


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    Base.metadata.create_all(engine)
    parar = threading.Event()
    if FILA_URL:
        fila = redis.Redis.from_url(
            FILA_URL, decode_responses=True, protocol=2, socket_connect_timeout=2,
            socket_timeout=consumidor.ESPERA_MS / 1000 + 3,   # mais do que a espera de cada leitura
        )
        threading.Thread(target=consumidor.rodar, args=(fila, parar), name="leitor-da-fila", daemon=True).start()
    yield
    parar.set()


app = FastAPI(
    title="HelpDesk TI · Serviço de Notificações", version="3.0.0", lifespan=ciclo_de_vida,
    docs_url="/docs" if DOCS_ATIVA else None, redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ATIVA else None,
)
app.add_middleware(CabecalhosDeSeguranca)
registrar_tratamentos(app)
app.include_router(router)


@app.get("/saude", tags=["Saúde"])
def saude():
    return {"servico": "notificacoes", "status": "ok", "fila": consumidor.situacao["fila"]}
