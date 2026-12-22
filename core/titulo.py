"""Estilos do título no vídeo: simples, adesivo, caixa, faixa rasgada e tarja preta.

O título é desenhado no ASS da legenda. Nos estilos com forma (caixa, faixa, tarja) a forma é um
desenho do ASS (``\\p1``) do tamanho do texto: a largura de cada linha é medida na própria fonte, com
a mesma conta do libass (a letra tem a altura winAscent + winDescent da tabela OS/2). O título é
quebrado em linhas por essa medida, com uma forma por linha, para nunca passar da tela.

O ASS do app usa a área 384 x 288 sobre o vídeo 1080 x 1920: o texto mantém a proporção (escala da
altura), mas desenhos e posições usam a escala da largura. ``ASPECTO`` converte uma largura de texto
para unidades do desenho.
"""
import hashlib
import random
import struct
import threading
from functools import lru_cache

from core.config import BASE_DIR

ESTILOS_TITULO = ('simples', 'adesivo', 'caixa', 'faixa', 'tarja')
#: Saída vertical do app e a área do ASS: quanto a largura do desenho estica em relação à do texto.
ASPECTO = (1920 / 288) / (1080 / 384)
#: Largura máxima de uma linha do título, em fração da tela.
LARGURA_MAXIMA = .86
#: Distância entre as linhas, em vezes o tamanho da letra.
ENTRELINHA = 1.32
#: A mesma distância nos estilos que têm a sua.
ENTRELINHA_ESTILO = {'adesivo': ENTRELINHA, 'caixa': 1.48, 'faixa': 1.48, 'tarja': 1.18}
_lock = threading.Lock()


def medidas_da_fonte(arquivo):
    """Medidas verticais da fonte, nas unidades dela: ``upm`` (unidades por em), ``win`` (acima e abaixo da linha
    de base no Windows, a altura que o libass dá à letra) e ``typo`` (as tipográficas, que outros programas usam)."""
    dados = arquivo.read_bytes()
    tabelas = {}
    for i in range(struct.unpack('>H', dados[4:6])[0]):
        registro = dados[12 + 16 * i:28 + 16 * i]
        tabelas[registro[:4].decode('latin-1')] = struct.unpack('>I', registro[8:12])[0]
    upm = struct.unpack('>H', dados[tabelas['head'] + 18:tabelas['head'] + 20])[0]
    os2 = tabelas['OS/2']
    typo_cima, typo_baixo = struct.unpack('>hh', dados[os2 + 68:os2 + 72])
    return {'upm': upm, 'win': struct.unpack('>HH', dados[os2 + 74:os2 + 78]), 'typo': (typo_cima, -typo_baixo)}


def metricas(arquivo):
    """(unidades por em, winAscent + winDescent) da fonte: a altura que o libass dá ao tamanho da letra."""
    medidas = medidas_da_fonte(arquivo)
    return medidas['upm'], sum(medidas['win'])


@lru_cache(maxsize=16)
def _medidor(arquivo):
    from PIL import ImageFont
    upm, altura = metricas(arquivo)
    return ImageFont.truetype(str(arquivo), upm), altura


def largura_texto(texto, arquivo, tamanho):
    """Largura do texto em unidades de texto do ASS (as da altura), no tamanho de letra dado."""
    with _lock:
        fonte, altura = _medidor(arquivo)
        return fonte.getlength(texto) * tamanho / altura


def quebrar(texto, arquivo, tamanho, largura_maxima):
    """Linhas do título, cada uma com no máximo ``largura_maxima`` (unidades de texto), quebrando entre palavras."""
    linhas, atual = [], ''
    for palavra in texto.split():
        tentativa = f'{atual} {palavra}'.strip()
        if atual and largura_texto(tentativa, arquivo, tamanho) > largura_maxima:
            linhas.append(atual)
            atual = palavra
        else:
            atual = tentativa
    return [*linhas, atual] if atual else linhas


def linhas_do_titulo(texto, arquivo, tamanho, estilo):
    """As linhas do título num estilo com forma (ou adesivo), já com a folga da forma descontada da largura."""
    folga = tamanho * (.55 if estilo in ('caixa', 'faixa') else .3)
    return quebrar(texto, arquivo, tamanho, 384 / ASPECTO * LARGURA_MAXIMA - 2 * folga)


