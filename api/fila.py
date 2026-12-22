"""Rotas da fila de vídeos. A regra toda fica em core/fila.py, para outras interfaces usarem as mesmas operações."""
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.models import PipelineRequest, StudioConfigRequest
from core.fila import ErroFila, fila
from core.plataformas import plataforma
from core.textos import tr

router = APIRouter(prefix='/fila')


class VideoDaFila(PipelineRequest):
    #: Enquadramento só deste vídeo; ausente, vale uma cópia do que está salvo no Modo Estúdio.
    enquadramento: StudioConfigRequest | None = None


class Posicao(BaseModel):
    posicao: int = Field(ge=0)


class Pausa(BaseModel):
    ativo: bool = True


def _fazer(acao, *args):
    try:
        acao(*args)
    except ErroFila as erro:
        raise HTTPException(409, str(erro)) from erro
    return fila.status()


@router.get('')
def status():
    return fila.status()


def _conferir(pedido):
    """(entrada, opções, enquadramento) do pedido, como a fila guarda."""
    # Um arquivo que não existe só apareceria de madrugada, com ninguém por perto.
    if plataforma(pedido.entrada) == 'arquivo' and not os.path.isfile(pedido.entrada):
        raise HTTPException(422, tr('pipeline.arquivo_ausente', entrada=pedido.entrada))
    manual = pedido.modo_curadoria == 'manual'
    opcoes = pedido.model_dump(exclude={'entrada', 'trechos', 'juntar', 'enquadramento'})
    opcoes.update(trechos=[t.model_dump(exclude_none=True) for t in pedido.trechos] if manual else None,
                  juntar=pedido.juntar and manual)
    enquadramento = pedido.enquadramento and {**pedido.enquadramento.model_dump(), 'enquadramento_feito': True}
    return pedido.entrada, opcoes, enquadramento


@router.post('/itens')
def adicionar(pedido: VideoDaFila):
    """Guarda o vídeo com as opções e o enquadramento dele."""
    return _fazer(fila.adicionar, *_conferir(pedido))


@router.put('/itens/{identificador}')
def editar(identificador: str, pedido: VideoDaFila):
    return _fazer(fila.editar, identificador, *_conferir(pedido))


@router.delete('/itens/{identificador}')
def remover(identificador: str):
    return _fazer(fila.remover, identificador)


@router.post('/itens/{identificador}/mover')
def mover(identificador: str, destino: Posicao):
    return _fazer(fila.mover, identificador, destino.posicao)


@router.post('/itens/{identificador}/repetir')
def repetir(identificador: str):
    return _fazer(fila.repetir, identificador)


@router.post('/limpar')
def limpar():
    return _fazer(fila.limpar)


@router.post('/iniciar')
def iniciar():
    return _fazer(fila.iniciar)


@router.post('/pausar')
def pausar(pausa: Pausa):
    return _fazer(fila.pausar, pausa.ativo)


@router.post('/parar')
def parar():
    return _fazer(fila.parar)
