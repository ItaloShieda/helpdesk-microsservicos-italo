def test_saude(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


def test_admin_cria_usuario(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Davi", "email": "davi@x.com", "perfil": "tecnico", "senha": "Forte1234"})
    assert r.status_code == 201
    assert "senha" not in r.json() and "senha_hash" not in r.json()


def test_email_repetido_e_recusado(cliente, contas):
    dados = {"nome": "Ana 2", "email": "ANA@x.com", "perfil": "solicitante", "senha": "Forte1234"}
    assert cliente.post("/usuarios", headers=contas["admin"]["headers"], json=dados).status_code == 422


def test_usuario_inexistente(cliente, contas):
    assert cliente.get("/usuarios/99", headers=contas["ana"]["headers"]).status_code == 404


def test_obter_usuario_mostra_o_perfil(cliente, contas):
    """É esta rota que o serviço de Chamados usa para conferir se alguém é técnico."""
    r = cliente.get(f"/usuarios/{contas['carla']['id']}", headers=contas["ana"]["headers"]).json()
    assert r["perfil"] == "tecnico" and "email" not in r


def test_lista_publica_nao_mostra_email(cliente, contas):
    lista = cliente.get("/usuarios", headers=contas["ana"]["headers"]).json()
    assert lista and all("email" not in u for u in lista)


def test_eu_mostra_os_proprios_dados(cliente, contas):
    assert cliente.get("/auth/eu", headers=contas["ana"]["headers"]).json()["email"] == "ana@x.com"


def test_trocar_a_propria_senha(cliente, contas):
    h = contas["ana"]["headers"]
    r = cliente.patch("/auth/senha", headers=h, json={"senha_atual": "Senha123", "senha_nova": "NovaSenha456"})
    assert r.status_code == 204
    assert cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "Senha123"}).status_code == 401
    assert cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "NovaSenha456"}).status_code == 200


def test_trocar_senha_exige_a_senha_atual_e_senha_forte(cliente, contas):
    h = contas["ana"]["headers"]
    assert cliente.patch("/auth/senha", headers=h, json={"senha_atual": "errada", "senha_nova": "NovaSenha456"}).status_code == 400
    assert cliente.patch("/auth/senha", headers=h, json={"senha_atual": "Senha123", "senha_nova": "fraca"}).status_code == 422
    assert cliente.patch("/auth/senha", json={"senha_atual": "Senha123", "senha_nova": "NovaSenha456"}).status_code == 401
