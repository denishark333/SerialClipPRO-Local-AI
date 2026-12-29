"""Legenda "Fala na cena": a fala vira parte da imagem. Cada frase tem palavras pequenas, de pincel, e uma palavra grande; uma
frase passa atrás da cabeça da pessoa e a seguinte cai na frente, embaixo dela. Em poucas palavras fortes, a câmera se aproxima dela.

O app escolhe tudo sozinho: a divisão das frases, a palavra grande, o lugar e o tamanho. O lugar sai do enquadramento do corte
e de onde a cabeça está (umas olhadas espalhadas, em ``pessoa.vistas``), e uma palavra só vai para trás se der para ler. Quem
está em cima sempre é dito antes de quem está embaixo. Na Revisão, a pessoa troca a palavra, o lugar e o zoom de cada frase, e as
outras ficam como o app deixou.

``planejar`` decide e devolve cada palavra com o lugar, o tamanho e os tempos. O vídeo desenha esse plano num ASS em pixels do
corte (1080 x 1920) e a prévia da tela desenha o mesmo plano (``frontend/src/falaNaCena.js``): as contas moram só aqui, e lá fica
só o movimento, com os números de ``efeitos.json``.
"""
from collections import namedtuple
from functools import partial
import math
from pathlib import Path
import unicodedata

import numpy as np

from core import legenda_forte, pessoa, registro
from core.composition import ALTURA_WEBCAM, modo_podcast
from core.efeitos_valores import VALORES
from core.execution import PipelineCancelado
from core.legenda_forte import MARGEM, _linhas, _termina, forca, palavra_forte, unidades
from core.linha_do_tempo import _da_marca, camadas
from core.subtitles import CORES, FONTES, _limpar, _tempo, filtro_desenhado
from core.texto_animado import ALTURA, CABECALHO, FPS, LARGURA, _medida
from core.titulo import cor_ass

V = VALORES['fala_na_cena']
PINCEL = V['pincel']
#: Palavras por frase, e quanto a frase fica depois da fala (s).
PALAVRAS, FICA = 5, .55
#: A frase de trás espera a da frente terminar, se ela começar até isto depois (s): as duas formam uma cena só.
JUNTA = .8
#: Largura que as palavras podem ocupar, distância das bordas de cima e de baixo e, quando o app escolhe o lugar e não há
#: pessoa, onde o texto termina: perto de onde as outras legendas ficam.
CABE, BORDA, CHAO = V['cabe'], 40, 1730
#: Altura das maiúsculas em cada enquadramento: (palavra grande, palavras pequenas).
NA_FRENTE, POR_TRAS = V['na_frente'], V['por_tras']
#: A menor palavra que ainda vale a pena atrás da cabeça.
MENOR = {'webcam': 100, 'cheia': 160}
#: Quanto da altura da palavra a cabeça cobre: o que se procura, o mínimo para parecer atrás dela e o máximo. De perto, na tela
#: toda, as letras são grandes e dá para ler com menos delas à vista.
COBRE = {'webcam': (.45, .3, .57), 'cheia': (.48, .3, .7)}
#: Quanto pode sumir atrás da pessoa, na posição normal dela e no pior momento: da palavra inteira e, depois, de uma letra só. Com a
#: média boa e as letras do meio apagadas, ninguém lê a palavra.
SOME = {'webcam': (.26, .38, .6, .75), 'cheia': (.33, .42, .56, .7)}
#: Os mesmos limites quando foi a pessoa que mandou a frase para trás, e a menor palavra (em vezes a ``MENOR``).
COBRE_PEDIDO, SOME_PEDIDO, MENOR_PEDIDO = .8, (.6, .75, 1, 1), .6
#: A largura de uma letra, em vezes a altura das maiúsculas.
UMA_LETRA = .5
#: Entre as pequenas e a grande; e quanto um acento sobe acima das maiúsculas.
VAO, ACENTO = V['vao'], .28
#: A partir de que parte das olhadas a frase conta como "com a pessoa à vista".
PRESENTE = .6
#: Onde começa o texto do peito, com a pessoa na tela toda, e a distância até o queixo.
PEITO, QUEIXO = 1290, 60
#: Colunas da tela em que a silhueta é comparada com a palavra.
COLUNAS = 90
#: Palavras juntas numa olhada só do recorte: janelas mais próximas que isto (s) viram uma.
EMENDA = 1.0
#: O zoom que o app escolhe: nunca na abertura do corte, com esta distância entre um e outro, um a cada tantos segundos no máximo,
#: só se a palavra ficar um tempo na tela (s) e se ela for forte mesmo.
ZOOM_DEPOIS, ZOOM_LONGE, ZOOM_CADA, ZOOM_FICA, ZOOM_FORCA = 1.5, 4.0, 6.0, .5, 5
#: O menor zoom que se nota: se nem ele cabe sem o queixo sair da imagem, não há zoom.
MENOR_ZOOM = .1

#: O enquadramento num instante: o ``tipo`` ('webcam', 'cheia', 'divisao' ou 'fundo'), a ``camada`` em que a pessoa aparece, o
#: número do plano e quando ele acaba.
Cena = namedtuple('Cena', 'tipo camada plano fim')
#: Onde a pessoa está na tela: o topo da cabeça, o queixo e o meio do rosto (px), e onde ela começa em cada coluna, uma linha por olhada.
Silhueta = namedtuple('Silhueta', 'topo queixo colunas x')


# ------------------------------------------------------------------------------------------------- a fala

def _nota(bloco, proxima):
    """Uma frase boa termina na palavra grande, tem umas três palavras e fica tempo de ler. Outra palavra forte no meio, que
    sairia pequena, conta contra: ela merece a própria frase."""
    forcas = [sum(map(forca, p['word'].split())) for p in bloco]
    k = max(range(len(bloco)), key=lambda i: (forcas[i], i))
    n = len(bloco)
    na_tela = (proxima['start'] if proxima else bloco[-1]['end'] + FICA) - bloco[0]['start']
    return (min(9, forcas[k]) - 4 * (n - 1 - k) - .9 * abs(n - 3) ** 1.3 - 6 - 12 * max(0, min(.7, .25 + .15 * n) - na_tela)
            + (2 if _termina(bloco[-1]['word'], ',.!?') else 0) - (5 if not forcas[k] else 0)
            - .7 * sum(f for i, f in enumerate(forcas) if i != k and f > 5))


