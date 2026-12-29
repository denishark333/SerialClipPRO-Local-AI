"""Collect original notices for distribution; does not import app/model runtimes."""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
NOTICE = re.compile(r'(?i)^(licen[sc]e|copying|notice|thirdparty|authors)')


def registrar(origem, destino, relativo, arquivos):
    """Copy bytes unchanged and reject paths outside the notice directory."""
    base = Path(destino).resolve()
    saida = (base / relativo).resolve()
    if not saida.is_relative_to(base) or saida == base:
        raise ValueError(f'Notice path outside output directory: {relativo}')
    dados = Path(origem).read_bytes()
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_bytes(dados)
    arquivos.append({'path': saida.relative_to(base).as_posix(),
                     'sha256': hashlib.sha256(dados).hexdigest(), 'bytes': len(dados)})


def coletar(destino, raiz=ROOT):
    destino, raiz = Path(destino), Path(raiz)
    arquivos, distribuicoes = [], []
    for dist in sorted(metadata.distributions(), key=lambda d: d.metadata['Name'].lower()):
        nome, versao = dist.metadata['Name'], dist.version
        slug = re.sub(r'[^A-Za-z0-9._-]', '_', nome + '-' + versao)
        avisos = []
        for item in dist.files or []:
            if item.suffix in {'.py', '.pyc'} or not NOTICE.match(item.name):
                continue
            relativo = Path(str(item))
            if relativo.is_absolute() or '..' in relativo.parts:
                continue
            origem = Path(dist.locate_file(item))
            if origem.is_file():
                alvo = Path('python-packages') / slug / relativo
                registrar(origem, destino, alvo, arquivos)
                avisos.append(alvo.as_posix())
        distribuicoes.append({'name': nome, 'version': versao,
                              'license_expression': dist.metadata.get('License-Expression'),
                              'notices': avisos})

    python_license = Path(sys.base_prefix) / 'LICENSE.txt'
    if not python_license.is_file():
        raise FileNotFoundError('Python runtime LICENSE.txt is required for distribution')
    registrar(python_license, destino, 'python-runtime/LICENSE.txt', arquivos)

    sources = json.loads((raiz / 'third_party/sources.json').read_text(encoding='utf-8'))
    for source in sources['files']:
        path = (raiz / 'third_party' / source['path']).resolve()
        if not path.is_relative_to((raiz / 'third_party').resolve()):
            raise ValueError('Invalid original-notice source path')
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError(f'Original notice hash mismatch: {source["path"]}')
        registrar(path, destino, Path('source-notices') / source['path'], arquivos)
    registrar(raiz / 'third_party/sources.json', destino, 'source-notices/sources.json', arquivos)

    for nome in ['LICENSE', 'THIRD_PARTY_LICENSES.md', 'THIRD_PARTY_COMPONENTS.md']:
        registrar(raiz / nome, destino, nome, arquivos)
    for pasta in [raiz / 'assets/fonts', raiz / 'assets/modelos', raiz / 'assets/cenas']:
        for path in sorted(pasta.rglob('*')):
            if path.is_file() and (NOTICE.match(path.name) or path.name == 'OFL.txt'):
                registrar(path, destino, Path('assets') / path.relative_to(raiz / 'assets'), arquivos)

    lock = json.loads((raiz / 'frontend/package-lock.json').read_text(encoding='utf-8'))
    frontend = []
    for pacote, info in sorted(lock['packages'].items()):
        if not pacote.startswith('node_modules/'):
            continue
        folder = (raiz / 'frontend' / pacote).resolve()
        if not folder.is_relative_to((raiz / 'frontend/node_modules').resolve()):
            raise ValueError('Invalid frontend dependency path')
        avisos = []
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                if path.is_file() and NOTICE.match(path.name):
                    alvo = Path('frontend-packages') / pacote.removeprefix('node_modules/') / path.name
                    registrar(path, destino, alvo, arquivos)
                    avisos.append(alvo.as_posix())
        frontend.append({'package': pacote, 'version': info.get('version'),
                         'license': info.get('license'), 'notices': avisos})

    indice = {'scope': 'Notices from the build environment and original source snapshots. '
                       'Listing a build tool does not assert that its code is redistributed in the app. '
                       'Model licenses document separate installation downloads; weights are not bundled here. '
                       'This inventory does not certify all native-library redistribution obligations.',
              'python_version': sys.version.split()[0], 'python_distributions': distribuicoes,
              'frontend_packages': frontend, 'files': arquivos}
    destino.mkdir(parents=True, exist_ok=True)
    (destino / 'index.json').write_text(json.dumps(indice, indent=2, ensure_ascii=False), encoding='utf-8')
    (destino / 'README.txt').write_text(
        'Serial ClipPRO - Third-party notices / Avisos de terceiros\n\n'
        'Original license bytes are preserved. index.json lists paths and SHA-256 hashes.\n'
        'See THIRD_PARTY_COMPONENTS.md for package composition, external downloads and source references.\n'
        'Build-environment tools are listed separately from claims about application contents.\n'
        'Model weights are not included in this notice directory.\n', encoding='utf-8')
    return indice


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args()
    indice = coletar(args.saida)
    print(f'Notices: {len(indice["files"])} original files; index: {args.saida / "index.json"}')
