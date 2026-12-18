"""A caixa do Podcast acompanha o rosto dentro do plano, como um operador de câmera.

O rosto é medido quatro vezes por segundo ao longo de cada trecho. O caminho é suavizado com meio
segundo para cada lado: como o corte já está gravado, a caixa começa a andar um instante antes de a
pessoa chegar, em vez de correr atrás dela. Uma folga segura gestos pequenos (respirar, falar com as
mãos) para a imagem não tremer; só um deslocamento de verdade faz a caixa andar. Na troca de câmera
a caixa pula junto com o corte.

O caminho fica no enquadramento do trecho em ``caminho``: no close, ``[(t, cx), ...]``; na tela
dividida, ``{'esquerda': [...], 'direita': [...]}``. ``t`` é contado do início do trecho e ``cx`` é o
centro do rosto em fração da largura. Sem movimento, nada muda: o trecho segue com a caixa parada.
"""
from itertools import pairwise
import statistics

import numpy as np

from core import rostos as detector

#: Medições do rosto por segundo.
MEDICOES_POR_SEGUNDO = 4
#: Largura (px) do quadro medido: o rosto do plano aberto (~5% da tela) fica com ~48 px.
LARGURA_MEDICAO = 960
#: Duração máxima (s) lida por vez: limita a memória dos quadros.
JANELA = 15
#: Medições de cada lado na média do caminho (2 = meio segundo antes e depois).
SUAVIZAR = 2
#: Folga (fração da largura) em que o rosto anda sem a caixa sair do lugar.
FOLGA = .02
#: Salto máximo do rosto (fração da largura) entre duas medições: mais que isso é outro rosto.
SALTO_MAXIMO = .25
#: Erro aceito (fração da largura) ao trocar o caminho medido por poucos pontos ligados por retas.
TOLERANCIA = .003
#: Pontos no máximo por trecho, para o filtro do FFmpeg não crescer sem limite.
PONTOS_MAXIMOS = 40
#: Pontos no máximo no corte inteiro: o filtro vai na linha de comando, que o Windows limita a ~32 mil
#: caracteres (cada ponto ocupa ~40). Passou disso, os caminhos ficam mais simples, não o render falha.
PONTOS_NO_CORTE = 300


