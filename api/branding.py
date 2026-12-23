from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from core import branding
from core.painel import painel
from core.textos import tr

router = APIRouter(prefix='/marca')


def _nas_outras_telas(config):
    """As telas abertas (o PC e o celular) recebem a marca salva, com a imagem nova se ela mudou."""
    painel.marca_salva({**config, 'imagem': branding.versao_da_imagem()})
    return config


@router.get('')
def config():
    return branding.carregar()


@router.put('')
def salvar(data: branding.MarcaConfig):
    return _nas_outras_telas(branding.salvar(data))


@router.put('/imagem')
async def upload(request: Request):
    dados = bytearray()
    async for parte in request.stream():
        dados.extend(parte)
        if len(dados) > 5 * 1024 * 1024:
            raise HTTPException(413, tr('marca.limite'))
    try:
        return _nas_outras_telas(branding.upload(bytes(dados)))
    except ValueError as erro:  # imagem fora do aceito: a frase do core diz o que enviar
        raise HTTPException(422, str(erro)) from erro


@router.get('/imagem')
def imagem():
    with branding.lock:
        caminho = branding.BRAND_DIR / 'logo.png'
        if not caminho.exists():
            raise HTTPException(404, tr('marca.ausente'))
        return Response(caminho.read_bytes(), media_type='image/png', headers={'Cache-Control': 'no-store'})


@router.delete('')
def remover():
    branding.remover()
    return _nas_outras_telas(branding.carregar())
