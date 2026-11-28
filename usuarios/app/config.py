"""Configurações do serviço de Usuários."""
import os

# Banco só deste serviço. No Docker, fica no volume `banco_usuarios`.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./usuarios.db")

# Proteção contra tentativas de adivinhar senhas
LOGIN_MAX_FALHAS = int(os.getenv("LOGIN_MAX_FALHAS", "5"))
LOGIN_JANELA_SEGUNDOS = int(os.getenv("LOGIN_JANELA_SEGUNDOS", "300"))
