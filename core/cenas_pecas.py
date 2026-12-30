"""As peças das cenas do Modo Livre (core/cenas.py): o cartão do vídeo, os botões, a folha da descrição, o cartão do número e a régua.

Tudo é desenhado aqui, com a fonte Space Grotesk e os ícones do With Icons (``assets/cenas``, licença MIT). Nenhuma marca de
plataforma aparece: os botões são só "Gostei" e "Inscrever-se". Cada peça recebe o tempo dela e devolve uma imagem RGBA com a
sombra já dentro, para ser posta pelo meio.
"""
from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from core.cenas_fala import escrever
from core.config import BASE_DIR

LARGURA, ALTURA = 1080, 1920
ICONES = BASE_DIR / 'assets' / 'cenas'
FONTE = BASE_DIR / 'assets' / 'fonts' / 'SpaceGrotesk' / 'SpaceGrotesk-Bold.ttf'
ESCURO, AMARELO, CINZA, CLARO = (22, 22, 32), (255, 206, 64), (118, 121, 138), (236, 238, 245)
#: A margem da sombra em volta das peças.
SOBRA = 110
TEXTOS = {'pt': {'gostei': 'Gostei', 'inscrever': 'Inscrever-se', 'inscrito': 'Inscrito', 'seguir': 'Seguir', 'seguindo': 'Seguindo',
                 'descricao': 'Descrição', 'comentarios': 'Comentários', 'bio': 'Bio'},
          'en': {'gostei': 'Like', 'inscrever': 'Subscribe', 'inscrito': 'Subscribed', 'seguir': 'Follow', 'seguindo': 'Following',
                 'descricao': 'Description', 'comentarios': 'Comments', 'bio': 'Bio'}}


# ------------------------------------------------------------------------------------------------------ o movimento

def preso(v):
    return 0. if v < 0 else 1. if v > 1 else v


def suave(t):
    """De 0 a 1, devagar nas duas pontas."""
    t = preso(t)
    return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2


def chega(t):
    """De 0 a 1, depressa no começo e pousando no fim."""
    return 1. if t >= 1 else 1 - 2 ** (-10 * preso(t))


def pulo(t):
    """Vai e volta: 0 nas pontas, 1 no meio."""
    return math.sin(math.pi * preso(t))


