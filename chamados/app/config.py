"""Configurações do serviço de Chamados."""
import os

from comum.banco import url_do_banco
from comum.fila import url_da_fila

# Banco só deste serviço: no Docker, o contêiner PostgreSQL banco-chamados.
DATABASE_URL = url_do_banco("chamados")

# Onde estão os outros serviços. No Docker, eles se chamam pelo nome (http://usuarios:8000).
USUARIOS_URL = os.getenv("USUARIOS_URL", "http://localhost:8001")
INVENTARIO_URL = os.getenv("INVENTARIO_URL", "http://localhost:8002")

# Tempo máximo de espera por outro serviço. Passou disso, responde 503 em vez de travar.
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "3"))

# A fila onde os eventos dos chamados são publicados (no Docker, o contêiner Redis "fila").
FILA_URL = url_da_fila()