def dividir(palavras):
    """As frases deste estilo (como ``legenda_forte.dividir``, com a palavra grande no fim)."""
    return legenda_forte.dividir(palavras, _nota, PALAVRAS)


def _pecas(palavras):
    """A frase separada: (palavras antes, a grande, depois), cada palavra {'texto', 'em'} com o instante em que é dita."""
    textos, quando = [], []
    for p in palavras:
        termos = p['word'].split()
        textos += termos
        quando += [p['start'] + (p['end'] - p['start']) * k / len(termos) for k in range(len(termos))]
    marcada, antes = None, 0
    for p in palavras:
        if p.get('forte'):
            marcada = antes
            break
        antes += len(p['word'].split())
    grupo = unidades(textos)[palavra_forte(textos, marcada)]
    soltas = [{'texto': texto, 'em': em} for texto, em in zip(textos, quando, strict=True)]
    for fim in {grupo[0] - 1, grupo[-1], len(textos) - 1} - {-1}:
        # No fim de cada linha, a vírgula e o ponto saem.
        soltas[fim]['texto'] = soltas[fim]['texto'].rstrip('.,;:') or soltas[fim]['texto']
    for k in grupo:
        soltas[k]['texto'] = soltas[k]['texto'].upper()
    return soltas[:grupo[0]], soltas[grupo[0]:grupo[-1] + 1], soltas[grupo[-1] + 1:]


# --------------------------------------------------------------------------------------- onde a pessoa está

def cena_do_plano(config, largura, altura, perfil=None, dados=None, plano=0, fim=math.inf):
    """O enquadramento de um plano (o perfil e os dados do segmento, como no render)."""
    if modo_podcast(config) and (perfil or config.get('perfil_podcast')) != 'centralizado':
        return Cena('divisao', None, plano, fim)
    lista = camadas(config, largura, altura, perfil, dados)
    webcam = next((c for c in lista if c['nome'] == 'webcam'), None)
    if webcam:
        return Cena('webcam', webcam, plano, fim)
    if perfil == 'conteudo' or any(c['fonte'] != 'video' for c in lista):
        return Cena('fundo', None, plano, fim)   # só o conteúdo, ou o vídeo inteiro com faixas em volta
    return Cena('cheia', lista[0], plano, fim)


class Olho:
    """O que o app sabe da imagem para escolher os lugares: o enquadramento de cada instante e a silhueta da pessoa nele."""

    def __init__(self, config, largura, altura, segmentos=None, fonte=None, desvio=0.0):
        """``desvio``: quanto somar ao tempo das palavras para virar o da ``fonte`` (pessoa.Fonte)."""
        self.planos = ([cena_do_plano(config, largura, altura, perfil, (resto or [None])[0], n, math.inf if n == len(segmentos) - 1 else fim)
                        for n, (_, fim, perfil, *resto) in enumerate(segmentos)] if segmentos
                       else [cena_do_plano(config, largura, altura)])
        self.fonte, self.desvio, self.vistas = fonte, desvio, {}

    def cena(self, t):
        return next(c for c in self.planos if t < c.fim or c is self.planos[-1])

    def trechos(self, frases):
        """Os trechos da fonte em que vale a pena olhar: as frases ditas com a pessoa podendo estar na tela."""
        return [(f[0]['start'] + self.desvio, f[-1]['end'] + self.desvio) for f in frases
                if self.cena(f[0]['start']).tipo in POR_TRAS]

    def lembrar(self, vistas, frases):
        """Guarda só as olhadas destas frases: a prévia e o vídeo decidem com as mesmas."""
        self.vistas = {k: vistas[k] for k in pessoa.olhadas(self.fonte, self.trechos(frases)) if k in vistas}

    def silhueta(self, a, b):
        """A ``Silhueta`` entre ``a`` e ``b`` (s, no tempo das palavras); None sem a pessoa à vista."""
        camada = self.cena(a).camada
        if not self.vistas or not camada:
            return None
        em = {k: k / pessoa.OLHADAS - self.desvio for k in self.vistas}
        dentro = [k for k in em if a <= em[k] < b] or [min(em, key=lambda k: abs(em[k] - (a + b) / 2))]
        return _juntar([_na_tela(camada, self.vistas[k], em[k]) for k in dentro])

    def passos(self, a, b):
        """[(instante, o que ``_na_tela`` diz)] entre ``a`` e ``b``, com o recorte já pronto; [] se ele não está."""
        camada = self.cena(a).camada
        vistas = pessoa.de_perto(self.fonte, a + self.desvio, b + self.desvio) if camada and self.fonte else None
        return [(t - self.desvio, _na_tela(camada, dela, t - self.desvio)) for t, dela in vistas or []]

    def conferida(self, a, b):
        """A ``Silhueta`` entre ``a`` e ``b`` vista no recorte pronto, várias vezes por segundo; None sem ele ou sem a pessoa à vista."""
        return _juntar([s for _, s in self.passos(a, b)])


def _juntar(olhadas):
    """A ``Silhueta`` de várias olhadas de ``_na_tela``; None se a pessoa não está na maioria delas."""
    achadas = [s for s in olhadas if s]
    if len(achadas) < max(1, PRESENTE * len(olhadas)):
        return None
    topo, queixo, x = (float(np.median([s[k] for s in achadas])) for k in (0, 1, 3))
    return Silhueta(topo, queixo, np.stack([s[2] for s in achadas]), x)


