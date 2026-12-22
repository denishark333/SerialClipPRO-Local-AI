"""Quem transcreve as falas: o Whisper deste PC (padrão) ou um serviço na nuvem com a chave da pessoa."""
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from api.ia import ESPERA_NOVO_TESTE, chave_digitada, recusar_durante_geracao
from core import cofre, registro, transcricao_nuvem as nuvem
from core.textos import tr

router = APIRouter(prefix='/transcricao')


class EscolhaServico(BaseModel):
    """Sem ``chave``, vale a que já está guardada. SecretStr: um erro de validação não devolve a chave."""
    provedor: str
    modelo: str
    chave: SecretStr | None = None


class EscolhaProvedor(BaseModel):
    provedor: str


def _recusar():
    recusar_durante_geracao('transcricao_nuvem.em_andamento')


def _falha_no_cofre(erro):
    registro.aviso('transcricao', str(erro))
    return HTTPException(500, tr('provedor.cofre'))


@router.get('')
def obter():
    return nuvem.descrever()


@router.get('/estado')
def estado():
    """O serviço em uso (None no PC) e se a chave dele está guardada. Não chama o serviço."""
    provedor = nuvem.carregar().provedor
    return {'servico': nuvem.servico(), 'pronto': provedor == nuvem.LOCAL or bool(nuvem.chave_final(provedor))}


@router.put('/provedor')
def alternar(escolha: EscolhaProvedor):
    """Alterna entre o PC e um serviço com chave guardada. Sem testar nada: a chave só foi guardada porque funcionou."""
    _recusar()
    if escolha.provedor != nuvem.LOCAL:
        if escolha.provedor not in nuvem.SERVICOS:
            raise HTTPException(422, tr('provedor.desconhecido'))
        if not nuvem.chave_final(escolha.provedor):
            raise HTTPException(422, tr('transcricao_nuvem.sem_chave', nome=nuvem.SERVICOS[escolha.provedor]['nome']))
    nuvem.salvar(nuvem.carregar().model_copy(update={'provedor': escolha.provedor}))
    return nuvem.descrever()


def _testar(provedor, modelo, chave):
    try:
        nuvem.testar(provedor, modelo, chave)
    except nuvem.ErroTranscricao as erro:
        if erro.tipo != 'lotado':
            raise
        time.sleep(ESPERA_NOVO_TESTE)
        nuvem.testar(provedor, modelo, chave)


@router.put('/servico')
def usar_servico(escolha: EscolhaServico):
    """Testa a chave com o modelo escolhido; só o que funcionou é guardado e passa a valer."""
    _recusar()
    if escolha.modelo not in nuvem.SERVICOS.get(escolha.provedor, {}).get('modelos', ()):
        raise HTTPException(422, tr('provedor.desconhecido'))
    nova = chave_digitada(escolha.chave)
    try:
        _testar(escolha.provedor, escolha.modelo, nova or nuvem.ler_chave(escolha.provedor))
        if nova:
            nuvem.guardar_chave(escolha.provedor, nova)
    except nuvem.ErroTranscricao as erro:
        raise HTTPException(503 if erro.passageira else 422, str(erro)) from erro
    except cofre.ErroCofre as erro:
        raise _falha_no_cofre(erro) from erro
    config = nuvem.carregar()
    nuvem.salvar(config.model_copy(update={'provedor': escolha.provedor,
                                           'modelos': {**config.modelos, escolha.provedor: escolha.modelo}}))
    return nuvem.descrever()


@router.delete('/servico/{provedor}')
def remover_chave(provedor: str):
    """Apaga a chave do cofre. Se o serviço estava em uso, a transcrição volta para o PC."""
    _recusar()
    if provedor not in nuvem.SERVICOS:
        raise HTTPException(422, tr('provedor.desconhecido'))
    try:
        nuvem.apagar_chave(provedor)
    except cofre.ErroCofre as erro:
        raise _falha_no_cofre(erro) from erro
    config = nuvem.carregar()
    if config.provedor == provedor:
        nuvem.salvar(config.model_copy(update={'provedor': nuvem.LOCAL}))
    return nuvem.descrever()
