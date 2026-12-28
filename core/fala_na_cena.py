"""Legenda "Fala na cena": a fala vira parte da imagem. Cada frase tem palavras pequenas, de pincel, e uma palavra grande; uma
frase passa atrás da cabeça da pessoa e a seguinte cai na frente, embaixo dela.

O app escolhe tudo sozinho: a divisão das frases, a palavra grande, o lugar e o tamanho. O lugar sai do enquadramento do corte
e de onde a cabeça está (umas olhadas espalhadas, em ``pessoa.vistas``), e uma palavra só vai para trás se der para ler. Quem
está em cima sempre é dito antes de quem está embaixo.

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
#: Parte da palavra que pode sumir atrás da pessoa: na posição normal dela e no pior momento.
SOME = {'webcam': (.26, .38), 'cheia': (.4, .5)}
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

#: O enquadramento num instante: o ``tipo`` ('webcam', 'cheia', 'divisao' ou 'fundo'), a ``camada`` em que a pessoa aparece, o
#: número do plano e quando ele acaba.
Cena = namedtuple('Cena', 'tipo camada plano fim')
#: Onde a pessoa está na tela: o topo da cabeça e o queixo (px), e onde ela começa em cada coluna, uma linha por olhada.
Silhueta = namedtuple('Silhueta', 'topo queixo colunas')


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
        achadas = [s for k in dentro for s in [_na_tela(camada, self.vistas[k], em[k])] if s]
        if len(achadas) < max(1, PRESENTE * len(dentro)):
            return None
        return Silhueta(float(np.median([s[0] for s in achadas])), float(np.median([s[1] for s in achadas])), np.stack([s[2] for s in achadas]))


def _na_tela(camada, vistas, t):
    """Uma olhada em pixels do corte: (topo da cabeça, queixo, onde a pessoa começa em cada coluna); None sem ninguém."""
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
    return float(colunas[meio].min()), y + alto / 2, colunas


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
        self.pincel, self.grande, self.escala = pincel, grande, escala
        self.cabe = CABE * min(1.0, escala)
        self.larguras = [grande.largura(p['texto']) for p in self.forte]
        self.larga = _soma(self.larguras, ESPACO_GRANDE)
        self.tem_forca = any(forca(p['texto']) for p in self.forte)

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

    def por_tras(self, tipo, silhueta, teto, ocupado=None):
        """O bloco atrás da cabeça: (peças, topo, fundo), ou None se a palavra não couber ou não der para ler.

        ``teto``: até onde o texto pode subir; ``ocupado``: (x0, x1, y1) do que já está ali em cima (a marca do canal)."""
        maxima, pequena = (v * self.escala for v in POR_TRAS[tipo])
        if self.depois or not self.tem_forca:
            return None   # depois da grande já vem a cabeça: a frase não teria onde terminar
        fileiras, alta = self.fileiras(self.antes, pequena)
        if len(fileiras) > 1:
            return None
        larguras = fileiras[0][1] if fileiras else []
        altura = min(maxima, self.cabe / self.larga)
        while altura >= MENOR[tipo] * min(1.0, self.escala):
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
                if (y + altura - silhueta.topo) / altura <= COBRE[tipo][2] and self._da_para_ler(tipo, silhueta, inicio, largura, y, altura):
                    if fileiras:
                        base = y - VAO / 2 - (0 if meio is not None else sobe)
                    pecas = _em_fila(self.forte, self.larguras, ESPACO_GRANDE, altura, LARGURA / 2, y + altura, self.grande, atras=True)
                    if fileiras:
                        pecas = _em_fila(fileiras[0][0], larguras, ESPACO, alta, LARGURA / 2 if meio is None else meio, base, self.pincel, atras=False) + pecas
                    return pecas, (base - alta if fileiras else y - sobe), y + altura
            altura *= .94
        return None

    @staticmethod
    def _da_para_ler(tipo, silhueta, inicio, largura, y, altura):
        """Some pouco da palavra atrás da pessoa, no normal do trecho e no pior momento dele?"""
        x = (np.arange(COLUNAS) + .5) * LARGURA / COLUNAS
        dentro = silhueta.colunas[:, (x >= inicio) & (x < inicio + largura)]
        some = np.clip((y + altura - dentro) / altura, 0, 1).mean(1)
        return float(np.median(some)) <= SOME[tipo][0] and float(some.max()) <= SOME[tipo][1]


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


def planejar(frases, opcoes, olho, duracao=math.inf, pausas=(), marca=None, atras=True):
    """O plano da fala: [{'lugar': 'atras' | 'frente', 'inicio', 'ate', 'meio', 'pecas'}], uma entrada por frase.

    ``frases``: as palavras de cada uma ([{'start', 'end', 'word'}]); ``pausas``: replays e congelados, em que a legenda some;
    ``marca``: (largura, altura, x, y) da marca do canal, ou uma função do instante; ``atras``: falso deixa tudo na frente.
    Cada peça: o texto, a fonte, o meio (x, y) e a altura das maiúsculas, o giro, e de quando a quando ela aparece."""
    escala = opcoes.get('tamanho_legenda', 100) / 100
    posicao, altura = opcoes.get('posicao_legenda', 'automatica'), opcoes.get('altura_legenda', 50)
    pincel, grande = _Letra(PINCEL), _Letra(opcoes.get('fonte_legenda', 'bangers'))
    frases, plano = [f for f in frases if f], []
    for n, palavras in enumerate(frases):
        inicio, fala = palavras[0]['start'], max(p['end'] for p in palavras)
        proxima = frases[n + 1][0]['start'] if n + 1 < len(frases) else math.inf
        limites = [duracao, *(a for a, _ in pausas if a >= fala - .05)]
        cena, frase = olho.cena(inicio), _Frase(palavras, pincel, grande, escala)
        silhueta = olho.silhueta(inicio, max(fala, inicio + .1)) if cena.tipo in POR_TRAS else None
        da_marca = marca(inicio) if callable(marca) else marca
        tipo = 'fundo' if cena.tipo == 'cheia' and not silhueta else cena.tipo
        ancora = _ancora(tipo, posicao, altura, silhueta, da_marca, bool(frase.antes), NA_FRENTE[tipo][1] * escala)
        pecas, meio, topo = frase.na_frente(tipo, ancora, V['giro'] + (tipo == 'cheia'))
        anterior, lugar = plano[-1] if plano else None, 'frente'
        # Uma atrás e a seguinte na frente: em cima fica sempre o que foi dito antes.
        em_cima = anterior and anterior['lugar'] == 'atras' and anterior['plano'] == cena.plano and inicio - anterior['fala'] <= JUNTA
        if atras and silhueta and posicao != 'topo' and not em_cima:
            ocupado = da_marca and (da_marca[2] - 14, da_marca[2] + da_marca[0] + 14, da_marca[3] + da_marca[1])
            if ocupado and da_marca[3] > silhueta.topo:
                ocupado = None   # a marca está mais embaixo: não disputa o lugar
            por_tras = frase.por_tras(cena.tipo, silhueta, BORDA / 2 if cena.tipo == 'webcam' else BORDA, ocupado)
            # O bloco da frente que vem depois não pode cair em cima do de trás.
            if por_tras and por_tras[2] < topo:
                pecas, meio, lugar = por_tras[0], (por_tras[1] + por_tras[2]) / 2, 'atras'
        ate = min(fala + FICA, proxima, *limites)
        if em_cima:
            # As duas saem juntas.
            anterior['ate'] = max(anterior['ate'], min(ate, anterior['limite']))
        if ate <= inicio:
            continue
        plano.append({'lugar': lugar, 'inicio': inicio, 'fala': fala, 'ate': ate, 'meio': meio, 'plano': cena.plano,
                      'limite': min([cena.fim, *limites]), 'indice': n, 'pecas': pecas})
    for item in plano:
        for peca in item['pecas']:
            peca.update(inicio=max(item['inicio'], peca.pop('em')), ate=item['ate'])
        for sobra in ('fala', 'plano', 'limite'):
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


def do_corte(fonte, desvio, frases, opcoes, config, dados, segmentos=None, duracao=math.inf, pausas=(), avisar=lambda parte: None):
    """Olha onde a pessoa está no vídeo e devolve ``planejar`` pronta para este corte: chamada sem nada, dá o plano; com
    ``atras=False``, o plano com tudo na frente. Sem conseguir olhar, as palavras ficam só na frente.

    ``dados``: a ``largura``, a ``altura`` e a ``marca`` do canal (ou None)."""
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
    return partial(planejar, frases, opcoes, olho, duracao, pausas, lugar_da_marca(dados.get('marca'), config, segmentos))


def na_previa(fonte, desvio, frases, opcoes, config, dados, duracao=math.inf):
    """O plano para a prévia da tela, no tempo da ``fonte``: {'pronto', 'progresso', 'falhou', 'frases', 'janelas'}. Enquanto o app
    ainda olha onde a pessoa está, vem tudo na frente e ``pronto`` falso; a tela pergunta de novo."""
    olho = Olho(config, dados['largura'], dados['altura'], None, fonte, desvio)
    indices, frases = [n for n, f in enumerate(frases) if f], [f for f in frases if f]
    trechos = olho.trechos(frases)
    vistas, parte, falhou = pessoa.vistas_adiantadas(fonte, trechos) if trechos else ({}, 1.0, False)
    if trechos and parte == 1:
        olho.lembrar(vistas, frases)
    plano = planejar(frases, opcoes, olho, duracao, marca=lugar_da_marca(dados.get('marca'), config))
    trechos_de_tras, letras = janelas(plano), {}
    for item in plano:
        item.update(indice=indices[item['indice']], inicio=item['inicio'] + desvio, ate=item['ate'] + desvio)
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
