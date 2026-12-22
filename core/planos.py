"""Troca automática de perfil do Podcast, plano a plano, pelos rostos de cada plano.

Cada troca de câmera abre um plano; em três quadros dele o detector conta os rostos. Um rosto
grande é close (perfil 2, corte único centrado nele); dois ou mais, ou um pequeno, são o plano
aberto (perfil 1, tela dividida com cada metade no rosto da pessoa). A decisão vale para o
plano inteiro, nunca quadro a quadro, para a imagem não tremer.
"""
from itertools import pairwise
import os
import re

import numpy as np

from core import rostos as detector

#: scdet (0 a 100): mudança entre quadros que conta como troca de plano.
LIMIAR_TROCA = 10
#: Trocas mais próximas que isso (segundos) são ignoradas: cortes rápidos viram um plano só.
PLANO_MINIMO = .6
#: No começo e no fim do corte basta isto: o que sobra da câmera vizinha é uma cena de verdade, cortada pela
#: seleção, e não um corte rápido. Sem ela, o último instante ficava com o enquadramento da pessoa anterior.
PONTA_MINIMA = .2
#: Pontos de cada plano (fração da duração) em que os rostos são contados.
AMOSTRAS = (.25, .5, .75)
#: Largura (px) do quadro entregue ao detector: rostos do plano aberto (~5% da tela) ficam com ~60 px.
LARGURA_DETECCAO = 1280
#: Um rosto sozinho com pelo menos essa largura (fração da tela) é close; menor, é plano aberto.
ROSTO_CLOSE = .07
#: Trechos mais curtos que isso (s), quando as amostras discordam, seguem o perfil vizinho: a tela
#: dividida não "pisca" por um erro do detector. Plano curto com as três amostras de acordo é uma
#: troca de câmera de verdade e fica com o seu perfil: herdar o vizinho cortava um close ao meio.
TRECHO_MINIMO = 1.5


def modo_automatico(config):
    return (bool(config.get('modo_estudio_ativo')) and config.get('layout_estudio') == 'podcast'
            and config.get('perfil_podcast') == 'automatico')


def trocas(video, executar, regiao=None):
    """Instantes (s) em que a imagem muda de plano. Com ``regiao`` (x, y, w, h em fração da tela),
    só ela conta: a webcam que liga ou some com o jogo rolando também vira troca."""
    filtro = f'scale=320:-2,scdet=threshold={LIMIAR_TROCA}'
    if regiao:
        x, y, w, h = regiao
        filtro = f'crop=iw*{w:.4f}:ih*{h:.4f}:iw*{x:.4f}:ih*{y:.4f},scale=160:-2,scdet=threshold={LIMIAR_TROCA}'
    resultado = executar(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-an',
                          '-vf', filtro, '-f', 'null', '-'])
    if resultado.returncode != 0:
        return []
    texto = resultado.stderr if isinstance(resultado.stderr, str) else resultado.stderr.decode('utf-8', 'replace')
    return sorted(float(t) for t in re.findall(r'lavfi\.scd\.time:\s*([\d.]+)', texto))


