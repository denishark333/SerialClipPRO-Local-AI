"""Abrir um instante de um VOD muito longo (HLS) sem cair na volta do relógio do MPEG-TS.

O tempo dos segmentos .ts é um contador de 33 bits a 90 kHz: volta ao zero a cada 26,5 h. Depois
disso, o ``-ss`` do FFmpeg numa lista HLS não acha o instante e devolve zero quadros com código 0,
sem erro nenhum (medido num VOD real de 45h50). A saída é não pedir o salto à lista inteira: daqui
sai uma lista curta, só com os segmentos em volta do trecho, e o ``-ss`` é relativo a ela.
"""
from functools import lru_cache
from pathlib import Path
import re
import time
import uuid
from urllib.parse import urljoin, urlsplit

import httpx

from core import registro
from core.erros import ErroFFmpeg
from core.textos import tr

#: Até aqui (s) vale o caminho de sempre. A volta é em 26,5 h, mas o relógio do VOD nem sempre
#: começa no zero (na Twitch, ~1 min): a folga cobre isso.
LIMITE = 24 * 3600
#: Segmentos a mais de cada lado: a soma das durações da lista difere alguns ms do relógio real.
FOLGA = 1
TENTATIVAS = 3
ESPERA = 2
#: A lista fica no disco e aponta para a rede; sem isto o FFmpeg recusa abrir os links dela.
PROTOCOLOS = ['-protocol_whitelist', 'file,crypto,data,http,https,tcp,tls']
_URI = re.compile(r'URI="([^"]+)"')


def eh_lista(fonte):
    partes = urlsplit(str(fonte))
    return partes.scheme in ('http', 'https') and partes.path.endswith('.m3u8')


@lru_cache(maxsize=4)
def _baixar(url):
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = httpx.get(url, timeout=30, follow_redirects=True)
            codigo = resposta.status_code
            if codigo < 400:
                return resposta.text
            falha, repetir = f'HTTP error {codigo}', codigo >= 500
        except httpx.HTTPError as erro:
            falha, repetir = f'I/O error: {type(erro).__name__}', True
        if not repetir or tentativa == TENTATIVAS:
            raise ErroFFmpeg(tr('ffmpeg.ler_lista'), falha)
        time.sleep(ESPERA)


def _segmentos(texto, url):
    """[(início, duração, linhas)] da lista, com links completos, e o número do primeiro segmento.

    Cada segmento leva a chave e o cabeçalho (fMP4) que valem para ele: podem ter sido declarados
    muito antes, fora do pedaço que interessa.
    """
    saida, inicio, primeiro = [], 0., 0
    duracao, proprias, vigentes = None, [], {}
    for linha in map(str.strip, texto.splitlines()):
        if linha.startswith('#EXTINF:'):
            duracao = float(linha[8:].split(',')[0])
            proprias.append(linha)
        elif linha.startswith(('#EXT-X-KEY:', '#EXT-X-MAP:')):
            vigentes[linha.split(':')[0]] = _URI.sub(lambda m: f'URI="{urljoin(url, m.group(1))}"', linha)
        elif linha.startswith(('#EXT-X-BYTERANGE:', '#EXT-X-DISCONTINUITY')) and 'SEQUENCE' not in linha:
            proprias.append(linha)
        elif linha.startswith('#EXT-X-MEDIA-SEQUENCE:'):
            primeiro = int(linha.split(':')[1])
        elif linha and not linha.startswith('#') and duracao is not None:
            saida.append((inicio, duracao, [*vigentes.values(), *proprias, urljoin(url, linha)]))
            inicio += duracao
            duracao, proprias = None, []
    return saida, primeiro


def abrir_em(fonte, inicio, fim, pasta):
    """(opções, fonte, início) para ler ``fonte`` de ``inicio`` a ``fim`` com ``opções -ss início -i fonte``.

    Antes de LIMITE, ou se a fonte não é uma lista HLS da rede, devolve o que recebeu. Levanta
    ErroFFmpeg se a lista não puder ser baixada.
    """
    if fim <= LIMITE or not eh_lista(fonte):
        return [], fonte, inicio
    segmentos, primeiro = _segmentos(_baixar(fonte), fonte)
    if segmentos and sum(segmentos[-1][:2]) < fim:
        # Live em andamento: a lista cresceu desde a última leitura.
        _baixar.cache_clear()
        segmentos, primeiro = _segmentos(_baixar(fonte), fonte)
    dentro = [n for n, (a, duracao, _) in enumerate(segmentos) if a + duracao > inicio and a < fim]
    if not dentro:
        registro.aviso('fonte', f'Trecho {inicio:.0f}s–{fim:.0f}s não encontrado na lista do vídeo; usando a lista inteira.')
        return [], fonte, inicio
    de, ate = max(0, dentro[0] - FOLGA), dentro[-1] + 1 + FOLGA
    escolhidos = segmentos[de:ate]
    linhas = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{int(max(s[1] for s in escolhidos)) + 1}',
              f'#EXT-X-MEDIA-SEQUENCE:{primeiro + de}', '#EXT-X-PLAYLIST-TYPE:VOD',
              *(linha for s in escolhidos for linha in s[2]), '#EXT-X-ENDLIST']
    lista = Path(pasta) / f'janela_{uuid.uuid4().hex[:8]}.m3u8'
    lista.write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    return list(PROTOCOLOS), str(lista), max(0., inicio - escolhidos[0][0])
