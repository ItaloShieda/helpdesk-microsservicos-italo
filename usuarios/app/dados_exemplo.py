"""Cria os usuários de exemplo quando o banco está vazio (só para aula).

Os ids saem na ordem abaixo (1 a 5). O serviço de Chamados usa esses mesmos
ids nos chamados de exemplo dele. Em produção, rode com DADOS_EXEMPLO=0.
"""
import os

from sqlalchemy.orm import Session

from app import servico
from app.esquemas import UsuarioCriar

SENHA = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")

USUARIOS = [
    ("Admin TI", "admin@empresa.com", "admin"),        # id 1
    ("Ana Souza", "ana@empresa.com", "solicitante"),   # id 2
    ("Bruno Lima", "bruno@empresa.com", "solicitante"),  # id 3
    ("Carla Dias", "carla@empresa.com", "tecnico"),    # id 4
    ("Diego Rocha", "diego@empresa.com", "tecnico"),   # id 5
]


def carregar(db: Session) -> None:
    if servico.listar(db):
        return
    for nome, email, perfil in USUARIOS:
        servico.criar(db, UsuarioCriar(nome=nome, email=email, perfil=perfil, senha=SENHA))
