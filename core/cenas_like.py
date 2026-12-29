"""Os modelos da cena de like do Modo Livre que ficam por cima do vídeo: a coluna, os avisos, a barra, o botão e as reações.

O cartão do vídeo e os objetos em volta estão em core/cenas_pecas.py. Aqui também cada parte só aparece na palavra que a pede, e nenhuma
marca de plataforma entra no desenho. ``sai`` (0 a 1): a cena indo embora.
"""
from functools import lru_cache
import math
import random

from PIL import Image, ImageDraw

from core.cenas_pecas import TEXTOS as BOTOES
from core.cenas_pecas import (AMARELO, CINZA, CLARO, ESCURO, LARGURA, SOBRA, _com_icone, _de_uma_cor, _pilula, _que_caiba, chega, com_sombra, entre,
                              folha, icone, letra, por, preso, pulo, redondo, seta, suave)

VERDE, BRANCO = (36, 178, 96), (255, 255, 255)
#: Os que formam um bloco, posto no peito, acima da cabeça ou no espaço que a imagem abre.
BLOCOS = ('avisos', 'barra', 'botao')
#: Os que mostram o rosto da pessoa numa bolinha.
COM_ROSTO = ('coluna', 'barra')
TEXTOS = {
    'pt': {'coluna': {'gostei': 'Curtiu', 'comentar': 'Comentou', 'compartilhar': 'Enviado', 'inscrever': 'Inscrito', 'seguir': 'Seguindo'},
           'avisos': {'gostei': 'Novo like no vídeo', 'comentar': 'Novo comentário', 'compartilhar': 'Vídeo compartilhado',
                      'inscrever': 'Nova inscrição no canal', 'seguir': 'Novo seguidor', 'sino': 'Sininho ativado'},
           'botao': {'gostei': 'Curtir', 'comentar': 'Comentar', 'compartilhar': 'Compartilhar', 'inscrever': 'Inscrever-se', 'seguir': 'Seguir',
                     'sino': 'Ativar sininho'},
           'agora': 'agora', 'ha': 'há {} s'},
    'en': {'coluna': {'gostei': 'Liked', 'comentar': 'Commented', 'compartilhar': 'Shared', 'inscrever': 'Subscribed', 'seguir': 'Following'},
           'avisos': {'gostei': 'New like on your video', 'comentar': 'New comment', 'compartilhar': 'Video shared',
                      'inscrever': 'New subscriber', 'seguir': 'New follower', 'sino': 'Notifications on'},
           'botao': {'gostei': 'Like', 'comentar': 'Comment', 'compartilhar': 'Share', 'inscrever': 'Subscribe', 'seguir': 'Follow',
                     'sino': 'Notifications'},
           'agora': 'now', 'ha': '{}s ago'}}


def pedidos(cena):
    """[(instante, pedido)] na ordem da fala. "sino": só quando ele é dito depois da inscrição."""
    todos = [(cena.get(nome), nome) for nome in ('gostei', 'comentar', 'compartilhar', 'inscrever')]
    if cena['sino'] is not None and cena['inscrever'] is not None and cena['sino'] > cena['inscrever'] + .3:
        todos.append((cena['sino'], 'sino'))
    return sorted((em, nome) for em, nome in todos if em is not None)


def _nome(cena, pedido):
    return 'seguir' if pedido == 'inscrever' and cena['seguir'] else pedido


def _icone_do(pedido):
    """O nome do ícone: a inscrição e o sininho dividem o sino."""
    return 'sino' if pedido == 'inscrever' else pedido


