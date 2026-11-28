"""Configurações do serviço de Chamados."""
import os

# Banco só deste serviço. No Docker, fica no volume `banco_chamados`.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chamados.db")

# Onde estão os outros serviços. No Docker, eles se chamam pelo nome (http://usuarios:8000).
USUARIOS_URL = os.getenv("USUARIOS_URL", "http://localhost:8001")
INVENTARIO_URL = os.getenv("INVENTARIO_URL", "http://localhost:8002")

# Tempo máximo de espera por outro serviço. Passou disso, responde 503 em vez de travar.
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "3"))
