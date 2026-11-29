"""Teste de ponta a ponta: usa o sistema inteiro pelo gateway, como a tela faz.

Uso (com tudo no ar, por exemplo depois de `docker compose up --build`):
    python testes_integracao/teste_ponta_a_ponta.py
    python testes_integracao/teste_ponta_a_ponta.py --inventario-fora      (depois de `docker compose stop inventario`)
    python testes_integracao/teste_ponta_a_ponta.py --notificacoes-fora    (depois de `docker compose stop notificacoes`)
    python testes_integracao/teste_ponta_a_ponta.py --notificacoes-voltou  (depois de `docker compose start notificacoes`)
"""
import os
import sys
import time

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


def esperar(condicao, segundos: float = 20) -> bool:
    """Os avisos chegam pela fila, um pouco depois: tenta de novo até dar certo ou acabar o tempo."""
    limite = time.monotonic() + segundos
    while True:
        try:
            if condicao():
                return True
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        if time.monotonic() > limite:
            return False
        time.sleep(0.5)


def avisos_do_chamado(headers: dict, chamado_id: int) -> list[str]:
    return [a["tipo"] for a in http.get("/notificacoes", headers=headers).json() if a["chamado_id"] == chamado_id]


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
    chegaram = esperar(lambda: {"ChamadoAberto", "ChamadoAtribuido"} <= set(avisos_do_chamado(carla, cid)))
    conferir(f"eventos viraram avisos para a Carla (pela fila): {avisos_do_chamado(carla, cid)}", chegaram)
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


def com_notificacoes_fora() -> None:
    print("Notificações fora do ar")
    carla, _ = entrar("carla@empresa.com")
    conferir("/saude mostra Notificações fora", http.get("/saude").json()["servicos"]["notificacoes"] == "fora do ar")
    r = http.get("/notificacoes", headers=carla)
    conferir(f"ver avisos: 503 \"{r.json()['detail']}\"", r.status_code == 503)
    r = http.post("/chamados", headers=carla, json={"titulo": "Aberto com Notificações fora", "descricao": "Teste", "prioridade": "baixa"})
    conferir("abrir chamado continua funcionando (o evento espera na fila)", r.status_code == 201)


def depois_que_notificacoes_voltou() -> None:
    print("Notificações de volta")
    carla, carla_id = entrar("carla@empresa.com")
    conferir("/saude mostra Notificações no ar", esperar(lambda: http.get("/saude").json()["servicos"]["notificacoes"] == "no ar"))
    meus = [c["id"] for c in http.get("/chamados", headers=carla).json() if c["solicitante_id"] == carla_id]
    cid = max(meus)
    chegou = esperar(lambda: "ChamadoAberto" in avisos_do_chamado(carla, cid))
    conferir(f"o aviso do chamado #{cid}, aberto com o serviço fora, chegou depois", chegou)


if __name__ == "__main__":
    if "--inventario-fora" in sys.argv:
        com_inventario_fora()
    elif "--notificacoes-fora" in sys.argv:
        com_notificacoes_fora()
    elif "--notificacoes-voltou" in sys.argv:
        depois_que_notificacoes_voltou()
    else:
        fluxo_completo()
    print("Tudo certo!")
