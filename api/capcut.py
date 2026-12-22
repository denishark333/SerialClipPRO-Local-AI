"""Enviar um corte da Galeria para o CapCut: o resumo do que vai, o envio e o andamento dele."""
import threading
import time

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field

from api import review as revisao
from core import capcut, registro, review
from core.disco import eh_disco_cheio
from core.erros import ErroEsperado, ErroFFmpeg
from core.execution import liberar_manutencao, reservar_manutencao
from core.textos import tr

router = APIRouter(prefix='/capcut')
lock = threading.Lock()
#: Do último envio: ``nome`` é o corte; ``projeto`` e ``fora``, o resultado (ver ``capcut.enviar``).
VAZIO = {'executando': False, 'nome': None, 'etapa': None, 'erro': None, 'projeto': None, 'fora': []}
estado = dict(VAZIO)


class Envio(BaseModel):
    nome: str = Field(min_length=1, max_length=260)


class Consulta(Envio):
    #: Os efeitos como estão na Edição aberta; ausente, os salvos no corte.
    efeitos: list[revisao.Efeito] | None = Field(default=None, max_length=60)


@router.get('/status')
def status():
    with lock:
        return dict(estado)


@router.post('/resumo')
def resumo(consulta: Consulta):
    lista = None if consulta.efeitos is None else [e.model_dump(exclude_none=True) for e in consulta.efeitos]
    try:
        return capcut.resumo(consulta.nome, lista)
    except OSError as erro:
        raise HTTPException(404, tr('revisao.sem_base')) from erro
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro


def _avisar(etapa):
    with lock:
        estado['etapa'] = etapa


def _esperar_revisao(identificador):
    """Espera o corte que está sendo refeito terminar e reserva a vez; o que vai é sempre o corte já salvo."""
    while (andamento := revisao.status())['executando']:
        time.sleep(.5)
    if andamento['erro'] and andamento.get('id') == identificador:
        raise ErroEsperado(tr('capcut.edicao_falhou', erro=andamento['erro']))
    # A Revisão solta a trava logo depois de avisar que terminou.
    for _ in range(20):
        if reservar_manutencao():
            return
        time.sleep(.25)
    raise ErroEsperado(tr('capcut.aguarde'))


def executar(identificador, esperar=False):
    reservado = not esperar
    try:
        if esperar:
            _esperar_revisao(identificador)
            reservado = True
        resultado = capcut.enviar(identificador, _avisar)
        with lock:
            estado.update(projeto=resultado['nome'], fora=resultado['fora'])
    except Exception as erro:
        if isinstance(erro, (ErroEsperado, ValueError)):
            frase = str(erro)
            registro.aviso(registro.categoria_de(erro, 'app'), f'CapCut: projeto não criado: {erro}')
        else:
            frase = tr('capcut.sem_espaco' if eh_disco_cheio(erro) else 'capcut.falhou')
            detalhe = f'\n{erro.detalhe}' if isinstance(erro, ErroFFmpeg) else ''
            registro.erro(registro.categoria_de(erro, 'app'), f'CapCut: projeto não criado: {erro}{detalhe}', erro)
        with lock:
            estado['erro'] = frase
    finally:
        with lock:
            estado.update(executando=False, etapa=None)
        if reservado:
            liberar_manutencao()


@router.post('/enviar')
def enviar(pedido: Envio, tarefas: BackgroundTasks):
    identificador = review.base_do_corte(pedido.nome)
    if identificador is None:
        raise HTTPException(404, tr('revisao.sem_base'))
    if capcut.pasta_projetos() is None:
        raise HTTPException(422, tr('capcut.nao_encontrado'))
    with lock:
        # Com um corte sendo refeito, o envio espera por ele; com o pipeline ou outro envio, não.
        esperar = not estado['executando'] and revisao.status()['executando']
        if estado['executando'] or not (esperar or reservar_manutencao()):
            raise HTTPException(409, tr('capcut.aguarde'))
        estado.update(VAZIO, executando=True, nome=pedido.nome, etapa='aplicando' if esperar else None)
    tarefas.add_task(executar, identificador, esperar)
    return {'nome': pedido.nome}