def rostos_no_trecho(video, inicio, fim, executar, largura, altura):
    """[(instante, rostos)] a cada 1/4 s entre ``inicio`` e ``fim`` (s), lidos em janelas de 15 s."""
    alt = max(2, round(LARGURA_MEDICAO * altura / largura / 2) * 2)
    tamanho = LARGURA_MEDICAO * alt * 3
    medicoes = []
    janela = inicio
    while fim - janela > 1e-3:
        duracao = min(JANELA, fim - janela)
        resultado = executar(['ffmpeg', '-v', 'error', '-ss', f'{janela:.3f}', '-t', f'{duracao:.3f}', '-i', str(video),
                              '-an', '-vf', f'fps={MEDICOES_POR_SEGUNDO},scale={LARGURA_MEDICAO}:{alt}',
                              '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], binario=True)
        dados = resultado.stdout if resultado.returncode == 0 and resultado.stdout else b''
        for indice in range(len(dados) // tamanho):
            imagem = np.frombuffer(dados, np.uint8, tamanho, indice * tamanho).reshape(alt, LARGURA_MEDICAO, 3)
            instante = janela + indice / MEDICOES_POR_SEGUNDO
            if instante < fim:
                medicoes.append((instante, detector.detectar(imagem)))
        janela += duracao
    return medicoes


def _escolher(rostos, referencia, anterior, lado):
    """Centro do rosto acompanhado nesta medição, ou None: do tamanho do de referência, no seu lado
    (na tela dividida) e perto de onde estava. Sem posição anterior (logo depois de uma troca de
    câmera), o maior deles."""
    candidatos = [r for r in rostos if r['w'] >= referencia['w'] / 2
                  and (lado is None or (r['cx'] < .5) == (lado == 'esquerda'))
                  and (anterior is None or abs(r['cx'] - anterior) <= SALTO_MAXIMO)]
    if not candidatos:
        return None
    if anterior is None:
        return max(candidatos, key=lambda r: r['w'])['cx']
    return min(candidatos, key=lambda r: abs(r['cx'] - anterior))['cx']


def _preencher(valores, padrao):
    """Medições sem rosto viram a reta entre as vizinhas; nas pontas, a mais próxima."""
    conhecidos = [i for i, v in enumerate(valores) if v is not None]
    if not conhecidos:
        return [padrao] * len(valores)
    return [float(v) for v in np.interp(range(len(valores)), conhecidos, [valores[i] for i in conhecidos])]


def _suavizar(valores):
    """Mediana de 3 (tira a medição errada solta) e média de meio segundo para cada lado. Nas pontas a
    janela encolhe igual dos dois lados: uma janela torta adiantaria ou atrasaria a caixa."""
    ultimo = len(valores) - 1
    mediana = [statistics.median(valores[max(0, i - 1):i + 2]) if 0 < i < ultimo else valores[i]
               for i in range(len(valores))]
    resultado = []
    for i in range(len(mediana)):
        lado = min(SUAVIZAR, i, ultimo - i)
        janela = mediana[i - lado:i + lado + 1]
        resultado.append(sum(janela) / len(janela))
    return resultado


#: Quanto da distância até o rosto a caixa vence a cada medição depois de começar a andar.
ALCANCE = .5
#: Abaixo disso (fração da largura) a caixa já está no rosto, e ele parou: ela volta a esperar a folga.
PARADO = .002


def _com_folga(valores):
    """A caixa espera enquanto o rosto fica na folga. Quando ele sai, ela alcança o rosto em cerca de
    meio segundo e anda junto, sem atraso; quando ele para, ela para centrada nele."""
    caixa, distancia, resultado = valores[0], None, []
    for i, valor in enumerate(valores):
        if distancia is None and abs(valor - caixa) > FOLGA:
            distancia = caixa - valor
        if distancia is not None:
            distancia *= 1 - ALCANCE
            caixa = valor + distancia
            parou = i == len(valores) - 1 or abs(valores[i + 1] - valor) < PARADO
            if parou and abs(distancia) < PARADO:
                caixa, distancia = valor, None
        resultado.append(caixa)
    return resultado


def _simplificar(pontos, tolerancia):
    """Poucos pontos ligados por retas que passam a menos de ``tolerancia`` do caminho (Douglas-Peucker)."""
    if len(pontos) < 3:
        return list(pontos)
    (t0, v0), (t1, v1) = pontos[0], pontos[-1]
    distancias = [abs(v - (v0 + (v1 - v0) * (t - t0) / (t1 - t0 or 1))) for t, v in pontos[1:-1]]
    pior = max(range(len(distancias)), key=distancias.__getitem__)
    if distancias[pior] <= tolerancia:
        return [pontos[0], pontos[-1]]
    return _simplificar(pontos[:pior + 2], tolerancia)[:-1] + _simplificar(pontos[pior + 1:], tolerancia)


def caminho(medicoes, referencia, inicio, fim, trocas=(), lado=None, pontos_maximos=PONTOS_MAXIMOS):
    """[(t, cx)] da caixa no trecho, com t contado do início, ou None se ela não precisar andar.

    ``trocas``: trocas de câmera dentro do trecho (s); em cada uma o caminho recomeça, e a caixa pula.
    """
    limites = [inicio, *sorted(t for t in trocas if inicio < t < fim), fim]
    pontos = []
    for comeco, final in pairwise(limites):
        # Cada câmera começa pelo maior rosto (do seu lado); daí em diante, o mais perto de onde estava.
        anterior = None
        instantes, valores = [], []
        for instante, rostos in medicoes:
            if comeco <= instante < final:
                valor = _escolher(rostos, referencia, anterior, lado)
                anterior = valor if valor is not None else anterior
                instantes.append(instante)
                valores.append(valor)
        if not instantes:
            continue
        valores = _com_folga(_suavizar(_preencher(valores, referencia['cx'] if anterior is None else anterior)))
        # O trecho da câmera começa no próprio corte e segura a última posição até o fim dele.
        trecho = [(comeco - inicio, valores[0]), *((t - inicio, v) for t, v in zip(instantes[1:], valores[1:], strict=True)),
                  (max(final - inicio - .001, instantes[-1] - inicio), valores[-1])]
        pontos.append(trecho)
    if not pontos or all(abs(v - referencia['cx']) < FOLGA / 2 for trecho in pontos for _, v in trecho):
        return None
    tolerancia = TOLERANCIA
    while True:
        resultado = [p for trecho in pontos for p in _simplificar(trecho, tolerancia)]
        if len(resultado) <= pontos_maximos or tolerancia > 1:
            break
        tolerancia *= 2
    # A posição do começo vale desde o zero, mesmo se a primeira medição atrasar um quadro.
    return [(0.0, resultado[0][1]), *resultado[1:]] if resultado[0][0] > 0 else resultado


def _com_caminhos(segmentos, medicoes, trocas, pontos_maximos):
    resultado = []
    for (inicio, fim, perfil, enquadramento), medidas in zip(segmentos, medicoes, strict=True):
        if perfil == 'centralizado' and enquadramento.get('rosto'):
            percurso = caminho(medidas, enquadramento['rosto'], inicio, fim, trocas, pontos_maximos=pontos_maximos)
            if percurso:
                enquadramento = {**enquadramento, 'caminho': percurso}
        elif perfil == 'dividido':
            percursos = {lado: caminho(medidas, enquadramento[lado], inicio, fim, trocas, lado, pontos_maximos)
                         for lado in ('esquerda', 'direita') if enquadramento.get(lado)}
            percursos = {lado: p for lado, p in percursos.items() if p}
            if percursos:
                enquadramento = {**enquadramento, 'caminho': percursos}
        resultado.append((inicio, fim, perfil, enquadramento))
    return resultado


def pontos_do_corte(segmentos):
    """Total de pontos dos caminhos de todos os trechos."""
    total = 0
    for *_, enquadramento in segmentos:
        percurso = (enquadramento or {}).get('caminho') or []
        total += sum(len(p) for p in percurso.values()) if isinstance(percurso, dict) else len(percurso)
    return total


def acompanhar(segmentos, trocas, video, executar, largura, altura):
    """Os segmentos do Podcast com o ``caminho`` da caixa em cada trecho onde o rosto anda."""
    medicoes = [rostos_no_trecho(video, inicio, fim, executar, largura, altura) for inicio, fim, *_ in segmentos]
    pontos_maximos = PONTOS_MAXIMOS
    resultado = _com_caminhos(segmentos, medicoes, trocas, pontos_maximos)
    while pontos_do_corte(resultado) > PONTOS_NO_CORTE and pontos_maximos > 4:
        pontos_maximos //= 2
        resultado = _com_caminhos(segmentos, medicoes, trocas, pontos_maximos)
    return resultado
