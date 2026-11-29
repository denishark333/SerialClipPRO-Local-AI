"""Troca automática de perfil do Podcast, plano a plano, pelos rostos de cada plano.

Cada troca de câmera abre um plano; em três quadros dele o detector conta os rostos. Um rosto
grande é close (perfil 2, corte único centrado nele); dois ou mais, ou um pequeno, são o plano
aberto (perfil 1, tela dividida com cada metade no rosto da pessoa). A decisão vale para o
plano inteiro, nunca quadro a quadro, para a imagem não tremer.
"""
import base64
import re

import numpy as np

from core import rostos as detector

#: Miniatura usada na comparação (largura, altura). O editor gera a referência no mesmo tamanho.
LARGURA_ASSINATURA, ALTURA_ASSINATURA = 48, 27
TAMANHO_ASSINATURA = LARGURA_ASSINATURA * ALTURA_ASSINATURA * 3
#: scdet (0 a 100): mudança entre quadros que conta como troca de plano.
LIMIAR_TROCA = 10
#: Trocas mais próximas que isso (segundos) são ignoradas: cortes rápidos viram um plano só.
PLANO_MINIMO = .6
#: Pontos de cada plano (fração da duração) em que os rostos são contados.
AMOSTRAS = (.25, .5, .75)
#: Largura (px) do quadro entregue ao detector: rostos do plano aberto (~5% da tela) ficam com ~60 px.
LARGURA_DETECCAO = 1280
#: Um rosto sozinho com pelo menos essa largura (fração da tela) é close; menor, é plano aberto.
ROSTO_CLOSE = .07


#: Trechos mais curtos que isso (s) seguem o perfil vizinho: a tela dividida não "pisca".
TRECHO_MINIMO = 1.5


def modo_automatico(config):
    return (bool(config.get('modo_estudio_ativo')) and config.get('layout_estudio') == 'podcast'
            and config.get('perfil_podcast') == 'automatico')


#: Campo de cada referência no enquadramento.
REFERENCIAS = {'dividido': 'referencia_plano_aberto', 'centralizado': 'referencia_close'}


def referencia(config, campo='referencia_plano_aberto'):
    """Assinatura salva no enquadramento, ou None se não houver uma válida."""
    try:
        dados = base64.b64decode(config.get(campo) or '', validate=True)
    except (ValueError, TypeError):
        return None
    return dados if len(dados) == TAMANHO_ASSINATURA else None


def trocas(video, executar):
    """Instantes (s) em que a imagem muda de plano."""
    resultado = executar(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-an',
                          '-vf', f'scale=320:-2,scdet=threshold={LIMIAR_TROCA}', '-f', 'null', '-'])
    if resultado.returncode != 0:
        return []
    texto = resultado.stderr if isinstance(resultado.stderr, str) else resultado.stderr.decode('utf-8', 'replace')
    return sorted(float(t) for t in re.findall(r'lavfi\.scd\.time:\s*([\d.]+)', texto))


def assinatura(video, instante, executar):
    resultado = executar(['ffmpeg', '-v', 'error', '-ss', f'{instante:.3f}', '-i', str(video), '-frames:v', '1',
                          '-vf', f'scale={LARGURA_ASSINATURA}:{ALTURA_ASSINATURA}:flags=area',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], binario=True)
    dados = resultado.stdout if resultado.returncode == 0 else b''
    return dados if len(dados) == TAMANHO_ASSINATURA else None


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
    if not modo_automatico(config) or duracao <= 0 or largura <= 0 or altura <= 0:
        return None
    cortes = [0.0]
    for instante in trocas(video, executar):
        if instante - cortes[-1] >= PLANO_MINIMO and duracao - instante >= PLANO_MINIMO:
            cortes.append(instante)
    planos = []
    for inicio, fim in zip(cortes, cortes[1:] + [duracao]):
        amostras = []
        for fracao in AMOSTRAS:
            imagem = quadro(video, inicio + (fim - inicio) * fracao, executar, largura, altura)
            amostras.append(detector.detectar(imagem) if imagem is not None else [])
        planos.append([inicio, fim, decidir(amostras)])
    if not any(decisao for _, _, decisao in planos):
        return None
    # Plano sem rosto (pessoa de costas, só a mesa) ou curto demais segue o anterior; no começo, o primeiro decidido.
    anterior = next(decisao for _, _, decisao in planos if decisao)
    for plano in planos:
        if plano[2] is None or plano[1] - plano[0] < TRECHO_MINIMO:
            plano[2] = anterior
        anterior = plano[2]
    resultado = []
    for inicio, fim, (perfil, enquadramento) in planos:
        if resultado and resultado[-1][3] is enquadramento:
            resultado[-1] = (resultado[-1][0], fim, perfil, enquadramento)
        else:
            resultado.append((inicio, fim, perfil, enquadramento))
    return resultado