def _na_tela(camada, vistas, t):
    """Uma olhada em pixels do corte: (topo da cabeça, queixo, onde a pessoa começa em cada coluna, meio do rosto); None sem ninguém."""
    if not vistas:
        return None
    (rw, rh, rx, ry), (cw, ch, cx, cy) = camada['recorte'], camada['caixa']
    if camada.get('movimento'):   # a imagem desliza para acompanhar o rosto
        cx = float(np.interp(t, *zip(*camada['movimento'], strict=True))) - cw / 2
    colunas, maior = np.full(COLUNAS, float(ALTURA)), None
    for (w, h, x, y), (fx, fy, alto), topos in vistas:
        px, py = cw / rw, ch / rh
        origem = rx + ((np.arange(COLUNAS) + .5) * LARGURA / COLUNAS - cx) / px   # o x do vídeo em cada coluna da tela
        dentro = (origem >= max(x, rx)) & (origem < min(x + w, rx + rw))
        k = np.clip(((origem - x) / w * len(topos)).astype(int), 0, len(topos) - 1)
        alturas = np.where(np.array(topos)[k] < 1, cy + (y + np.array(topos)[k] * h - ry) * py, ALTURA)
        colunas = np.where(dentro, np.minimum(colunas, np.maximum(cy, alturas)), colunas)
        rosto = cx + (x + fx * w - rx) * px, cy + (y + fy * h - ry) * py, alto * h * py
        maior = rosto if not maior or rosto[2] > maior[2] else maior
    x, y, alto = maior
    meio = np.abs((np.arange(COLUNAS) + .5) * LARGURA / COLUNAS - x) < .35 * alto
    if not meio.any() or colunas[meio].min() > y:
        return None
    return float(colunas[meio].min()), y + alto / 2, colunas, min(float(LARGURA), max(0.0, x))


# --------------------------------------------------------------------------------------------- as palavras

class _Letra:
    """Medidas de uma fonte em vezes a altura das maiúsculas."""

    def __init__(self, fonte):
        self.fonte = fonte
        self.letra, self.maiuscula, corpo, desvio = _medida(fonte)
        self.corpo, self.desvio = corpo / self.maiuscula, desvio / self.maiuscula   # o \\fs do ASS e o centro da linha
        self.em = self.letra.size / self.maiuscula                                  # o tamanho da letra no CSS

    def largura(self, texto):
        return max(.1, self.letra.getlength(texto) / self.maiuscula)

    def acentos(self, texto):
        """Onde estão os acentos de cima: [(de, até)] desde o começo do texto."""
        return [(self.largura(texto[:k]) if k else 0.0, self.largura(texto[:k + 1])) for k, c in enumerate(texto)
                if any(unicodedata.combining(m) == 230 for m in unicodedata.normalize('NFD', c))]


ESPACO, ESPACO_GRANDE = .34, .24


def _soma(larguras, espaco=ESPACO):
    return sum(larguras) + espaco * (len(larguras) - 1)


def _em_fila(soltas, larguras, espaco, altura, meio, base, letra, giro=0, **resto):
    """As palavras lado a lado, com o ``meio`` da fila em x e a linha de base em ``base``."""
    x, saida = meio - _soma(larguras, espaco) * altura / 2, []
    for solta, largura in zip(soltas, larguras, strict=True):
        cx = x + largura * altura / 2
        saida.append({'texto': solta['texto'], 'em': solta['em'], 'fonte': letra.fonte, 'x': cx, 'altura': altura, 'giro': giro,
                      'y': base - altura / 2 - math.tan(math.radians(giro)) * (cx - meio), **resto})
        x += (largura + espaco) * altura
    return saida


def _sem_bater(acentos, largura, inicio, fim, ordem):
    """O meio (x) de uma fileira de ``largura`` em que ela não fica em cima dos acentos da palavra grande, que vai de
    ``inicio`` a ``fim``; None se ela bate em todo lugar."""
    lugares = {'esquerda': max(BORDA, inicio) + largura / 2, 'centro': (inicio + fim) / 2, 'direita': min(LARGURA - BORDA, fim) - largura / 2}
    for nome in ordem:
        meio = min(LARGURA - BORDA - largura / 2, max(BORDA + largura / 2, lugares[nome]))
        if all(meio + largura / 2 + 12 < a or meio - largura / 2 - 12 > b for a, b in acentos):
            return meio
    return None


