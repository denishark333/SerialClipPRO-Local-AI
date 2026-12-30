"""Os desenhos das cenas do Modo Livre que nascem do assunto da fala (core/cenas_frases.py): a placa de quem fala, o relógio, a folhinha, os
itens da lista, o carimbo, o antes e depois e o gráfico.

Vale aqui a regra de todas: a peça pode chegar antes da palavra, mas em branco. O número, o nome, o lado para onde a barra vai e o
carimbo só aparecem quando são ditos. ``sai`` (0 a 1): a cena indo embora.
"""
from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from core.cenas_like import _bola, certo
from core.cenas_pecas import (ALTURA, AMARELO, CINZA, ESCURO, LARGURA, SOBRA, _de_uma_cor, _que_caiba, chega, com_sombra, entre, folha, icone, letra,
                              passo_do_numero, por, preso, pulo, redondo, suave, texto_do_numero)

BRANCO, VERMELHO, VERDE = (255, 255, 255), (238, 68, 72), (36, 178, 96)
#: Os que formam um bloco, posto no peito, acima da cabeça ou no espaço que a imagem abre.
BLOCOS = ('placa', 'itens')
#: Os que ficam atrás da cabeça, no espaço que a imagem abre; o relógio e o gráfico têm também uma etiqueta na frente do peito.
DE_PALCO = ('relogio', 'calendario', 'grafico')
#: Os que mexem na imagem inteira.
DE_TELA = ('carimbo', 'divisao')
#: Os que mostram a foto de perfil do canal ou, sem ela, o rosto da pessoa.
COM_ROSTO = ('placa',)
#: O meio da etiqueta nas cenas de palco (px).
ETIQUETA_DO_PALCO = 1410
#: As cenas de palco com uma etiqueta no peito da pessoa, e a altura dela. Com o rosto perto da câmera, não sobra peito: ela vai para cima.
ALTO_DA_ETIQUETA = {'relogio': 150, 'grafico': 212}


# ----------------------------------------------------------------------------------------------------- as peças miúdas

@lru_cache(64)
def etiqueta(texto, cor, tinta=BRANCO, tamanho=92, margem=56, alto=164, raio=40, cabe=940):
    """Uma pílula de uma cor só com o texto no meio."""
    fonte = _que_caiba(texto, tamanho, cabe - 2 * margem)
    largura = round(fonte.getlength(texto)) + 2 * margem
    imagem = _de_uma_cor(redondo(largura, alto, raio), cor)
    ImageDraw.Draw(imagem).text((largura / 2, alto / 2 - 2), texto, font=fonte, fill=tinta, anchor='mm')
    return com_sombra(imagem, 60, 16, 20, .45)


