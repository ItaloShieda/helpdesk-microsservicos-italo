"""Testes de segurança do serviço de Usuários: login, tokens e permissões."""
from datetime import datetime, timedelta, timezone

import jwt

from app import config
from comum import config as comum
from tests.conftest import SENHA


def token_falso(sub, segredo, **extra):
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(sub), "perfil": "admin", "iss": comum.JWT_EMISSOR, "iat": agora,
             "exp": agora + timedelta(hours=1), **extra}
    return {"Authorization": "Bearer " + jwt.encode(dados, segredo, algorithm="none" if segredo is None else "HS256")}


def test_rotas_exigem_login(cliente, contas):
    for rota in ("/usuarios", "/usuarios/1", "/auth/eu"):
        assert cliente.get(rota).status_code == 401, rota


def test_login_com_senha_errada(cliente, contas):
    r = cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "errada123"})
    assert r.status_code == 401 and r.json()["detail"] == "E-mail ou senha inválidos."


def test_login_com_email_inexistente_tem_a_mesma_mensagem(cliente, contas):
    r = cliente.post("/auth/login", json={"email": "ninguem@x.com", "senha": "errada123"})
    assert r.status_code == 401 and r.json()["detail"] == "E-mail ou senha inválidos."


def test_bloqueio_apos_varias_senhas_erradas(cliente, contas):
    for _ in range(config.LOGIN_MAX_FALHAS):
        cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "errada123"})
    # mesmo com a senha certa, fica bloqueado por um tempo
    assert cliente.post("/auth/login", json={"email": "ana@x.com", "senha": SENHA}).status_code == 429


def test_token_tem_o_perfil(cliente, contas):
    token = contas["carla"]["headers"]["Authorization"].split()[1]
    assert jwt.decode(token, comum.JWT_SEGREDO, algorithms=["HS256"], issuer=comum.JWT_EMISSOR)["perfil"] == "tecnico"


def test_token_adulterado(cliente, contas):
    token = contas["ana"]["headers"]["Authorization"] + "x"
    assert cliente.get("/auth/eu", headers={"Authorization": token}).status_code == 401


def test_token_assinado_com_outro_segredo(cliente, contas):
    h = token_falso(contas["admin"]["id"], "segredo-de-outra-pessoa-com-mais-de-32-caracteres")
    assert cliente.get("/auth/eu", headers=h).status_code == 401


def test_token_sem_assinatura_alg_none(cliente, contas):
    assert cliente.get("/auth/eu", headers=token_falso(contas["admin"]["id"], None)).status_code == 401


def test_token_expirado(cliente, contas):
    antigo = datetime.now(timezone.utc) - timedelta(hours=2)
    h = token_falso(contas["ana"]["id"], comum.JWT_SEGREDO, iat=antigo, exp=antigo + timedelta(minutes=5))
    assert cliente.get("/auth/eu", headers=h).status_code == 401


def test_token_com_perfil_inventado(cliente, contas):
    h = token_falso(contas["ana"]["id"], comum.JWT_SEGREDO, perfil="superusuario")
    assert cliente.get("/usuarios", headers=h).status_code == 401


def test_senha_guardada_com_hash(sessao, contas):
    from app.modelos import Usuario
    with sessao() as db:
        u = db.query(Usuario).filter_by(email="ana@x.com").one()
        assert SENHA not in u.senha_hash and u.senha_hash.startswith("scrypt$")


def test_senha_fraca_e_recusada(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "solicitante", "senha": "abcdefgh"})
    assert r.status_code == 422


def test_solicitante_nao_cria_usuario(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["ana"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "admin", "senha": "Forte1234"})
    assert r.status_code == 403


def test_requisicao_grande_demais(cliente, contas):
    corpo = '{"nome": "' + "x" * 70000 + '"}'
    r = cliente.post("/usuarios", headers={**contas["admin"]["headers"], "Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413
