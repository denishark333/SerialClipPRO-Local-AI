"""Página Celular do PC: liga o acesso, mostra o QR Code e a lista de aparelhos. Só atende o próprio PC."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.routes import exigir_pedido_local
from core.celular import VALIDADE_CODIGO, celular
from core.servidor_celular import servidor
from core.textos import tr

router = APIRouter(prefix='/celular', dependencies=[Depends(exigir_pedido_local)])


class Ligar(BaseModel):
    ligado: bool


class Endereco(BaseModel):
    #: None: o da conexão em uso, escolhido pelo app.
    ip: str | None = None


def _situacao():
    return {'ligado': celular.ligado, 'no_ar': servidor.no_ar, 'erro': servidor.erro and tr(f'celular.{servidor.erro}'),
            'endereco': servidor.endereco and servidor.endereco[0],
            'link': servidor.endereco and 'http://{}:{}'.format(*servidor.endereco), 'enderecos': servidor.enderecos,
            'codigo_segundos': celular.segundos_do_codigo(), 'aparelhos': celular.aparelhos()}


@router.get('')
async def situacao():
    return _situacao()


@router.put('')
async def ligar(escolha: Ligar):
    await servidor.ligar(escolha.ligado)
    return _situacao()


@router.put('/endereco')
async def escolher_endereco(escolha: Endereco):
    if escolha.ip is not None and escolha.ip not in [e['ip'] for e in servidor.enderecos]:
        raise HTTPException(422, tr('celular.sem_rede'))
    celular.preferir(escolha.ip)
    await servidor.ajustar()
    return _situacao()


@router.post('/codigo')
def codigo():
    """QR Code novo. O endereço completo não vai para log nenhum: a parte secreta fica depois do "#"."""
    import segno
    if not servidor.endereco:
        raise HTTPException(409, tr(f"celular.{servidor.erro or 'desligado'}"))
    ip, porta = servidor.endereco
    qr = segno.make(f'http://{ip}:{porta}/conectar#{celular.novo_codigo()}', error='m', micro=False)
    # Sempre preto no branco, com a margem do padrão: no tema escuro, um código claro não é lido por todo celular.
    return {'qr': qr.svg_data_uri(scale=8, border=4, dark='#000', light='#fff'), 'segundos': VALIDADE_CODIGO}


@router.delete('/aparelhos/{identificador}')
def desconectar(identificador: str):
    if not celular.desconectar(identificador):
        raise HTTPException(404, tr('celular.aparelho_ausente'))
    return _situacao()
