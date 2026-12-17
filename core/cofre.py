"""Chaves de API no Gerenciador de Credenciais do Windows.

A chave nunca vai para arquivo do app, log ou relatório: o Windows a guarda cifrada para o usuário atual.
Fala direto com a API do sistema (advapi32), sem biblioteca a mais.
"""
import ctypes
import hashlib
import os
import re
from ctypes import wintypes

from core.config import DATA_DIR, PASTA_APP_INSTALADO

_TIPO_GENERICO = 1
_SO_NESTE_PC = 2
_NAO_ENCONTRADA = 1168
#: Caracteres que cabem num cabeçalho HTTP, sem espaços; o limite cobre as chaves longas dos serviços.
_CHAVE_VALIDA = re.compile(r'[\x21-\x7e]{8,1000}')


class ErroCofre(RuntimeError):
    """O Windows não deixou ler, gravar ou apagar a credencial. Nunca leva a chave no texto."""

    categoria = 'ia'

    def __init__(self, acao, codigo=0):
        super().__init__(f'Gerenciador de Credenciais do Windows: falha ao {acao} (código {codigo}).')
        self.codigo = codigo


class _Credencial(ctypes.Structure):
    _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD), ('TargetName', wintypes.LPWSTR),
                ('Comment', wintypes.LPWSTR), ('LastWritten', wintypes.FILETIME),
                ('CredentialBlobSize', wintypes.DWORD), ('CredentialBlob', ctypes.POINTER(ctypes.c_char)),
                ('Persist', wintypes.DWORD), ('AttributeCount', wintypes.DWORD), ('Attributes', ctypes.c_void_p),
                ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]


def _api():
    if os.name != 'nt':
        raise ErroCofre('abrir o cofre fora do Windows')
    api = ctypes.WinDLL('advapi32', use_last_error=True)
    api.CredWriteW.argtypes = [ctypes.POINTER(_Credencial), wintypes.DWORD]
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                              ctypes.POINTER(ctypes.POINTER(_Credencial))]
    api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    api.CredFree.argtypes = [ctypes.c_void_p]
    api.CredFree.restype = None
    for funcao in (api.CredWriteW, api.CredReadW, api.CredDeleteW):
        funcao.restype = wintypes.BOOL
    return api


def _alvo(provedor):
    """Nome da credencial. Outra pasta de dados (desenvolvimento, testes) não mexe na chave do app instalado."""
    if DATA_DIR == PASTA_APP_INSTALADO.resolve():
        return f'Serial ClipPRO/{provedor}'
    pasta = hashlib.sha256(str(DATA_DIR).lower().encode('utf-8')).hexdigest()[:8]
    return f'Serial ClipPRO ({pasta})/{provedor}'


def limpar(chave):
    """A chave sem espaços e quebras das pontas; levanta ValueError se não parece uma chave."""
    chave = (chave or '').strip()
    if not _CHAVE_VALIDA.fullmatch(chave):
        raise ValueError('chave fora do formato')
    return chave


def guardar(provedor, chave):
    dados = limpar(chave).encode('utf-8')
    conteudo = ctypes.create_string_buffer(dados, len(dados))
    credencial = _Credencial(Type=_TIPO_GENERICO, TargetName=_alvo(provedor), CredentialBlobSize=len(dados),
                             CredentialBlob=ctypes.cast(conteudo, ctypes.POINTER(ctypes.c_char)),
                             Persist=_SO_NESTE_PC, UserName=provedor)
    if not _api().CredWriteW(ctypes.byref(credencial), 0):
        raise ErroCofre('guardar a chave', ctypes.get_last_error())


def ler(provedor):
    """A chave guardada, ou None."""
    api = _api()
    ponteiro = ctypes.POINTER(_Credencial)()
    if not api.CredReadW(_alvo(provedor), _TIPO_GENERICO, 0, ctypes.byref(ponteiro)):
        codigo = ctypes.get_last_error()
        if codigo == _NAO_ENCONTRADA:
            return None
        raise ErroCofre('ler a chave', codigo)
    try:
        credencial = ponteiro.contents
        return ctypes.string_at(credencial.CredentialBlob, credencial.CredentialBlobSize).decode('utf-8', 'replace')
    finally:
        api.CredFree(ponteiro)


def apagar(provedor):
    """Remove a chave; sem chave guardada, não faz nada."""
    if not _api().CredDeleteW(_alvo(provedor), _TIPO_GENERICO, 0):
        codigo = ctypes.get_last_error()
        if codigo != _NAO_ENCONTRADA:
            raise ErroCofre('remover a chave', codigo)


# ---------------------------------------------------------------- arquivo cifrado
# O Gerenciador de Credenciais para em 2,5 KB, pouco para um login. A DPAPI cifra dados de qualquer tamanho para o
# usuário atual do Windows; quem chama guarda o resultado num arquivo.
class _Bloco(ctypes.Structure):
    _fields_ = [('tamanho', wintypes.DWORD), ('dados', ctypes.POINTER(ctypes.c_char))]


_SEM_JANELA = 1


def _dpapi(funcao, dados, acao):
    if os.name != 'nt':
        raise ErroCofre('abrir o cofre fora do Windows')
    crypt32, kernel32 = ctypes.WinDLL('crypt32', use_last_error=True), ctypes.WinDLL('kernel32')
    kernel32.LocalFree.argtypes, kernel32.LocalFree.restype = [ctypes.c_void_p], ctypes.c_void_p
    conteudo = ctypes.create_string_buffer(dados, len(dados))
    entrada, saida = _Bloco(len(dados), ctypes.cast(conteudo, ctypes.POINTER(ctypes.c_char))), _Bloco()
    if not getattr(crypt32, funcao)(ctypes.byref(entrada), None, None, None, None, _SEM_JANELA, ctypes.byref(saida)):
        raise ErroCofre(acao, ctypes.get_last_error())
    try:
        return ctypes.string_at(saida.dados, saida.tamanho)
    finally:
        kernel32.LocalFree(ctypes.cast(saida.dados, ctypes.c_void_p))


def cifrar(dados):
    return _dpapi('CryptProtectData', dados, 'cifrar a conta')


def decifrar(dados):
    return _dpapi('CryptUnprotectData', dados, 'abrir a conta')
