"""Acrescenta ao requirements-build.lock.txt o SHA-256 de cada pacote, tirado do PyPI.

Com os hashes, o ``pip install -r requirements-build.lock.txt`` entra no modo de conferência:
recusa qualquer arquivo diferente do que foi publicado quando o lock foi feito.

Uso (depois de mudar alguma versão no lock):

    build-env\\Scripts\\python.exe scripts\\travar_hashes.py

O script lê só as linhas ``pacote==versão`` (as linhas de hash antigas são refeitas) e guarda
os hashes do código-fonte e das wheels que servem no Windows x64 (``win_amd64`` ou ``any``),
o único alvo do instalador.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

LOCK = Path(__file__).resolve().parent.parent / 'requirements-build.lock.txt'
CABECALHO = ('# Gerado a partir do build-env; os hashes vêm de scripts/travar_hashes.py.\n'
             '# Para mudar uma versão: edite a linha "pacote==versão" e rode o script de novo.\n')
_PINO = re.compile(r'^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;\\]+)')


def serve_no_windows_x64(nome_arquivo):
    """Código-fonte (.tar.gz/.zip) ou wheel para win_amd64 ou qualquer plataforma."""
    if not nome_arquivo.endswith('.whl'):
        return nome_arquivo.endswith(('.tar.gz', '.zip'))
    plataformas = nome_arquivo[:-4].split('-')[-1].split('.')
    return any(p in ('any', 'win_amd64') for p in plataformas)


def pinos(texto):
    """(pacote, versão) de cada linha fixada, na ordem do arquivo."""
    return [m.groups() for linha in texto.splitlines() if (m := _PINO.match(linha.strip()))]


def hashes_do_pypi(pacote, versao):
    with urllib.request.urlopen(f'https://pypi.org/pypi/{pacote}/{versao}/json', timeout=30) as resposta:
        arquivos = json.load(resposta)['urls']
    escolhidos = sorted({a['digests']['sha256'] for a in arquivos if serve_no_windows_x64(a['filename'])})
    if not escolhidos:
        raise SystemExit(f'{pacote}=={versao}: nenhum arquivo para Windows x64 no PyPI.')
    return escolhidos


def montar(lista, buscar=hashes_do_pypi):
    blocos = []
    for pacote, versao in lista:
        linhas = [f'{pacote}=={versao}'] + [f'    --hash=sha256:{h}' for h in buscar(pacote, versao)]
        blocos.append(' \\\n'.join(linhas))
    return CABECALHO + '\n'.join(blocos) + '\n'


def main():
    lista = pinos(LOCK.read_text(encoding='utf-8'))
    if not lista:
        raise SystemExit('Nenhum pacote==versão encontrado no lock.')
    LOCK.write_text(montar(lista), encoding='utf-8', newline='\n')
    print(f'{len(lista)} pacotes com hash em {LOCK.name}.')


if __name__ == '__main__':
    sys.exit(main())
