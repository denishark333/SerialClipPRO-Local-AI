"""A cabeça sem a cadeira: o segundo olhar do recorte da pessoa (core/pessoa.py), com o PP-HumanSeg (Apache 2.0) no onnxruntime.

O recorte do corpo leva junto a cadeira que aparece atrás da cabeça, e o texto some atrás dela. Aqui outro modelo olha cada
rosto bem de perto, onde ele separa bem a pessoa do encosto, e o resultado entra no lugar do recorte do corpo em volta da
cabeça. O resto segue como estava, com o tronco completado onde faltar. Medido em vídeos reais: visto de longe, ele também
leva a cadeira.
"""
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
import os
import threading

import numpy as np
from PIL import Image, ImageFilter

from core.config import BASE_DIR

MODELO = BASE_DIR / 'assets' / 'modelos' / 'pphumanseg' / 'human_segmentation_pphumanseg_2023mar.onnx'
#: Lado da imagem que o modelo recebe, em pontos (fixo nele).
LADO = 192
#: Quanto o modelo vê em volta do meio do rosto, em alturas dele: ((acima, abaixo, de cada lado), peso na média).
DE_PERTO = (((1.0, .7, .85), 1.3), ((1.15, .9, 1.0), 1.0), ((1.3, 1.1, 1.1), .7))
#: Um olhar aberto, só do queixo para baixo: completa o tronco que o recorte do corpo perde (uma camisa preta no escuro). Só vale
#: quando a pessoa vai até a parte de baixo da imagem; sem isso ele inventa um corpo onde a webcam acaba.
TRONCO, QUEIXO = (1.8, 3.2, 3.0), (.3, .6)
#: Fora dessa janela, cada ponto do corpo é da pessoa ou da cadeira, conforme a cor leva mais fácil a uma ou à outra: quanto custa
#: andar um passo e quanto pesa a cor mudar nele, numa imagem ``MENOR`` vezes menor.
ANDAR, MUDAR, MENOR = .02, 1.0, 4
#: Na dúvida, é cadeira: quanto o caminho até a pessoa precisa ser mais curto.
DUVIDA = .1
#: O que a janela de perto diz com certeza: quanto ela vale ali, e até quanto de pessoa ainda é cadeira.
CERTEZA = (.2, .12)
#: O detector olha um quadro a cada tantos vistos; entre eles o rosto anda em linha reta, com a média de ``SUAVE`` vistos.
CADA, SUAVE = 6, 5
#: Altura mínima do rosto (fração do lado menor) e quantos rostos, dos maiores, ganham este olhar.
MENOR_ROSTO, MAIS_ROSTOS = .09, 3
#: Uma mudança destas no brilho médio, de um quadro visto para outro, é troca de câmera: o rosto de antes não vale depois.
TROCA = 28
#: A faixa de opacidade que vira de 0 a 1.
BORDA = (.35, .7)

#: O caminho de um rosto: ``de`` e ``ate`` (quadros vistos, sem o último) e, em cada um, (meio x, meio y, altura) em pontos.
Caminho = namedtuple('Caminho', 'de ate pontos')


