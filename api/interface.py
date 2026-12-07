from fastapi import APIRouter
from pydantic import BaseModel, Field

from core import interface, registro

router = APIRouter(prefix='/interface')


@router.get('')
def obter():
    escolhido = interface.salvo()
    return {'idioma': escolhido or interface.idioma_do_sistema(), 'escolhido': escolhido is not None,
            'disponiveis': list(interface.IDIOMAS)}


@router.put('')
def salvar(config: interface.ConfigInterface):
    interface.salvar(config)
    return obter()


class ErroDaTela(BaseModel):
    """Falha ao desenhar uma parte da interface, como o React a relata. Tamanhos limitados: vai para o log."""
    mensagem: str = Field(default='', max_length=1000)
    onde: str = Field(default='', max_length=100)
    pilha: str = Field(default='', max_length=6000)


@router.post('/erro')
def erro_da_tela(erro: ErroDaTela):
    """Registra no errors.log a falha que a tela de erro mostrou: sem isto, ela não deixaria rastro."""
    registro.erro('interface', f"Tela com erro ({erro.onde or 'app'}): {erro.mensagem}"
                  + (f"\n{erro.pilha}" if erro.pilha else ''))
    return {'registrado': True}
