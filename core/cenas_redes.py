"""A cena das redes no Modo Livre: onde seguir a pessoa, quando ela pede ("me segue na Twitch", "me segue nas redes").

Três modelos: as faixas, uma para cada rede; a pilha, com as mesmas faixas chegando uma por uma, três na tela; e os logos num cartão, com um
nome só. A faixa é o logo da rede, a cor dela e o nome da pessoa lá. Os logos ficam na forma e nas cores das próprias marcas, e só aparecem para
levar ao canal da pessoa. O que é dito e quando está em core/redes.py. ``sai`` (0 a 1): a cena indo embora.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.cenas_pecas import (BASE_DIR, ESCURO, LARGURA, SOBRA, _de_uma_cor, _que_caiba, chega, com_sombra, entre, folha, icone, por, preso, pulo, redondo,
                              suave)

BLOCOS = ('faixas', 'pilha', 'logos')
#: Os que têm a faixa da própria pessoa, com a foto de perfil ou o rosto dela.
COM_ROSTO = ('faixas', 'pilha')
FONTE = BASE_DIR / 'assets' / 'fonts' / 'Orbitron' / 'Orbitron-SemiBold.ttf'
PRETO, BRANCO = (6, 5, 10), (255, 255, 255)
#: A cor do nome em cada rede, clara o bastante para se ler no preto, e as duas da borda, de cima para baixo. ``None``: a faixa da pessoa.
CORES = {'twitch': ((176, 112, 255), (169, 112, 255), (100, 65, 165)), 'youtube': ((255, 46, 66), (255, 70, 90), (190, 0, 30)),
         'kick': ((83, 252, 24), (120, 255, 70), (40, 150, 10)), 'instagram': ((255, 84, 186), (131, 58, 180), (252, 140, 60)),
         'tiktok': (BRANCO, (37, 244, 238), (254, 44, 85)), 'facebook': ((92, 156, 255), (80, 150, 255), (8, 80, 200)), None: (BRANCO, BRANCO, (150, 152, 170))}
#: Os logos que mudam sobre o cartão branco.
_NO_CLARO = {'kick': 'kick_claro', 'tiktok': 'tiktok_claro'}
#: A faixa grande, a das duas colunas e a da pessoa: o alto delas e o vão entre uma e outra (px).
_ALTA, _MENOR, _DA_PESSOA, _VAO = 128, 108, 124, 18
_COLUNA, _MAIOR = 494, 900
#: Até quantas ficam uma embaixo da outra; mais do que isto, elas vão em duas colunas.
_UMA_COLUNA = 3
#: Quantas a pilha mostra, e o ritmo dela (s): o normal e o mais depressa que ainda dá para ler.
NA_PILHA, _RITMO, _DEPRESSA = 3, .55, .3
_CARTAO = (960, 266)


@lru_cache(None)
def _letra(tamanho):
    return ImageFont.truetype(str(FONTE), tamanho)


def tempos(cena, modelo):
    """(quando a faixa da pessoa chega, ou None; quando chega cada rede). Uma rede dita chega na palavra dela; "todas", uma atrás da outra."""
    if not cena['todas']:
        return None, [item['em'] for item in cena['itens']]
    quantas = len(cena['itens'])
    passo = {'faixas': .12, 'logos': .09, 'pilha': max(.16, min(_RITMO, (cena['fim'] - cena['em'] - 1.3) / quantas))}[modelo]
    primeira = 0 if modelo == 'logos' else 1
    return None if modelo == 'logos' else cena['em'], [cena['em'] + passo * (k + primeira) for k in range(quantas)]


def cabe_na_pilha(cena):
    """Dá tempo de ler as faixas uma por uma?"""
    return not cena['todas'] or cena['fim'] - cena['em'] >= 1.3 + _DEPRESSA * len(cena['itens'])


# --------------------------------------------------------------------------------------------------------------- as faixas

def _largura(textos, alto):
    """A largura em que o maior dos nomes cabe sem sobra."""
    return min(_MAIOR, max(round(alto * 3.6), *(2 * round((alto * 1.42 + _letra(round(alto * .46)).getlength(texto)) / 2) for texto in textos)))


@lru_cache(32)
def _faixa(rede, texto, largura, alto):
    """A pílula preta com o logo e o nome na cor da rede."""
    cor, em_cima, embaixo = CORES[rede]
    borda, y = max(3, round(alto * .036)), np.linspace(0, 1, alto)[:, None, None]
    degrade = np.repeat(np.array(em_cima, float) * (1 - y) + np.array(embaixo, float) * y, largura, 1)
    imagem = Image.fromarray(degrade.astype('uint8')).convert('RGBA')
    imagem.putalpha(redondo(largura, alto, alto // 2))
    imagem.alpha_composite(_de_uma_cor(redondo(largura - 2 * borda, alto - 2 * borda, alto // 2 - borda), PRETO), (borda, borda))
    lado, x = _logo(alto, rede)
    vao, tamanho = round(alto * .16), round(alto * .46)
    while tamanho > 14 and _letra(tamanho).getlength(texto) > largura - x - lado - vao - alto * .3:
        tamanho -= 1
    if rede:
        imagem.alpha_composite(icone(f'redes/{rede}', lado), (x, (alto - lado) // 2))
    ImageDraw.Draw(imagem).text((x + lado + vao, alto / 2), texto, font=_letra(tamanho), fill=cor, anchor='lm')
    return com_sombra(imagem, 44, 10, 14, .45)


def _logo(alto, rede):
    """(o lado do logo, onde ele começa) na faixa; a foto da pessoa é maior e encosta mais na ponta."""
    return (round(alto * .6), round(alto * .32)) if rede else (round(alto * .74), round(alto * .16))


def _da_pessoa(cena, rosto, alto, largura):
    """A faixa com o nome da pessoa e a foto dela."""
    peca = _faixa(None, cena['apelido'], largura, alto)
    lado, x = _logo(alto, None)
    if rosto:
        peca = peca.copy()
        por(peca, rosto, 44 + x + lado / 2, peca.height / 2, lado / rosto.width)
    return peca


def _grade(cena):
    """(o alto do bloco, o alto da faixa da pessoa com o vão, [(meio, altura desde o topo, largura, alto)] de cada rede)."""
    quantas, textos = len(cena['itens']), [item['texto'] for item in cena['itens']]
    antes = _DA_PESSOA + _VAO if cena['todas'] else 0
    if quantas <= _UMA_COLUNA:
        largura, passo = _largura(textos, _ALTA), _ALTA + _VAO
        lugares = [(LARGURA / 2, antes + _ALTA / 2 + n * passo, largura, _ALTA) for n in range(quantas)]
        return antes + quantas * passo - _VAO, antes, lugares
    passo, lados = _MENOR + _VAO, (_COLUNA + _VAO) / 2
    lugares = []
    for n in range(quantas):
        linha, coluna = divmod(n, 2)
        sozinha = n == quantas - 1 and coluna == 0
        lugares.append((LARGURA / 2 if sozinha else LARGURA / 2 + (lados if coluna else -lados), antes + _MENOR / 2 + linha * passo, _COLUNA, _MENOR))
    return antes + -(-quantas // 2) * passo - _VAO, antes, lugares


def faixas(imagem, cena, t, y, rosto, sai):
    """Uma faixa para cada rede, entrando pelos dois lados; com todas, a da pessoa em cima. ``y``: o meio do bloco."""
    if sai > .99:
        return
    da_pessoa, quando = tempos(cena, 'faixas')
    altura, _, lugares = _grade(cena)
    topo = y - altura / 2
    if da_pessoa is not None:
        chegou = chega((t - da_pessoa + .05) / .5)
        por(imagem, _da_pessoa(cena, rosto, _DA_PESSOA, _largura([cena['apelido']], _DA_PESSOA)), LARGURA / 2, topo + _DA_PESSOA / 2 + 90 * (1 - chegou),
            entre(.7, 1, chegou) * (1 - .25 * sai), opaca=min(1., chegou * 1.6) * (1 - sai))
    for n, (item, em, (x, desce, largura, alto)) in enumerate(zip(cena['itens'], quando, lugares, strict=True)):
        chegou, lado = chega((t - em + .05) / .5), 1 if n % 2 else -1
        if chegou < .02:
            continue
        por(imagem, _faixa(item['rede'], item['texto'], largura, alto), x + lado * 760 * (1 - chegou) + lado * 820 * suave(sai * 1.2 - .05 * n), topo + desce,
            1 + .05 * pulo((t - em) / .35), opaca=min(1., chegou * 1.6))


def pilha(imagem, cena, t, y, rosto, sai):
    """As faixas chegando uma por uma: a nova entra em cima e empurra as outras, três na tela. ``y``: o meio do bloco."""
    da_pessoa, quando = tempos(cena, 'pilha')
    largura, passo = _largura([item['texto'] for item in cena['itens']] + [cena['apelido']] * cena['todas'], _ALTA), _ALTA + _VAO
    lista = [(em, item) for em, item in zip(quando, cena['itens'], strict=True)]
    if da_pessoa is not None:
        lista.insert(0, (da_pessoa, None))
    topo = y - altura_do_bloco(cena, 'pilha') / 2 + _ALTA / 2
    for n, (em, item) in enumerate(lista):
        chegou = chega((t - em + .05) / .5)
        degrau = sum(chega((t - outra + .05) / .5) for outra, _ in lista[n + 1:])
        fica = 1 - preso((degrau - NA_PILHA + 1) * 1.6)
        if chegou < .02 or fica <= .01 or sai > .99:
            continue
        peca = _faixa(item['rede'], item['texto'], largura, _ALTA) if item else _da_pessoa(cena, rosto, _ALTA, largura)
        por(imagem, peca, LARGURA / 2, topo + degrau * passo - 90 * (1 - chegou) + 90 * suave(sai), (1 - .05 * degrau) * entre(.88, 1, chegou),
            opaca=min(1., chegou * 1.5) * (1 - .1 * degrau) * fica * (1 - sai))


# ---------------------------------------------------------------------------------------------------------------- os logos

def logos(imagem, cena, t, y, rosto, sai):
    """Todos os logos num cartão, com um nome só embaixo. ``y``: o meio do bloco."""
    quando = tempos(cena, 'logos')[1]
    chegou = chega((t - min(quando) + .05) / .5)
    if chegou < .02 or sai > .99:
        return
    (largura, alto), quantos = _CARTAO, len(quando)
    peca = folha(largura, alto, 60).copy()
    passo = min(190, (largura - 90) / quantos)
    for n, (item, em) in enumerate(zip(cena['itens'], quando, strict=True)):
        veio, salta = chega((t - em) / .4), pulo((t - em) / .4)
        por(peca, icone(f"redes/{_NO_CLARO.get(item['rede'], item['rede'])}", 104), SOBRA + largura / 2 + (n - (quantos - 1) / 2) * passo, SOBRA + 88,
            entre(.4, 1, veio) * (1 + .15 * salta), opaca=min(1., veio * 1.5))
    ImageDraw.Draw(peca).text((SOBRA + largura / 2, SOBRA + 202), cena['apelido'], font=_que_caiba(cena['apelido'], 66, largura - 120), fill=ESCURO, anchor='mm')
    por(imagem, peca, LARGURA / 2, y + 140 * (1 - chegou) + 140 * suave(sai), entre(.85, 1, chegou), opaca=min(1., chegou * 1.6) * (1 - sai))


# ----------------------------------------------------------------------------------------------------------------- o bloco

def altura_do_bloco(cena, modelo):
    if modelo == 'logos':
        return _CARTAO[1]
    if modelo == 'pilha':
        return (_ALTA + _VAO) * min(NA_PILHA, len(cena['itens']) + cena['todas']) - _VAO
    return _grade(cena)[0]


def momentos(cena, forma):
    """[(instante, quanto dura)] dos movimentos rápidos desta cena, para o desenho deles ser mais fino."""
    if forma not in BLOCOS:
        return []
    da_pessoa, quando = tempos(cena, forma)
    return [(em - .05, .34) for em in ([da_pessoa] if da_pessoa is not None else []) + quando]
