"""Configurações do serviço de Usuários."""
import os

from comum.banco import url_do_banco

# Banco só deste serviço: no Docker, o contêiner PostgreSQL banco-usuarios.
DATABASE_URL = url_do_banco("usuarios")

# Proteção contra tentativas de adivinhar senhas
LOGIN_MAX_FALHAS = int(os.getenv("LOGIN_MAX_FALHAS", "5"))
LOGIN_JANELA_SEGUNDOS = int(os.getenv("LOGIN_JANELA_SEGUNDOS", "300"))