class _Frase:
    """Uma frase com as medidas prontas, para ser montada na frente ou atrás."""

    def __init__(self, palavras, pincel, grande, escala):
        self.antes, self.forte, self.depois = _pecas(palavras)
        depois = self.depois[0]['em'] if self.depois else max(p['end'] for p in palavras)
        self.dita = max(0.0, depois - self.forte[0]['em'])   # quanto tempo a palavra grande leva
        self.pincel, self.grande, self.escala = pincel, grande, escala
        self.cabe = CABE * min(1.0, escala)
        self.larguras = [grande.largura(p['texto']) for p in self.forte]
        self.larga = _soma(self.larguras, ESPACO_GRANDE)
        self.forca = sum(forca(p['texto']) for p in self.forte)

    def lugar_da_grande(self, pecas):
        """Onde a palavra grande ficou: (começo, largura, topo, altura)."""
        peca = next(p for p in pecas if p['atras'])
        largura = self.larga * peca['altura']
        return (LARGURA - largura) / 2, largura, peca['y'] - peca['altura'] / 2, peca['altura']

    def acentos(self, altura, inicio):
        """Os acentos da palavra grande na tela, com ela começando em ``inicio`` (x)."""
        saida, x = [], inicio
        for solta, largura in zip(self.forte, self.larguras, strict=True):
            saida += [(x + a * altura, x + b * altura) for a, b in self.grande.acentos(solta['texto'])]
            x += (largura + ESPACO_GRANDE) * altura
        return saida

    def fileiras(self, soltas, altura):
        """As pequenas em uma ou mais linhas: [([palavras], [larguras])] e a altura que coube."""
        larguras = [self.pincel.largura(p['texto']) for p in soltas]
        linhas, altura = _linhas(larguras, altura, self.cabe * .94)
        return [([soltas[i] for i in linha], [larguras[i] for i in linha]) for linha in linhas], altura

    def na_frente(self, tipo, ancora, giro):
        """O bloco na frente da imagem. ``ancora``: ('linha', a base da primeira linha), ('meio', y), ('alto', y) ou ('baixo', y).
        Devolve (peças, meio do bloco, topo)."""
        maxima, pequena = (v * self.escala for v in NA_FRENTE[tipo])
        altura = min(maxima, self.cabe / self.larga)
        inicio = LARGURA / 2 - self.larga * altura / 2
        acentos, pecas, y = self.acentos(altura, inicio), [], 0.0
        antes, alta = self.fileiras(self.antes, pequena)
        for n, (soltas, larguras) in enumerate(antes):
            y += alta * (1.5 if n else 1)
            meio = LARGURA / 2
            if n == len(antes) - 1:
                livre = _sem_bater(acentos, _soma(larguras) * alta, inicio, inicio + self.larga * altura, ('centro', 'direita', 'esquerda'))
                meio, desce = (livre, 0) if livre is not None else (meio, ACENTO * altura)
            pecas += _em_fila(soltas, larguras, ESPACO, alta, meio, y, self.pincel, giro)
        primeira = alta if antes else 0.0
        if antes:
            y += VAO + math.tan(math.radians(giro)) * _soma(antes[-1][1]) * alta / 2 + desce
        elif acentos:
            y += ACENTO * altura
        y += altura
        pecas += _em_fila(self.forte, self.larguras, ESPACO_GRANDE, altura, LARGURA / 2, y, self.grande)
        depois, baixa = self.fileiras(self.depois, pequena)
        for n, (soltas, larguras) in enumerate(depois):
            y += baixa * 1.5 if n else baixa + VAO + math.tan(math.radians(giro)) * _soma(larguras) * baixa / 2 + 8
            pecas += _em_fila(soltas, larguras, ESPACO, baixa, LARGURA / 2, y, self.pincel, giro)
        como, onde = ancora
        topo = {'linha': onde - (primeira or 0), 'meio': onde - y / 2, 'alto': onde, 'baixo': onde - y}[como]
        topo = max(BORDA, min(ALTURA - BORDA - y, topo))
        return [{**p, 'y': p['y'] + topo, 'atras': False} for p in pecas], topo + y / 2, topo

    def por_tras(self, tipo, silhueta, teto, ocupado=None, pedido=False):
        """O bloco atrás da cabeça: (peças, topo, fundo), ou None se a palavra não couber ou não der para ler.

        ``teto``: até onde o texto pode subir; ``ocupado``: (x0, x1, y1) do que já está ali em cima (a marca do canal); ``pedido``:
        foi a pessoa que mandou, e aí basta caber."""
        maxima, pequena = (v * self.escala for v in POR_TRAS[tipo])
        if self.depois or not (self.forca or pedido):
            return None   # depois da grande já vem a cabeça: a frase não teria onde terminar
        fileiras, alta = self.fileiras(self.antes, pequena)
        if len(fileiras) > 1:
            return None
        larguras = fileiras[0][1] if fileiras else []
        altura = min(maxima, self.cabe / self.larga)
        ate, some = (COBRE_PEDIDO, SOME_PEDIDO) if pedido else (COBRE[tipo][2], SOME[tipo])
        while altura >= MENOR[tipo] * min(1.0, self.escala) * (MENOR_PEDIDO if pedido else 1):
            largura = self.larga * altura
            inicio = (LARGURA - largura) / 2
            acentos = self.acentos(altura, inicio)
            sobe = ACENTO * altura if acentos else 0.0
            livre_da_marca = ocupado[2] + 10 if ocupado and inicio < ocupado[1] and inicio + largura > ocupado[0] else 0.0
            minimo = max(teto, livre_da_marca) + sobe
            base = meio = None
            if fileiras:
                de_fileira = _soma(larguras) * alta
                meio = _sem_bater(acentos + ([ocupado[:2]] if ocupado and ocupado[2] > teto else []), de_fileira, inicio, inicio + largura,
                                  ('esquerda', 'direita', 'centro'))
                # Sem lugar ao lado do acento, as pequenas ficam acima dele.
                de_cima = teto if meio is not None else max(teto, livre_da_marca)
                minimo = max(minimo, de_cima + alta + VAO / 2 + (0 if meio is not None else sobe))
            for cobre in COBRE[tipo][:2]:
                y = max(minimo, silhueta.topo - (1 - cobre) * altura)
                if (y + altura - silhueta.topo) / altura <= ate and _da_para_ler(some, silhueta.colunas, inicio, largura, y, altura):
                    if fileiras:
                        base = y - VAO / 2 - (0 if meio is not None else sobe)
                    pecas = _em_fila(self.forte, self.larguras, ESPACO_GRANDE, altura, LARGURA / 2, y + altura, self.grande, atras=True)
                    if fileiras:
                        pecas = _em_fila(fileiras[0][0], larguras, ESPACO, alta, LARGURA / 2 if meio is None else meio, base, self.pincel, atras=False) + pecas
                    return pecas, (base - alta if fileiras else y - sobe), y + altura
            altura *= .94
        return None


def _da_para_ler(limites, colunas, inicio, largura, y, altura):
    """Some pouco da palavra atrás da pessoa, no normal do trecho e no pior momento dele? E a letra mais escondida, ainda se lê?"""
    x = (np.arange(COLUNAS) + .5) * LARGURA / COLUNAS
    some = np.clip((y + altura - colunas[:, (x >= inicio) & (x < inicio + largura)]) / altura, 0, 1)
    letra = max(1, min(some.shape[1], round(UMA_LETRA * altura * COLUNAS / LARGURA)))
    de_cada = np.lib.stride_tricks.sliding_window_view(some, letra, axis=1).mean(2).max(1)
    return all(float(quanto) <= limite for quanto, limite in
               zip((np.median(some.mean(1)), some.mean(1).max(), np.median(de_cada), de_cada.max()), limites, strict=True))


# -------------------------------------------------------------------------------------------------- o zoom

def _zoom(tipo, silhueta, em, ate, limite):
    """A câmera se aproximando da pessoa de ``em`` a ``ate``: {'area', 'inicio', 'ate', 'acaba', 'x', 'y', 'quanto'}, crescendo a partir
    do alto da cabeça, para o espaço de cima continuar da palavra. None se o queixo sairia da imagem."""
    chao = ALTURA_WEBCAM + 20 if tipo == 'webcam' else PEITO   # o quadro do rosto passa um pouco do queixo
    cabe = (chao - silhueta.topo) / max(1.0, silhueta.queixo - silhueta.topo) - 1 - V['zoom']['avanca'] * 2
    quanto = min(V['zoom'][tipo], cabe)
    if quanto < MENOR_ZOOM:
        return None
    return {'area': tipo, 'inicio': em, 'ate': ate, 'acaba': min(ate + V['zoom']['sai'], limite), 'x': silhueta.x, 'y': max(0.0, silhueta.topo),
            'quanto': quanto}


