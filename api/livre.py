"""Rotas do Modo Livre. A regra toda fica em core/livre.py."""
import os
import re
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from starlette.requests import ClientDisconnect

from api.video_local import EXTENSOES_VIDEO
from core.cenas_troca import MAXIMO_DA_FOTO
from core.execution import finalizar_execucao, reservar_execucao
from core.livre import ErroLivre, livre
from core.textos import tr

router = APIRouter(prefix='/livre')
#: O take vai para o disco em blocos deste tamanho, sem passar inteiro pela memória.
BLOCO = 4 * 1024 * 1024


class Ordem(BaseModel):
    ids: list[str] = Field(max_length=100)


class Cena(BaseModel):
    """Como a pessoa quer uma cena do vídeo pronto."""
    forma: Literal['video', 'fichas', 'numero', 'regua', 'objetos', 'foto', 'nenhuma']
    #: O que ela escreveu em cada campo da cena (core/cenas_fala.campos).
    textos: dict[str, str] | None = Field(default=None, max_length=12)
    foto: str | None = Field(default=None, pattern=r'^foto_[0-9a-f]{32}\.jpg$')


class Montagem(BaseModel):
    idioma: Literal["pt", "en", "es", "fr", "de", "it", "ja", "ko", "auto"] = "pt"


def _fazer(acao, *args):
    try:
        return acao(*args)
    except ErroLivre as erro:
        raise HTTPException(409, str(erro)) from erro


@router.get('')
def estado():
    return livre.estado()


async def _receber(request, provisorio):
    """Grava no disco o corpo do pedido (o vídeo cru), em blocos."""
    recebido, bloco = 0, bytearray()
    with open(provisorio, 'wb') as arquivo:
        async for pedaco in request.stream():
            bloco += pedaco
            recebido += len(pedaco)
            if len(bloco) >= BLOCO:
                await run_in_threadpool(arquivo.write, bytes(bloco))
                bloco.clear()
        await run_in_threadpool(arquivo.write, bytes(bloco))
    return recebido


@router.post('/takes')
async def enviar(request: Request, nome: str = Query(min_length=1, max_length=255)):
    """Recebe um take (o arquivo vem cru no corpo do pedido) e o põe no fim da lista."""
    nome = re.split(r'[\\/]', nome)[-1]
    extensao = os.path.splitext(nome)[1].lower()
    if extensao not in EXTENSOES_VIDEO:
        raise HTTPException(422, tr('livre.nao_e_video'))
    tamanho = request.headers.get('content-length', '')
    provisorio = await run_in_threadpool(_fazer, livre.abrir_envio, extensao, int(tamanho) if tamanho.isdigit() else 0)
    try:
        if not await _receber(request, provisorio):
            raise HTTPException(422, tr('livre.nao_e_video'))
        return await run_in_threadpool(livre.guardar, provisorio, nome)
    except ErroLivre as erro:
        raise HTTPException(422, str(erro)) from erro
    except ClientDisconnect as erro:
        raise HTTPException(400, tr('livre.envio_parou')) from erro
    finally:
        await run_in_threadpool(livre.fechar_envio, provisorio)


@router.get('/takes/{identificador}/miniatura')
def miniatura(identificador: str):
    arquivo = livre.miniatura(identificador)
    if arquivo is None:
        raise HTTPException(404, tr('livre.ausente'))
    return FileResponse(arquivo, media_type='image/jpeg', headers={'Cache-Control': 'private, max-age=86400'})


@router.get('/cenas/{numero}/miniatura')
def miniatura_da_cena(numero: int):
    arquivo = livre.miniatura_da_cena(numero)
    if arquivo is None:
        raise HTTPException(404, tr('livre.ausente'))
    # O número se repete no vídeo seguinte: a tela pergunta de novo sempre.
    return FileResponse(arquivo, media_type='image/jpeg', headers={'Cache-Control': 'no-cache'})


@router.post('/cenas/{numero}')
def trocar_cena(numero: int, pedido: Cena, background_tasks: BackgroundTasks):
    """Troca, corrige ou tira uma cena; o vídeo é refeito em segundo plano e o estado conta quanto falta."""
    if _fazer(livre.trocar, numero, pedido.forma, pedido.textos, pedido.foto):
        background_tasks.add_task(livre.refazer)
    return livre.estado()


@router.post('/cenas/{numero}/amostra')
def amostra_da_cena(numero: int, pedido: Cena):
    """Um quadro do vídeo com a cena do jeito pedido, sem mudar nada."""
    return Response(_fazer(livre.amostra, numero, pedido.forma, pedido.textos, pedido.foto), media_type='image/jpeg', headers={'Cache-Control': 'no-store'})


@router.post('/fotos')
async def enviar_foto(request: Request):
    """Recebe a foto que a pessoa escolheu para uma cena (o arquivo vem cru no corpo do pedido)."""
    conteudo = bytearray()
    async for pedaco in request.stream():
        if len(conteudo) <= MAXIMO_DA_FOTO:   # passou disso: lê o resto sem guardar, e a frase chega à tela
            conteudo += pedaco
    return {'foto': await run_in_threadpool(_fazer, livre.guardar_foto, bytes(conteudo))}


@router.delete('/takes/{identificador}')
def tirar(identificador: str):
    return _fazer(livre.tirar, identificador)


@router.delete('/takes')
def tirar_todos():
    return _fazer(livre.tirar)


@router.put('/ordem')
def ordenar(pedido: Ordem):
    return _fazer(livre.ordenar, pedido.ids)


@router.post('/montar')
def montar(pedido: Montagem, background_tasks: BackgroundTasks):
    execucao = reservar_execucao()
    if execucao is None:
        raise HTTPException(409, tr('pipeline.ja_em_execucao'))
    try:
        lista = livre.comecar(execucao)
        background_tasks.add_task(livre.montar, lista, execucao, pedido.idioma)
    except Exception as erro:
        finalizar_execucao(execucao)
        if isinstance(erro, ErroLivre):
            raise HTTPException(409, str(erro)) from erro
        raise
    return livre.estado()


@router.post('/cancelar')
def cancelar():
    return livre.cancelar()


@router.post('/voltar')
def voltar():
    return _fazer(livre.voltar)