class Modelo:
    """A sessão do modelo, aberta no primeiro uso, como a do corpo."""

    def __init__(self):
        self.sessao, self.trava = None, threading.Lock()

    def abrir(self):
        with self.trava:   # dois blocos ao mesmo tempo usam a mesma sessão
            if self.sessao is None:
                import onnxruntime
                opcoes = onnxruntime.SessionOptions()
                opcoes.log_severity_level = 3
                opcoes.intra_op_num_threads = 1   # os quadros é que andam lado a lado
                self.sessao = onnxruntime.InferenceSession(str(MODELO), opcoes, providers=['CPUExecutionProvider'])
        return self.sessao

    def __call__(self, imagem):
        """Quanto de cada ponto é da pessoa (0 a 1), para uma imagem RGB de ``LADO`` x ``LADO`` (uint8)."""
        sessao = self.abrir()
        entrada = (imagem.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        return sessao.run(None, {sessao.get_inputs()[0].name: entrada})[0][0, 1]


# --------------------------------------------------------------------------------------- onde está o rosto

def _planos(brilho):
    """Os quadros vistos separados pelas trocas de câmera: [(primeiro, último sem ele)]."""
    pequeno = brilho[:, ::4, ::4].astype(np.float32)
    trocas = [k + 1 for k in range(len(pequeno) - 1) if np.abs(pequeno[k + 1] - pequeno[k]).mean() > TROCA]
    return list(zip([0, *trocas], [*trocas, len(pequeno)], strict=True))


def seguir(quadros, numeros=None, detectar=None):
    """O ``Caminho`` de cada rosto grande nos quadros vistos. ``numeros``: o número de cada visto no vídeo, para blocos vizinhos
    olharem os mesmos quadros."""
    numeros = range(len(quadros)) if numeros is None else numeros
    grade = [n // (CADA * max(1, numeros[1] - numeros[0])) for n in numeros] if len(quadros) > 1 else [0]
    if detectar is None:
        from core.rostos import detectar
    altura, largura = quadros.shape[1:3]
    caminhos = []
    for de, ate in _planos(quadros[:, :, :, 1]):
        olhados = [k for k in range(de, ate) if k == de or grade[k] != grade[k - 1]]
        trilhas = []
        for k in olhados:
            livres = list(trilhas)
            for r in sorted(detectar(quadros[k][:, :, ::-1]), key=lambda r: -r['h']):
                alto = r['h'] * altura
                if alto < MENOR_ROSTO * min(altura, largura):
                    break
                ponto = r['cx'] * largura, (r['y'] + r['h'] / 2) * altura, alto
                dele = min(livres, key=lambda t: np.hypot(t[-1][1][0] - ponto[0], t[-1][1][1] - ponto[1]), default=None)
                if dele and np.hypot(dele[-1][1][0] - ponto[0], dele[-1][1][1] - ponto[1]) < .9 * max(alto, dele[-1][1][2]):
                    livres.remove(dele)
                    dele.append((k, ponto))
                else:
                    trilhas.append([(k, ponto)])
        # Um rosto visto uma vez só, entre várias olhadas, costuma ser engano do detector.
        firmes = [t for t in trilhas if len(t) > 1 or len(olhados) < 3]
        for trilha in sorted(firmes, key=lambda t: -np.median([p[2] for _, p in t]))[:MAIS_ROSTOS]:
            quando, pontos = [k for k, _ in trilha], np.array([p for _, p in trilha])
            reto = np.stack([np.interp(np.arange(de, ate), quando, pontos[:, i]) for i in range(3)], 1)
            janela = np.hanning(2 * SUAVE + 1)
            janela /= janela.sum()
            caminhos.append(Caminho(de, ate, np.stack(
                [np.convolve(np.pad(reto[:, i], SUAVE, 'edge'), janela, 'valid') for i in range(3)], 1)))
    return caminhos


# ------------------------------------------------------------------------------------------- contas de imagem

def _caixa(a, r):
    """A média em volta de cada ponto (``r`` de cada lado), nos dois últimos eixos. Soma fatias inteiras em vez de acumular: o
    processador faz várias contas de uma vez."""
    for eixo in (-2, -1):
        a = np.moveaxis(a, eixo, 0)
        n, soma = len(a), a.copy()
        for longe in range(1, min(r, len(a) - 1) + 1):
            soma[longe:] += a[:-longe]
            soma[:-longe] += a[longe:]
        quantos = np.minimum(n, np.arange(n) + r + 1) - np.maximum(0, np.arange(n) - r)
        soma /= quantos.astype(soma.dtype).reshape(-1, *[1] * (a.ndim - 1))
        a = np.moveaxis(soma, 0, eixo)
    return a


def _encostar(quadro, mascara, r=3, eps=.0009):
    """Leva a borda da máscara até a borda que existe na imagem (filtro guiado pela cor). A conta é feita na metade do tamanho e
    só o resultado dela volta ao tamanho do quadro: bem mais rápido, e nos vídeos medidos a borda sai igual."""
    altura, largura = mascara.shape
    metade = max(8, largura // 2), max(8, altura // 2)
    pequeno = np.asarray(Image.fromarray(quadro).resize(metade, Image.BOX), np.float32).transpose(2, 0, 1) / 255
    p = np.asarray(Image.fromarray(mascara.astype(np.float32)).resize(metade, Image.BOX))
    meio = pequeno.mean((1, 2), keepdims=True)   # em volta da cor média, 32 bits bastam para a conta
    a, b, c = pequeno - meio
    ma, mb, mc, mp, aa, ab, ac, bb, bc, cc, pa, pb, pc = _caixa(
        np.stack([a, b, c, p, a * a, a * b, a * c, b * b, b * c, c * c, a * p, b * p, c * p]), r)
    aa, ab, ac = aa - ma * ma + eps, ab - ma * mb, ac - ma * mc
    bb, bc, cc = bb - mb * mb + eps, bc - mb * mc, cc - mc * mc + eps
    pa, pb, pc = pa - ma * mp, pb - mb * mp, pc - mc * mp
    # A inversa da matriz de cada ponto (3 x 3, simétrica), escrita por extenso: dez vezes mais rápido que o numpy.linalg.
    i_aa, i_ab, i_ac = bb * cc - bc * bc, ac * bc - ab * cc, ab * bc - ac * bb
    i_bb, i_bc, i_cc = aa * cc - ac * ac, ab * ac - aa * bc, aa * bb - ab * ab
    det = aa * i_aa + ab * i_ab + ac * i_ac
    ra, rb, rc = ((i_aa * pa + i_ab * pb + i_ac * pc) / det, (i_ab * pa + i_bb * pb + i_bc * pc) / det,
                  (i_ac * pa + i_bc * pb + i_cc * pc) / det)
    finais = np.ascontiguousarray(_caixa(np.stack([ra, rb, rc, mp - ra * ma - rb * mb - rc * mc]), r))
    ra, rb, rc, resto = (np.asarray(Image.fromarray(f).resize((largura, altura), Image.BILINEAR)) for f in finais)
    cor = quadro.astype(np.float32) / 255 - meio[:, 0, 0]
    return np.clip(ra * cor[..., 0] + rb * cor[..., 1] + rc * cor[..., 2] + resto, 0, 1)


def _distancia(livre, semente, lado, baixo):
    """Quanto custa chegar da ``semente`` a cada ponto andando só por onde está ``livre``, em todos os quadros ao mesmo tempo
    (quadro, altura, largura). ``lado`` e ``baixo``: o custo de cada passo para a direita e para baixo."""
    custo, muro = (np.where(onde, 0, np.inf).astype(np.float32) for onde in (semente, livre))
    # Varre a imagem nos quatro sentidos, uma linha ou coluna por vez, até nada mais mudar.
    for _ in range(12):
        antes = custo
        for eixo, passo in ((2, lado), (1, baixo)):
            linhas, muros, passos = (np.ascontiguousarray(np.moveaxis(a, eixo, 0)) for a in (custo, muro, passo))
            linhas = linhas.copy()
            for k in range(1, len(linhas)):
                np.minimum(linhas[k], linhas[k - 1] + passos[k - 1] + muros[k], out=linhas[k])
            for k in range(len(linhas) - 2, -1, -1):
                np.minimum(linhas[k], linhas[k + 1] + passos[k] + muros[k], out=linhas[k])
            custo = np.moveaxis(linhas, 0, eixo)
        if np.array_equal(antes, custo):
            break
    return custo


def _rampa(inicio, fim, tamanho, macio, borda):
    """1 de ``inicio`` a ``fim``, caindo a 0 em ``macio`` pontos para dentro; na beira da imagem não cai."""
    x = np.arange(tamanho, dtype=np.float32) + .5
    antes = np.ones(tamanho, np.float32) if inicio <= 0 else np.clip((x - inicio) / macio, 0, 1)
    depois = np.ones(tamanho, np.float32) if fim >= borda else np.clip((fim - x) / macio, 0, 1)
    return antes * depois


# ------------------------------------------------------------------------------------------------- o recorte

def _janela(ponto, medida, altura, largura):
    """(x0, x1, y0, y1) do que o modelo vê em volta do rosto, dentro da imagem."""
    (cx, cy, alto), (acima, abaixo, lado) = ponto, medida
    x0, y0 = int(max(0, min(largura - 8, cx - lado * alto))), int(max(0, min(altura - 8, cy - acima * alto)))
    return x0, int(max(x0 + 8, min(largura, cx + lado * alto))), y0, int(max(y0 + 8, min(altura, cy + abaixo * alto)))


def _olhar(quadro, ponto, medida, modelo):
    """A máscara do que o modelo vê numa janela, com a média da imagem e do espelho dela: (janela, máscara)."""
    x0, x1, y0, y1 = janela = _janela(ponto, medida, *quadro.shape[:2])
    imagem = np.asarray(Image.fromarray(quadro[y0:y1, x0:x1]).resize((LADO, LADO), Image.BILINEAR))
    media = (modelo(imagem) + modelo(imagem[:, ::-1])[:, ::-1]) / 2
    return janela, np.asarray(Image.fromarray(media).resize((x1 - x0, y1 - y0), Image.BILINEAR))


def _de_perto(quadro, ponto, modelo):
    """A média dos olhares de perto, do tamanho do quadro (0 fora deles)."""
    soma, pesos = np.zeros(quadro.shape[:2], np.float32), np.zeros(quadro.shape[:2], np.float32)
    for medida, peso in DE_PERTO:
        (x0, x1, y0, y1), mascara = _olhar(quadro, ponto, medida, modelo)
        soma[y0:y1, x0:x1] += peso * mascara
        pesos[y0:y1, x0:x1] += peso
    return soma / np.maximum(pesos, 1e-6)


def _tronco(quadro, ponto, modelo):
    """O corpo do queixo para baixo, pelo olhar aberto (0 no resto); tudo 0 se a pessoa não vai até embaixo da imagem."""
    altura, largura = quadro.shape[:2]
    corpo, (_, cy, alto) = np.zeros((altura, largura), np.float32), ponto
    if cy + TRONCO[1] * alto < altura:
        return corpo
    (x0, x1, y0, y1), mascara = _olhar(quadro, ponto, TRONCO, modelo)
    corpo[y0:y1, x0:x1] = mascara
    de = int(min(altura - 8, max(0, cy + QUEIXO[0] * alto)))
    baixo = np.clip((np.arange(de, altura) - cy - QUEIXO[0] * alto) / ((QUEIXO[1] - QUEIXO[0]) * alto), 0, 1)[:, None]
    corpo[:de] = 0
    corpo[de:] = _encostar(quadro[de:], corpo[de:]) * baixo
    return corpo


def _menor(mascara):
    altura, largura = mascara.shape
    return np.asarray(Image.fromarray(mascara.astype(np.float32)).resize((largura // MENOR, altura // MENOR), Image.BOX))


def _cabeca(quadro, perto, ponto):
    """A cabeça vista de perto, com a borda na borda da imagem, e quanto ela vale em cada ponto (0 fora da janela)."""
    altura, largura = perto.shape
    x0, x1, y0, y1 = _janela(ponto, DE_PERTO[-1][0], altura, largura)
    folga, macio, cabeca = 12, .2 * ponto[2], np.zeros_like(perto)
    r = slice(max(0, y0 - folga), y1 + folga), slice(max(0, x0 - folga), x1 + folga)
    cabeca[r] = np.clip((_encostar(quadro[r], perto[r]) - BORDA[0]) / (BORDA[1] - BORDA[0]), 0, 1)
    return cabeca, _rampa(x0, x1, largura, macio, largura) * _rampa(y0, y1, altura, macio, altura)[:, None]


def _da_pessoa(quadros, corpos, de_perto, pesos, outros):
    """Quanto de cada ponto do corpo é da pessoa, e não da cadeira (0 a 1), em cada quadro.

    Na janela de perto se sabe qual é qual: o que o recorte do corpo levou e o olhar de perto não quis é cadeira. Dali para
    fora, cada ponto fica com quem ele alcança com menos mudança de cor: o braço com o ombro, o encosto com o encosto."""
    altura, largura = corpos.shape[1:]
    corpo, perto, dentro = (np.stack([_menor(m) for m in mascaras]) for mascaras in (corpos, de_perto, pesos))
    cadeira = (dentro > CERTEZA[0]) & (corpo > .5) & (perto < CERTEZA[1])
    if not cadeira.any():
        return np.ones_like(corpos)
    pessoa = (dentro > CERTEZA[0]) & (perto > 1 - 2 * CERTEZA[1])
    y, x = np.mgrid[0:corpo.shape[1], 0:corpo.shape[2]] * MENOR
    for k, rostos in enumerate(outros):
        for ox, oy, alto in rostos:
            pessoa[k] |= np.hypot(x - ox, y - oy) < .4 * alto
    livre = (corpo > .25) | pessoa | cadeira
    cores = np.stack([np.asarray(Image.fromarray(q).resize(corpo.shape[:0:-1], Image.BOX), np.float32) for q in quadros]) / 255
    passos = [ANDAR + MUDAR * np.abs(np.diff(cores, axis=eixo)).sum(3) for eixo in (2, 1)]
    dela, do_encosto = (_distancia(livre, semente, *passos) for semente in (pessoa, cadeira))
    with np.errstate(invalid='ignore'):
        fica = np.where(np.isinf(do_encosto), 1, np.clip(.5 + (do_encosto - dela - DUVIDA) / .15, 0, 1))
    prontas = []
    for f, onde in zip(fica, livre, strict=True):
        # As migalhas (um ou dois pontos soltos no meio do encosto) saem.
        f = np.minimum(f, np.asarray(Image.fromarray((f * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))) / 255)
        # A beirada, onde o recorte do corpo já é fraco, segue o ponto ao lado: sem isso sobra o contorno da cadeira.
        dela_ali, ali = _caixa(np.stack([f * onde, onde.astype(f.dtype)]), 2)
        f = np.where(onde, f, np.where(ali > 0, dela_ali / np.maximum(ali, 1e-6), 1))
        prontas.append(np.asarray(Image.fromarray(f.astype(np.float32)).resize((largura, altura), Image.BILINEAR)))
    return np.stack(prontas)


def recortar(quadros, corpos, modelo, firmar, numeros=None, quais=None, detectar=None):
    """Os recortes do corpo (``corpos``) com cada cabeça refeita de perto.

    ``quadros``: os que mostram para onde o rosto vai; ``quais``: os índices, neles, dos que têm recorte (sem isso, todos);
    ``firmar``: tira as piscadas de uma sequência de máscaras (a de core/pessoa.py). Sem rosto à vista, o recorte do corpo fica
    como veio."""
    caminhos = seguir(quadros, numeros, detectar)
    if not caminhos:
        return corpos
    quais = np.arange(len(quadros)) if quais is None else np.asarray(quais)
    quadros, corpos = quadros[quais], corpos.copy()
    com_modelo = []
    for de, ate, pontos in caminhos:
        a, b = np.searchsorted(quais, (de, ate))
        if a >= b:
            continue
        pontos = pontos[quais[a:b] - de]
        # O rosto de um personagem ou de um pôster não é da pessoa: o recorte do corpo também precisa ver alguém ali.
        no_rosto = [corpos[a + i][slice(*_janela(p, (.3, .3, .3), *corpos.shape[1:])[2:]), slice(*_janela(p, (.3, .3, .3), *corpos.shape[1:])[:2])].mean()
                    for i, p in enumerate(pontos)]
        if np.median(no_rosto) > .5:
            com_modelo.append((a, b, pontos))
    if not com_modelo:
        return corpos
    modelo.abrir()
    with ThreadPoolExecutor(max(1, min(6, (os.cpu_count() or 2) // 3))) as fila:
        for a, b, pontos in com_modelo:
            outros = [[p[i - oa] for oa, ob, p in com_modelo if oa <= i < ob and p is not pontos] for i in range(a, b)]
            perto = firmar(np.stack(list(fila.map(lambda q, p: _de_perto(q, p, modelo), quadros[a:b], pontos))), quadros[a:b, :, :, 1])
            tronco = firmar(np.stack(list(fila.map(lambda q, p: _tronco(q, p, modelo), quadros[a:b], pontos))), quadros[a:b, :, :, 1])
            corpos[a:b] = np.maximum(corpos[a:b], np.clip((tronco - BORDA[0]) / (BORDA[1] - BORDA[0]), 0, 1))
            cabecas, pesos = (np.stack(m) for m in zip(*fila.map(_cabeca, quadros[a:b], perto, pontos), strict=True))
            fica = firmar(_da_pessoa(quadros[a:b], corpos[a:b], perto, pesos, outros), quadros[a:b, :, :, 1])
            corpos[a:b] = corpos[a:b] * fica * (1 - pesos) + cabecas * pesos
    return corpos