def zoom_no_instante(zoom, t):
    """Quantas vezes a imagem está ampliada em ``t`` (composition.zoom_da_fala faz a mesma conta no filtro)."""
    if not zoom['inicio'] <= t < zoom['acaba']:
        return 1.0
    v, passou, volta = V['zoom'], t - zoom['inicio'], min(1.0, max(0.0, (t - zoom['ate']) / V['zoom']['sai']))
    entrou = 1 - (1 - min(1.0, passou / v['entra'])) ** 4
    return 1 + (zoom['quanto'] * entrou + v['avanca'] * min(v['avanca_ate'], passou)) * (1 - volta * volta * (3 - 2 * volta))


def _ampliada(colunas, zoom, quanto):
    """As ``colunas`` da silhueta com a imagem ampliada em ``quanto`` a partir do ponto do ``zoom``."""
    x = (np.arange(COLUNAS) + .5) * LARGURA / COLUNAS
    de = np.clip(((zoom['x'] + (x - zoom['x']) / quanto) * COLUNAS / LARGURA).astype(int), 0, COLUNAS - 1)
    vistas = colunas[:, de]
    return np.where(vistas < ALTURA, zoom['y'] + (vistas - zoom['y']) * quanto, ALTURA)


def _legivel_com_zoom(item, zoom, silhueta, olho, conferindo):
    """A palavra de trás do ``item`` ainda se lê com a imagem se aproximando? Com o recorte pronto, ele responde instante a instante."""
    passos = [(t, s) for t, s in olho.passos(max(item['inicio'], zoom['inicio']), item['ate']) if s] if conferindo else []
    colunas = (np.stack([_ampliada(s[2][None], zoom, zoom_no_instante(zoom, t))[0] for t, s in passos]) if passos
               else _ampliada(silhueta.colunas, zoom, zoom_no_instante(zoom, zoom['ate'] - .001)))
    return _da_para_ler(SOME[zoom['area']], colunas, *item['de_tras'])


def _escolher_zooms(plano, duracao, camera, olho, conferindo):
    """Marca em ``do_app`` as frases em que o app se aproxima: as palavras mais fortes, poucas e longe umas das outras. ``camera``:
    trechos em que a pessoa já pôs um zoom dela."""
    def serve(n):
        item, zoom = plano[n], plano[n]['cabe_zoom']
        if not zoom or item['forca'] < ZOOM_FORCA or zoom['inicio'] < ZOOM_DEPOIS or item['ate'] - zoom['inicio'] < ZOOM_FICA:
            return False
        if any(a < zoom['acaba'] and b > zoom['inicio'] for a, b in camera):
            return False
        # De perto a cabeça cobre mais: as palavras atrás dela têm de continuar legíveis.
        atras = [i for i in plano[max(0, n - 1):n + 1] if i['de_tras'] and i['ate'] > zoom['inicio']]
        return all(_legivel_com_zoom(i, zoom, item['silhueta'], olho, conferindo) for i in atras)
    fim = min(duracao, max((item['ate'] for item in plano), default=0.0))
    escolhidos = []
    for n in sorted(filter(serve, range(len(plano))), key=lambda n: (-min(10, plano[n]['forca']) - 2 * plano[n]['dita'] - 2 * bool(plano[n]['de_tras']), n)):
        if len(escolhidos) < max(1, round(fim / ZOOM_CADA)) and all(abs(plano[n]['cabe_zoom']['inicio'] - plano[k]['cabe_zoom']['inicio']) >= ZOOM_LONGE for k in escolhidos):
            escolhidos.append(n)
    for n, item in enumerate(plano):
        item['do_app']['zoom'] = n in escolhidos


def com_zoom(config, plano, taxa):
    """A ``config`` do corte com os zooms do plano, para composition.compor_video. ``taxa``: quadros por segundo do vídeo."""
    zooms = [item['zoom'] for item in plano if item['zoom']]
    return {**config, 'zoom_da_fala': {'taxa': taxa, 'zooms': zooms}} if zooms else config


# ------------------------------------------------------------------------------------------------- o plano

def _ancora(tipo, posicao, altura, silhueta, marca, com_pequenas, pequena):
    """Onde vai o bloco da frente: o lugar deste enquadramento ou o que a pessoa escolheu."""
    if posicao == 'manual':
        return 'meio', ALTURA * min(95.0, max(5.0, float(altura))) / 100
    if posicao == 'topo':
        return 'alto', MARGEM
    if posicao == 'embaixo' or (posicao == 'divisao' and tipo not in ('webcam', 'divisao')):
        return 'baixo', ALTURA - MARGEM
    if tipo == 'webcam':
        if marca and marca[1] < ALTURA_WEBCAM < marca[1] + marca[3]:   # a marca do canal está na divisão: o texto vai embaixo dela
            return 'alto', marca[1] + marca[3] + 14
        return ('linha', ALTURA_WEBCAM - 32) if com_pequenas else ('alto', ALTURA_WEBCAM - 14)
    if tipo == 'divisao':
        return 'meio', ALTURA / 2
    if tipo == 'cheia':
        return 'linha', max(PEITO, silhueta.queixo + QUEIXO + pequena) + (0 if com_pequenas else VAO * 2.5)
    return 'baixo', CHAO


def escolha(palavras, qual):
    """O que a pessoa escolheu na Revisão para esta frase ('lugar' ou 'zoom'); None deixa com o app."""
    return next((p[qual] for p in palavras if p.get(qual) is not None), None)


def marcar(grupo):
    """As palavras da frase com as escolhas dela: a palavra forte, o lugar e o zoom (as frases viram listas de palavras no caminho)."""
    escolhas = {qual: grupo[qual] for qual in ('lugar', 'zoom') if grupo.get(qual) is not None}
    return [{**p, **escolhas} for p in legenda_forte.marcar(grupo)]


