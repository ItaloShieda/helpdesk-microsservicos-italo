"""Cria os equipamentos de exemplo quando o banco está vazio (só para aula).

Os ids saem na ordem abaixo (1 a 3). O serviço de Chamados usa esses mesmos
ids nos chamados de exemplo dele. Em produção, rode com DADOS_EXEMPLO=0.
"""
from sqlalchemy.orm import Session

from app import servico
from app.esquemas import AtivoCriar

ATIVOS = [
    ("PAT-0001", "computador", "Desktop Dell OptiPlex", "Financeiro"),  # id 1
    ("PAT-0002", "impressora", "Impressora HP LaserJet", "RH"),        # id 2
    ("PAT-0003", "notebook", "Notebook Lenovo ThinkPad", "TI"),         # id 3
]


def carregar(db: Session) -> None:
    if servico.listar(db):
        return
    for patrimonio, tipo, descricao, setor in ATIVOS:
        servico.criar(db, AtivoCriar(patrimonio=patrimonio, tipo=tipo, descricao=descricao, setor=setor))
