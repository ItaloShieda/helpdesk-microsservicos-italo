"""Configurações do serviço de Inventário."""
import os

# Banco só deste serviço. No Docker, fica no volume `banco_inventario`.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventario.db")
