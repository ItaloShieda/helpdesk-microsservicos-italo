"""Configurações do serviço de Notificações."""
import os

from comum.banco import url_do_banco
from comum.fila import url_da_fila

# Banco só deste serviço: no Docker, o contêiner PostgreSQL banco-notificacoes.
DATABASE_URL = url_do_banco("notificacoes")

# A fila de onde vêm os eventos dos chamados (no Docker, o contêiner Redis "fila").
FILA_URL = url_da_fila()

# Nome deste leitor na fila. Fixo: se o serviço reiniciar, ele retoma os eventos que
# tinha recebido e ainda não tinha confirmado.
CONSUMIDOR = os.getenv("CONSUMIDOR", "notificacoes-1")
