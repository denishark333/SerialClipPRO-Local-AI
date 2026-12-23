"""Rotas dos controles compartilhados entre as telas abertas (core/painel.py)."""
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.painel import painel
from core.textos import tr

router = APIRouter(prefix='/painel')


class Mudancas(BaseModel):
    mudancas: dict[str, Any]


@router.get('')
def estado():
    return painel.estado()


@router.post('')
def mudar(pedido: Mudancas):
    try:
        return painel.mudar(pedido.mudancas)
    except ValueError as erro:
        raise HTTPException(422, tr('celular.pedido_invalido')) from erro