def entre(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------------------------------------------------ o básico

@lru_cache(None)
def letra(tamanho):
    return ImageFont.truetype(str(FONTE), tamanho)


@lru_cache(64)
def redondo(largura, altura, raio, x=0, y=0, total=None, maior=2):
    """A máscara de um retângulo de cantos redondos, dentro de uma imagem de tamanho ``total``."""
    w, h = total or (largura, altura)
    mascara = Image.new('L', (w * maior, h * maior), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([x * maior, y * maior, (x + largura) * maior - 1, (y + altura) * maior - 1], raio * maior, fill=255)
    return mascara.resize((w, h), Image.LANCZOS)


@lru_cache(None)
def icone(nome, lado):
    return Image.open(ICONES / f'{nome}.png').convert('RGBA').resize((lado, lado), Image.LANCZOS)


def _de_uma_cor(mascara, cor):
    return Image.merge('RGBA', [*(Image.new('L', mascara.size, c) for c in cor), mascara])


def sombra(mascara, partes=((34, 36, .42), (8, 8, .2))):
    """A sombra de uma forma: ``partes`` são (quanto desce, quanto espalha, quanto escurece)."""
    soma = Image.new('RGBA', mascara.size, (0, 0, 0, 0))
    for desce, espalha, quanto in partes:
        parte = ImageChops.offset(mascara, 0, desce).filter(ImageFilter.GaussianBlur(espalha)).point(lambda v, q=quanto: int(v * q))
        soma = Image.alpha_composite(soma, _de_uma_cor(parte, (4, 4, 12)))
    return soma


def com_sombra(imagem, margem, desce=16, espalha=18, quanto=.5):
    maior = Image.new('RGBA', (imagem.width + 2 * margem, imagem.height + 2 * margem), (0, 0, 0, 0))
    maior.paste(imagem, (margem, margem), imagem)
    return Image.alpha_composite(sombra(maior.getchannel('A'), ((desce, espalha, quanto),)), maior)


@lru_cache(16)
def folha(largura, altura, raio, cor=(255, 255, 255), fundo=(238, 240, 247)):
    """Uma folha de cantos redondos com sombra e margem ``SOBRA``."""
    total = largura + 2 * SOBRA, altura + 2 * SOBRA
    mascara = redondo(largura, altura, raio, SOBRA, SOBRA, total)
    y = np.linspace(0, 1, total[1])[:, None, None]
    cores = np.array(cor, float) * (1 - y) + np.array(fundo, float) * y
    imagem = Image.fromarray(np.repeat(cores, total[0], 1).astype('uint8')).convert('RGBA')
    imagem.putalpha(mascara)
    return Image.alpha_composite(sombra(mascara), imagem)


def por(imagem, peca, x, y, escala=1., giro=0., opaca=1.):
    """Põe a peça com o meio em (x, y)."""
    if opaca <= .01 or escala <= .01:
        return
    if escala != 1:
        peca = peca.resize((max(1, round(peca.width * escala)), max(1, round(peca.height * escala))), Image.BICUBIC, reducing_gap=2)
    if giro:
        peca = peca.rotate(giro, Image.BICUBIC, expand=True)
    x0, y0 = round(x - peca.width / 2), round(y - peca.height / 2)
    if x0 >= imagem.width or y0 >= imagem.height or x0 + peca.width <= 0 or y0 + peca.height <= 0:
        return
    alfa = peca.getchannel('A')
    imagem.paste(peca.convert('RGB') if imagem.mode == 'RGB' else peca, (x0, y0), alfa.point(lambda v: int(v * opaca)) if opaca < 1 else alfa)


def _que_caiba(texto, tamanho, largura):
    """A letra no maior tamanho, até ``tamanho``, em que o texto cabe na ``largura``."""
    while tamanho > 20 and letra(tamanho).getlength(texto) > largura:
        tamanho -= 2
    return letra(tamanho)


# --------------------------------------------------------------------------------------------- like e inscrição

CARTAO = 960, 776
_BORDA, _TELA = 28, (904, 508)
#: Os botões no cartão: (x, largura) do like e da inscrição, quando os dois aparecem e quando só um aparece.
_BOTOES = {'gostei': (0, 372), 'inscrever': (396, 508), 'sozinho': (0, 904)}
_Y_BOTOES, _ALTO_BOTAO = _BORDA + _TELA[1] + 88, 118


def botoes(cena):
    """Os botões que a fala pediu: {nome: (x, largura)} no cartão."""
    pedidos = [nome for nome in ('gostei', 'inscrever') if cena[nome] is not None]
    return {nome: _BOTOES[nome if len(pedidos) > 1 else 'sozinho'] for nome in pedidos}


def _pilula(largura, antes, depois, u, de_onde):
    """O botão com a cor nova se espalhando a partir de onde ele foi apertado."""
    cor = Image.new('RGB', (largura, _ALTO_BOTAO), antes)
    if u > 0:
        onda, raio = Image.new('L', cor.size, 0), largura * 1.05 * u
        ImageDraw.Draw(onda).ellipse([de_onde - raio, _ALTO_BOTAO / 2 - raio, de_onde + raio, _ALTO_BOTAO / 2 + raio], fill=255)
        cor.paste(depois, (0, 0), onda)
    imagem = cor.convert('RGBA')
    imagem.putalpha(redondo(largura, _ALTO_BOTAO, _ALTO_BOTAO // 2))
    return imagem


def _com_icone(imagem, texto, nome, lado, tamanho, giro=0., escala=1., opaco=1.):
    """O ícone e o texto juntos, no meio do botão."""
    fonte, vao = letra(tamanho), 18
    total = lado + vao + fonte.getlength(texto)
    x = (imagem.width - total) / 2
    desenho = icone(nome, lado)
    if giro or escala != 1:
        desenho = desenho.resize((round(lado * escala),) * 2, Image.BICUBIC).rotate(giro, Image.BICUBIC)
    por(imagem, desenho, x + lado / 2, imagem.height / 2 - 2, opaca=opaco)
    ImageDraw.Draw(imagem).text((x + lado + vao, imagem.height / 2), texto, font=fonte, fill=ESCURO, anchor='lm')


def cartao_do_video(cena, t, capa, andamento):
    """O vídeo da pessoa num cartão, com os botões que ela pediu: cada um só é apertado na palavra dele.

    ``capa``: uma imagem do próprio vídeo; ``andamento`` (0 a 1): em que ponto dele a fala está."""
    textos, imagem = TEXTOS[cena['idioma']], folha(*CARTAO, 56).copy()
    x0, y0, (largura, altura) = SOBRA + _BORDA, SOBRA + _BORDA, _TELA
    imagem.paste(capa, (x0, y0), redondo(largura, altura, 38))
    meio, risco = y0 + altura + 44, ImageDraw.Draw(imagem)
    risco.rounded_rectangle([x0, meio - 6, x0 + largura, meio + 6], 6, fill=(222, 224, 234))
    ate = x0 + max(14., largura * andamento)
    risco.rounded_rectangle([x0, meio - 6, ate, meio + 6], 6, fill=ESCURO)
    risco.ellipse([ate - 15, meio - 15, ate + 15, meio + 15], fill=ESCURO)
    for nome, (x, larga) in botoes(cena).items():
        em = cena[nome]
        virou, aperto = chega((t - em) / .42), pulo((t - em + .06) / .26)
        if nome == 'gostei':
            botao = _pilula(larga, CLARO, AMARELO, virou, larga / 2)
            salta = pulo((t - em) / .44)
            _com_icone(botao, textos['gostei'], 'gostei', 88, 50, giro=16 * salta, escala=1 + .3 * salta)
        else:
            antes, depois = (('seguir', 'seguindo') if cena['seguir'] else ('inscrever', 'inscrito'))
            botao = _pilula(larga, ESCURO, CLARO, virou, larga / 2)
            sino = em if cena['sino'] is None else cena['sino']
            if t < em + .04:
                ImageDraw.Draw(botao).text((larga / 2, _ALTO_BOTAO / 2), textos[antes], font=letra(50), fill=(255, 255, 255), anchor='mm')
            elif cena['seguir'] and cena['sino'] is None or t < sino:
                ImageDraw.Draw(botao).text((larga / 2, _ALTO_BOTAO / 2 + 14 * (1 - chega((t - em - .04) / .3))), textos[depois], font=letra(50),
                                           fill=ESCURO, anchor='mm')
            else:
                passou = max(0., t - sino)
                _com_icone(botao, textos[depois], 'sino', 88, 50, giro=22 * math.sin(passou * 26) * math.exp(-passou * 3.2),
                           escala=1 + .3 * pulo(passou / .4))
        por(imagem, botao, SOBRA + _BORDA + x + larga / 2, SOBRA + _Y_BOTOES + _ALTO_BOTAO / 2, 1 - .05 * aperto)
    return imagem


_SETA = [(0, 0), (0, 62), (15, 49), (26, 75), (38, 70), (27, 45), (47, 44)]


@lru_cache(None)
def seta():
    """O ponteiro do mouse, com a ponta em (22, 16) de uma imagem de 120 x 140."""
    grande = Image.new('L', (480, 560), 0)
    ImageDraw.Draw(grande).polygon([((x * 1.25 + 22) * 4, (y * 1.25 + 16) * 4) for x, y in _SETA], fill=255)
    dentro = grande.filter(ImageFilter.GaussianBlur(4)).point(lambda v: 255 if v > 110 else 0).resize((120, 140), Image.LANCZOS)
    fora = dentro.filter(ImageFilter.MaxFilter(7))
    return Image.alpha_composite(Image.alpha_composite(sombra(fora, ((10, 9, .5),)), _de_uma_cor(fora, (255, 255, 255))),
                                 _de_uma_cor(dentro, ESCURO))


def cliques(cena):
    """[(instante, x, y)] de cada clique, com (x, y) no cartão (sem a sombra)."""
    onde = {nome: (_BORDA + x + larga * .74, _Y_BOTOES + _ALTO_BOTAO * .62) for nome, (x, larga) in botoes(cena).items()}
    pedidos = [(cena['gostei'], 'gostei'), (cena['inscrever'], 'inscrever')]
    if cena['sino'] is not None and cena['sino'] > (cena['inscrever'] or 0) + .3:
        pedidos.append((cena['sino'], 'inscrever'))
    return sorted((em, *onde[nome]) for em, nome in pedidos if em is not None)


def ponteiro(imagem, cena, t, x0, y0, fora):
    """O ponteiro indo de botão em botão. (x0, y0): o canto do cartão na tela; ``fora``: de onde ele vem e para onde vai."""
    pontos = [(em, x0 + x, y0 + y) for em, x, y in cliques(cena)]
    if not pontos:
        return
    caminho = [(pontos[0][0] - .5, *fora), *pontos, (pontos[-1][0] + .95, *fora)]
    n = next((k for k, p in enumerate(caminho) if t < p[0]), len(caminho))
    if n in (0, len(caminho)):
        return
    (a, xa, ya), (b, xb, yb) = caminho[n - 1], caminho[n]
    saida = n == len(caminho) - 1
    # Ele espera no botão e sai a tempo de chegar na hora da palavra seguinte.
    u = suave((t - (a + .45 if saida else max(a, b - .5))) / (.5 if saida else min(.5, b - a)))
    x, y = entre(xa, xb, u), entre(ya, yb, u) - 60 * pulo(u) * (xa != xb)
    for em, cx, cy in pontos:
        onda = preso((t - em) / .45)
        if 0 < onda < 1:
            raio = int(20 + 90 * chega(onda))
            anel = Image.new('L', (2 * raio + 8,) * 2, 0)
            ImageDraw.Draw(anel).ellipse([4, 4, 2 * raio + 4, 2 * raio + 4], outline=int(210 * (1 - onda)), width=7)
            imagem.paste((255, 255, 255), (int(cx - raio - 4), int(cy - raio - 4)), anel)
    aperto = max(pulo((t - em + .06) / .24) for em, *_ in pontos)
    por(imagem, seta(), x + 38, y + 54, 1 - .16 * aperto)


# ----------------------------------------------------------------------------------------------- links na descrição

FICHA = 470, 316
FOLHA_DOS_LINKS = LARGURA, 860
#: As cores do alto de cada ficha de link: de cima, embaixo.
_CORES_DOS_LINKS = (((255, 214, 92), (246, 164, 20)), ((104, 158, 255), (46, 92, 222)), ((186, 140, 255), (112, 62, 214)))


@lru_cache(8)
def _corrente(lado, cor=(255, 255, 255)):
    """O desenho de um link: dois elos presos."""
    q, tela = 4, Image.new('L', (lado * 4, lado * 4), 0)
    largo, alto, grosso = lado * q * .52, lado * q * .27, round(lado * q * .078)
    desenho = ImageDraw.Draw(tela)
    for dx in (-1, 1):
        cx = lado * q / 2 + dx * lado * q * .17
        desenho.rounded_rectangle([cx - largo / 2, lado * q / 2 - alto / 2, cx + largo / 2, lado * q / 2 + alto / 2], alto / 2, outline=255, width=grosso)
    return _de_uma_cor(tela.rotate(45, Image.BICUBIC).resize((lado, lado), Image.LANCZOS), cor)


@lru_cache(8)
def ficha(texto, numero):
    """O cartão de um link, com o nome que a pessoa disse."""
    largura, altura = FICHA
    imagem = folha(largura, altura, 44).copy()
    de, ate = _CORES_DOS_LINKS[numero % len(_CORES_DOS_LINKS)]
    y = np.linspace(0, 1, 176)[:, None, None]
    cor = Image.fromarray(np.repeat(np.array(de, float) * (1 - y) + np.array(ate, float) * y, largura - 36, 1).astype('uint8'))
    imagem.paste(cor, (SOBRA + 18, SOBRA + 18), redondo(largura - 36, 176, 30))
    elo = _corrente(128)
    imagem.paste(elo, (SOBRA + (largura - 128) // 2, SOBRA + 18 + 24), elo)
    desenho = ImageDraw.Draw(imagem)
    desenho.text((SOBRA + 32, SOBRA + 236), texto, font=_que_caiba(texto, 48, largura - 64), fill=ESCURO, anchor='lm')
    desenho.rounded_rectangle([SOBRA + 32, SOBRA + 276, SOBRA + 236, SOBRA + 288], 6, fill=(214, 217, 228))
    return imagem


def lugares_dos_links(quantos):
    """Onde ficam as fichas: (escala na mão, [x], y a partir do alto da folha, escala na folha)."""
    if quantos == 1:
        return .98, [540], 300, 1.
    if quantos == 2:
        return .94, [292, 788], 288, .95
    return .7, [200, 540, 880], 240, .69


@lru_cache(8)
def folha_dos_links(quantos):
    """A folha que sobe de baixo, com os lugares ainda vazios."""
    largura, altura = FOLHA_DOS_LINKS
    imagem = folha(largura, altura, 60).copy()
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle([SOBRA + largura / 2 - 50, SOBRA + 18, SOBRA + largura / 2 + 50, SOBRA + 26], 4, fill=(206, 209, 220))
    _, colunas, y, escala = lugares_dos_links(quantos)
    w, h = round(FICHA[0] * escala), round(FICHA[1] * escala)
    for x in colunas:
        imagem.paste((227, 229, 238), (SOBRA + x - w // 2, SOBRA + y - h // 2), redondo(w, h, round(44 * escala)))
    # As linhas de texto que toda descrição tem.
    for n, larga in enumerate((900, 760, 840)):
        desenho.rounded_rectangle([SOBRA + 58, SOBRA + y + h // 2 + 50 + 52 * n, SOBRA + 58 + larga, SOBRA + y + h // 2 + 72 + 52 * n], 11, fill=(229, 231, 239))
    return imagem


def titulo_da_folha(imagem, cena, t, y):
    """O nome do lugar, escrito na folha só quando a pessoa diz onde os links estão."""
    texto, em = TEXTOS[cena['idioma']][cena['lugar']], cena['lugar_em']
    desenho, disse = ImageDraw.Draw(imagem), chega((t - em + .04) / .35)
    if disse < .5:
        desenho.rounded_rectangle([58, y + 60, 58 + 220, y + 88], 14, fill=(222, 225, 234))
    else:
        desenho.text((58, y + 74 + 10 * (1 - disse)), texto, font=letra(50), fill=ESCURO, anchor='lm')


# -------------------------------------------------------------------------------------- objetos em volta e a foto da pessoa

def objetos(cena):
    """O que fica dos dois lados da cabeça, cada um na palavra dele: [{'icone' ou 'ficha' (o número dela), 'em', 'parte' (do tamanho)}]."""
    if cena['tipo'] == 'links':
        return [{'ficha': n, 'em': item['em'], 'parte': 1.} for n, item in enumerate(cena['itens'])]
    if cena['tipo'] == 'like':
        inscricao = [cena[c] for c in ('sino', 'inscrever') if cena[c] is not None][:1]
        pedidos = [(nome, cena[nome]) for nome in ('gostei', 'comentar', 'compartilhar') if cena.get(nome) is not None] + [('sino', em) for em in inscricao]
    elif cena['tipo'] == 'assunto':
        return [{**objeto, 'parte': 1.} for objeto in cena['objetos']]
    else:
        pedidos = [('moedas', cena['passos'][-1]['em'])]
    if len(pedidos) == 1:   # um pedido só: outro igual, menor, responde do outro lado
        nome, em = pedidos[0]
        return [{'icone': nome, 'em': em, 'parte': 1.}, {'icone': nome, 'em': em + .16, 'parte': .74}]
    return [{'icone': nome, 'em': em, 'parte': 1.} for nome, em in pedidos]


def desenho_do_objeto(objeto, cena, largura):
    """(o objeto com a sombra dele, a escala em que ele fica com a ``largura``)."""
    if 'ficha' in objeto:
        n = objeto['ficha']
        return ficha(cena['itens'][n]['texto'], n), largura / FICHA[0]
    return _solto(objeto['icone'], largura), 1.


@lru_cache(8)
def _solto(nome, lado):
    return com_sombra(icone(nome, lado), 60, 20, 20, .5)


def tamanho_da_foto(medidas, largura, altura):
    """(largura, altura) da foto sem cortar nada, no maior tamanho que cabe."""
    escala = min(largura / medidas[0], altura / medidas[1])
    return max(80, round(medidas[0] * escala)), max(80, round(medidas[1] * escala))


@lru_cache(4)
def cartao_da_foto(arquivo, largura, altura):
    """A foto que a pessoa escolheu, num cartão branco."""
    imagem = folha(largura + 36, altura + 36, 50).copy()
    with Image.open(arquivo) as foto:
        imagem.paste(foto.convert('RGB').resize((largura, altura), Image.LANCZOS), (SOBRA + 18, SOBRA + 18), redondo(largura, altura, 34))
    return imagem


# --------------------------------------------------------------------------------------------------- os números

def passo_do_numero(cena, t):
    """Em que número da cena o instante está: o passo e o anterior a ele (None no primeiro)."""
    passos = cena['passos']
    n = max((k for k, p in enumerate(passos) if t >= p['de'] - .12), default=0)
    return passos[n], passos[n - 1] if n else None


def texto_do_numero(cena, t):
    """(o número neste instante, já terminou de ser dito?)"""
    passo, anterior = passo_do_numero(cena, t)
    em = max(passo['de'] + .16, passo['em'] - .06)
    if t >= em:
        return escrever(passo, idioma=cena['idioma']), True
    partida = anterior['valor'] if anterior else 0.
    if cena['tipo'] == 'variacao' and anterior and anterior['antes'] + anterior['depois'] != passo['antes'] + passo['depois']:
        partida = 0.   # de "+20%" para "-10%", o número recomeça do zero
    valor = entre(partida, passo['valor'], 1 - (1 - preso((t - passo['de'] + .12) / (em - passo['de'] + .12))) ** 2)
    return escrever(passo, valor, cena['idioma']), False


def _mais_largo(cena, passo):
    """O texto mais comprido por que o número passa: "1,99 m" antes de "2 m"."""
    return max((escrever(passo, idioma=cena['idioma']), escrever(passo, passo['valor'] * .99, cena['idioma'])), key=letra(150).getlength)


def tamanho_do_cartao(cena):
    """(largura, altura) do cartão do número, com lugar para o maior texto da cena."""
    larguras = [letra(150).getlength(_mais_largo(cena, p)) for p in cena['passos']]
    miudo = letra(54)
    linhas = [miudo.getlength(p[campo]) for p in cena['passos'] for campo in ('quase', 'mais', 'rotulo') if p[campo]]
    com_icone = 176 if _icone_do_numero(cena) else 0
    largura = min(920, max([max(larguras) + com_icone, *linhas, 300]) + 120)
    altura = 206 + (62 if any(p['quase'] for p in cena['passos']) else 0) + (66 if any(p['rotulo'] or p['mais'] for p in cena['passos']) else 0) + (
        40 if _parte(cena) is not None else 0)
    return round(largura), altura


def _icone_do_numero(cena):
    if cena['tipo'] == 'medida':
        return 'regua'
    return 'moedas' if cena['tipo'] == 'valor' and cena['passos'][0]['antes'] else None


def _parte(cena):
    """A porcentagem vira também uma barra: quanto dela, ou None."""
    passo = cena['passos'][-1]
    return passo['valor'] / 100 if passo['depois'] == '%' and passo['valor'] <= 100 else None


def cartao_do_numero(cena, t):
    """O número contando até a palavra acabar; ali o cartão fica amarelo."""
    largura, altura = tamanho_do_cartao(cena)
    passo, anterior = passo_do_numero(cena, t)
    texto, disse = texto_do_numero(cena, t)
    primeiro = cena['passos'][0]
    pronto = chega((t - max(primeiro['de'] + .16, primeiro['em'] - .06)) / .3)
    imagem = folha(largura, altura, 58).copy()
    if pronto > .02:
        imagem = Image.blend(imagem, folha(largura, altura, 58, (255, 217, 92), (250, 190, 40)), pronto)
    y = SOBRA + 103
    desenho, meio = ImageDraw.Draw(imagem), SOBRA + largura / 2
    if any(p['quase'] for p in cena['passos']):
        if passo['quase'] and t >= passo['quase_em'] - .04:
            desenho.text((meio, SOBRA + 62), passo['quase'], font=letra(54), fill=ESCURO, anchor='mm')
        y += 62
    nome, lado = _icone_do_numero(cena), 150
    espaco = largura - 100 - (lado + 26 if nome else 0)
    fonte = _que_caiba(_mais_largo(cena, passo), 150, espaco)
    # O número conta no mesmo lugar em que termina: o cartão é medido pelo texto mais comprido.
    larga = fonte.getlength(_mais_largo(cena, passo))
    x = meio - (larga + (lado + 26 if nome else 0)) / 2
    if nome:
        bate = pulo((t - passo['em'] + .06) / .4)
        por(imagem, icone(nome, lado), x + lado / 2, y - 6 - 16 * bate, 1 + .16 * bate, 9 * math.sin(2 * math.pi * preso((t - passo['em'] + .06) / .5)))
        x += lado + 26
    if anterior and passo.get('troca') and t < passo['de'] + .1:
        risco = suave((t - passo['de'] + .12) / .2)
        desenho.text((x, y), escrever(anterior, idioma=cena['idioma']), font=fonte, fill=ESCURO, anchor='lm')
        desenho.line([x - 10, y + 6, x - 10 + (larga + 20) * risco, y + 6 - 22 * risco], fill=(206, 44, 44), width=14)
    else:
        desenho.text((x + larga / 2, y), texto, font=fonte, fill=ESCURO, anchor='mm')
    y += 103
    if _parte(cena) is not None:
        x0, x1 = SOBRA + 60, SOBRA + largura - 60
        cheio = _parte(cena) * (1. if disse else preso((t - passo['de'] + .12) / max(.05, passo['em'] - passo['de'] + .06)))
        desenho.rounded_rectangle([x0, y - 10, x1, y + 12], 11, fill=(226, 178, 40) if pronto > .5 else (222, 224, 234))
        desenho.rounded_rectangle([x0, y - 10, x0 + max(22, (x1 - x0) * cheio), y + 12], 11, fill=ESCURO)
        y += 40
    if passo['rotulo'] and disse and t >= (passo.get('rotulo_em') or 0.) - .04:
        desenho.text((meio, y + 14), passo['rotulo'], font=_que_caiba(passo['rotulo'], 54, largura - 90), fill=ESCURO, anchor='mm')
    elif passo['mais'] and t >= passo['mais_em'] - .04:
        desenho.text((meio, y + 14), passo['mais'], font=_que_caiba(passo['mais'], 54, largura - 90), fill=ESCURO, anchor='mm')
    return imagem


# -------------------------------------------------------------------------------------------------------- a régua

_PASSOS_DA_REGUA = (.01, .05, .1, .5, 1, 5, 10, 50, 100, 500, 1000, 5000)


def _texto_da_medida(cena, t):
    """O que a etiqueta da régua mostra agora."""
    passo = cena['passos'][0]
    texto, disse = texto_do_numero(cena, t)
    if not disse:
        return texto
    if passo['mais'] and t >= passo['mais_em'] - .04:
        texto = f"{texto} {passo['mais']}"
    return f"{passo['quase']} {texto}" if passo['quase'] else texto


def largura_da_etiqueta(cena):
    return letra(64).getlength(_texto_da_medida(cena, math.inf)) + 72


def regua(imagem, cena, t, onde, lado, topo_livre=150):
    """A régua crescendo de baixo para cima até a medida dita, presa na imagem.

    ``onde``: leva um ponto da imagem na hora da palavra para onde ele está agora, e diz de quanto ele cresceu; ``lado``: 1 com a
    etiqueta à direita dela, -1 à esquerda. Devolve a etiqueta e o lugar dela, para ir por cima da pessoa."""
    passo, x, (base, alvo) = cena['passos'][0], cena['regua']['x'], cena['regua']['y']
    em = max(passo['de'] + .16, passo['em'] - .06)
    sobe = suave((t - passo['de'] + .24) / (em - passo['de'] + .24))
    if sobe <= 0:
        return None
    mais = chega((t - passo['mais_em']) / .32) if passo['mais'] else 0.
    pronto = chega((t - em) / .3)
    salto = next((s for s in _PASSOS_DA_REGUA if passo['valor'] / s <= 24), 10000)
    tracos = max(1, passo['valor'] / salto)
    (bx, by), cresce = onde(x, base)
    (_, ay), _ = onde(x, alvo)
    vao, grosso = (by - ay) / tracos, 9 * max(1., cresce * .9)
    ponta = entre(by, ay, sobe)
    camada = Image.new('RGBA', imagem.size, (0, 0, 0, 0))
    desenho = ImageDraw.Draw(camada)
    fim = min(ALTURA + 40, by)
    if ponta < fim:
        desenho.rounded_rectangle([bx - grosso / 2, ponta, bx + grosso / 2, fim], grosso / 2, fill=(255, 255, 255, 255))
    for n in range(int(tracos) + 1):
        y = by - vao * n
        if y < ponta - 1 or not -20 < y < ALTURA + 20:
            continue
        comprido = (58 if n % 10 == 0 else 40 if n % 5 == 0 else 22) * max(1., cresce * .9) * (chega((y - ponta) / 90) if sobe < 1 else 1) * lado
        desenho.rounded_rectangle([min(bx, bx + comprido), y - grosso * .38, max(bx, bx + comprido), y + grosso * .38], grosso * .38, fill=(255, 255, 255, 255))
    alto = ponta - vao * 1.6 * mais
    dourado = pronto if not passo['mais'] else mais
    if dourado > .02:
        if passo['mais']:
            desenho.rounded_rectangle([bx - grosso * .75, alto, bx + grosso * .75, ponta], grosso * .7, fill=(*AMARELO, 255))
        desenho.rounded_rectangle([bx - 34 * dourado, alto - grosso * .7, bx + 34 * dourado, alto + grosso * .7], grosso * .6, fill=(*AMARELO, 255))
    escuro = camada.getchannel('A').filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * .75))
    imagem.paste((0, 0, 0), (4, 6), escuro)
    imagem.paste(camada, (0, 0), camada)
    texto, fonte = _texto_da_medida(cena, t), letra(64)
    larga = round(max(fonte.getlength(texto), 220) + 72)
    pilula = Image.new('RGBA', (larga, 112), tuple(int(entre(255, c, pronto)) for c in AMARELO) + (255,))
    pilula.putalpha(redondo(larga, 112, 56))
    ImageDraw.Draw(pilula).text((larga / 2, 56), texto, font=fonte, fill=ESCURO, anchor='mm')
    salta = max(pulo((t - em) / .3), pulo((t - (passo['mais_em'] or -9)) / .3))
    y = min(max(alto + 8, topo_livre), ALTURA - 300)
    cx = min(LARGURA - 30 - larga / 2, max(30 + larga / 2, bx + lado * (78 + larga / 2)))
    return com_sombra(pilula, 50), cx, y, 1 + .06 * salta, chega((sobe - .04) / .2)
