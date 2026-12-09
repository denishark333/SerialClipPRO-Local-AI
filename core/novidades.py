"""Novidades: o histórico de versões (CHANGELOG) da última versão publicada.

O app lê o CHANGELOG direto do GitHub, na tag da última Release, como o verificador de
atualização. Assim uma instalação antiga mostra o que mudou nas versões que ela ainda não
tem, e não só o histórico que veio junto com ela. Sem internet (ou com o GitHub fora), vale
a cópia que vem no pacote do app.

A consulta fica guardada por uma hora; uma falha, por dez minutos, para a página abrir na
hora com a cópia local em vez de esperar a rede de novo.
"""
import json
import re
import threading
import time

from core import atualizacao
from core.config import BASE_DIR
from core.version import APP_VERSION

ARQUIVOS = {'pt': 'CHANGELOG.pt-BR.md', 'en': 'CHANGELOG.md'}
URL_BRUTA = 'https://raw.githubusercontent.com/{repositorio}/{tag}/{arquivo}'
# Só leitura de texto: a página não deve esperar tanto quanto o download de um instalador.
TIMEOUT = 8
VALIDADE_OK = 60 * 60
VALIDADE_FALHA = 10 * 60
LIMITE_BYTES = 2 * 1024 * 1024

_lock = threading.Lock()
_cache = {}


def arquivo_do_idioma(idioma):
    return ARQUIVOS['en' if str(idioma or '').lower().startswith('en') else 'pt']


def separar_versoes(texto):
    """'## Serial ClipPRO 3.3.0' ... ->[('3.3.0', 'corpo'), ...], na ordem do arquivo (mais recente primeiro)."""
    versoes = []
    atual = None
    linhas = []
    for linha in str(texto).splitlines():
        # '## Serial ClipPRO 3.3.0' (formato atual) ou '## 3.2.5' (tags publicadas antes dele).
        titulo = re.match(r'^##\s+(?:Serial\s+ClipPRO\s+)?v?(\d+\.\d+\.\d+)\b', linha, re.IGNORECASE)
        if titulo:
            if atual:
                versoes.append((atual, '\n'.join(linhas).strip()))
            atual, linhas = titulo.group(1), []
        elif atual:
            linhas.append(linha)
    if atual:
        versoes.append((atual, '\n'.join(linhas).strip()))
    return versoes


def _baixar_do_github(arquivo):
    """(tag, texto) do CHANGELOG na tag da última Release."""
    with atualizacao._abrir(atualizacao.URL_ULTIMA, timeout=TIMEOUT) as resposta:
        tag = str(json.load(resposta).get('tag_name', '')).strip()
    if atualizacao.versao_tupla(tag) is None:
        raise ValueError('tag inesperada')
    url = URL_BRUTA.format(repositorio=atualizacao.REPOSITORIO, tag=tag, arquivo=arquivo)
    with atualizacao._abrir(url, timeout=TIMEOUT) as resposta:
        return tag.lstrip('v'), resposta.read(LIMITE_BYTES).decode('utf-8')


def _texto_local(arquivo):
    try:
        return (BASE_DIR / arquivo).read_text(encoding='utf-8')
    except OSError:
        return ''


def _texto(arquivo):
    """(fonte, ultima_publicada, texto): do GitHub quando der; senão, a cópia local."""
    agora = time.monotonic()
    with _lock:
        guardado = _cache.get(arquivo)
        if guardado and agora < guardado['expira']:
            return guardado['valor']
    try:
        ultima, texto = _baixar_do_github(arquivo)
        valor, validade = ('github', ultima, texto), VALIDADE_OK
    except (OSError, ValueError, UnicodeDecodeError):
        valor, validade = ('local', None, _texto_local(arquivo)), VALIDADE_FALHA
    with _lock:
        _cache[arquivo] = {'valor': valor, 'expira': agora + validade}
    return valor


def novidades(idioma):
    """Versões do histórico, marcando as mais novas que a instalada."""
    fonte, ultima, texto = _texto(arquivo_do_idioma(idioma))
    instalada = atualizacao.versao_tupla(APP_VERSION)
    versoes = [{'versao': versao, 'texto': corpo,
                'nova': bool(instalada and atualizacao.versao_tupla(versao) > instalada)}
               for versao, corpo in separar_versoes(texto)]
    if ultima is None and versoes:
        ultima = versoes[0]['versao']
    return {'atual': APP_VERSION, 'ultima': ultima, 'fonte': fonte, 'versoes': versoes}


def limpar_cache():
    with _lock:
        _cache.clear()
