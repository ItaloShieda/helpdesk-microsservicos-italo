import json

import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import consumidor
from app.database import Base, get_db
from app.main import app
from comum import tokens
from comum.fila import FILA


def login(usuario_id: int, perfil: str) -> dict:
    """Simula o login: o token é igual ao que o serviço de Usuários entregaria."""
    token, _ = tokens.criar(usuario_id, perfil)
    return {"Authorization": f"Bearer {token}"}


def evento(tipo: str, quando: str = "2026-11-28T10:00:00", **dados) -> dict:
    """Um evento no formato que o serviço de Chamados publica na fila."""
    return {"tipo": tipo, "dados": json.dumps(dados), "quando": quando}


class FilaFalsa:
    """Faz o papel do Redis Streams: entrega os eventos e anota as confirmações (XACK).

    Como no Redis, o que foi entregue e não confirmado volta na leitura com "0".
    Quando não há mais eventos novos, pede para o leitor parar (fim do teste).
    """

    def __init__(self, parar, novos=(), falhas=0):
        self.parar = parar
        self.novos = list(novos)
        self.entregues: dict[str, dict] = {}   # entregues e ainda não confirmados
        self.confirmados: list[str] = []
        self.falhas = falhas                   # quantas leituras falham antes de a fila "voltar"
        self.grupo_criado = False

    def xgroup_create(self, fila, grupo, id, mkstream):
        if self.grupo_criado:
            raise redis.ResponseError("BUSYGROUP Consumer Group name already exists")
        self.grupo_criado = True

    def xreadgroup(self, grupo, consumidor, streams, count=None, block=None):
        if self.falhas:
            self.falhas -= 1
            raise redis.ConnectionError("fila fora do ar")
        if streams[FILA] == "0":
            return [[FILA, list(self.entregues.items())]]
        if not self.novos:
            self.parar.set()
            return []
        lote, self.novos = self.novos, []
        self.entregues.update(lote)
        return [[FILA, lote]]

    def xack(self, fila, grupo, evento_id):
        self.entregues.pop(evento_id, None)
        self.confirmados.append(evento_id)


@pytest.fixture
def sessoes(monkeypatch):
    """Banco novo, em memória, para cada teste. O leitor da fila grava nele."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(consumidor, "SessionLocal", fabrica)
    monkeypatch.setattr(consumidor, "PAUSA_SEGUNDOS", 0)
    return fabrica


@pytest.fixture
def cliente(sessoes):
    def db_de_teste():
        db = sessoes()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = db_de_teste
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def contas():
    return {"ana": login(2, "solicitante"), "bia": login(3, "solicitante"), "carla": login(4, "tecnico")}