def planejar(frases, opcoes, olho, duracao=math.inf, pausas=(), marca=None, camera=(), cenas=(), atras=True):
    """O plano da fala: [{'lugar': 'atras' | 'frente', 'inicio', 'ate', 'meio', 'pecas', 'zoom', 'do_app', 'sem_atras', 'sem_zoom'}], uma
    entrada por frase.

    ``frases``: as palavras de cada uma ([{'start', 'end', 'word'}], com as escolhas de ``marcar``); ``pausas``: replays e congelados,
    em que a legenda some; ``marca``: (largura, altura, x, y) da marca do canal, ou uma função do instante; ``camera``: trechos que já
    têm um zoom da pessoa; ``cenas``: as do Modo Livre (cenas_fala.janelas), em que a fala fica na frente, no lugar que a cena deixou para
    ela; ``atras``: falso deixa tudo na frente; os índices de algumas frases, só elas podem ir para trás, e o recorte pronto confere se
    dá para ler (``conferir``).
    Cada peça: o texto, a fonte, o meio (x, y) e a altura das maiúsculas, o giro, e de quando a quando ela aparece. ``zoom``: o de
    ``_zoom``, ou None. ``do_app``: o lugar e o zoom que o app escolheria. ``sem_atras`` e ``sem_zoom``: por que não dá ('pessoa': ninguém
    à vista; 'fim': há palavras depois da grande; 'espaco'), ou None se dá."""
    frases = [f for f in frases if f]
    conferindo = atras not in (True, False)
    montar = partial(_montar, frases, opcoes, olho, duracao, pausas, marca, cenas, conferindo)
    pedidos = [escolha(f, 'lugar') for f in frases]
    plano = montar([None if atras is True or atras and n in atras else 'frente' for n in range(len(frases))])
    _escolher_zooms(plano, duracao, camera, olho, conferindo)
    if atras and any(pedidos):
        # As outras frases ficam como o app já as tinha deixado: mexer numa não muda as vizinhas.
        do_app = {item['indice']: item['do_app'] for item in plano}
        plano = montar([pedido or do_app.get(n, {}).get('lugar', 'frente') for n, pedido in enumerate(pedidos)], pedidos)
        for item in plano:
            item['do_app'] = do_app.get(item['indice'], {'lugar': 'frente', 'zoom': False})
    seguinte = None
    for item in reversed(plano):
        do_app = item['do_app']['zoom'] = item['do_app']['zoom'] and opcoes.get('zoom_legenda', True)
        pedido = escolha(frases[item['indice']], 'zoom')
        cabe = item.pop('cabe_zoom')
        item['zoom'] = cabe if (do_app if pedido is None else pedido) else None
        if item['zoom']:
            if seguinte and seguinte['inicio'] < item['zoom']['acaba']:
                # Dois seguidos: a câmera volta antes de se aproximar de novo.
                item['zoom'].update(ate=max(item['zoom']['inicio'] + V['zoom']['entra'], min(item['zoom']['ate'], seguinte['inicio'] - V['zoom']['sai'])),
                                    acaba=seguinte['inicio'])
            seguinte = item['zoom']
        for sobra in ('forca', 'dita', 'de_tras', 'silhueta'):
            del item[sobra]
    return plano


def conferir(montar, recortar=lambda trechos: None):
    """O plano em duas voltas. Na primeira, as olhadas espalhadas dizem que frases podem ir para trás; ``recortar`` recebe os trechos
    delas. Na segunda, com o recorte pronto, a frase que não dá para ler muda de altura ou vem para a frente. ``montar``: ``planejar``,
    faltando só o ``atras``."""
    plano = montar(atras=True)
    de_tras = {item['indice'] for item in plano if item['lugar'] == 'atras'}
    if de_tras:
        recortar(janelas(plano))
        plano = montar(atras=de_tras)
    return plano