@lru_cache(None)
def _bola(lado, cor, com=False):
    bola = _de_uma_cor(redondo(lado, lado, lado // 2), cor)
    return com_sombra(bola, 40, 10, 14, .4) if com else bola


@lru_cache(None)
def certo(lado):
    """O sinal de feito."""
    imagem, u = _de_uma_cor(redondo(lado * 4, lado * 4, lado * 2), VERDE), lado / 25
    ImageDraw.Draw(imagem).line([(28 * u, 52 * u), (44 * u, 68 * u), (73 * u, 34 * u)], fill=BRANCO, width=round(11 * u), joint='curve')
    return imagem.resize((lado, lado), Image.LANCZOS)


def _toca(passou):
    """O giro do sino tocando."""
    return 22 * math.sin(passou * 26) * math.exp(-passou * 3.2)


# ------------------------------------------------------------------------------------------------------------- a coluna

_PASSO_COLUNA, _BOTAO_COLUNA = 224, 156


def altura_da_coluna(cena):
    return _PASSO_COLUNA * len([p for p in pedidos(cena) if p[1] != 'sino'])


@lru_cache(64)
def _escrito(texto):
    fonte = letra(30)
    imagem = Image.new('RGBA', (round(fonte.getlength(texto)) + 24, 56), (0, 0, 0, 0))
    ImageDraw.Draw(imagem).text((imagem.width / 2, 28), texto, font=fonte, fill=BRANCO, anchor='mm', stroke_width=4, stroke_fill=(10, 10, 16))
    return imagem


def coluna(imagem, cena, t, lugar, rosto, sai):
    """Botões redondos surgindo de um lado da tela, um para cada pedido. ``lugar``: {'x', 'y' (do primeiro), 'lado' (-1 ou 1)}."""
    textos, lista = TEXTOS[cena['idioma']]['coluna'], pedidos(cena)
    sino = next((em for em, nome in lista if nome == 'sino'), None)
    lista = [p for p in lista if p[1] != 'sino']
    for n, (em, nome) in enumerate(lista):
        chegou = chega((t - em + .05) / .5)
        if chegou < .02 or sai > .99:
            continue
        # O que acabou de ser pedido fica maior, até o próximo.
        foco = 1 - suave((t - lista[n + 1][0]) / .3) if n + 1 < len(lista) else 1.
        fora = lugar['lado'] * 230
        x, y = lugar['x'] + fora * (1 - chegou) + fora * suave(sai * 1.3 - .08 * n), lugar['y'] + n * _PASSO_COLUNA
        salta = pulo((t - em) / .42)
        escala = (1 + .08 * foco) * (1 + .16 * salta)
        por(imagem, _bola(_BOTAO_COLUNA, AMARELO if nome == 'gostei' else BRANCO, True), x, y, escala)
        if nome == 'inscrever' and rosto:
            por(imagem, rosto, x, y, escala * 136 / rosto.width)
        else:
            por(imagem, icone(nome, 104), x, y - 2, escala, 10 * salta)
        if nome == 'inscrever':
            tocou = sino is not None and t >= sino
            feito = chega((t - (sino if tocou else em + .28)) / .3)
            if tocou:
                por(imagem, _bola(76, BRANCO), x + 58, y + 50, entre(.7, 1, feito))
                por(imagem, icone('sino', 62), x + 58, y + 49, entre(.7, 1, feito), _toca(t - sino))
            else:
                por(imagem, certo(54), x + 56, y + 52, feito)
        por(imagem, _escrito(textos[_nome(cena, nome)]), x, y + 106, opaca=min(1., chegou * 1.4))


# -------------------------------------------------------------------------------------------------------------- os avisos

#: Quantos ficam na tela: quando chega mais um, o mais antigo sai.
AVISOS = 3
_AVISO, _PASSO_AVISO = (880, 134), 134


def avisos(imagem, cena, t, y, sai):
    """Avisos como os do celular: o mais novo chega em cima e empurra os outros para baixo. ``y``: o meio do bloco."""
    textos, lista = TEXTOS[cena['idioma']], pedidos(cena)
    topo = y - altura_do_bloco(cena, 'avisos') / 2 + _AVISO[1] / 2
    for n, (em, nome) in enumerate(lista):
        chegou = chega((t - em + .05) / .5)
        # Em que degrau da pilha ele está, contando os que chegaram depois.
        degrau = sum(chega((t - outro + .05) / .5) for outro, _ in lista[n + 1:])
        fica = 1 - preso((degrau - AVISOS + 1) * 1.6)
        if chegou < .02 or fica <= .01 or sai > .99:
            continue
        passou, texto = int(max(0., t - em)), textos['avisos'][_nome(cena, nome)]
        peca = _aviso(texto, _icone_do(nome), textos['ha'].format(passou) if passou else textos['agora'])
        por(imagem, peca, LARGURA / 2, topo + degrau * _PASSO_AVISO - 90 * (1 - chegou) + 90 * suave(sai),
            (1 - .05 * degrau) * entre(.88, 1, chegou) * (1 + .03 * pulo((t - em) / .3)), opaca=min(1., chegou * 1.5) * (1 - .07 * degrau) * fica * (1 - sai))


@lru_cache(64)
def _aviso(texto, nome, quando):
    peca = folha(*_AVISO, 46).copy()
    por(peca, icone(nome, 96), SOBRA + 84, SOBRA + 66)
    desenho = ImageDraw.Draw(peca)
    desenho.text((SOBRA + 160, SOBRA + 49), texto, font=_que_caiba(texto, 46, _AVISO[0] - 200), fill=ESCURO, anchor='lm')
    desenho.text((SOBRA + 160, SOBRA + 96), quando, font=letra(30), fill=CINZA, anchor='lm')
    return peca


# --------------------------------------------------------------------------------------------------------------- a barra

_ALTO_BARRA, _FOTO_BARRA, _VAGA, _PILULA_BARRA = 176, 140, 148, 372


def barra(imagem, cena, t, y, rosto, sai):
    """Uma barra com o rosto da pessoa, que cresce a cada pedido."""
    lista = pedidos(cena)
    sino = next((em for em, nome in lista if nome == 'sino'), None)
    lista = [p for p in lista if p[1] != 'sino']
    vagas = [(_PILULA_BARRA if nome == 'inscrever' else _VAGA) * chega((t - em + .05) / .5) for em, nome in lista]
    chegou = chega((t - lista[0][0] + .12) / .5)
    if chegou < .02 or sai > .99:
        return
    largura = 2 * round((_ALTO_BARRA + sum(vagas) + (18 if sum(vagas) > 1 else 0)) / 2)
    y, some = y + 260 * (1 - chegou) + 260 * suave(sai), min(1., chegou * 1.5) * (1 - sai)
    x = LARGURA / 2 - largura / 2
    por(imagem, _folha_da_barra(largura), LARGURA / 2, y, opaca=some)
    if rosto:
        por(imagem, rosto, x + _ALTO_BARRA / 2, y, _FOTO_BARRA / rosto.width, opaca=some)
    else:
        por(imagem, _bola(_FOTO_BARRA, CLARO), x + _ALTO_BARRA / 2, y, opaca=some)
    x += _ALTO_BARRA
    for n, ((em, nome), vaga) in enumerate(zip(lista, vagas, strict=True)):
        cheio = _PILULA_BARRA if nome == 'inscrever' else _VAGA
        meio, cabe = x + vaga / 2, vaga / cheio
        x += vaga
        if cabe < .05:
            continue
        salta = pulo((t - em) / .42)
        if nome == 'inscrever':
            por(imagem, _pilula_da_barra(cena, t, em, sino), meio, y, cabe * (1 + .05 * salta), opaca=some)
            continue
        foco = 1 - suave((t - lista[n + 1][0]) / .3) if n + 1 < len(lista) else 1.
        por(imagem, _bola(124, tuple(round(entre(a, b, foco)) for a, b in zip(CLARO, AMARELO, strict=True))), meio, y, cabe, opaca=some)
        por(imagem, icone(nome, 88), meio, y - 2, cabe * (1 + .25 * salta), 12 * salta, some)
        por(imagem, certo(42), meio + 43, y + 41, chega((t - em - .3) / .3), opaca=some)


@lru_cache(48)
def _folha_da_barra(largura):
    return folha(largura, _ALTO_BARRA, _ALTO_BARRA // 2)


def _pilula_da_barra(cena, t, em, sino):
    textos, (antes, depois) = BOTOES[cena['idioma']], ('seguir', 'seguindo') if cena['seguir'] else ('inscrever', 'inscrito')
    apertou = em + .34
    botao = _pilula(_PILULA_BARRA - 24, ESCURO, CLARO, chega((t - apertou) / .42), (_PILULA_BARRA - 24) / 2)
    if t < apertou:
        ImageDraw.Draw(botao).text((botao.width / 2, botao.height / 2), textos[antes], font=_que_caiba(textos[antes], 46, botao.width - 40), fill=BRANCO, anchor='mm')
    elif sino is None or t < sino:
        ImageDraw.Draw(botao).text((botao.width / 2, botao.height / 2), textos[depois], font=_que_caiba(textos[depois], 46, botao.width - 40), fill=ESCURO, anchor='mm')
    else:
        _com_icone(botao, textos[depois], 'sino', 66, 40, giro=_toca(t - sino), escala=1 + .3 * pulo((t - sino) / .4))
    return botao


# --------------------------------------------------------------------------------------------------------------- o botão

_BOTAO, _FUNDURA, _FEITOS = (900, 220), 26, 74


@lru_cache(16)
def _botao(texto, nome):
    """(a parte de cima do botão, a lateral dele)."""
    forma = redondo(*_BOTAO, _BOTAO[1] // 2)
    cima = folha(*_BOTAO, _BOTAO[1] // 2, (255, 222, 104), (255, 190, 30)).crop((SOBRA, SOBRA, SOBRA + _BOTAO[0], SOBRA + _BOTAO[1]))
    cima.putalpha(forma)
    fonte = _que_caiba(texto, 104, _BOTAO[0] - 290)
    x = (_BOTAO[0] - 140 - 26 - fonte.getlength(texto)) / 2
    por(cima, icone(nome, 146), x + 70, _BOTAO[1] / 2, giro=8)
    ImageDraw.Draw(cima).text((x + 166, _BOTAO[1] / 2), texto, font=fonte, fill=ESCURO, anchor='lm')
    return cima, com_sombra(_de_uma_cor(forma, (206, 138, 8)), 90, 14, 26, .5)


def botao(imagem, cena, t, y, sai):
    """Um botão grande que troca a cada pedido, com o ponteiro apertando. ``y``: o meio do bloco."""
    textos, lista = TEXTOS[cena['idioma']]['botao'], pedidos(cena)
    n = max((k for k, (em, _) in enumerate(lista) if t >= em - .05), default=None)
    if n is None or sai > .99:
        return
    y += (_BOTAO[1] - altura_do_bloco(cena, 'botao')) / 2
    em, nome = lista[n]
    chegou, aperto = chega((t - em + .05) / .42), pulo((t - em - .26) / .3)
    escala, some, desce = entre(.72 if n else .5, 1, chegou) * (1 - .25 * sai), min(1., chegou * 2) * (1 - sai), 200 * suave(sai)
    cima, lateral = _botao(textos[_nome(cena, nome)], _icone_do(nome))
    por(imagem, lateral, LARGURA / 2, y + _FUNDURA + desce, escala, opaca=some)
    por(imagem, cima, LARGURA / 2, y + (_FUNDURA - 4) * aperto + desce, escala, opaca=some)
    if len(lista) > 1:
        for k, (quando, _) in enumerate(lista[:n + 1]):
            por(imagem, certo(56), LARGURA / 2 + (k - (len(lista) - 1) / 2) * 78, y + _BOTAO[1] / 2 + _FUNDURA + _FEITOS / 2 + 18 + desce,
                chega((t - quando - .42) / .3), opaca=1 - sai)
    # O ponteiro chega com o primeiro pedido e fica por ali.
    veio = suave((t - lista[0][0] + .02) / .34)
    por(imagem, seta(), entre(LARGURA + 120, 852, veio), y + entre(330, 118, veio) + 10 * aperto + desce, 1.5 * (1 - .12 * aperto), opaca=1 - sai)


# ------------------------------------------------------------------------------------------------------------- as reações

#: Quantos ícones sobem a cada pedido, o intervalo entre eles e quanto cada um leva para subir (s).
_QUANTOS, _INTERVALO, _SOBE = 14, .075, (1.7, 2.5)
#: De onde eles saem e até onde vão (px).
_DE, _ATE = 1540, 170


@lru_cache(None)
def _reacao(nome, lado):
    return com_sombra(icone(nome, lado), 26, 8, 10, .4)


def reacoes(imagem, cena, t, na_frente, sai, lados=(True, True)):
    """Ícones subindo pelos dois lados, como nas lives. ``na_frente``: os que passam na frente da pessoa, ou os que passam atrás dela.
    ``lados``: (esquerda, direita) em que o rosto não está no caminho dos da frente."""
    if sai > .99:
        return
    for k, (em, pedido) in enumerate(pedidos(cena)):
        nome, sorte = _icone_do(pedido), random.Random(11 + 7 * k)
        for j in range(_QUANTOS):
            direita, de_tras, dura = j % 2 == 1, j % 3 == 2, sorte.uniform(*_SOBE)
            borda, lado, balanco, giro = sorte.uniform(60, 104), 10 * sorte.randint(12, 16), sorte.uniform(0, 6.3), sorte.uniform(-16, 16)
            if de_tras:   # um pouco menores e mais para dentro: somem atrás dela e voltam
                borda, lado = borda + sorte.uniform(60, 220), lado - 20
            de_tras = de_tras or not lados[direita]
            u = (t - em - j * _INTERVALO) / dura
            if de_tras == na_frente or not 0 < u < 1:
                continue
            x = (LARGURA - borda if direita else borda) + 18 * math.sin(balanco + 5 * u)
            por(imagem, _reacao(nome, lado), x, entre(_DE, _ATE, 1 - (1 - u) ** 1.35), entre(.3, 1, chega(u * 5)), giro + 8 * math.sin(balanco + 7 * u),
                min(1., u * 9, (1 - u) * 4) * (1 - sai))


# --------------------------------------------------------------------------------------------------------------- o bloco

def altura_do_bloco(cena, modelo):
    quantos = len(pedidos(cena))
    if modelo == 'avisos':
        return _AVISO[1] + _PASSO_AVISO * (min(AVISOS, quantos) - 1)
    return _ALTO_BARRA if modelo == 'barra' else _BOTAO[1] + _FUNDURA + (_FEITOS + 18 if quantos > 1 else 0)
