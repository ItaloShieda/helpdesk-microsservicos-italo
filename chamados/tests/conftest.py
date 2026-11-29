import json

import httpx
import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import clientes, eventos
from app.database import Base, get_db
from app.main import app
from comum import tokens

# O que os serviços de Usuários e de Inventário "sabem" nos testes
USUARIOS = {1: ("Admin", "admin"), 2: ("Ana", "solicitante"), 3: ("Bia", "solicitante"), 4: ("Carla", "tecnico")}
ATIVOS = {1: {"id": 1, "patrimonio": "PAT-1", "tipo": "computador", "descricao": "Desktop", "setor": "TI"}}


class ServicosFalsos:
    """Faz o papel dos serviços de Usuários e de Inventário, sem rede."""

    def __init__(self):
        self.fora_do_ar: set[str] = set()   # "usuarios" e/ou "inventario"
        self.lentos: set[str] = set()       # simula passar do timeout
        self.pedidos: list[httpx.Request] = []

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        servico = "usuarios" if pedido.url.path.startswith("/usuarios/") else "inventario"
        if servico in self.fora_do_ar:
            raise httpx.ConnectError("conexão recusada", request=pedido)
        if servico in self.lentos:
            raise httpx.ReadTimeout("passou do tempo limite", request=pedido)
        item_id = int(pedido.url.path.rsplit("/", 1)[1])
        if servico == "usuarios" and item_id in USUARIOS:
            nome, perfil = USUARIOS[item_id]
            return httpx.Response(200, json={"id": item_id, "nome": nome, "perfil": perfil})
        if servico == "inventario" and item_id in ATIVOS:
            return httpx.Response(200, json=ATIVOS[item_id])
        return httpx.Response(404, json={"detail": "Não encontrado."})


class FilaFalsa:
    """Faz o papel da fila (Redis): anota os eventos publicados."""

    def __init__(self):
        self.eventos: list[dict] = []
        self.fora_do_ar = False

    def xadd(self, nome, campos, **opcoes):
        if self.fora_do_ar:
            raise redis.ConnectionError("fila fora do ar")
        self.eventos.append({"tipo": campos["tipo"], **json.loads(campos["dados"])})
        return f"{len(self.eventos)}-0"


@pytest.fixture(autouse=True)
def fila(monkeypatch):
    falsa = FilaFalsa()
    monkeypatch.setattr(eventos, "fila", falsa)
    return falsa


@pytest.fixture
def servicos(monkeypatch):
    falsos = ServicosFalsos()
    monkeypatch.setattr(clientes, "http", httpx.Client(transport=httpx.MockTransport(falsos)))
    return falsos


@pytest.fixture
def cliente(monkeypatch, servicos):
    """Banco novo, em memória, para cada teste."""
    monkeypatch.setenv("DADOS_EXEMPLO", "0")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def db_de_teste():
        db = Sessao()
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
    """Tokens iguais aos que o serviço de Usuários entregaria no login."""
    resultado = {}
    for usuario_id, apelido in [(1, "admin"), (2, "ana"), (3, "bia"), (4, "carla")]:
        token, _ = tokens.criar(usuario_id, USUARIOS[usuario_id][1])
        resultado[apelido] = {"headers": {"Authorization": f"Bearer {token}"}, "id": usuario_id, "token": token}
    return resultado


@pytest.fixture
def ativo():
    return ATIVOS[1]
