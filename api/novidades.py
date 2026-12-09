from fastapi import APIRouter, Query

from core import novidades as nucleo

router = APIRouter()


@router.get('/novidades')
def novidades(idioma: str = Query('pt-BR')):
    """Histórico de versões para a página Novidades (do GitHub ou, sem rede, o do pacote)."""
    return nucleo.novidades(idioma)