def quadro(video, instante, executar, largura, altura):
    """Quadro BGR no tamanho da detecção, ou None se o FFmpeg não entregar."""
    alt = max(2, round(LARGURA_DETECCAO * altura / largura / 2) * 2)
    resultado = executar(['ffmpeg', '-v', 'error', '-ss', f'{instante:.3f}', '-i', str(video), '-frames:v', '1',
                          '-vf', f'scale={LARGURA_DETECCAO}:{alt}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         binario=True)
    dados = resultado.stdout if resultado.returncode == 0 else b''
    if len(dados) != LARGURA_DETECCAO * alt * 3:
        return None
    return np.frombuffer(dados, np.uint8).reshape(alt, LARGURA_DETECCAO, 3)


def _media(lista):
    return {k: sum(r[k] for r in lista) / len(lista) for k in ('x', 'y', 'w', 'h', 'cx')}


def decidir(amostras):
    """(perfil, enquadramento) de um plano pelos rostos de cada amostra, ou None sem rosto.

    Empate na contagem fica com a maior. Close só com um rosto grande ({'rosto': ...}); no plano
    aberto ({'esquerda': ..., 'direita': ...}) valem os dois rostos maiores, pois a mesa pode
    mostrar mais gente, e um rosto pequeno sozinho ocupa o seu lado.
    """
    contagens = [len(a) for a in amostras]
    n = max(set(contagens), key=lambda c: (contagens.count(c), c))
    validas = [a for a in amostras if len(a) == n]
    if n == 0:
        return None
    if n == 1:
        rosto = _media([a[0] for a in validas])
        if rosto['w'] >= ROSTO_CLOSE:
            return 'centralizado', {'rosto': rosto}
        lado = 'esquerda' if rosto['cx'] < .5 else 'direita'
        return 'dividido', {'esquerda': None, 'direita': None, lado: rosto}
    pares = [sorted(sorted(a, key=lambda r: -r['w'])[:2], key=lambda r: r['cx']) for a in validas]
    return 'dividido', {'esquerda': _media([p[0] for p in pares]), 'direita': _media([p[1] for p in pares])}


def segmentos(config, video, duracao, executar, largura=1920, altura=1080):
    """[(início, fim, perfil, enquadramento)] do corte no modo automático.

    ``executar(comando, binario=False)`` roda o FFmpeg e devolve o CompletedProcess. Retorna None
    fora do modo automático ou sem nenhum rosto no corte: ele segue com o perfil 1 inteiro.
    """
    if not modo_automatico(config):
        return None
    return analisar(video, duracao, executar, largura, altura)


def segmentos_do_corte(config, video, duracao, executar, largura=1920, altura=1080):
    """Segmentos do corte pelo layout: perfis do Podcast automático, ou quadros da webcam que mudou
    de lugar (Webcam + conteúdo). None: o corte inteiro segue a config, como sempre.

    Se a análise de rostos falhar (o detector não carrega nesta máquina, um quadro que não sai), o
    corte sai com o layout fixo da config, o mesmo de quando não há rosto, em vez de falhar: sem
    isso, um problema no detector derrubava todos os cortes dos layouts com rosto.
    """
    from core.execution import PipelineCancelado
    try:
        if modo_automatico(config):
            return segmentos(config, video, duracao, executar, largura, altura)
        from core import webcam
        return webcam.segmentos(config, video, duracao, executar, largura, altura)
    except PipelineCancelado:
        raise
    except Exception as erro:  # noqa: BLE001 - qualquer falha da análise vira layout fixo
        from core import registro
        registro.erro('rostos', f'Análise de rostos indisponível para {os.path.basename(str(video))}; '
                                f'o corte sai com o layout fixo do estúdio.', erro)
        return None


def amostrar(video, duracao, executar, largura, altura, regiao=None, memo=None, trocas_tela=None):
    """[(início, fim, amostras)] de cada plano: os rostos de três quadros dele (fração da tela).

    ``regiao``: trocas detectadas também nela (o quadro da webcam). ``memo``: rostos por instante já
    analisados e ``trocas_tela``: trocas da imagem inteira já medidas, para a prévia não refazer.
    """
    if duracao <= 0 or largura <= 0 or altura <= 0:
        return []
    instantes = list(trocas_tela) if trocas_tela is not None else trocas(video, executar)
    if regiao:
        instantes = sorted(instantes + trocas(video, executar, regiao))
    cortes = [0.0]
    for instante in instantes:
        if instante - cortes[-1] >= (PLANO_MINIMO if len(cortes) > 1 else PONTA_MINIMA) and duracao - instante >= PONTA_MINIMA:
            cortes.append(instante)
    memo = {} if memo is None else memo
    cenas = []
    for inicio, fim in pairwise(cortes + [duracao]):
        amostras = []
        for fracao in AMOSTRAS:
            instante = round(inicio + (fim - inicio) * fracao, 2)
            if instante not in memo:
                imagem = quadro(video, instante, executar, largura, altura)
                memo[instante] = detector.detectar(imagem) if imagem is not None else []
            amostras.append(memo[instante])
        cenas.append((inicio, fim, amostras))
    return cenas


def analisar(video, duracao, executar, largura, altura):
    """Planos do vídeo com perfil e enquadramento pelos rostos, ou None sem nenhum rosto.

    No render a caixa ainda acompanha o rosto dentro de cada plano (``core.acompanhamento``).
    """
    from core import acompanhamento
    cenas = amostrar(video, duracao, executar, largura, altura)
    resultado = decidir_planos(cenas)
    if resultado:
        resultado = acompanhamento.acompanhar(resultado, [inicio for inicio, _, _ in cenas[1:]],
                                              video, executar, largura, altura)
    return resultado


def decidir_planos(cenas):
    """Perfil e enquadramento de cada plano a partir das amostras (de ``amostrar``), ou None sem rosto."""
    planos = [[inicio, fim, decidir(amostras), len({len(a) for a in amostras}) == 1] for inicio, fim, amostras in cenas]
    if not any(plano[2] for plano in planos):
        return None
    # Plano sem rosto (pessoa de costas, só a mesa), ou curto com as amostras em dúvida, segue o
    # anterior; no começo, o primeiro decidido.
    anterior = next(plano[2] for plano in planos if plano[2])
    for plano in planos:
        inicio, fim, decisao, firme = plano
        if decisao is None or (fim - inicio < TRECHO_MINIMO and not firme):
            plano[2] = anterior
        anterior = plano[2]
    resultado = []
    for inicio, fim, (perfil, enquadramento), _ in planos:
        if resultado and resultado[-1][3] is enquadramento:
            resultado[-1] = (resultado[-1][0], fim, perfil, enquadramento)
        else:
            resultado.append((inicio, fim, perfil, enquadramento))
    return resultado