def _montar(frases, opcoes, olho, duracao, pausas, marca, cenas, conferindo, lugares, pedidos=None):
    """As frases nos lugares dados (None: o app escolhe), ainda sem os zooms. ``conferindo``: com o recorte pronto; ``pedidos``: os que a
    pessoa escolheu."""
    escala = opcoes.get('tamanho_legenda', 100) / 100
    posicao, altura = opcoes.get('posicao_legenda', 'automatica'), opcoes.get('altura_legenda', 50)
    pincel, grande = _Letra(PINCEL), _Letra(opcoes.get('fonte_legenda', 'bangers'))
    plano = []
    for n, palavras in enumerate(frases):
        inicio, fala = palavras[0]['start'], max(p['end'] for p in palavras)
        proxima = frases[n + 1][0]['start'] if n + 1 < len(frases) else math.inf
        da_cena = next((c for c in cenas if inicio < c[1] - .1 and fala > c[0] + .1), None)
        # Uma cena vai começar: o que foi dito antes dela sai junto com a imagem de antes.
        limites = [duracao, *(a for a, _ in pausas if a >= fala - .05), *(c[0] for c in cenas if not da_cena and c[0] > inicio)]
        cena, frase = olho.cena(inicio), _Frase(palavras, pincel, grande, escala)
        silhueta = olho.silhueta(inicio, max(fala, inicio + .1)) if cena.tipo in POR_TRAS else None
        ate = min(fala + FICA, proxima, *limites)
        # O recorte vê o tempo todo em que a palavra fica na tela, e não só a fala.
        conferida = olho.conferida(inicio, ate) if conferindo and silhueta and lugares[n] != 'frente' and ate > inicio else None
        da_marca = marca(inicio) if callable(marca) else marca
        tipo = 'fundo' if cena.tipo == 'cheia' and not silhueta else cena.tipo
        ancora = (('meio', ALTURA * da_cena[2]) if da_cena and da_cena[2] is not None
                  else _ancora(tipo, posicao, altura, silhueta, da_marca, bool(frase.antes), NA_FRENTE[tipo][1] * escala))
        pecas, meio, topo = frase.na_frente(tipo, ancora, V['giro'] + (tipo == 'cheia'))
        anterior, lugar, fundo = plano[-1] if plano else None, 'frente', None
        # Uma atrás e a seguinte na frente: em cima fica sempre o que foi dito antes.
        em_cima = (anterior and anterior['lugar'] == 'atras' and anterior['plano'] == cena.plano and inicio - anterior['fala'] <= JUNTA
                   and anterior['fundo'] < topo)
        ocupado = da_marca and (da_marca[2] - 14, da_marca[2] + da_marca[0] + 14, da_marca[3] + da_marca[1])
        if ocupado and silhueta and da_marca[3] > silhueta.topo:
            ocupado = None   # a marca está mais embaixo: não disputa o lugar
        teto = BORDA / 2 if cena.tipo == 'webcam' else BORDA
        por_tras = partial(frase.por_tras, cena.tipo, conferida or silhueta, teto, ocupado) if silhueta else None
        sem_atras = 'pessoa' if not silhueta else 'espaco' if da_cena else 'fim' if frase.depois else None
        pedida = None
        if not sem_atras:
            # Quem mandou a frase para trás já a viu lá: o recorte só ajusta a altura dela.
            pedida = por_tras(pedido=True) or (conferida and frase.por_tras(cena.tipo, silhueta, teto, ocupado, pedido=True))
            sem_atras = None if pedida else 'espaco'
        achada = None
        if not sem_atras and (lugares[n] == 'atras' or (lugares[n] is None and posicao != 'topo' and not em_cima)):
            achada = por_tras()
            # O bloco da frente que vem depois não pode cair em cima do de trás.
            if lugares[n] is None and achada and achada[2] >= topo:
                achada = None
            if not achada and pedidos and pedidos[n] == 'atras':
                achada = pedida
        if achada:
            pecas, meio, fundo, lugar, em_cima = achada[0], (achada[1] + achada[2]) / 2, achada[2], 'atras', False
        if em_cima:
            # As duas saem juntas, se a de trás continuar legível.
            juntas = min(ate, anterior['limite'])
            if conferindo and juntas > anterior['ate']:
                pior, legivel = [v for limite in SOME[anterior['tipo']][1::2] for v in (limite, limite)], anterior['ate']
                for t, s in olho.passos(anterior['ate'], juntas):
                    if s and not _da_para_ler(pior, s[2][None], *anterior['de_tras']):
                        juntas = legivel   # a cabeça subiu: ela sai um passo antes
                        break
                    legivel = t
            anterior['ate'] = max(anterior['ate'], juntas)
        if ate <= inicio:
            continue
        plano.append({'lugar': lugar, 'inicio': inicio, 'fala': fala, 'ate': ate, 'meio': meio, 'plano': cena.plano, 'fundo': fundo,
                      'limite': min([cena.fim, *limites]), 'indice': n, 'pecas': pecas, 'do_app': {'lugar': lugar}, 'sem_atras': sem_atras,
                      'silhueta': conferida or silhueta, 'tipo': cena.tipo, 'forca': frase.forca, 'dita': frase.dita, 'em': frase.forte[0]['em'],
                      'de_tras': frase.lugar_da_grande(pecas) if achada else None, 'da_cena': da_cena})
    for item in plano:
        em, limite, silhueta, tipo = (item.pop(k) for k in ('em', 'limite', 'silhueta', 'tipo'))
        item['silhueta'] = silhueta
        item['cabe_zoom'] = _zoom(tipo, silhueta, em, item['ate'], limite) if silhueta and em < item['ate'] and not item.pop('da_cena') else None
        item.pop('da_cena', None)
        item['sem_zoom'] = None if item['cabe_zoom'] else 'espaco' if silhueta else 'pessoa'
        for peca in item['pecas']:
            peca.update(inicio=max(item['inicio'], peca.pop('em')), ate=item['ate'])
        for sobra in ('fala', 'plano', 'fundo'):
            del item[sobra]
    return plano


def janelas(plano, emenda=EMENDA):
    """Os trechos [(início, fim)] em que há palavras atrás da pessoa, juntando os vizinhos."""
    saida = []
    for a, b in sorted((item['inicio'], item['ate'] + V['sai']) for item in plano if item['lugar'] == 'atras'):
        if saida and a - saida[-1][1] <= emenda:
            saida[-1] = (saida[-1][0], max(b, saida[-1][1]))
        else:
            saida.append((a, b))
    return saida


# ------------------------------------------------------------------------------------------------- vídeo

def no_instante(t, falta):
    """O movimento de uma palavra, ``t`` segundos depois de entrar e a ``falta`` segundos de sair: (deslocamento em y, opacidade,
    rastro vertical em px); None fora da tela."""
    if t < 0 or falta <= -V['sai']:
        return None
    entrou, sai = 1 - (1 - min(1.0, t / V['entra'])) ** 4, max(0.0, -falta / V['sai'])
    return ((1 - entrou) * V['sobe'] - sai * sai * V['sai_sobe'], min(1.0, t / V['aparece']) * (1 - sai),
            (1 - entrou) * V['borrao'] + sai * V['sai_borrao'])


#: O rastro é feito de cópias da palavra espalhadas na altura.
COPIAS = 5


def _linhas_da_peca(peca, letra, cor):
    """As linhas ``Dialogue`` de uma palavra: quadro a quadro enquanto ela se mexe, uma só enquanto fica parada."""
    corpo, texto = peca['altura'] * letra.corpo, _limpar(peca['texto'])
    base = f"\\an5\\fn{FONTES[letra.fonte][0]}\\fs{corpo:.2f}\\bord0\\shad0" + (f"\\frz{peca['giro']}" if peca['giro'] else '')
    linhas = []

    def desenhar(camada, de, ate, y, alfa, tinta, desfoque):
        if _tempo(de) != _tempo(ate) and alfa > .004:
            linhas.append(f"Dialogue: {camada},{_tempo(de)},{_tempo(ate)},Default,,0,0,0,,{{{base}\\pos({peca['x']:.2f},{y - letra.desvio * peca['altura']:.2f})"
                          f"\\alpha&H{round(255 * (1 - min(1.0, alfa))):02X}&\\blur{desfoque:.1f}\\1c{tinta}}}{texto}\n")
    primeiro, ultimo = math.ceil(peca['inicio'] * FPS - 1e-6), math.ceil((peca['ate'] + V['sai']) * FPS)
    parado, some = primeiro + math.ceil(V['entra'] * FPS), math.floor(peca['ate'] * FPS)
    q = primeiro
    while q < ultimo:
        anda = max(1, some - q) if parado <= q < some else 1
        estado = no_instante((q + 1) / FPS - peca['inicio'], peca['ate'] - q / FPS)
        de, ate = max(0.0, (q - .5) / FPS), (q + anda - .5) / FPS
        q += anda
        if not estado:
            continue
        dy, alfa, rastro = estado
        y = peca['y'] + dy
        for tamanho, forte in V['sombra']:
            # O desfoque do libass, no desvio da amostra.
            desenhar(0, de, ate, y, alfa * forte, '&H000000&', tamanho / .85)
        if rastro < 3:
            desenhar(1, de, ate, y, alfa, cor, .6)
            continue
        cada = 1 - (1 - min(.995, alfa)) ** (1 / COPIAS)
        for k in range(COPIAS):
            desenhar(1, de, ate, y + (2 * k / (COPIAS - 1) - 1) * rastro * .8, cada, cor, .6 + rastro * .22)
    return linhas


