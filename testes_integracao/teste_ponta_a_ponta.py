"""Teste de ponta a ponta: usa o sistema inteiro pelo gateway, como a tela faz.

Uso (com tudo no ar, por exemplo depois de `docker compose up --build`):
    python testes_integracao/teste_ponta_a_ponta.py
    python testes_integracao/teste_ponta_a_ponta.py --inventario-fora   (depois de `docker compose stop inventario`)
"""
import os
import sys

import httpx

GATEWAY = os.getenv("GATEWAY_URL", "http://localhost:8000")
SENHA = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")
http = httpx.Client(base_url=GATEWAY, timeout=10)


def conferir(descricao: str, condicao: bool) -> None:
    print(("  OK   " if condicao else "  FALHOU ") + descricao)
    if not condicao:
        sys.exit(1)


def entrar(email: str) -> tuple[dict, int]:
    r = http.post("/auth/login", json={"email": email, "senha": SENHA})
    conferir(f"login de {email}", r.status_code == 200)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["usuario"]["id"]


def fluxo_completo() -> None:
    print("Saúde")
    saude = http.get("/saude").json()
    conferir(f"todos os serviços no ar: {saude['servicos']}", set(saude["servicos"].values()) == {"no ar"})

    print("Segurança")
    for rota in ("/chamados", "/ativos", "/usuarios", "/notificacoes", "/auth/eu"):
        conferir(f"GET {rota} sem token responde 401", http.get(rota).status_code == 401)
    conferir("token falso responde 401", http.get("/chamados", headers={"Authorization": "Bearer abc"}).status_code == 401)

    carla, carla_id = entrar("carla@empresa.com")
    ana, ana_id = entrar("ana@empresa.com")

    print("Fluxo completo de um chamado (como técnica)")
    r = http.post("/chamados", headers=carla, json={"titulo": "Teste de ponta a ponta", "descricao": "Passando pelo gateway",
                                                    "prioridade": "critica", "ativo_id": 1})
    conferir("abrir chamado com equipamento (Chamados confere no Inventário)", r.status_code == 201)
    cid = r.json()["id"]
    r = http.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": carla_id})
    conferir("atribuir à Carla (Chamados confere no serviço de Usuários)", r.json().get("status") == "em_atendimento")
    r = http.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": ana_id})
    conferir("atribuir a quem não é técnico é recusado", r.status_code == 422)
    conferir("comentar", http.post(f"/chamados/{cid}/comentarios", headers=carla, json={"texto": "Resolvido."}).status_code == 201)
    conferir("resolver", http.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "resolvido"}).status_code == 200)
    r = http.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "fechado"})
    conferir("fechar", r.json().get("status") == "fechado")
    avisos = [a["tipo"] for a in http.get("/notificacoes", headers=carla).json()]
    conferir(f"notificações da Carla: {avisos}", "ChamadoAberto" in avisos and "ChamadoAtribuido" in avisos)
    conferir("painel", http.get("/chamados/painel", headers=carla).json()["total"] >= 4)

    print("Permissões (como solicitante)")
    meus = http.get("/chamados", headers=ana).json()
    conferir("Ana só vê os próprios chamados", meus and all(c["solicitante_id"] == ana_id for c in meus))
    conferir("Ana não vê o chamado da Carla (404)", http.get(f"/chamados/{cid}", headers=ana).status_code == 404)
    r = http.post("/ativos", headers=ana, json={"patrimonio": "PAT-9", "tipo": "outro", "descricao": "X", "setor": "TI"})
    conferir("Ana não cadastra equipamento (403)", r.status_code == 403)


def com_inventario_fora() -> None:
    print("Inventário fora do ar")
    carla, _ = entrar("carla@empresa.com")
    conferir("/saude mostra o Inventário fora", http.get("/saude").json()["servicos"]["inventario"] == "fora do ar")
    conferir("lista de usuários continua funcionando", http.get("/usuarios", headers=carla).status_code == 200)
    conferir("lista de chamados continua funcionando", http.get("/chamados", headers=carla).status_code == 200)
    r = http.post("/chamados", headers=carla, json={"titulo": "Com equipamento", "descricao": "Teste", "prioridade": "alta", "ativo_id": 1})
    conferir(f"abrir com equipamento: 503 \"{r.json()['detail']}\"", r.status_code == 503)
    r = http.post("/chamados", headers=carla, json={"titulo": "Sem equipamento", "descricao": "Teste", "prioridade": "alta"})
    conferir("abrir sem equipamento continua funcionando", r.status_code == 201)


if __name__ == "__main__":
    com_inventario_fora() if "--inventario-fora" in sys.argv else fluxo_completo()
    print("Tudo certo!")
