"""Impede o Windows de suspender enquanto uma execução do pipeline está em andamento.

O pedido é o mesmo que um player de vídeo faz: vale só para a linha de execução que o fez e
só até ser retirado. A tela continua podendo apagar, e o perfil de energia do usuário não muda.
Como o Windows prende o pedido à linha de execução, ``manter_acordado`` precisa envolver o
trabalho inteiro dentro da mesma thread (é o que ``executar_pipeline_background`` faz).
Fora do Windows, não faz nada.
"""
import ctypes
import sys
import threading
from contextlib import contextmanager

from core import registro

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
#: Threads com o pedido feito: a fila envolve vários vídeos, e o fim de cada um não pode retirar o dela.
_pedido = threading.local()


def _definir_estado(flags):
    """Chama SetThreadExecutionState; devolve False se não der (fora do Windows ou falha da API)."""
    if sys.platform != 'win32':
        return False
    try:
        funcao = ctypes.windll.kernel32.SetThreadExecutionState
        funcao.restype = ctypes.c_uint32
        funcao.argtypes = [ctypes.c_uint32]
        return funcao(flags) != 0
    except (AttributeError, OSError):
        return False


@contextmanager
def manter_acordado():
    """Pede ao Windows para não suspender durante o bloco e sempre retira o pedido ao sair.

    Dentro de outro ``manter_acordado`` da mesma thread, não faz nada: quem pediu primeiro é quem retira.
    """
    if getattr(_pedido, 'ativo', False):
        yield True
        return
    ativo = _definir_estado(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    if ativo:
        registro.atividade('pipeline', '[Energia] O Windows não vai suspender enquanto a execução durar.')
    elif sys.platform == 'win32':
        registro.aviso('pipeline', '[Energia] Não foi possível pedir ao Windows para não suspender.')
    _pedido.ativo = ativo
    try:
        yield ativo
    finally:
        _pedido.ativo = False
        if ativo:
            _definir_estado(ES_CONTINUOUS)