def escrever(pasta, plano, opcoes):
    """Grava em ``pasta`` a fala do corte: {'atras' ou 'frente': o filtro que a desenha}, só com as camadas que têm palavras."""
    letras = {fonte: _Letra(fonte) for fonte in {PINCEL, opcoes.get('fonte_legenda', 'bangers')}}
    cor, linhas = cor_ass(CORES[opcoes.get('cor_legenda', 'amarelo')]), {'atras': [], 'frente': []}
    for item in plano:
        for peca in item['pecas']:
            linhas['atras' if peca['atras'] else 'frente'] += _linhas_da_peca(peca, letras[peca['fonte']], cor)
    filtros = {}
    for camada, dela in linhas.items():
        if dela:
            arquivo = Path(pasta) / f'fala_{camada}.ass'
            arquivo.write_text(CABECALHO + ''.join(dela), encoding='utf-8')
            filtros[camada] = filtro_desenhado(arquivo, set(letras))
    return filtros


def do_corte(fonte, desvio, frases, opcoes, config, dados, segmentos=None, duracao=math.inf, pausas=(), camera=(), cenas=(),
             avisar=lambda parte: None, ao_recortar=lambda parte: None):
    """Olha onde a pessoa está no vídeo e devolve ``planejar`` pronta para este corte: chamada sem nada, recorta a pessoa onde há
    palavras atrás dela e dá o plano conferido; com ``atras=False``, o plano com tudo na frente. Sem conseguir olhar, as palavras ficam
    só na frente.

    ``dados``: a ``largura``, a ``altura`` e a ``marca`` do canal (ou None). ``avisar`` e ``ao_recortar``: quanto já foi das olhadas e
    do recorte."""
    olho = Olho(config, dados['largura'], dados['altura'], segmentos, fonte, desvio)
    frases = [f for f in frases if f]
    trechos = olho.trechos(frases)
    if trechos:
        try:
            olho.lembrar(pessoa.vistas(fonte, trechos, avisar), frases)
        except PipelineCancelado:
            raise
        except Exception as erro:  # noqa: BLE001 - sem saber onde a pessoa está, a legenda sai na frente
            registro.erro('rostos', f'Não deu para ver onde a pessoa está; a fala fica na frente: {erro}', erro)
    montar = partial(planejar, frases, opcoes, olho, duracao, pausas, lugar_da_marca(dados.get('marca'), config, segmentos), camera, cenas)

    def recortar(trechos):
        try:
            pessoa.recortar_trechos(fonte, [(a + desvio, min(b + desvio, fonte.duracao)) for a, b in trechos], ao_recortar)
        except PipelineCancelado:
            raise
        except Exception:  # noqa: BLE001, S110 - quem põe o recorte no corte (pessoa.usar_no_corte) tenta de novo e avisa
            pass
    return lambda atras=True: conferir(montar, recortar) if atras else montar(atras=False)


def na_previa(fonte, desvio, frases, opcoes, config, dados, duracao=math.inf, camera=(), cenas=()):
    """O plano para a prévia da tela, no tempo da ``fonte``: {'pronto', 'progresso', 'falhou', 'frases', 'janelas'}. Enquanto o app
    ainda olha onde a pessoa está, vem tudo na frente e ``pronto`` falso; a tela pergunta de novo."""
    olho = Olho(config, dados['largura'], dados['altura'], None, fonte, desvio)
    indices, frases = [n for n, f in enumerate(frases) if f], [f for f in frases if f]
    trechos = olho.trechos(frases)
    vistas, parte, falhou = pessoa.vistas_adiantadas(fonte, trechos) if trechos else ({}, 1.0, False)
    if trechos and parte == 1:
        olho.lembrar(vistas, frases)
    plano = conferir(partial(planejar, frases, opcoes, olho, duracao, marca=lugar_da_marca(dados.get('marca'), config), camera=camera, cenas=cenas))
    trechos_de_tras, letras = janelas(plano), {}
    for item in plano:
        item.update(indice=indices[item['indice']], inicio=item['inicio'] + desvio, ate=item['ate'] + desvio)
        if item['zoom']:
            item['zoom'].update({k: item['zoom'][k] + desvio for k in ('inicio', 'ate', 'acaba')})
        for peca in item['pecas']:
            letra = letras.setdefault(peca['fonte'], _Letra(peca['fonte']))
            # ``corpo``: o tamanho da letra no CSS.
            peca.update(inicio=peca['inicio'] + desvio, ate=peca['ate'] + desvio, corpo=peca['altura'] * letra.em)
    return {'pronto': parte == 1 or falhou, 'progresso': round(parte, 3), 'falhou': falhou, 'frases': plano,
            'janelas': [(a + desvio, b + desvio) for a, b in trechos_de_tras]}


def lugar_da_marca(marca, config, segmentos=None):
    """A caixa da marca do canal em cada instante, que as palavras respeitam: uma função do tempo, ou None sem marca."""
    if not marca:
        return None
    trechos = _da_marca(marca, config, segmentos, math.inf)
    return lambda t: next((caixa for a, b, caixa in trechos if a <= t < b), None)