@lru_cache(8)
def _disco(lado, cor, certa):
    """Um botão redondo com o sinal de certo ou de errado."""
    y = np.linspace(0, 1, lado)[:, None, None]
    cores = np.array([min(255, v + 46) for v in cor], float) * (1 - y) + np.array([v * .82 for v in cor], float) * y
    imagem = Image.fromarray(np.repeat(cores, lado, 1).astype('uint8')).convert('RGBA')
    imagem.putalpha(redondo(lado, lado, lado // 2))
    sinal, u = Image.new('L', (lado * 2,) * 2, 0), lado / 50
    desenho, grosso = ImageDraw.Draw(sinal), round(13 * u)
    for risco in ([[(27, 52), (43, 68), (74, 35)]] if certa else [[(31, 31), (69, 69)], [(69, 31), (31, 69)]]):
        pontos = [(x * u, y * u) for x, y in risco]
        desenho.line(pontos, fill=255, width=grosso, joint='curve')
        for x, y in pontos:
            desenho.ellipse([x - grosso / 2, y - grosso / 2, x + grosso / 2, y + grosso / 2], fill=255)
    sinal = sinal.resize((lado, lado), Image.LANCZOS)
    imagem.alpha_composite(_de_uma_cor(ImageChops.offset(sinal, 0, 8).point(lambda v: v * .25), (0, 0, 0)))
    imagem.alpha_composite(_de_uma_cor(sinal, BRANCO))
    return com_sombra(imagem, 70, 22, 24, .5)


def _em_linhas(texto, largura, maior, menor):
    """(as linhas, o tamanho da letra) do ``texto`` em uma linha só ou, se ela ficar miúda, em duas."""
    fonte = _que_caiba(texto, maior, largura)
    if letra(menor).getlength(texto) <= largura:
        return [texto], fonte.size
    palavras, melhor = texto.split(), None
    for corte in range(1, len(palavras)):
        linhas = [' '.join(palavras[:corte]), ' '.join(palavras[corte:])]
        larga = max(letra(menor).getlength(linha) for linha in linhas)
        if melhor is None or larga < melhor[0]:
            melhor = larga, linhas
    linhas = melhor[1] if melhor else [texto]
    return linhas, _que_caiba(max(linhas, key=letra(menor).getlength), menor, largura).size


# ----------------------------------------------------------------------------------------------------------- a placa

_ALTO_PLACA, _FOTO_PLACA = 236, 200


def _larguras_da_placa(cena):
    nome, canal = _que_caiba(cena['nome'], 92, 620), _que_caiba(cena['canal'] or '', 46, 620)
    return nome, canal, 2 * round(max(500., 268 + max(nome.getlength(cena['nome']), canal.getlength(cena['canal'] or '')) + 78) / 2)


@lru_cache(48)
def _folha_da_placa(largura):
    return folha(largura, _ALTO_PLACA, _ALTO_PLACA // 2)


@lru_cache(2)
def _moldura(lado):
    return com_sombra(_de_uma_cor(redondo(lado, lado, lado // 2), BRANCO), 60, 18, 22, .5)


def placa(imagem, cena, t, y, rosto, sai):
    """A foto do canal salta quando a pessoa se apresenta, e a placa se abre no nome. ``y``: o meio dela."""
    chegou = chega((t - cena['em'] + .05) / .5)
    if chegou < .02 or sai > .99:
        return
    abre, some, y = suave((t - cena['nome_em'] + .1) / .42), 1 - sai, y + 240 * suave(sai)
    nome, canal, largura = _larguras_da_placa(cena)
    x = entre(LARGURA / 2, LARGURA / 2 - largura / 2 + _ALTO_PLACA / 2, abre)
    if abre < 1:   # as ondas em volta da foto, enquanto o nome não vem
        for atraso in (0., .45):
            onda = ((t - cena['em'] - atraso) / .9) % 1. if t > cena['em'] + atraso else 0.
            por(imagem, _bola(480, AMARELO), x, y, entre(.5, 1, chega(onda)), opaca=.5 * (1 - onda) * (1 - abre) * some * (onda > 0))
    if abre > .02:
        larga = 2 * round(entre(_ALTO_PLACA, largura, abre) / 2)
        por(imagem, _folha_da_placa(larga), entre(x, LARGURA / 2, abre) if abre < 1 else LARGURA / 2, y, opaca=some)
    foto = entre(270, _FOTO_PLACA, abre) * entre(.4, 1, chegou) * (1 + .12 * pulo((t - cena['em']) / .4))
    if abre < 1:
        por(imagem, _moldura(294), x, y, foto / 270, opaca=(1 - abre) * some)
    if rosto:
        por(imagem, rosto, x, y, foto / rosto.width, opaca=some)
    else:
        por(imagem, _ninguem(), x, y, foto / 270, opaca=some)
    disse = chega((t - cena['nome_em'] - .14) / .34)
    if disse > .05 and some > .3:
        # O nome desce para dar lugar ao canal só quando ele é dito.
        outro = chega((t - max(cena['nome_em'] + .14, cena['canal_em'] or 0.)) / .34) if cena['canal'] else 0.
        texto = _escrito_da_placa(cena['nome'], cena['canal'], nome.size, canal.size, round(outro, 2))
        por(imagem, texto, LARGURA / 2 - largura / 2 + 268 + texto.width / 2 + 40 * (1 - disse), y, opaca=disse * some)


@lru_cache(1)
def _ninguem():
    """Sem a foto do canal e sem um rosto na imagem: uma pessoa qualquer. A letra do nome contaria quem é antes da hora."""
    imagem, corpo = _bola(270, AMARELO).copy(), Image.new('L', (270, 270), 0)
    desenho = ImageDraw.Draw(corpo)
    desenho.ellipse([91, 58, 179, 146], fill=255)
    desenho.ellipse([51, 162, 219, 350], fill=255)
    imagem.paste(ESCURO, (0, 0), ImageChops.multiply(corpo, imagem.getchannel('A')))
    return imagem


@lru_cache(64)
def _escrito_da_placa(nome, canal, do_nome, do_canal, outro):
    imagem = Image.new('RGBA', (660, _ALTO_PLACA), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    desenho.text((0, _ALTO_PLACA / 2 - 4 - 28 * outro), nome, font=letra(do_nome), fill=ESCURO, anchor='lm')
    if outro > .02:
        camada = Image.new('RGBA', imagem.size, (0, 0, 0, 0))
        ImageDraw.Draw(camada).text((2, _ALTO_PLACA / 2 + 52 + 14 * (1 - outro)), canal, font=letra(do_canal), fill=(*CINZA, round(255 * outro)), anchor='lm')
        imagem.alpha_composite(camada)
    return imagem


# ----------------------------------------------------------------------------------------------------- os itens da lista

#: Quantos ficam na tela: quando vem mais um, o mais antigo sai por cima.
ITENS = 3
_ITEM, _PASSO_ITEM, _TEXTO_DO_ITEM = (860, 152), 170, 650


def _entra(cena):
    """Quando o item novo chega: na palavra dele, ou com a cena, se ela esperou outra sair."""
    return cena['em'] if cena['em'] >= cena['inicio'] else cena['inicio'] + .07 * (len(cena['itens']) - 1)


def itens(imagem, cena, t, y, sai):
    """Os itens que já foram, marcados, e o que está sendo dito, em amarelo. ``y``: o meio do bloco."""
    lista, ultimo = cena['itens'], len(cena['itens']) - 1
    em = _entra(cena)
    novo = chega((t - em + .05) / .45)
    topo = y - altura_do_bloco(cena, 'itens') / 2 + _ITEM[1] / 2
    sobe = max(0, ultimo - ITENS) + (novo if ultimo >= ITENS else 0.)
    for n, item in enumerate(lista):
        lugar = n - sobe
        # Os que já foram estavam na tela com a cena anterior ou entram juntos no começo desta.
        chegou = novo if n == ultimo else 1. if cena.get('continua') else chega((t - cena['inicio'] - .07 * n) / .4)
        opaca = min(1., chegou * 1.5) * preso(1 + lugar * 1.6 if lugar < 0 else 1.) * (1 - sai)
        if chegou < .02 or opaca < .02:
            continue
        foco = novo if n == ultimo else 0.
        if n == ultimo - 1 and cena.get('continua'):
            foco = 1 - chega((t - em + .05) / .35)
        ditas = sum(t >= quando - .05 for quando in item['quando']) / max(1, len(item['quando'])) if n == ultimo else 1.
        por(imagem, _cartao_do_item(item['texto'], n + 1, ditas, round(foco * 8) / 8), LARGURA / 2, topo + lugar * _PASSO_ITEM + 190 * (1 - chegou) + 200 * suave(sai),
            entre(.94, 1.04, foco) * (1 + .04 * (pulo((t - em) / .3) if n == ultimo else 0.)), opaca=opaca)


@lru_cache(96)
def _cartao_do_item(texto, numero, ditas, foco):
    if 0 < foco < 1:
        return Image.blend(_cartao_do_item(texto, numero, ditas, 0), _cartao_do_item(texto, numero, ditas, 1), foco)
    imagem = folha(*_ITEM, 48, *(((255, 214, 92), (255, 198, 48)) if foco else (BRANCO, (238, 240, 247)))).copy()
    desenho, x, y = ImageDraw.Draw(imagem), SOBRA + 84, SOBRA + _ITEM[1] / 2
    if foco:
        por(imagem, _bola(104, ESCURO), x, y)
        desenho.text((x, y - 2), str(numero), font=letra(64), fill=BRANCO, anchor='mm')
    else:
        por(imagem, certo(100), x, y)
    x, tinta = SOBRA + 168, ESCURO if foco else (92, 95, 112)
    if not texto:   # o app não entendeu o item: ficam as linhas de um texto, sem palavras
        for k, larga in enumerate((430, 280)):
            desenho.rounded_rectangle([x, y - 32 + 40 * k, x + larga, y - 8 + 40 * k], 12, fill=(226, 172, 34) if foco else (218, 221, 232))
        return imagem
    linhas, tamanho = _em_linhas(texto, _TEXTO_DO_ITEM, 66, 46)
    # Cada palavra só aparece quando é dita, já no lugar em que vai ficar.
    mostra = math.ceil(round(ditas * len(texto.split()), 3))
    for k, linha in enumerate(linhas):
        palavras = linha.split()
        desenho.text((x, y - 2 + (k - (len(linhas) - 1) / 2) * tamanho * 1.12), ' '.join(palavras[:max(0, mostra)]), font=letra(tamanho), fill=tinta, anchor='lm')
        mostra -= len(palavras)
    return imagem


def altura_do_bloco(cena, modelo):
    return _ALTO_PLACA if modelo == 'placa' else _ITEM[1] + _PASSO_ITEM * (min(ITENS, cena['total']) - 1)


# --------------------------------------------------------------------------------------------------- o relógio e a folhinha

@lru_cache(2)
def _mostrador(lado):
    """O relógio sem os ponteiros, no dobro do tamanho."""
    grande, meio = _de_uma_cor(redondo(lado * 2, lado * 2, lado, maior=1), (252, 252, 255)), lado
    desenho = ImageDraw.Draw(grande)
    desenho.ellipse([0, 0, lado * 2 - 1, lado * 2 - 1], outline=ESCURO, width=44)
    return grande, meio


@lru_cache(2)
def _riscos(lado):
    grande = Image.new('RGBA', (lado * 2, lado * 2), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(grande)
    for n in range(60):
        angulo, (largo, dentro) = math.radians(n * 6), (18, .8) if n % 5 == 0 else (8, .85)
        ponta = lambda raio, a=angulo: (lado + lado * raio * math.sin(a), lado - lado * raio * math.cos(a))  # noqa: E731
        desenho.line([ponta(dentro), ponta(.89)], fill=ESCURO if n % 5 == 0 else (170, 172, 186), width=largo)
    return grande


@lru_cache(48)
def _relogio(lado, fatia, corre):
    """O relógio com a ``fatia`` pintada e o ponteiro em ``corre`` (graus)."""
    base, meio = _mostrador(lado)
    grande = base.copy()
    desenho = ImageDraw.Draw(grande)
    if fatia > .5:
        desenho.pieslice([meio * .22, meio * .22, meio * 1.78, meio * 1.78], -90, -90 + fatia, fill=AMARELO)
    grande.alpha_composite(_riscos(lado))
    for graus, tamanho, largo, cor in ((0, .5, 40, ESCURO), (corre, .72, 28, VERMELHO)):
        angulo = math.radians(graus)
        desenho.line([(meio, meio), (meio + meio * tamanho * math.sin(angulo), meio - meio * tamanho * math.cos(angulo))], fill=cor, width=largo)
    desenho.ellipse([meio - 52, meio - 52, meio + 52, meio + 52], fill=ESCURO)
    return com_sombra(grande.resize((lado, lado), Image.LANCZOS), 80, 24, 28, .5)


def relogio(imagem, cena, t, alto, sai):
    """O relógio atrás da cabeça: o ponteiro corre enquanto o tempo é dito. ``alto``: onde a cabeça começa. Com a etiqueta em cima, ele fica
    menor, embaixo dela."""
    chegou = chega((t - cena['inicio'] - .06) / .55)
    if chegou < .02 or sai > .99:
        return
    passo = cena['passos'][0]
    alvo = min(360., passo['valor'] * (30 if cena['unidade'] == 'h' else 6))
    anda = suave((t - passo['de'] + .05) / max(.55, passo['em'] - passo['de'] + .25))
    comeca = 296 if cena.get('etiqueta') == 'em_cima' else 118
    lado = min(700, 2 * round((alto + 58 - comeca) / 2))
    por(imagem, _relogio(lado, round(alvo * anda), round((alvo + 360) * anda) % 360), LARGURA / 2, comeca + lado / 2 - 420 * (1 - chegou) - 700 * suave(sai),
        entre(.8, 1, chegou))


def escrito_do_tempo(cena, t=math.inf):
    """O que a etiqueta diz neste instante: o número e, quando é dita, a unidade."""
    passo = cena['passos'][0]
    texto = texto_do_numero(cena, t)[0]
    if passo['quase']:
        texto = f"{passo['quase']} {texto}"
    return f"{texto} {passo['rotulo']}" if passo['rotulo'] and t >= passo['rotulo_em'] - .05 else texto


def etiqueta_do_tempo(imagem, cena, t, sai):
    passo = cena['passos'][0]
    chegou = chega((t - passo['de'] + .05) / .4)
    if chegou > .02 and sai < .99:
        y = 193 - 120 * (1 - chegou) - 260 * suave(sai) if cena.get('etiqueta') == 'em_cima' else ETIQUETA_DO_PALCO + 60 * (1 - chegou)
        por(imagem, etiqueta(escrito_do_tempo(cena, t), AMARELO, ESCURO, 84, 50, ALTO_DA_ETIQUETA['relogio']), LARGURA / 2, y,
            entre(.7, 1, chegou) * (1 + .06 * pulo((t - passo['em'] + .05) / .3)) * (1 - .3 * suave(sai)), opaca=min(1., chegou * 1.6) * (1 - sai))


_FOLHINHA = 600, 610
#: Quantas folhas caem, no máximo, até chegar ao número.
_FOLHAS = 4


@lru_cache(24)
def _pagina(titulo, numero, velha=False):
    """Uma folha do calendário. ``titulo`` ou ``numero`` vazios: ainda não foram ditos."""
    largura, altura = _FOLHINHA
    imagem = _de_uma_cor(redondo(largura, altura, 54), (252, 252, 255) if not velha else (236, 238, 245))
    alto = Image.new('L', (largura, altura), 0)
    alto.paste(redondo(largura, 330, 54), (0, 0))
    ImageDraw.Draw(alto).rectangle([0, 158, largura, altura], fill=0)
    imagem.paste(Image.new('RGBA', (largura, altura), (*VERMELHO, 255)), (0, 0), alto)
    desenho = ImageDraw.Draw(imagem)
    if titulo:
        desenho.text((largura / 2, 88), titulo, font=_que_caiba(titulo, 76, largura - 80), fill=BRANCO, anchor='mm')
    else:
        desenho.rounded_rectangle([largura / 2 - 120, 76, largura / 2 + 120, 104], 14, fill=(255, 150, 150))
    if numero:
        desenho.text((largura / 2, 382), numero, font=_que_caiba(numero, 350, largura - 60), fill=ESCURO if not velha else (150, 153, 170), anchor='mm')
    return com_sombra(imagem, 80, 24, 28, .5)


@lru_cache(None)
def _argola():
    return com_sombra(_de_uma_cor(redondo(34, 96, 17), (210, 213, 224)), 20, 6, 6, .4)


def calendario(imagem, cena, t, alto, sai):
    """A folhinha atrás da cabeça: as folhas caem até o número dito. ``alto``: onde a cabeça começa."""
    chegou = chega((t - cena['inicio'] - .06) / .55)
    if chegou < .02 or sai > .99:
        return
    passo = cena['passos'][0]
    final, titulo = round(passo['valor']), passo['rotulo'].upper() if passo['rotulo'] and t >= passo['rotulo_em'] - .05 else ''
    # A última folha cai na palavra; as outras, antes dela, se o número deu tempo.
    caem = min(_FOLHAS, final - 1) if cena['unidade'] != 'data' else 1
    ultima = max(passo['de'] + .02, passo['em'] - .3)
    primeira = max(passo['de'] - .02, ultima - .16 * (caem - 1))
    horas = [primeira + (ultima - primeira) * n / max(1, caem - 1) for n in range(caem)] or [ultima]
    ja = sum(t >= hora for hora in horas)
    numero = '' if t < horas[0] else str(final - (len(horas) - ja))
    escala = min(1., (alto + 40 - 120) / _FOLHINHA[1]) * entre(.8, 1, chegou)
    x, y = LARGURA / 2, 118 + _FOLHINHA[1] * escala / 2 - 420 * (1 - chegou) - 700 * suave(sai)
    por(imagem, _pagina(titulo, numero), x, y, escala)
    for n, hora in enumerate(horas):
        cai = preso((t - hora) / .75)
        if 0 < cai < 1:
            de_antes = '' if n == 0 else str(final - len(horas) + n)
            por(imagem, _pagina(titulo if n else '', de_antes, True), x + 330 * cai, y + 40 * cai + 900 * cai * cai, escala * (1 - .15 * cai), -46 * cai)
    for lado in (-1, 1):
        por(imagem, _argola(), x + lado * 205 * escala, y - _FOLHINHA[1] * escala / 2 + 4, escala)


# ------------------------------------------------------------------------------------------------------------ o gráfico

_BARRA, _VAO_BARRA = 148, 192
#: As cinco barras: antes da palavra, e depois que o número sobe. Se ele cai, é o contrário.
_PARADAS, _SUBINDO = (300, 340, 310, 345, 320), (150, 200, 290, 430, 640)


@lru_cache(8)
def _coluna(cor, fundo):
    """Uma barra no tamanho maior; as outras são cortes dela."""
    y = np.linspace(0, 1, 680)[:, None, None]
    cores = np.array(cor, float) * (1 - y) + np.array(fundo, float) * y
    return Image.fromarray(np.repeat(cores, _BARRA, 1).astype('uint8'))


def _linha_com_seta(pontos, cor, grossa=34):
    camada = Image.new('RGBA', (LARGURA, 1000), (0, 0, 0, 0))
    desenho, (x1, y1), (x2, y2) = ImageDraw.Draw(camada), *pontos[-2:]
    angulo = math.atan2(y2 - y1, x2 - x1)
    pontos = [*pontos[:-1], (x2 - 40 * math.cos(angulo), y2 - 40 * math.sin(angulo))]
    desenho.line(pontos, fill=cor, width=grossa, joint='curve')
    for x, y in pontos[:-1]:
        desenho.ellipse([x - grossa / 2, y - grossa / 2, x + grossa / 2, y + grossa / 2], fill=cor)
    desenho.polygon([(x2 + 30 * math.cos(angulo), y2 + 30 * math.sin(angulo)), *(
        (x2 - 70 * math.cos(angulo) + lado * 66 * math.sin(angulo), y2 - 70 * math.sin(angulo) - lado * 66 * math.cos(angulo)) for lado in (1, -1))], fill=cor)
    return camada


def _viradas(cena):
    """[(o instante, se sobe)] de cada mudança dita. Nos vídeos montados antes de um gráfico poder ter várias, há só uma."""
    return cena.get('viradas') or [(cena['em'], cena['sobe'])]


def _barras(cena, t):
    """A altura de cada barra neste instante: elas viram a cada mudança dita."""
    barras = _PARADAS
    for em, sobe in _viradas(cena):
        foi = chega((t - em + .03) / .6)
        barras = [entre(a, b, foi) for a, b in zip(barras, _SUBINDO if sobe else _SUBINDO[::-1], strict=True)]
    return barras


def _subida(quando, t):
    """De 0 (descendo) a 1 (subindo) neste instante. ``quando``: [(o instante, se sobe)]."""
    agora = float(quando[0][1])
    for em, sobe in quando[1:]:
        agora = entre(agora, float(sobe), chega((t - em + .03) / .6))
    return agora


def _cor_da_mudanca(subida):
    return tuple(round(entre(a, b, subida)) for a, b in zip(VERMELHO, VERDE, strict=True))


def grafico(imagem, cena, t, base, sai):
    """Cinco barras atrás da cabeça, iguais até a palavra dizer para que lado vão. ``base``: o chão delas."""
    if sai > .99:
        return
    disse = chega((t - cena['em'] + .03) / .6)
    barras, cor, altos = _barras(cena, t), _cor_da_mudanca(_subida(_viradas(cena), t)), []
    alcance = min(1., (base - 170) / max(_SUBINDO))
    for n in range(5):
        entrou = chega((t - cena['inicio'] - .06 - .05 * n) / .5) * (1 - suave(sai))
        alta = barras[n] * alcance * entrou
        x = LARGURA / 2 + (n - 2) * _VAO_BARRA
        altos.append((x, base - alta))
        if alta < 40:
            continue
        coluna = _coluna(BRANCO, (214, 218, 232))
        if n == 4 and disse > .01:
            coluna = Image.blend(coluna, _coluna(cor, tuple(int(v * .8) for v in cor)), disse)
        alta = round(alta)
        imagem.paste((0, 0, 0), (round(x - _BARRA / 2) - 40, round(base) - alta - 30), _sombra_da_barra(alta // 16 * 16))
        imagem.paste(coluna.crop((0, 0, _BARRA, alta)), (round(x - _BARRA / 2), round(base) - alta), redondo(_BARRA, alta, 34) if alta in _SUBINDO or alta % 4 == 0 else _cantos(alta))
    anda = suave((t - cena['em'] - .08) / .5) * (1 - preso(sai * 2))
    if anda > .04:
        # A linha passa um pouco acima das barras e vai sendo riscada.
        pontos = [(x, y - 64) for x, y in altos]
        pontos[0], pontos[-1] = (pontos[0][0] - 30, pontos[0][1]), (pontos[-1][0] + 16, max(120., pontos[-1][1]))
        ate = anda * 4
        riscados = [*pontos[:int(ate) + 1]]
        if ate % 1 > .02 and int(ate) < 4:
            a, b = pontos[int(ate)], pontos[int(ate) + 1]
            riscados.append((entre(a[0], b[0], ate % 1), entre(a[1], b[1], ate % 1)))
        if len(riscados) > 1:
            linha = _linha_com_seta(riscados, AMARELO)
            escura = linha.getchannel('A').resize((270, 250)).filter(ImageFilter.GaussianBlur(4)).resize(linha.size, Image.BILINEAR).point(lambda v: int(v * .45))
            imagem.paste((4, 4, 12), (0, 16), escura)
            imagem.paste(linha, (0, 0), linha)


def _cantos(alta):
    """A máscara de uma barra em movimento, sem encher a memória com um tamanho por quadro."""
    mascara = Image.new('L', (_BARRA, alta), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, _BARRA - 1, alta - 1], 34, fill=255)
    return mascara


@lru_cache(48)
def _sombra_da_barra(alta):
    maior = Image.new('L', (_BARRA + 80, alta + 90), 0)
    ImageDraw.Draw(maior).rounded_rectangle([40, 50, 40 + _BARRA, 50 + alta], 34, fill=120)
    return maior.filter(ImageFilter.GaussianBlur(18))


def etiqueta_do_grafico(imagem, cena, t, sai):
    """O tamanho da mudança, quando ele é dito. Em cima, ela fica no canto que as barras deixam vazio."""
    if not cena['passos'] or sai > .99:
        return
    chegou, passo = chega((t - cena['passos'][0]['de'] + .05) / .4), passo_do_numero(cena, t)[0]
    if chegou > .02:
        x, y = LARGURA / 2, ETIQUETA_DO_PALCO - 10 + 60 * (1 - chegou)
        # Ela muda de cor com o número, e não com a palavra que vem antes dele.
        subida = _subida([(p['de'], sobe) for p, (_, sobe) in zip(cena['passos'], _viradas(cena), strict=True)], t)
        if cena.get('etiqueta') == 'em_cima':
            x, y = entre(766, 314, subida), 236 - 120 * (1 - chegou) - 260 * suave(sai)
        por(imagem, etiqueta(texto_do_numero(cena, t)[0], _cor_da_mudanca(subida), BRANCO, 142, 64, ALTO_DA_ETIQUETA['grafico'], 52), x, y,
            entre(.6, 1, chegou) * (1 + .1 * pulo((t - passo['em'] + .05) / .32)) * (1 - .3 * suave(sai)), opaca=min(1., chegou * 1.6) * (1 - sai))


# ------------------------------------------------------------------------------------------------------------- o carimbo

ALTO_DO_CARIMBO, LADO_DO_DISCO = 220, 330


def carimbo(imagem, camera, mascara, cena, t, sai):
    """Uma luz em volta da pessoa, o sinal atrás dela e o carimbo batendo na frente do peito."""
    cor, em = VERDE if cena['certo'] else VERMELHO, cena['em']
    luz = chega((t - em + .04) / .35) * (1 - sai)
    if luz < .01:
        return imagem
    imagem = Image.blend(imagem, Image.new('RGB', imagem.size, tuple(v // 4 for v in cor)), (.35 if mascara else .16) * luz)
    if mascara:
        pequena = mascara.resize((270, 480), Image.BILINEAR).filter(ImageFilter.MaxFilter(7))
        pulsa = 1 + .12 * math.sin((t - em) * 5)
        for espalha, forca in ((11, .75), (4, .9)):
            aro = pequena.filter(ImageFilter.GaussianBlur(espalha)).resize(imagem.size, Image.BICUBIC)
            imagem.paste(cor, (0, 0), aro.point(lambda v, f=forca: int(min(255, v * f * luz * pulsa))))
        disco = cena['disco']
        if disco:
            chegou = chega((t - em) / .45)
            por(imagem, _disco(LADO_DO_DISCO, cor, cena['certo']), entre(LARGURA / 2 + (disco['x'] - LARGURA / 2) * .4, disco['x'], chegou), disco['y'],
                entre(.4, 1, chegou) * (1 - .4 * sai), (10 if disco['x'] < LARGURA / 2 else -10) + 26 * (1 - chegou), min(1., chegou * 2) * (1 - sai))
        imagem.paste(camera, (0, 0), mascara)
    bate = preso((t - em + .02) / .16)
    treme = 9 * math.sin((t - em) * 60) * math.exp(-max(0., t - em - .12) * 14) if t > em + .12 else 0.
    texto = etiqueta(cena['texto'], cor, BRANCO, 136, 70, ALTO_DO_CARIMBO, 48)
    por(imagem, texto, LARGURA / 2 + treme, cena['y'] + 60 * sai, entre(1.9, 1, bate * bate) * (1 - .25 * sai), -4 if cena['certo'] else 5, bate * (1 - sai))
    return imagem


# ------------------------------------------------------------------------------------------------------- antes e depois

ALTO_DA_DIVISAO = 150


def _fria(quadro):
    return ImageEnhance.Brightness(ImageOps.colorize(ImageOps.grayscale(quadro), (10, 14, 28), (206, 214, 232))).enhance(.82)


@lru_cache(None)
def _puxador():
    """O botão redondo da linha que divide a imagem."""
    imagem = com_sombra(_de_uma_cor(redondo(116, 116, 58), BRANCO), 40, 10, 12, .4)
    desenho, meio = ImageDraw.Draw(imagem), imagem.width / 2
    for lado in (-1, 1):
        desenho.line([(meio + lado * 14, meio - 20), (meio + lado * 34, meio), (meio + lado * 14, meio + 20)], fill=ESCURO, width=10, joint='curve')
    return imagem


def _nomes(cena):
    return [item['texto'] or '' for item in cena['itens']]


def divisao(imagem, camera, _, cena, t, sai):
    """No "antes" a imagem perde a cor; no "depois" uma linha passa e a traz de volta. Entre dois lados, cada um acende na vez dele."""
    um, outro, y = chega((t - cena['em'] + .06) / .5), suave((t - cena['outro_em'] + .12) / .55), cena['y']
    if um < .01:
        return imagem
    fria, meio = _fria(camera), LARGURA // 2
    if cena['lados']:
        # Os dois lados já nascem divididos: o que está sendo dito fica aceso.
        for x0, apagado in ((0, outro), (meio, 1 - outro)):
            parte = x0, 0, x0 + meio, ALTURA
            imagem.paste(Image.blend(camera.crop(parte), fria.crop(parte), .92 * apagado * um * (1 - sai)), (x0, 0))
        x, risca = meio, um * (1 - sai)
    else:
        x = round(entre(entre(LARGURA + 90, meio, outro), -90, suave(sai)))
        apagada = Image.blend(camera, fria, um) if um < 1 else fria
        if x > 0:
            imagem.paste(apagada.crop((0, 0, min(LARGURA, x), ALTURA)), (0, 0))
        risca = float(outro > .001)
    if risca > .01:
        ImageDraw.Draw(imagem).rectangle([x - 6, ALTURA * (1 - risca) / 2, x + 5, ALTURA * (1 + risca) / 2], fill=BRANCO)
        por(imagem, _puxador(), x, y, .8 * (min(1., risca * 1.2) if cena['lados'] else 1.))
    some = 1 - preso(sai * 1.8)
    for n, (texto, chegou) in enumerate(zip(_nomes(cena), (um, chega((t - cena['outro_em'] + .04) / .45)), strict=True)):
        if not texto or chegou < .02 or some < .02:
            continue
        # O primeiro fica no meio até o outro lado ser dito.
        encolhe = 1. if n or cena['lados'] else outro
        onde = LARGURA / 4 - 14 if n == 0 else LARGURA * 3 / 4 + 14
        por(imagem, etiqueta(texto, AMARELO if n else BRANCO, ESCURO, 84, 44, ALTO_DA_DIVISAO, cabe=round(entre(900, 430, encolhe))), entre(LARGURA / 2, onde, encolhe), y + 60 * (1 - chegou),
            entre(.6, 1, chegou) * entre(1, .88, encolhe) * (1 + .06 * pulo((t - (cena['outro_em'] if n else cena['em'])) / .3)), opaca=min(1., chegou * 1.6) * some)
    return imagem


# ------------------------------------------------------------------------------------------------- o brilho de um objeto

#: Onde ficam as estrelas (px, a partir do objeto; o lado dele é para a direita) e o tamanho de cada uma.
_ESTRELAS = ((-40, -330, 106), (170, -250, 74), (-90, 270, 88), (150, 250, 64))


@lru_cache(None)
def _luz():
    return _de_uma_cor(redondo(560, 560, 280, 170, 170, (900, 900)).filter(ImageFilter.GaussianBlur(70)).point(lambda v: int(v * .7)), AMARELO)


@lru_cache(8)
def _estrela(lado):
    return com_sombra(icone('estrela', lado), 24, 8, 10, .4)


def brilho(imagem, em, t, x, y, lado, sai, com_luz=True):
    """A luz e as estrelas em volta de um objeto que merece: o troféu, a medalha, a coroa. ``lado``: de que lado da pessoa ele está;
    ``com_luz`` falso: só as estrelas, quando elas passam na frente da pessoa."""
    chegou = chega((t - em) / .6)
    if chegou < .02 or sai > .99:
        return
    if com_luz:
        por(imagem, _luz(), x, y, entre(.5, 1, chegou) * (1 + .05 * math.sin((t - em) * 4)), opaca=chegou * (1 - sai))
    for n, (dx, dy, tamanho) in enumerate(_ESTRELAS):
        veio = chega((t - em - .1 - .08 * n) / .45)
        por(imagem, _estrela(tamanho), min(LARGURA - 50, max(50, x - lado * dx)), y + dy, veio * (1 + .14 * math.sin((t - em) * 5 + 2 * n)) * (1 - .4 * sai),
            14 * math.sin((t - em) * 2 + n), min(1., veio * 2) * (1 - sai))


# --------------------------------------------------------------------------------------------------- quando ela se mexe

def momentos(cena, forma):
    """[(instante, quanto dura)] dos movimentos rápidos desta cena, para o desenho deles ser mais fino."""
    if forma == 'placa':
        return [(cena['em'] - .05, .34), (cena['nome_em'] - .1, .42)]
    if forma == 'itens':
        return [(_entra(cena) - .05, .34)]
    if forma == 'grafico':
        return [(cena['em'] - .03, .5), *((p['de'] - .05, .3) for p in cena['passos'])]
    if forma in ('relogio', 'calendario'):
        return [(p['de'] - .05, p['em'] - p['de'] + .5) for p in cena['passos']]
    if forma == 'carimbo':
        return [(cena['em'] - .02, .2)]
    return [(cena['outro_em'] - .12, .55)] if forma == 'divisao' else []

