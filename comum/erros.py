"""Erros de negócio e como cada um vira uma resposta HTTP."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError


class NaoEncontrado(Exception):
    """O recurso pedido não existe (ou o usuário não pode vê-lo)."""


class RegraDeNegocio(Exception):
    """A operação viola uma regra do sistema."""


class SemPermissao(Exception):
    """O usuário está logado, mas não pode fazer esta operação."""


class ServicoIndisponivel(Exception):
    """Outro serviço não respondeu a tempo (fora do ar, lento ou com erro)."""


def registrar_tratamentos(app: FastAPI) -> None:
    def resposta(codigo: int):
        return lambda request, erro: JSONResponse(status_code=codigo, content={"detail": str(erro)})

    app.add_exception_handler(NaoEncontrado, resposta(404))
    app.add_exception_handler(RegraDeNegocio, resposta(422))
    app.add_exception_handler(SemPermissao, resposta(403))
    app.add_exception_handler(ServicoIndisponivel, resposta(503))

    @app.exception_handler(IntegrityError)
    def tratar_conflito(request: Request, erro: IntegrityError):
        # Não expõe detalhes do banco na resposta
        return JSONResponse(status_code=409, content={"detail": "O registro conflita com outro já existente."})
