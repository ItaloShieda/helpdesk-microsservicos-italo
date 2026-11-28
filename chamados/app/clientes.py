"""Chamadas HTTP para os outros serviços.

No monólito, isto era uma chamada de função (`usuarios.servico.obter_tecnico`).
Agora é uma requisição pela rede, e a rede pode falhar. Por isso:
- toda chamada tem tempo limite (timeout);
- o token do usuário é repassado no cabeçalho Authorization;
- se o outro serviço estiver fora do ar, vira ServicoIndisponivel (503).
"""
import httpx

from app.config import INVENTARIO_URL, TIMEOUT_SEGUNDOS, USUARIOS_URL
from comum.erros import NaoEncontrado, RegraDeNegocio, ServicoIndisponivel

http = httpx.Client(timeout=TIMEOUT_SEGUNDOS)


def _buscar(servico: str, url: str, token: str) -> dict | None:
    """Faz o GET e devolve o JSON, ou None se o outro serviço responder 404."""
    try:
        resposta = http.get(url, headers={"Authorization": f"Bearer {token}"})
    except httpx.RequestError as erro:  # fora do ar, nome não encontrado ou passou do timeout
        raise ServicoIndisponivel(
            f"O serviço de {servico} está fora do ar. Tente de novo em instantes."
        ) from erro
    if resposta.status_code == 404:
        return None
    if resposta.status_code != 200:
        raise ServicoIndisponivel(f"O serviço de {servico} respondeu com erro ({resposta.status_code}).")
    return resposta.json()


def obter_ativo(ativo_id: int, token: str) -> dict:
    ativo = _buscar("Inventário", f"{INVENTARIO_URL}/ativos/{ativo_id}", token)
    if ativo is None:
        raise NaoEncontrado(f"Ativo {ativo_id} não encontrado.")
    return ativo


def obter_tecnico(usuario_id: int, token: str) -> dict:
    usuario = _buscar("Usuários", f"{USUARIOS_URL}/usuarios/{usuario_id}", token)
    if usuario is None:
        raise NaoEncontrado(f"Usuário {usuario_id} não encontrado.")
    if usuario["perfil"] != "tecnico":
        raise RegraDeNegocio(f"Usuário {usuario_id} não é técnico.")
    return usuario
