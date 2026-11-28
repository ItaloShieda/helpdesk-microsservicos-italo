"""Endereço do banco de cada serviço.

No Docker, cada serviço tem o seu próprio contêiner PostgreSQL (BANCO_HOST).
A senha não fica no código: vem de um arquivo criado pelo contêiner `segredo`.
Sem Docker (ou nos testes), usa um arquivo SQLite local.
"""
import os
from pathlib import Path
from urllib.parse import quote


def url_do_banco(nome: str) -> str:
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    host = os.getenv("BANCO_HOST")
    if not host:
        return f"sqlite:///./{nome}.db"
    senha = Path(os.getenv("BANCO_SENHA_ARQUIVO", "/segredo/banco")).read_text().strip()
    usuario = os.getenv("BANCO_USUARIO", "helpdesk")
    return f"postgresql+psycopg://{usuario}:{quote(senha)}@{host}:5432/{nome}"
