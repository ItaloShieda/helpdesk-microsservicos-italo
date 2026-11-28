import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from comum import tokens


def login(usuario_id: int, perfil: str) -> dict:
    """Simula o login: o token é igual ao que o serviço de Usuários entregaria."""
    token, _ = tokens.criar(usuario_id, perfil)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def cliente(monkeypatch):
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
    return {"admin": login(1, "admin"), "ana": login(2, "solicitante"), "carla": login(4, "tecnico")}
