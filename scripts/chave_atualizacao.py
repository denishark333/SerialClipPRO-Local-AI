"""Chaves de assinatura dos instaladores (uso do mantenedor).

    python scripts/chave_atualizacao.py gerar
        Cria a chave principal, que assina as versões.

    python scripts/chave_atualizacao.py gerar reserva
        Cria a chave reserva, num arquivo separado. Depois do backup, ela fica
        só fora do PC (pendrives): é o que salva as atualizações se a
        principal se perder ou vazar.

    python scripts/chave_atualizacao.py assinar <instalador.exe> <versao>
        Grava <instalador.exe>.sig, que deve ser anexado à Release junto do .exe.
        Aceita qualquer chave que o app conheça (CHAVES_PUBLICAS).

Nos dois "gerar", a chave pública mostrada vai para CHAVES_PUBLICAS em
core/atualizacao.py. A chave privada nunca entra no repositório. Caminhos:
CLIPPRO_CHAVE_ATUALIZACAO (ou %USERPROFILE%\\.serialclippro\\chave-atualizacao.pem)
para a principal; chave-atualizacao-reserva.pem na mesma pasta para a reserva.

Troca de chave (a principal se perdeu ou vazou):
    1. Assinar a próxima versão com a reserva: CLIPPRO_CHAVE_ATUALIZACAO
       apontando para o arquivo da reserva (no pendrive).
    2. Nessa mesma versão, CHAVES_PUBLICAS passa a ser (reserva, nova reserva):
       a reserva vira a principal, "gerar reserva" cria a próxima e a chave
       antiga sai da lista.
    3. O arquivo da reserva antiga vira o chave-atualizacao.pem; backup de tudo.
Quem estiver numa versão anterior à que trouxe a reserva só conhece a chave
antiga: essas instalações atualizam uma vez pelo site.
"""
import base64
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

PASTA = Path(os.environ.get('USERPROFILE', str(Path.home()))) / '.serialclippro'
PADRAO = PASTA / 'chave-atualizacao.pem'
RESERVA = PASTA / 'chave-atualizacao-reserva.pem'


def caminho_chave():
    return Path(os.environ.get('CLIPPRO_CHAVE_ATUALIZACAO', str(PADRAO)))


def publica_b64(privada):
    bruta = privada.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(bruta).decode('ascii')


def gerar(destino, nome):
    if destino.exists():
        sys.exit(f'Já existe uma chave em {destino}. Não sobrescrevo: apague-a manualmente se for mesmo trocar.')
    privada = Ed25519PrivateKey.generate()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(privada.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
    print(f'Chave {nome}: {destino}  (faça backup em local seguro; nunca envie ao Git)')
    print(f'Chave pública da {nome} para CHAVES_PUBLICAS em core/atualizacao.py: {publica_b64(privada)}')


def assinar(instalador, versao):
    from core.atualizacao import CHAVES_PUBLICAS, assinatura_valida, mensagem_assinada
    instalador = Path(instalador)
    privada = serialization.load_pem_private_key(caminho_chave().read_bytes(), password=None)
    if publica_b64(privada) not in CHAVES_PUBLICAS:
        sys.exit('A chave privada não corresponde a nenhuma de CHAVES_PUBLICAS em core/atualizacao.py.')
    resumo = hashlib.sha256()
    with open(instalador, 'rb') as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b''):
            resumo.update(bloco)
    assinatura = base64.b64encode(privada.sign(mensagem_assinada(versao, instalador.name, resumo.hexdigest()))).decode()
    if not assinatura_valida(versao, instalador.name, resumo.hexdigest(), assinatura):
        sys.exit('A assinatura gerada não confere.')
    saida = instalador.with_name(instalador.name + '.sig')
    saida.write_text(assinatura + '\n', encoding='ascii')
    print(f'Assinatura: {saida}')


if __name__ == '__main__':
    if sys.argv[1:] == ['gerar']:
        gerar(caminho_chave(), 'principal')
    elif sys.argv[1:] == ['gerar', 'reserva']:
        gerar(RESERVA, 'reserva')
    elif sys.argv[1:2] == ['assinar'] and len(sys.argv) == 4:
        assinar(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
