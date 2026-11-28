"""Configurações do serviço de Inventário."""
import os

from comum.banco import url_do_banco

# Banco só deste serviço: no Docker, o contêiner PostgreSQL banco-inventario.
DATABASE_URL = url_do_banco("inventario")
