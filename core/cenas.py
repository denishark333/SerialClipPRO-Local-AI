"""Coloca no vídeo do Modo Livre as cenas que a fala pede (core/cenas_fala.py), desenhadas com as peças de core/cenas_pecas.py.

A cena entra na imagem antes da legenda, da Marca do Canal e da Revisão: daí em diante, o vídeo é um corte como outro qualquer. O
motor só recebe o vídeo, os instantes das palavras e onde a pessoa está; ele não sabe nada de template nem de enquadramento.

Há três jeitos de a cena ocupar a tela, e o app escolhe olhando a pessoa:

* ``palco``: a imagem vira um quadro menor, com a cabeça saindo dele, e a cena fica em volta. Serve em qualquer enquadramento.
* ``acima`` e ``peito``: a imagem continua inteira, e o cartão do número vai atrás da cabeça, no espaço de cima, ou na frente do peito.
* ``regua``: a régua fica presa no lugar filmado, atrás da pessoa, e acompanha a câmera.

O rosto nunca é coberto, e só os trechos com cena são redesenhados.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import math
import os
from pathlib import Path
import subprocess
import threading

import numpy as np
from PIL import Image, ImageFilter

from core import pessoa, registro
from core.cenas_pecas import (ALTURA, CARTAO, FICHA, LARGURA, SOBRA, cartao_do_numero, cartao_do_video, chega, cliques, entre, ficha, folha_dos_links,
                              largura_da_etiqueta, lugares_dos_links, ponteiro, por, preso, pulo, redondo, regua, suave, tamanho_do_cartao,
                              titulo_da_folha)
from core.erros import ErroFFmpeg
from core.execution import encerrar_arvore, executar_comando
from core.textos import tr

#: O quadro da pessoa em cada cena de palco: onde ele começa e termina (px), a altura da cabeça nele e o meio da legenda (0 a 1).
PALCOS = {'like': {'alto': 955, 'baixo': 1745, 'cabeca': 480, 'legenda': 1640 / ALTURA},
          'links': {'alto': 560, 'baixo': 1230, 'cabeca': 420, 'legenda': 1135 / ALTURA},
          'numero': {'alto': 520, 'baixo': 1745, 'cabeca': 660, 'legenda': 1610 / ALTURA}}
#: Quanto a imagem leva para virar o quadro, e para voltar (s).
VIRA = .5
#: Duas cenas de palco a menos disto uma da outra (s) dividem o mesmo palco, sem a imagem voltar no meio.
MESMO_PALCO = .9
#: Quanto da cabeça sai pelo alto do quadro (px), e a largura maior dele.
SAI, LARGO = 80, 1020
#: Quanto a cabeça entra na frente do cartão do número (px): o bastante para ele ficar atrás dela, sem cobrir o número.
ENCOSTA = 14
#: Se a cena termina a menos disto do fim do vídeo (s), ela fica até o fim.
ATE_O_FIM = .6
#: O alto e a base da régua na tela (px), e o mínimo que ela fica depois da medida dita (s) se a gravação mudar de lugar.
REGUA, TEMPO_DE_LER = (400, 1690), .45
#: Movimento rápido é desenhado mais de uma vez por quadro e somado: (o normal, o das fichas caindo). Em 60 quadros por segundo,
#: menos vezes bastam.
RASTRO = {True: (3, 6), False: (4, 8)}
#: Quanto do trabalho é achar a pessoa; o resto é desenhar.
PARTE_DA_PESSOA = .5
#: O lado da imagem em que o movimento da câmera é medido.
_MINI = 270, 480


# ------------------------------------------------------------------------------------------------ onde a pessoa está

def _suavizar(valores, sigma):
    if sigma < .5 or len(valores) < 3:
        return valores
    raio = int(3 * sigma)
    peso = np.exp(-np.arange(-raio, raio + 1) ** 2 / (2 * sigma ** 2))
    return np.convolve(np.pad(valores, raio, 'edge'), peso / peso.sum(), 'valid')


def _continuar(imagem, largura, altura, x0, x1, y0, y1):
    """``imagem`` (o quadro do vídeo) entre ``x0`` e ``x1``, ``y0`` e ``y1`` de uma área de ``largura`` x ``altura`` mais larga que
    ela: os lados que faltam continuam com a cor da borda, desfocada, sem emenda à vista. Devolve a área e a máscara da imagem nela."""
    miudo = np.asarray(imagem.resize((108, 192), Image.BOX), np.float32)
    linhas = np.clip(((np.arange(altura // 10) * 10 + 5 - y0) / max(1., y1 - y0) * 192).astype(int), 0, 191)
    perto, distante = ([np.stack([_suavizar(borda.mean(1)[:, c], sigma) for c in range(3)], 1)[linhas][:, None] for borda in (miudo[:, :7], miudo[:, -7:])]
                       for sigma in (4, 26))
    x = np.arange(largura // 10) * 10 + 5.
    direita = np.clip((x - x0) / max(1., x1 - x0), 0, 1)[None, :, None]
    longe = np.clip(np.maximum(x0 - x, x - x1) / largura, 0, 1)[None, :, None]
    solta = np.clip(longe * 7, 0, 1)   # quanto mais longe da borda, menos detalhe
    lados = [p * (1 - solta) + d * solta for p, d in zip(perto, distante, strict=True)]
    fundo = (lados[0] * (1 - direita) + lados[1] * direita) * (1 - .9 * longe)
    fundo = Image.fromarray(np.clip(fundo, 0, 255).astype(np.uint8)).resize((largura, altura), Image.BICUBIC)
    x = np.arange(largura) + .5
    rampa = np.minimum(np.clip((x - x0) / 70, 0, 1) if x0 > 1 else 1., np.clip((x1 - x) / 70, 0, 1) if x1 < largura - 1 else 1.) * np.ones(largura)
    rampa = np.uint8(255 * rampa * rampa * (3 - 2 * rampa))
    return fundo, Image.fromarray(np.broadcast_to(rampa, (altura, largura)).copy())


class Pessoa:
    """A cabeça da pessoa e a máscara dela em cada quadro das cenas."""

    def __init__(self, fonte, taxa, emendas=()):
        self.fonte, self.taxa, self.emendas = fonte, taxa, emendas
        self._blocos, self._trava = {}, threading.Lock()

    def _bloco(self, n):
        with self._trava:
            if n not in self._blocos:
                if len(self._blocos) > 3:
                    self._blocos.pop(min(self._blocos, key=lambda k: abs(k - n) * -1))
                self._blocos[n] = pessoa.ler_bloco(self.fonte.pasta, n)[0]
            return self._blocos[n]

    def _faixa(self, q):
        n = min(int(q / self.taxa), max(0, math.ceil(self.fonte.duracao) - 1))
        faixa = self._bloco(n)
        return faixa, min(max(0, q - faixa.primeiro), faixa.quantos - 1)

    def mascara(self, q):
        """A máscara do quadro ``q``, com a borda firme: uma imagem 'L' no tamanho do modelo."""
        faixa, k = self._faixa(q)
        return Image.fromarray(faixa.mascaras[k]).point(lambda v: 0 if v < 56 else 255 if v > 204 else (v - 56) * 255 // 148)

    def medir(self, a, b):
        """Onde a cabeça está do quadro ``a`` ao ``b``: {'topo', 'queixo', 'x'} em px, um valor por quadro; None sem ninguém."""
        ks, rostos, presentes, total = [], [], 0, 0
        for n in range(int(a / self.taxa), int((b - 1) / self.taxa) + 1):
            faixa = self._bloco(min(n, max(0, math.ceil(self.fonte.duracao) - 1)))
            presentes, total = presentes + faixa.presentes, total + faixa.quantos
            for k, x, y, alto in faixa.rostos:
                ks.append(faixa.primeiro + k)
                rostos.append((x * LARGURA, y * ALTURA, alto * ALTURA))
        if not ks or presentes < .5 * total:
            return None
        quadros, rostos = np.arange(a, b), np.array(rostos)
        trechos = self._sem_saltos(np.array(ks), rostos, a, b)
        x, y, alto = np.empty(b - a), np.empty(b - a), np.empty(b - a)
        for de, ate in trechos:
            dele = [i for i, k in enumerate(ks) if de <= k < ate] or [int(np.argmin([min(abs(k - de), abs(k - ate)) for k in ks]))]
            for destino, coluna in ((x, 0), (y, 1), (alto, 2)):
                destino[de - a:ate - a] = np.interp(quadros[de - a:ate - a], np.array(ks)[dele], rostos[dele, coluna])
        topo = np.array([self._topo(q, x[q - a], y[q - a], alto[q - a]) for q in quadros])
        for de, ate in trechos:
            parte = slice(de - a, ate - a)
            # Um dedo na frente da testa não muda a altura da cabeça: vale o normal do trecho, com um pouco do movimento.
            topo[parte] = np.clip(topo[parte], np.median(topo[parte]) - .5 * alto[parte], np.median(topo[parte]) + .3 * alto[parte])
            for valores in (x, y, alto, topo):
                valores[parte] = _suavizar(valores[parte], .4 * float(self.taxa))
        return {'topo': topo, 'queixo': y + alto / 2, 'x': x, 'trechos': [(de - a, ate - a) for de, ate in trechos]}

    def _sem_saltos(self, ks, rostos, a, b):
        """Os trechos entre as emendas em que a pessoa muda de lugar de uma vez: o quadro muda junto, sem deslizar."""
        cortes = [a]
        for emenda in self.emendas:
            q = round(emenda * self.taxa)
            antes, depois = rostos[ks < q], rostos[ks >= q]
            if a + 2 < q < b - 2 and len(antes) and len(depois):
                salto = np.abs(antes[-1] - depois[0])
                if max(salto[0], salto[1]) > 45 or salto[2] > .15 * antes[-1][2]:
                    cortes.append(q)
        return list(zip(cortes, [*cortes[1:], b], strict=True))

    def _topo(self, q, x, y, alto):
        faixa, k = self._faixa(q)
        mascara = faixa.mascaras[k]
        h, w = mascara.shape
        colunas = mascara[:, max(0, int((x - .35 * alto) * w / LARGURA)):max(1, math.ceil((x + .35 * alto) * w / LARGURA))]
        linhas = np.nonzero((colunas > 127).mean(1) > .3)[0]
        topo = linhas[0] * ALTURA / h if len(linhas) else y - .75 * alto
        return min(max(topo, y - 1.3 * alto), y - .45 * alto)

    def ocupa(self, q, x0, x1, y0, y1):
        """Quanto (0 a 1) deste pedaço da tela é da pessoa no quadro ``q``."""
        faixa, k = self._faixa(q)
        h, w = faixa.mascaras[k].shape
        parte = faixa.mascaras[k][int(y0 * h / ALTURA):max(1, int(y1 * h / ALTURA)), int(x0 * w / LARGURA):max(1, int(x1 * w / LARGURA))]
        return float((parte > 127).mean()) if parte.size else 0.


# --------------------------------------------------------------------------------------------- o movimento da câmera

def _par(antes, depois, pontos, meio=9, busca=8):
    """(escala, deslocamento) da imagem ``antes`` para a ``depois``, pelos ``pontos`` que se repetem nela; None se não der para saber."""
    de, para = [], []
    alto, largo = antes.shape
    margem = meio + busca + 1
    for x, y in pontos:
        if not (margem < x < largo - margem and margem < y < alto - margem):
            continue
        molde = antes[y - meio:y + meio + 1, x - meio:x + meio + 1]
        desvio = molde.std()
        if desvio < 9:
            continue
        perto = depois[y - margem + 1:y + margem, x - margem + 1:x + margem]
        vistas = np.lib.stride_tricks.sliding_window_view(perto, molde.shape)
        medias = vistas.mean((2, 3))
        notas = (np.einsum('ijkl,kl->ij', vistas, molde - molde.mean()) / molde.size) / (desvio * (np.sqrt(np.maximum(
            np.einsum('ijkl,ijkl->ij', vistas, vistas) / molde.size - medias ** 2, 0)) + 1e-3))
        i, j = np.unravel_index(notas.argmax(), notas.shape)
        if notas[i, j] < .8 or i in (0, 2 * busca) or j in (0, 2 * busca):
            continue
        dy = (notas[i - 1, j] - notas[i + 1, j]) / (2 * (notas[i - 1, j] - 2 * notas[i, j] + notas[i + 1, j]) + 1e-9)
        dx = (notas[i, j - 1] - notas[i, j + 1]) / (2 * (notas[i, j - 1] - 2 * notas[i, j] + notas[i, j + 1]) + 1e-9)
        de.append((x, y))
        para.append((x + j - busca + dx, y + i - busca + dy))
    if len(de) < 10:
        return None
    de, para, peso, escala = np.array(de, float), np.array(para, float), np.ones(len(de)), 1.
    for _ in range(12):   # os pontos que andam sozinhos vão perdendo peso
        md, mp = (de * peso[:, None]).sum(0) / peso.sum(), (para * peso[:, None]).sum(0) / peso.sum()
        escala = ((de - md) * (para - mp) * peso[:, None]).sum() / (((de - md) ** 2) * peso[:, None]).sum()
        erro = np.hypot(*((para - mp) - escala * (de - md)).T)
        peso = 1 / (1 + (erro / .35) ** 2)
    return (float(escala), mp - escala * md) if (erro < .8).mean() > .4 else None


class Camera:
    """Para onde cada ponto do lugar filmado foi, do quadro da palavra (``fixo``) para os outros."""

    def __init__(self, video, taxa, a, b, fixo, dela, executar, juntos=4):
        #: ``corte``: o quadro em que a gravação muda de lugar de uma vez, ou None.
        self.a, self.fixo, self.passos, self.corte = a, min(max(fixo, a), b - 1) - a, None, None
        largo, alto = _MINI
        lido = executar(['ffmpeg', '-v', 'error', *_entrar(a, taxa), '-i', str(video), '-an', '-vf', f'scale={largo}:{alto}:flags=area,format=gray',
                         '-frames:v', str(b - a), '-f', 'rawvideo', '-'])
        quadros = np.frombuffer(lido.stdout, np.uint8)
        quadros = quadros[:len(quadros) // (largo * alto) * largo * alto].reshape(-1, alto, largo).astype(np.float32)
        if len(quadros) < 2:
            return
        grade = [(x, y) for x in range(22, largo - 20, 24) for y in range(22, alto - 20, 27)]

        def medir(k):
            # Só o fundo conta: a pessoa se mexe por conta própria.
            mascara = np.asarray(dela.mascara(a + k).resize(_MINI)) if dela else None
            return _par(quadros[k], quadros[k + 1], [p for p in grade if mascara is None or mascara[p[1], p[0]] < 60])
        with ThreadPoolExecutor(juntos) as fila:
            pares = list(fila.map(medir, range(len(quadros) - 1)))
        self.corte = next((a + k + 1 for k, p in enumerate(pares) if p is None and np.abs(quadros[k + 1] - quadros[k]).mean() > 22), None)
        if self.corte:
            pares = pares[:self.corte - a - 1]
        if not pares or sum(p is None for p in pares) > .4 * len(pares):
            return
        escala, desloca, passos = 1., np.zeros(2), [(1., 0., 0.)]
        for par in pares:
            if par:
                escala, desloca = escala * par[0], par[0] * desloca + par[1]
            passos.append((escala, *(desloca * (LARGURA / largo))))
        passos = np.array(passos)
        relativo = passos[:, 0] / passos[min(self.fixo, len(passos) - 1), 0]
        # Um número destes só sai de uma conta que se perdeu: melhor a régua parada.
        if relativo.min() > .5 and relativo.max() < 2.:
            self.passos = passos

    def ponto(self, q, x, y):
        """((x, y) agora, quanto o lugar cresceu na tela)."""
        if self.passos is None:
            return (x, y), 1.
        agora, fixo = (self.passos[min(max(0, k), len(self.passos) - 1)] for k in (q - self.a, self.fixo))
        cresce = agora[0] / fixo[0]
        return ((x - fixo[1]) * cresce + agora[1], (y - fixo[2]) * cresce + agora[2]), cresce


# ---------------------------------------------------------------------------------------------------- a escolha do jeito

def _palco_da(cena):
    return PALCOS.get(cena['tipo'], PALCOS['numero'])


def _regua_que_cabe(cena, dela, visto, q):
    """Onde a régua fica sem a etiqueta dela cobrir o rosto: {'x', 'y': (base, alto), 'lado'}, ou None."""
    larga = largura_da_etiqueta(cena)
    alto, base = REGUA
    if visto is None:
        return {'x': 150, 'y': (base, alto), 'lado': 1}
    topo, queixo = float(np.percentile(visto['topo'], 15)), float(np.percentile(visto['queixo'], 85))
    x, meia = float(np.median(visto['x'])), .5 * (queixo - topo)
    opcoes = []
    for lado, coluna in ((1, 130), (-1, LARGURA - 130)):
        coberta = dela.ocupa(q, coluna - 60, coluna + 60, alto, base)
        if coberta > .5:
            continue
        for em_cima in (alto, topo - 110):
            esquerda = coluna + 78 if lado == 1 else coluna - 78 - larga
            bate = em_cima + 80 > topo - 20 and em_cima - 60 < queixo and esquerda < x + meia + 20 and esquerda + larga > x - meia - 20
            if em_cima >= 230 and not bate and 20 <= esquerda and esquerda + larga <= LARGURA - 20:
                opcoes.append((coberta, em_cima != alto, {'x': coluna, 'y': (base, round(em_cima)), 'lado': lado}))
    return min(opcoes, key=lambda o: o[:2])[2] if opcoes else None


def _encosta(cena):
    """Quanto a cabeça entra na frente do cartão: nada quando ele termina na barra da porcentagem."""
    return ENCOSTA - 34 if any('%' in p['depois'] for p in cena['passos']) else ENCOSTA


def escolher(cena, dela, visto, q, com_regua=True):
    """Como a cena ocupa a tela. Devolve o que muda nela: {'jeito', 'legenda', ...}. ``q``: o quadro da palavra principal."""
    if cena['tipo'] in PALCOS:
        return {'jeito': 'palco', 'legenda': _palco_da(cena)['legenda']}
    if cena['tipo'] == 'medida' and com_regua:
        onde = _regua_que_cabe(cena, dela, visto, q)
        if onde:
            return {'jeito': 'regua', 'legenda': None, 'regua': onde}
    altura = tamanho_do_cartao(cena)[1]
    if visto is None:
        return {'jeito': 'acima', 'legenda': None, 'y': 300 + altura / 2}
    topo, queixo = float(np.percentile(visto['topo'], 5)), float(np.percentile(visto['queixo'], 90))
    if topo + _encosta(cena) - altura >= 120:
        return {'jeito': 'acima', 'legenda': None, 'y': topo + _encosta(cena) - altura / 2 if topo < 760 else topo * .55}
    if queixo + 60 + altura <= 1480:
        y = queixo + 60 + altura / 2
        return {'jeito': 'peito', 'legenda': min(.88, (y + altura / 2 + 150) / ALTURA), 'y': y}
    return {'jeito': 'palco', 'legenda': PALCOS['numero']['legenda']}


def _juntar_palcos(cenas, duracao):
    """[[cenas do mesmo palco] ou [uma cena só]], já com o fim de cada uma acertado."""
    grupos = []
    for cena in cenas:
        if cena['fim'] > duracao - ATE_O_FIM:
            cena['fim'] = round(duracao, 3)
        anterior = grupos[-1][-1] if grupos else None
        if anterior and anterior['jeito'] == cena['jeito'] == 'palco' and cena['inicio'] - anterior['fim'] < MESMO_PALCO:
            anterior['fim'] = cena['inicio']
            grupos[-1].append(cena)
        else:
            grupos.append([cena])
    return grupos


# ------------------------------------------------------------------------------------------------------------ desenhar

def _entrar(q, taxa):
    """Abre o vídeo no quadro ``q``: um quarto de quadro antes, para o arredondamento do tempo nunca pular ele."""
    return ['-ss', f'{max(0., float((q - Fraction(1, 4)) / taxa)):.5f}']


def _fundo(quadro):
    """O fundo do palco: a própria imagem, desfocada e escura, com um grão que evita faixas."""
    pequeno = quadro.resize((27, 48), Image.BOX).filter(ImageFilter.GaussianBlur(4)).resize((LARGURA, ALTURA), Image.BICUBIC)
    y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    luz = 1 - .5 * np.hypot((x - LARGURA / 2) / LARGURA, (y - ALTURA * .4) / ALTURA)
    cor = np.asarray(pequeno, np.float32)
    cor = (cor * .42 + cor.mean() * .02) * luz[..., None] + np.array([8, 9, 14], np.float32)
    return Image.fromarray(np.clip(cor + np.random.default_rng(3).normal(0, 1.1, (ALTURA, LARGURA, 1)), 0, 255).astype(np.uint8))


def _capa(quadro, rosto):
    """O quadro do vídeo que aparece no cartão, deitado: de perto, com a imagem desfocada dos lados."""
    w, h = 904, 508
    x, y, alto = rosto or (LARGURA / 2, ALTURA * .4, 420)
    escala = min(w / LARGURA, 230 / alto)
    larga, alta = round(LARGURA * escala), round(ALTURA * escala)
    em_x, em_y = round(w / 2 - x * escala), min(0, max(h - alta, round(h * .56 - y * escala)))
    if larga >= w:
        em_x = min(0, max(w - larga, em_x))
    fundo, mascara = _continuar(quadro, w, h, em_x, em_x + larga, em_y, em_y + alta)
    imagem = Image.new('RGB', (w, h))
    imagem.paste(quadro.resize((larga, alta), Image.LANCZOS), (em_x, em_y))
    fundo.paste(imagem, (0, 0), mascara)
    return fundo


class Desenho:
    """Um grupo de cenas pronto para ser desenhado: cada quadro da janela vira a imagem com a cena."""

    def __init__(self, grupo, visto, dela, taxa, a, primeiro_quadro, capa, duracao, camera=None):
        self.cenas, self.visto, self.dela, self.taxa, self.a = grupo, visto, dela, taxa, a
        self.capa, self.duracao, self.camera = capa, duracao, camera
        self.palco = grupo[0]['jeito'] == 'palco'
        self.fica = grupo[-1]['fim'] >= duracao - .01
        if self.palco:
            self.fundo, self._sombras = _fundo(primeiro_quadro), {}
            self.lugares = [self._encaixar(_palco_da(cena)) for cena in grupo]

    # -------------------------------------------------------------------------------- a imagem no palco
    def _encaixar(self, palco):
        """O tamanho e o lugar da imagem em cada quadro, com a cabeça saindo pelo alto do quadro da pessoa: (escala, x, y)."""
        alto, baixo = palco['alto'], palco['baixo']
        if self.visto is None:
            return {**palco, 'escala': np.array([LARGO / LARGURA]), 'x': np.array([(LARGURA - LARGO) / 2]),
                    'y': np.array([(alto + baixo) / 2 - ALTURA * .46 * LARGO / LARGURA]), 'sai': np.array([0.])}
        topo, queixo, x = (self.visto[c] for c in ('topo', 'queixo', 'x'))
        escala, sai = np.empty(len(topo)), np.empty(len(topo))
        for de, ate in self.visto['trechos']:
            cabeca, em_cima = float(np.median((queixo - topo)[de:ate])), float(np.median(topo[de:ate]))
            sai[de:ate] = SAI if em_cima > 30 else 0   # a cabeça já vem cortada na gravação: ela não tem como sair do quadro
            escala[de:ate] = max(.4, min(1.8, palco['cabeca'] / max(60., cabeca)), (baixo - alto + SAI) / (ALTURA - min(em_cima, ALTURA * .55)))
        # A cabeça no meio do quadro. Com a imagem mais larga que ele, até onde ela alcança; mais estreita, os lados são continuados.
        meia = np.minimum(LARGO / 2, LARGURA * escala / 2 - 160)
        return {**palco, 'escala': escala, 'sai': sai, 'x': LARGURA / 2 - np.clip(x * escala, meia, LARGURA * escala - meia),
                'y': np.maximum(np.minimum(alto - sai - topo * escala, alto - sai), baixo - ALTURA * escala)}

    def _virada(self, t):
        entra = suave((t - self.cenas[0]['inicio']) / VIRA)
        return entra if self.fica else entra * (1 - suave((t - self.cenas[-1]['fim'] + VIRA) / VIRA))

    def _quadro(self, t, q):
        """O quadro da pessoa neste instante: {'alto', 'baixo', 'margem', 'escala', 'x', 'y', 'sai'}."""
        n = max((k for k, c in enumerate(self.cenas) if t >= c['inicio']), default=0)
        k = min(max(0, q - self.a), len(self.lugares[0]['escala']) - 1)
        valor = lambda lugar, campo: float(lugar[campo][k]) if isinstance(lugar[campo], np.ndarray) else lugar[campo]  # noqa: E731
        campos = ('alto', 'baixo', 'escala', 'x', 'y', 'sai')
        atual = {c: valor(self.lugares[n], c) for c in campos}
        if n:
            u = suave((t - self.cenas[n]['inicio']) / VIRA)
            atual = {c: entre(valor(self.lugares[n - 1], c), atual[c], u) for c in campos}
        virada = self._virada(t)
        inteira = {'alto': 0., 'baixo': float(ALTURA), 'escala': 1., 'x': 0., 'y': 0., 'sai': 0.}
        margem = (LARGURA - LARGO) / 2 * virada
        return {**{c: entre(inteira[c], atual[c], virada) for c in campos}, 'margem': margem, 'virada': virada}

    def _sombra(self, largura, altura, virada):
        """A sombra do quadro da pessoa, feita pequena e ampliada: uma por tamanho."""
        chave = largura // 4, altura // 4, round(virada, 1)
        if chave not in self._sombras:
            maior = Image.new('L', (largura // 4 + 60, altura // 4 + 60), 0)
            maior.paste(int(135 * virada), (30, 30, 30 + largura // 4, 30 + altura // 4))
            if len(self._sombras) > 40:
                self._sombras.clear()
            self._sombras[chave] = maior.filter(ImageFilter.GaussianBlur(9)).resize((maior.width * 4, maior.height * 4), Image.BILINEAR)
        return self._sombras[chave]

    def _por_pessoa(self, imagem, camera, mascara, onde):
        """Põe o quadro da pessoa, com a cabeça saindo pelo alto dele."""
        margem, alto, baixo = round(onde['margem']), round(onde['alto']), round(onde['baixo'])
        largura, altura, escala = LARGURA - 2 * margem, baixo - alto, onde['escala']
        ver = lambda origem, y0, h, ex=1., ey=1.: origem.transform(  # noqa: E731
            (largura, h), Image.AFFINE, (ex / escala, 0, (margem - onde['x']) / escala * ex, 0, ey / escala, (y0 - onde['y']) / escala * ey), Image.BICUBIC)
        sombra = self._sombra(largura, altura, onde['virada'])
        imagem.paste((0, 0, 0), (margem - 120, alto - 100), sombra)
        quadro, x0 = ver(camera, alto, altura), onde['x'] - margem
        if x0 > 1 or x0 + LARGURA * escala < largura - 1:
            fundo, dela = _continuar(camera, largura, altura, x0, x0 + LARGURA * escala, onde['y'] - alto, onde['y'] - alto + ALTURA * escala)
            fundo.paste(quadro, (0, 0), dela)
            quadro = fundo
        imagem.paste(quadro, (margem, alto), redondo(largura, altura, max(1, round(48 * onde['virada']))))
        sai = round(onde['sai']) + 60 if onde['sai'] > 1 and mascara else 0
        if sai:
            y0 = max(0, alto - sai)
            recorte = ver(mascara, y0, alto + 3 - y0, mascara.width / LARGURA, mascara.height / ALTURA)
            imagem.paste(ver(camera, y0, alto + 3 - y0), (margem, y0), recorte)

    # ----------------------------------------------------------------------------------------- as cenas
    def _sai_de_cena(self, cena, t, quanto=.42):
        """De 0 a 1: a peça indo embora no fim da cena."""
        return 0. if cena.get('corta') or self.fica and cena is self.cenas[-1] else suave((t - cena['fim'] + quanto) / quanto)

    def _like(self, imagem, cena, t):
        chegou, sai = chega((t - cena['inicio'] - .1) / .6), self._sai_de_cena(cena, t)
        if chegou < .02 or sai > .99:
            return
        meio = 100 + CARTAO[1] / 2
        y, escala = entre(meio - 300, meio, chegou) - 700 * sai, entre(.86, 1, chegou)
        por(imagem, cartao_do_video(cena, t, self.capa, preso(t / self.duracao)), LARGURA / 2, y, escala, opaca=min(1., chegou * 1.5))
        if not sai:
            ponteiro(imagem, cena, t, (LARGURA - CARTAO[0]) / 2, y - CARTAO[1] / 2, (LARGURA + 110, meio + 330))

    def _links(self, imagem, cena, t, na_frente):
        """As fichas saem de trás da cabeça na palavra de cada uma e, quando a pessoa diz onde estão, caem na folha."""
        itens, sai = cena['itens'], self._sai_de_cena(cena, t)
        na_mao, colunas, y_folha, na_folha = lugares_dos_links(len(itens))
        quadro = PALCOS['links']
        topo = entre(ALTURA + 60, 1275, chega((t - cena['inicio'] - .12) / .6)) + 760 * sai
        if na_frente and topo < ALTURA + 20:
            peca = folha_dos_links(len(itens))
            imagem.paste(peca.convert('RGB'), (-SOBRA, round(topo) - SOBRA), peca.getchannel('A'))
            titulo_da_folha(imagem, cena, t, topo)
        for n, (item, x_final) in enumerate(zip(itens, colunas, strict=True)):
            chegou = chega((t - item['em']) / .6)
            cai = suave((t - max(cena['lugar_em'], item['em'] + .55) - .09 * n) / .56)
            if chegou < .02 or (cai > .02) != na_frente:
                continue
            lado = 0 if len(itens) == 1 else (n / (len(itens) - 1) - .5) * 2
            # Uma ficha só fica bem em cima da cabeça: mais alta, para o nome não sumir atrás dela.
            alto = quadro['alto'] - SAI - FICHA[1] * na_mao / 2 + (26 if len(itens) > 1 else -22)
            x = entre(LARGURA / 2 + lado * 40, x_final, chegou) + (lado or 1) * 170 * pulo(cai)
            y = entre(entre(quadro['alto'] + 260, alto, chegou) + 5 * math.sin(t * 1.6 + n), topo + y_folha, cai)
            por(imagem, ficha(item['texto'], n), x, y, entre(entre(.5, na_mao, chegou), na_folha, cai) * (1 - .45 * pulo(cai)),
                entre(-lado * 7 * chegou, 0, cai), min(1., chegou * 2))

    def _cartao(self, imagem, cena, t, y):
        chegou, sai = chega((t - cena['inicio'] - .06) / .5), self._sai_de_cena(cena, t, .34)
        if chegou < .02 or sai > .99:
            return
        passo = cena['passos'][0]
        bate = pulo((t - passo['em'] + .04) / .32)
        vem = {'acima': 240, 'peito': 200, 'palco': 260}[cena['jeito']]
        por(imagem, cartao_do_numero(cena, t), LARGURA / 2, y + vem * (1 - chegou) + vem * sai, entre(.6, 1, chegou) * (1 - .3 * sai) * (1 + .05 * bate),
            opaca=min(1., chegou * 1.6) * (1 - sai))

    def _na_tela_cheia(self, imagem, camera, mascara, t, q):
        """A imagem inteira, com o número ou a régua atrás da pessoa."""
        cena, etiqueta = self.cenas[0], None
        if cena['jeito'] == 'regua':
            com_regua = imagem.copy()
            onde = lambda x, y: self.camera.ponto(q, x, y) if self.camera else ((x, y), 1.)  # noqa: E731
            etiqueta = regua(com_regua, cena, t, onde, cena['regua']['lado'])
            some = self._sai_de_cena(cena, t, .3)
            imagem = Image.blend(com_regua, imagem, some) if some else com_regua
        else:
            self._cartao(imagem, cena, t, cena['y'])
        if mascara and cena['jeito'] != 'peito':
            imagem.paste(camera, (0, 0), mascara.resize((LARGURA, ALTURA), Image.BICUBIC))
        if etiqueta:
            peca, x, y, escala, opaca = etiqueta
            por(imagem, peca, x, y, escala, opaca=opaca * (1 - some))
        return imagem

    def desenhar(self, t, q, camera, mascara):
        if not self.palco:
            return self._na_tela_cheia(camera.copy(), camera, mascara, t, q)
        onde = self._quadro(t, q)
        if onde['virada'] < .001:
            return camera.copy()
        imagem = self.fundo.copy()
        # A cena que está saindo e a que está entrando dividem o palco por um instante.
        agora = [c for c in self.cenas if c['inicio'] <= t <= c['fim'] + .001]
        for cena in agora:
            if cena['tipo'] == 'like':
                self._like(imagem, cena, t)
            elif cena['tipo'] == 'links':
                self._links(imagem, cena, t, na_frente=False)
            else:
                altura = tamanho_do_cartao(cena)[1]
                self._cartao(imagem, cena, t, max(90 + altura / 2, PALCOS['numero']['alto'] - SAI + _encosta(cena) - altura / 2))
        self._por_pessoa(imagem, camera, mascara, onde)
        for cena in agora:
            if cena['tipo'] == 'links':
                self._links(imagem, cena, t, na_frente=True)
        return imagem

    def _depressa(self, t):
        """Quanto a cena está se mexendo neste instante: 0 parada, 1 depressa, 2 com as fichas caindo."""
        passa = lambda a, dura: a - .02 <= t <= a + dura  # noqa: E731
        for cena in self.cenas:
            if cena['tipo'] == 'links' and any(passa(max(cena['lugar_em'], i['em'] + .55) + .09 * n, .56) for n, i in enumerate(cena['itens'])):
                return 2
        for cena in self.cenas:
            if passa(cena['inicio'], .62) or (not self.fica and passa(cena['fim'] - VIRA, VIRA)):
                return 1
            if cena['tipo'] == 'like' and any(passa(em - .5, .5) or passa(em + .45, .5) for em, *_ in cliques(cena)):
                return 1
            if cena['tipo'] == 'links' and any(passa(i['em'], .34) for i in cena['itens']):
                return 1
        return 0

    def quadro(self, q, camera):
        """O quadro ``q`` do vídeo com a cena, em bytes RGB."""
        t, mascara = float(q / self.taxa), self.dela.mascara(q) if self.dela else None
        depressa = self._depressa(t)
        vezes = RASTRO[self.taxa > 45][depressa - 1] if depressa else 1
        partes = [self.desenhar(t + k * .55 / float(self.taxa) / vezes, q, camera, mascara) for k in range(vezes)]
        if vezes == 1:
            return partes[0].tobytes()
        soma = np.zeros((ALTURA, LARGURA, 3), np.uint16)
        for parte in partes:
            soma += np.asarray(parte)
        return (soma // vezes).astype(np.uint8).tobytes()


# ------------------------------------------------------------------------------------------------------------- o vídeo

_COR = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']


def _abrir(comando, **canais):
    return subprocess.Popen(comando, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), **canais)


def _gravar_janela(video, desenho, a, b, taxa, destino, execucao, avisar, juntos):
    """Desenha os quadros de ``a`` até antes de ``b``, vários ao mesmo tempo, e grava na ordem."""
    tamanho = LARGURA * ALTURA * 3
    leitor = _abrir(['ffmpeg', '-v', 'error', *_entrar(a, taxa), '-i', str(video), '-an', '-frames:v', str(b - a), '-f', 'rawvideo', '-pix_fmt',
                     'rgb24', '-'], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    escritor = _abrir(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{LARGURA}x{ALTURA}', '-r', str(taxa), '-i', '-',
                       '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '10',
                       *_COR, str(destino)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    try:
        ultimo, fila = None, deque()
        with ThreadPoolExecutor(juntos) as pintores:
            for q in range(a, b):
                execucao.verificar()
                lido = leitor.stdout.read(tamanho)
                if len(lido) == tamanho:
                    ultimo = Image.frombuffer('RGB', (LARGURA, ALTURA), lido, 'raw', 'RGB', 0, 1)
                if ultimo is None:
                    raise ErroFFmpeg(tr('livre.cenas_falhou'), 'sem quadros')
                fila.append(pintores.submit(desenho.quadro, q, ultimo))
                while len(fila) > 2 * juntos or (q == b - 1 and fila):
                    escritor.stdin.write(fila.popleft().result())
                    avisar((q + 1 - a - len(fila)) / (b - a))
        escritor.stdin.close()
        if escritor.wait(timeout=60):
            raise ErroFFmpeg(tr('livre.cenas_falhou'), f'código {escritor.returncode}')
    finally:
        for processo in (leitor, escritor):
            encerrar_arvore(processo)
            for canal in (processo.stdin, processo.stdout):
                if canal:
                    try:
                        canal.close()
                    except OSError:
                        pass
            processo.wait()


def _encaixar_no_video(video, pedacos, taxa, destino, execucao):
    """O vídeo inteiro com os pedaços redesenhados no lugar deles; o som é o mesmo."""
    filtros, atual = [], '[0:v]'
    for n, (a, _) in enumerate(pedacos, 1):
        filtros.append(f'[{n}:v]setpts=(N+{a})/{taxa}/TB[c{n}];{atual}[c{n}]overlay=eof_action=pass:repeatlast=0:format=yuv420[v{n}]')
        atual = f'[v{n}]'
    comando = ['ffmpeg', '-v', 'error', '-y', '-i', str(video), *(p for _, arquivo in pedacos for p in ('-i', str(arquivo))), '-filter_complex',
               ';'.join(filtros), '-map', atual, '-map', '0:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', *_COR,
               '-c:a', 'copy', '-movflags', '+faststart', str(destino)]
    resultado = executar_comando(comando, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if resultado.returncode:
        raise ErroFFmpeg(tr('livre.cenas_falhou'), resultado.stderr)


def _capa_do_video(video, duracao, executar):
    """O melhor de cinco quadros espalhados: o rosto mais de frente."""
    from core import rostos
    melhor = None
    for parte in (.12, .3, .48, .66, .84):
        lido = executar(['ffmpeg', '-v', 'error', '-ss', f'{duracao * parte:.3f}', '-i', str(video), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt',
                         'rgb24', '-']).stdout
        if len(lido) != LARGURA * ALTURA * 3:
            continue
        quadro = np.frombuffer(lido, np.uint8).reshape(ALTURA, LARGURA, 3)
        try:
            vistos = rostos.detectar(quadro[:, :, ::-1])
        except Exception:  # noqa: BLE001 - sem o detector, a capa é o meio da imagem
            vistos = []
        rosto = max(vistos, key=lambda r: r['h'], default=None)
        nota = rosto['nota'] if rosto else 0
        if melhor is None or nota > melhor[0]:
            melhor = nota, quadro, rosto and (rosto['cx'] * LARGURA, (rosto['y'] + rosto['h'] / 2) * ALTURA, rosto['h'] * ALTURA)
    return _capa(Image.fromarray(melhor[1]), melhor[2]) if melhor else None


def colocar(video, destino, cenas, duracao, pasta, config, execucao, emendas=(), avisar=lambda feitas, parte: None):
    """Grava em ``destino`` o ``video`` (1080 x 1920) com as cenas e devolve a lista delas, com o jeito e o lugar da legenda de cada uma.

    ``avisar``: chamada com quantas cenas já estão prontas e quanto (0 a 1) do trabalho todo já foi."""
    executar = lambda comando: executar_comando(comando, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE)  # noqa: E731
    fonte = pessoa.fonte_do_corte(pasta, video, {'largura': LARGURA, 'altura': ALTURA, 'config': config}, config, None, [(0., duracao, 1.)])
    taxa, total = fonte.taxa, math.ceil(duracao * fonte.taxa)
    cenas = [dict(cena) for cena in cenas]
    blocos = sorted({n for c in cenas for n in pessoa.blocos_do_trecho(fonte, c['inicio'], min(duracao, c['fim'] + MESMO_PALCO))})
    feitos = {}

    def da_pessoa(bloco, parte):
        execucao.verificar()
        feitos[bloco] = parte
        avisar(0, PARTE_DA_PESSOA * sum(feitos.values()) / len(blocos))
    dela = None
    try:
        pessoa.preparar(fonte, blocos, avisar=da_pessoa)
        dela = Pessoa(fonte, taxa, emendas)
    except Exception as erro:  # noqa: BLE001 - sem o recorte, a cena sai na frente da imagem
        execucao.verificar()
        registro.aviso('pipeline', f'[Modo Livre] Cenas sem o recorte da pessoa: {erro}')
    juntos = max(1, min(8, (os.cpu_count() or 2) // 3))

    def quadros(inicio, fim):
        return math.ceil(inicio * taxa), min(total, math.ceil(fim * taxa))
    cameras = {}
    for cena in cenas:
        a, b = quadros(cena['inicio'], min(duracao, cena['fim']))
        palavra = min(max(a, round((cena['passos'][0]['em'] if 'passos' in cena else cena['inicio']) * taxa)), b - 1)
        visto = dela.medir(a, b) if dela else None
        if cena['tipo'] == 'medida':
            # A régua só existe enquanto a gravação está no mesmo lugar: quem aparece depois não conta para ela.
            camera = Camera(video, taxa, a, b, palavra, dela, executar, juntos)
            da_para_ler = not camera.corte or float(camera.corte / taxa) >= cena['passos'][0]['em'] + TEMPO_DE_LER
            ate_o_corte = dela.medir(a, camera.corte) if visto and camera.corte and da_para_ler else visto
            escolha = escolher(cena, dela, ate_o_corte, palavra, da_para_ler)
            if escolha['jeito'] == 'regua':
                cameras[cena['inicio']] = camera
                if camera.corte:
                    cena.update(fim=round(float(camera.corte / taxa), 3), corta=True)
                cena.update(escolha)
                continue
        cena.update(escolher(cena, dela, visto, palavra, com_regua=False))
    capa = _capa_do_video(video, duracao, executar) if any(c['tipo'] == 'like' for c in cenas) else None
    grupos, pedacos, prontas = _juntar_palcos(cenas, duracao), [], 0
    for n, grupo in enumerate(grupos):
        execucao.verificar()
        a, b = quadros(grupo[0]['inicio'], grupo[-1]['fim'])
        visto = dela.medir(a, b) if dela else None
        primeiro = Image.frombytes('RGB', (LARGURA, ALTURA), executar(
            ['ffmpeg', '-v', 'error', *_entrar(a, taxa), '-i', str(video), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']).stdout)
        desenho = Desenho(grupo, visto, dela if visto else None, taxa, a, primeiro, capa, duracao, cameras.get(grupo[0]['inicio']))
        arquivo = Path(pasta) / f'cena_{n}.mp4'

        def do_grupo(parte, antes=prontas, quantas=len(grupo)):   # noqa: B008
            feito = antes + parte * quantas
            avisar(int(feito), PARTE_DA_PESSOA + (.95 - PARTE_DA_PESSOA) * feito / len(cenas))
        _gravar_janela(video, desenho, a, b, taxa, arquivo, execucao, do_grupo, juntos)
        pedacos.append((a, arquivo))
        prontas += len(grupo)
    _encaixar_no_video(video, pedacos, taxa, destino, execucao)
    for _, arquivo in pedacos:
        arquivo.unlink(missing_ok=True)
    avisar(len(cenas), 1.)
    return cenas
