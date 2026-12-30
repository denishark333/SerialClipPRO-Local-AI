from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from core import branding, perfil
from core.painel import painel
from core.textos import tr

router = APIRouter(prefix='/marca')


def _nas_outras_telas(config):
    """As telas abertas (o PC e o celular) recebem a marca salva, com as imagens novas se elas mudaram."""
    painel.marca_salva({**config, 'imagem': branding.versao_da_imagem(), 'perfil': perfil.versao()})
    return config


@router.get('')
def config():
    return branding.carregar()


@router.put('')
def salvar(data: branding.MarcaConfig):
    return _nas_outras_telas(branding.salvar(data))


async def _receber(request, maximo, grande, guardar):
    dados = bytearray()
    async for parte in request.stream():
        dados.extend(parte)
        if len(dados) > maximo:
            raise HTTPException(413, tr(grande))
    try:
        return _nas_outras_telas(await run_in_threadpool(guardar, bytes(dados)))
    except ValueError as erro:  # imagem fora do aceito: a frase do core diz o que enviar
        raise HTTPException(422, str(erro)) from erro


@router.put('/imagem')
async def upload(request: Request):
    return await _receber(request, 5 * 1024 * 1024, 'marca.limite', branding.upload)


@router.get('/imagem')
def imagem():
    with branding.lock:
        caminho = branding.BRAND_DIR / 'logo.png'
        if not caminho.exists():
            raise HTTPException(404, tr('marca.ausente'))
        return Response(caminho.read_bytes(), media_type='image/png', headers={'Cache-Control': 'no-store'})


@router.put('/perfil')
async def enviar_perfil(request: Request):
    return await _receber(request, perfil.MAXIMO, 'marca.perfil_limite', perfil.enviar)


@router.get('/perfil')
def foto_de_perfil():
    foto = perfil.ler()
    if foto is None:
        raise HTTPException(404, tr('marca.ausente'))
    return Response(foto, media_type='image/png', headers={'Cache-Control': 'no-store'})


@router.delete('/perfil')
def remover_perfil():
    return _nas_outras_telas(perfil.remover())


@router.delete('')
def remover():
    branding.remover()
    return _nas_outras_telas(branding.carregar())