def cor_ass(rgb):
    return f'&H{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}&'


def texto_escuro(rgb):
    """True se o texto sobre essa cor deve ser preto (fundo claro)."""
    r, g, b = (int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b > .55


def palavra_destacada(palavras, escolhida):
    """Índice da palavra em destaque na tarja: a escolhida na Revisão ou, sem escolha, a mais longa (a última, no empate)."""
    if not palavras:
        return None
    if isinstance(escolhida, int) and 0 <= escolhida < len(palavras):
        return escolhida
    return max(range(len(palavras)), key=lambda i: (len(palavras[i]), i))


def _num(valor):
    return f'{valor:.2f}'.rstrip('0').rstrip('.')


def _retangulo_arredondado(largura, altura, raio):
    """Caixa de cantos redondos, em unidades do desenho (x já esticado pelo ASPECTO)."""
    rx, ry = raio * ASPECTO, raio
    k = .5523  # curva de Bézier que imita um quarto de círculo
    w, h = largura, altura
    return (f'm {_num(rx)} 0 l {_num(w - rx)} 0 b {_num(w - rx + rx * k)} 0 {_num(w)} {_num(ry - ry * k)} {_num(w)} {_num(ry)} '
            f'l {_num(w)} {_num(h - ry)} b {_num(w)} {_num(h - ry + ry * k)} {_num(w - rx + rx * k)} {_num(h)} {_num(w - rx)} {_num(h)} '
            f'l {_num(rx)} {_num(h)} b {_num(rx - rx * k)} {_num(h)} 0 {_num(h - ry + ry * k)} 0 {_num(h - ry)} '
            f'l 0 {_num(ry)} b 0 {_num(ry - ry * k)} {_num(rx - rx * k)} 0 {_num(rx)} 0')


def _faixa_rasgada(largura, altura, semente):
    """Faixa de papel com as pontas rasgadas e as bordas levemente irregulares, sempre igual para o mesmo texto."""
    sorte = random.Random(semente)
    dente = altura / 7
    pontos = []
    passos = max(4, round(largura / (altura * ASPECTO * .9)))
    for i in range(passos + 1):  # borda de cima, quase reta
        pontos.append((largura * i / passos, sorte.uniform(0, altura * .06)))
    for i in range(1, 8):  # ponta direita rasgada
        pontos.append((largura - sorte.uniform(0, dente * ASPECTO * 1.6), altura * i / 8))
    for i in range(passos, -1, -1):  # borda de baixo
        pontos.append((largura * i / passos, altura - sorte.uniform(0, altura * .06)))
    for i in range(7, 0, -1):  # ponta esquerda rasgada
        pontos.append((sorte.uniform(0, dente * ASPECTO * 1.6), altura * i / 8))
    (x0, y0), *resto = pontos
    return f'm {_num(x0)} {_num(y0)} l ' + ' '.join(f'{_num(x)} {_num(y)}' for x, y in resto)


def eventos(texto, inicio, fim, *, estilo, fonte_ass, arquivo, tamanho, rgb, altura, destaque=None, tempo):
    """Linhas ``Dialogue`` do título num estilo com forma (ou adesivo), centradas na altura (fração da tela).

    ``fonte_ass``: o nome da fonte para o ``\\fn``; ``arquivo``: o TTF dela, para medir. ``tempo``
    formata os instantes do ASS.
    """
    folga = tamanho * (.55 if estilo in ('caixa', 'faixa') else .3)
    linhas = linhas_do_titulo(texto, arquivo, tamanho, estilo)
    passo = tamanho * ENTRELINHA_ESTILO.get(estilo, ENTRELINHA)
    centro_y = 288 * altura
    primeiro_y = centro_y - passo * (len(linhas) - 1) / 2
    escuro = texto_escuro(rgb)
    letra = cor_ass('000000' if escuro else 'FFFFFF')
    base = f'\\fn{fonte_ass}\\fs{_num(tamanho)}'
    a, b = tempo(inicio), tempo(fim)
    resultado = []
    palavras_antes = 0
    destaque_global = palavra_destacada(texto.split(), destaque) if estilo == 'tarja' else None
    for indice, linha in enumerate(linhas):
        y = primeiro_y + passo * indice
        largura = largura_texto(linha, arquivo, tamanho)
        palavras = linha.split()
        if estilo == 'adesivo':
            # Duas camadas, como um adesivo recortado: por baixo o contorno branco grosso com sombra;
            # por cima a letra na cor escolhida, com um contorno escuro fino que separa as letras.
            # A letra preta (a cor branca, que sumiria no contorno) vai sem ele: escuro no escuro, as letras grudariam.
            preta = rgb.upper() == 'FFFFFF'
            cor = cor_ass('111111' if preta else rgb)
            posicao = f'{{\\an5\\pos(192,{_num(y)}){base}'
            resultado.append(f'Dialogue: 1,{a},{b},Default,,0,0,0,,{posicao}\\1c&HFFFFFF&\\3c&HFFFFFF&'
                             f'\\bord{_num(tamanho * .24)}\\4c&H000000&\\4a&H70&\\shad{_num(tamanho * .14)}}}{linha}\n')
            resultado.append(f'Dialogue: 2,{a},{b},Default,,0,0,0,,{posicao}\\1c{cor}\\3c&H1A1A1A&'
                             f'\\bord{0 if preta else _num(tamanho * .07)}\\shad0}}{linha}\n')
            continue
        if estilo == 'caixa':
            caixa_w, caixa_h = (largura + 2 * folga) * ASPECTO, tamanho * 1.28
            forma = _retangulo_arredondado(caixa_w, caixa_h, tamanho * .32)
            resultado.append(f'Dialogue: 1,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(y)})\\bord0\\shad0'
                             f'\\1c{cor_ass(rgb)}\\p1}}{forma}{{\\p0}}\n')
            resultado.append(f'Dialogue: 2,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(y)}){base}\\bord0\\shad0\\1c{letra}}}{linha}\n')
        elif estilo == 'faixa':
            semente = int(hashlib.sha1(f'{texto}|{indice}'.encode()).hexdigest()[:8], 16)
            forma = _faixa_rasgada((largura + 2 * folga) * ASPECTO, tamanho * 1.34, semente)
            giro = '\\frz2' if indice % 2 == 0 else '\\frz-1.5'
            resultado.append(f'Dialogue: 1,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(y)}){giro}\\bord0'
                             f'\\4c&H000000&\\4a&H80&\\shad{_num(tamanho * .08)}\\1c{cor_ass(rgb)}\\p1}}{forma}{{\\p0}}\n')
            resultado.append(f'Dialogue: 2,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(y)}){giro}{base}\\bord0\\shad0\\1c{letra}}}{linha}\n')
        elif estilo == 'tarja':
            if indice == 0:
                altura_tarja = passo * (len(linhas) - 1) + tamanho * 1.55
                resultado.append(f'Dialogue: 1,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(centro_y)})\\bord0\\shad0'
                                 f'\\1c&H000000&\\1a&H10&\\p1}}m 0 0 l 384 0 384 {_num(altura_tarja)} 0 {_num(altura_tarja)}{{\\p0}}\n')
            cor_destaque = cor_ass('FFFF00' if rgb.upper() == 'FFFFFF' else rgb)
            partes = []
            for posicao, palavra in enumerate(palavras):
                if palavras_antes + posicao == destaque_global:
                    partes.append(f'{{\\1c{cor_destaque}}}{palavra}{{\\1c&HFFFFFF&}}')
                else:
                    partes.append(palavra)
            resultado.append(f'Dialogue: 2,{a},{b},Default,,0,0,0,,{{\\an5\\pos(192,{_num(y)}){base}\\bord0\\shad0'
                             f'\\1c&HFFFFFF&}}{" ".join(partes)}\n')
        palavras_antes += len(palavras)
    return ''.join(resultado)


def arquivo_da_fonte(relativo):
    return BASE_DIR / 'assets' / 'fonts' / relativo
