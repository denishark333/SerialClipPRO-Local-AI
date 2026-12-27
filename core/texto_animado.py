"""Texto animado da Edição: uma frase com movimento, por cima do vídeo ou passando por trás da pessoa.

Por trás da pessoa (o recorte dela vem de ``core/pessoa.py``):

- Dá a volta: as letras saem de um lado, passam atrás da cabeça e pousam na frente.
- Anel: a frase gira em volta da cabeça, metade atrás e metade na frente.
- Espia: as palavras aparecem dos dois lados da cabeça e voltam; um segundo texto cai na frente.
- Paredão: a frase corre em linhas atrás da pessoa, uma para cada lado.
- Leque: a frase bate no meio e abre em cópias para cima e para baixo.

Só na frente:

- Quique: as palavras pulam uma a uma, como borracha.
- Subindo: cada palavra sobe de dentro da linha e, no fim, sai por cima.
- Montada: a frase vira um cartaz montado linha a linha, com a câmera andando nele até abrir no todo.

O libass não tem essas curvas: cada peça (a letra, a palavra ou a frase, conforme o movimento) vira um evento por quadro
(60 por segundo), com a posição, o tamanho e o giro já calculados aqui. São dois arquivos ASS próprios, em pixels do corte
(1080 x 1920): o de trás, desenhado antes da pessoa, e o da frente, embaixo da legenda. A prévia da tela faz as mesmas contas em ``frontend/src/textoAnimado.js``; ``tests/dados/efeitos_contas.json`` confere
os dois lados.

As medidas do texto (larguras das peças) entram em vezes a altura das maiúsculas, para as contas não dependerem da
fonte. O texto sai sempre em maiúsculas: é por elas que cada peça é centralizada.
"""
from itertools import pairwise
import math
from pathlib import Path

from core.efeitos_valores import VALORES
from core.subtitles import CORES, FONTES, _tempo, texto_titulo
from core.textos import tr
from core.titulo import arquivo_da_fonte, cor_ass, medidas_da_fonte, palavra_destacada

LARGURA, ALTURA = 1080, 1920
V = VALORES['animado']
MOVIMENTOS, TAMANHOS, LIMITE = tuple(V['movimentos']), V['tamanhos'], V['limite']
#: Movimentos que passam por trás da pessoa.
ATRAS = tuple(V['atras'])
#: Os que andam letra por letra: o contorno de todas fica embaixo do miolo de todas, e uma letra nunca corta a vizinha.
POR_LETRA = ('volta', 'anel')
PONTO = '•'
#: Fatias por segundo: o dobro dos quadros da maioria dos cortes; num de 60, uma por quadro.
FPS = 60
BRANCO = 'FFFFFF'

CABECALHO = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,100,&Hffffff,&Hffffff,&H0,&H0,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _uma_linha(valor):
    return texto_titulo(valor if isinstance(valor, str) else '')


def conferir(efeito):
    """Os campos próprios do efeito, conferidos; ValueError se algum não serve. Nos que passam por trás da pessoa, ``x`` e
    ``y`` são o meio da cabeça dela e só vêm quando a pessoa clicou na tela: sem eles, o app acha a cabeça sozinho."""
    texto, movimento = _uma_linha(efeito.get('texto')), efeito.get('movimento')
    por_tras = movimento in ATRAS
    pontos = {eixo: efeito[eixo] for eixo in (('x', 'y') if por_tras else ('y',)) if efeito.get(eixo) is not None}
    if not por_tras:
        pontos.setdefault('y', V['altura'])
    frente = _uma_linha(efeito.get('texto_frente')) if movimento == 'espia' else ''
    if (not texto or max(len(texto), len(frente)) > LIMITE or movimento not in MOVIMENTOS
            or efeito.get('fonte', 'bangers') not in FONTES or efeito.get('cor', 'dourado') not in CORES
            or efeito.get('tamanho', 'medio') not in TAMANHOS
            or any(not isinstance(valor, (int, float)) or not 0 <= valor <= 100 for valor in pontos.values())):
        raise ValueError(tr('efeitos.invalido'))
    return {'texto': texto, **({'texto_frente': frente} if frente else {}), 'movimento': movimento,
            'fonte': efeito.get('fonte', 'bangers'), 'tamanho': efeito.get('tamanho', 'medio'),
            'cor': efeito.get('cor', 'dourado'), **{eixo: float(valor) for eixo, valor in pontos.items()}}


# ------------------------------------------------------------------------------------------------ curvas

def _mola(t, freio=13, ritmo=22):
    """Passa do ponto e volta, cada vez menos."""
    return 0.0 if t <= 0 else 1 - math.exp(-freio * t) * math.cos(ritmo * t)


def _parte(t, duracao):
    return min(1.0, max(0.0, t / duracao))


def _freia(t, duracao):
    """Sai rápido e freia no fim."""
    return 1 - (1 - _parte(t, duracao)) ** 4


def _macio(t, duracao):
    p = _parte(t, duracao)
    return p * p * (3 - 2 * p)


# ---------------------------------------------------------------------------------------- lugar das palavras

def _quebrar(larguras, maximo):
    """Índices das palavras em cada linha, com no máximo ``maximo`` de largura."""
    linhas, atual, soma = [], [], 0.0
    for i, largura in enumerate(larguras):
        nova = soma + V['espaco'] + largura if atual else largura
        if atual and nova > maximo:
            linhas.append(atual)
            atual, soma = [i], largura
        else:
            atual, soma = [*atual, i], nova
    return [*linhas, atual] if atual else linhas


def _lado_a_lado(linha, larguras, altura):
    """[(índice, x do meio)] das palavras de uma linha centralizada em x = 0."""
    total = (sum(larguras[i] for i in linha) + V['espaco'] * (len(linha) - 1)) * altura
    x, lugares = -total / 2, []
    for i in linha:
        lugares.append((i, x + larguras[i] * altura / 2))
        x += (larguras[i] + V['espaco']) * altura
    return lugares


def _em_linhas(larguras, tamanho):
    """Frase em linhas do mesmo tamanho: {índice: (x, y, altura)} a partir do meio do bloco, e a altura do bloco.
    A letra encolhe se a frase passar de ``linhas`` linhas ou se uma palavra sozinha não couber."""
    return _em_bloco(larguras, TAMANHOS[tamanho], V['largura'], V['linhas'])


def _em_bloco(larguras, altura, largura, maximo):
    while altura > 8 and (max(larguras) * altura > largura or len(_quebrar(larguras, largura / altura)) > maximo):
        altura *= .95
    linhas, passo = _quebrar(larguras, largura / altura), altura * V['entrelinha']
    lugares = {i: (x, (n - (len(linhas) - 1) / 2) * passo, altura)
               for n, linha in enumerate(linhas) for i, x in _lado_a_lado(linha, larguras, altura)}
    return lugares, linhas, passo * (len(linhas) - 1) + altura


def _em_cartaz(larguras, letras, tamanho):
    """Cartaz: cada linha ocupa a largura toda, com a altura que ela pedir (até ``cartaz_altura`` da largura). Devolve os
    lugares como ``_em_linhas``, mais o meio de cada linha."""
    largura = V['cartaz'][tamanho]
    alvo = max(max(letras), round(math.sqrt(sum(letras) * 1.9)))
    linhas, conta = [], 0
    for i, quantas in enumerate(letras):
        if linhas and conta + 1 + quantas <= alvo:
            linhas[-1].append(i)
            conta += 1 + quantas
        else:
            linhas.append([i])
            conta = quantas
    soltos, meios, y = {}, [], 0.0
    for linha in linhas:
        total = sum(larguras[i] for i in linha) + V['espaco'] * (len(linha) - 1)
        altura = min(largura / total, largura * V['cartaz_altura'])
        soltos.update({i: (x, y + altura / 2, altura) for i, x in _lado_a_lado(linha, larguras, altura)})
        meios.append(y + altura / 2)
        y += altura * (1 + V['cartaz_vao'])
    total = y - altura * V['cartaz_vao']
    lugares = {i: (x, meio - total / 2, altura) for i, (x, meio, altura) in soltos.items()}
    return lugares, linhas, total, [meio - total / 2 for meio in meios]


def pecas(movimento, texto, frente=''):
    """O que se move em cada movimento: ([as peças, na ordem das contas], letras de cada palavra, e as do texto da frente)."""
    palavras, da_frente = texto.upper().split(), frente.upper().split()
    if movimento in POR_LETRA:
        lista = [letra for palavra in palavras for letra in palavra] + ([PONTO] if movimento == 'anel' else [])
    elif movimento in ('paredao', 'leque'):
        lista = [' '.join(palavras)]
    else:
        lista = palavras + ([letra for palavra in da_frente for letra in palavra] if movimento == 'espia' else [])
    return lista, [len(p) for p in palavras], [len(p) for p in da_frente] if movimento == 'espia' else []


def _letra_por_letra(larguras, letras, tamanho):
    """As letras no lugar de pouso: [(x, y, altura)] a partir do meio do bloco, a altura dele e as da palavra em destaque."""
    limites = [sum(letras[:k]) for k in range(len(letras) + 1)]
    folga = V['folga']
    por_palavra = [larguras[a:b] for a, b in pairwise(limites)]
    lugares, _, bloco = _em_linhas([sum(palavra) + folga * (len(palavra) - 1) for palavra in por_palavra], tamanho)
    soltas = []
    for k, palavra in enumerate(por_palavra):
        meio, y, altura = lugares[k]
        x = meio - (sum(palavra) + folga * (len(palavra) - 1)) * altura / 2
        for largura in palavra:
            soltas.append((x + largura * altura / 2, y, altura))
            x += (largura + folga) * altura
    forte = palavra_destacada(['x' * q for q in letras], None)
    return soltas, bloco, list(range(limites[forte], limites[forte + 1]))


def _pouso(cy, bloco):
    """Altura do meio do texto que pousa na frente: abaixo do rosto, sem descer até a legenda."""
    return min(cy + V['pouso'], V['pouso_maximo'], V['pouso_fundo'] - bloco / 2)


def _dentro(valor, minimo, maximo):
    return (minimo + maximo) / 2 if minimo > maximo else min(max(valor, minimo), maximo)


def _montar_volta(plano, tamanho, larguras, letras, duracao, cx, cy):
    v, util = V['volta'], duracao - plano['saida']
    lugares, bloco, fortes = _letra_por_letra(larguras, letras, tamanho)
    plano.update(lugares=lugares, fortes=fortes, cx=cx, cy=cy, pouso=_pouso(cy, bloco), viagem=min(v['viagem'], util * .5),
                 passo=min(v['passo'], util * .2 / len(larguras)))


def _montar_anel(plano, tamanho, larguras, letras, duracao, cx, cy):
    v, folga, espaco = V['anel'], V['folga'], V['espaco']
    raio, altura, meios, x, k = v['raios'][tamanho], v['alturas'][tamanho], [], 0.0, 0
    for quantas in [*letras, 1]:   # a última "palavra" é o ponto, entre o fim da frase e o começo da próxima
        for largura in larguras[k:k + quantas]:
            meios.append(x + largura / 2)
            x += largura + folga
        k += quantas
        x += espaco - folga
    volta = 2 * math.pi * raio
    vezes = max(1, math.floor(volta / (x * altura) + .5))
    cabe = min(1.05, volta / (x * altura * vezes))
    plano.update(meios=[2 * math.pi * meio / x / vezes for meio in meios], vezes=vezes, altura=altura * cabe, raio=raio,
                 fortes=list(range(len(larguras) - 1)), ritmo=max(1.0, 2 / duracao),
                 cx=_dentro(cx, raio + 40, LARGURA - raio - 40), cy=_dentro(cy + v['abaixo'], 250, 1500))


def _montar_espia(plano, tamanho, larguras, letras, duracao, cx, cy, frente):
    v, n = V['espia'], len(letras)
    palavras, soltas = larguras[:n], larguras[n:]
    # Metade de cada lado da cabeça, com as larguras o mais parecidas possível; uma palavra só vai para o lado mais livre.
    corte = min(range(1, n), key=lambda k: abs(sum(palavras[:k]) - sum(palavras[k:]))) if n > 1 else 1
    livre = {-1: cx - v['cabeca'], 1: LARGURA - cx - v['cabeca']}
    lados = [-1, 1] if n > 1 else [-1 if cx >= LARGURA / 2 else 1]
    lados = [lado if livre[lado] >= v['sobra'] else (1 if livre[1] >= livre[-1] else -1) for lado in lados]
    juntos, grupos = len(lados) == 2 and lados[0] == lados[1], []
    for k, (lado, (a, b)) in enumerate(zip(lados, ((0, corte), (corte, n)), strict=False)):
        lugares, linhas, bloco = _em_bloco(palavras[a:b], v['alturas'][tamanho], v['largura'], 3)
        meia = max(sum(palavras[a + i] for i in linha) + V['espaco'] * (len(linha) - 1) for linha in linhas) * lugares[0][2] / 2
        # Com os dois do mesmo lado, um fica em cima do outro.
        y = cy + ((-bloco / 2 - 70, bloco / 2 + 20)[k] if juntos else (-140, 0)[k])
        grupos.append({'de': a, 'lugares': [lugares[i] for i in range(b - a)], 'giro': 9 if lado < 0 else -8,
                       'x': _dentro(cx + lado * v['afasta'], 30 + meia, LARGURA - 30 - meia), 'y': _dentro(y, bloco / 2 + 40, ALTURA - 40 - bloco / 2),
                       'entra': k * min(.32, duracao * .08)})
    fortes, util = [palavra_destacada(['x' * q for q in letras], None)], duracao - plano['saida']
    plano.update(grupos=grupos, cx=cx, volta=duracao * .44 if frente else util - .22, soltas=[], fortes=fortes)
    if frente:
        lugares, bloco, da_frente = _letra_por_letra(soltas, frente, tamanho)
        cai = plano['volta'] + .25
        plano.update(soltas=lugares, pouso=_pouso(cy, bloco), cai=cai, passo=min(.035, (util - cai) * .4 / len(soltas)),
                     fortes=fortes + [n + i for i in da_frente])


def _montar_paredao(plano, tamanho, larguras, letras, duracao, cx, cy):
    v = V['paredao']
    altura = min(v['alturas'][tamanho], v['largura'] / larguras[0])
    entre = altura * v['entrelinha']
    lados = min(3, max(1, math.ceil((v['cobre'] / entre - 1) / 2)))
    plano.update(altura=altura, entre=entre, lados=lados, vao=(larguras[0] + .4) * altura, meia=larguras[0] * altura / 2, fortes=[0],
                 cy=max(cy + v['abaixo'], lados * entre + altura / 2 + 20))


def _montar_leque(plano, tamanho, larguras, letras, duracao, cx, cy):
    v = V['leque']
    altura = min(v['alturas'][tamanho], v['largura'] / larguras[0])
    entre = altura * v['entrelinha']
    lados = min(3, max(1, math.floor(v['cobre'] / entre)))
    plano.update(altura=altura, entre=entre, lados=lados, fortes=[0], cy=max(cy, lados * entre + altura / 2 + 20))


def montar(movimento, tamanho, y, larguras, letras, duracao, x=50, frente=()):
    """O plano do texto: onde cada peça (de ``pecas``) fica e quando entra. ``larguras``: em vezes a altura das maiúsculas;
    ``letras``: quantas letras tem cada palavra (``frente``: do texto da frente do Espia); ``x`` e ``y`` (% da tela): o meio
    do texto na altura ou, nos que passam por trás da pessoa, o meio da cabeça dela."""
    n, saida = len(larguras), min(V['saida'], duracao * .2)
    if movimento in ATRAS:
        plano = {'movimento': movimento, 'duracao': duracao, 'saida': saida}
        _MONTAR[movimento](plano, tamanho, larguras, letras, duracao, LARGURA * x / 100, ALTURA * y / 100,
                           **({'frente': frente} if movimento == 'espia' else {}))
        return plano
    passo = min(V['passo'], (duracao - saida) * .6 / n)
    plano = {'movimento': movimento, 'duracao': duracao, 'saida': saida, 'passo': passo, 'ritmo': passo / V['passo'],
             'quando': [i * passo for i in range(n)]}
    if movimento == 'montada':
        lugares, linhas, total, meios = _em_cartaz(larguras, letras, tamanho)
        zoom = min(1.0, V['cartaz_total'] / total)
        plano.update(meios=meios, zoom=zoom, abre=plano['quando'][-1] + (V['abre'] * plano['ritmo'] if len(linhas) > 1 else 0))
        # As linhas de cor alternam de baixo para cima: a última, que bate, é sempre colorida.
        fortes = {i for k, linha in enumerate(reversed(linhas)) if k % 2 == 0 for i in linha}
        bloco = total * zoom
    else:
        lugares, linhas, bloco = _em_linhas(larguras, tamanho)
        fortes = {palavra_destacada(['x' * q for q in letras], None)}
    plano.update(lugares=[lugares[i] for i in range(n)], linhas=linhas, fortes=sorted(fortes),
                 centro=min(max(ALTURA * y / 100, bloco / 2 + V['margem']), ALTURA - bloco / 2 - V['margem']))
    return plano


_MONTAR = {'volta': _montar_volta, 'anel': _montar_anel, 'espia': _montar_espia, 'paredao': _montar_paredao, 'leque': _montar_leque}


# ------------------------------------------------------------------------------------------- cada instante

def _estado(i, x, y, altura, escala=1.0, giro=0.0, alfa=1.0, janela=None, volta=0.0, luz=1.0, atras=False, vazado=False, copia=0):
    """``volta``: giro em torno do próprio eixo vertical, em graus; ``luz``: a cor escurece com a distância; ``atras``: vai na
    camada de trás da pessoa; ``vazado``: só o contorno, em branco; ``copia``: qual das repetições da mesma peça."""
    return {'i': i, 'x': x, 'y': y, 'altura': altura, 'escala': escala, 'giro': giro, 'alfa': alfa, 'janela': janela,
            'volta': volta, 'luz': luz, 'atras': atras, 'vazado': vazado, 'copia': copia}


def _some(plano, t):
    return 1 - _macio(t - (plano['duracao'] - plano['saida']), plano['saida'])


def _dando_a_volta(plano, t):
    v, fica = V['volta'], _some(plano, t)
    for i, (dx, dy, altura) in enumerate(plano['lugares']):
        s = t - i * plano['passo'] + 1 / FPS
        if s <= 0:
            continue
        k = _macio(s, plano['viagem'])
        angulo, pousa, d = math.radians(285 * (1 - k)), _macio(k - .68, .32), s - plano['viagem']
        x = plano['cx'] + 20 + v['raio'] * math.sin(angulo)
        y = plano['cy'] - v['sobe'] + v['desce'] * k
        onda = altura * .092 * math.sin(6 * d - i * .6) * _macio(d - .3, .4) if d > 0 else 0.0
        perto = (math.cos(angulo) + 1) / 2
        quica = 1 + .28 * math.exp(-8 * d) * math.sin(22 * d) if d > 0 else 1.0
        yield _estado(i, x + (LARGURA / 2 + dx - x) * pousa, y + (plano['pouso'] + dy - y) * pousa + onda, altura, (.62 + .38 * perto) * quica,
                      (4 if i % 2 else -4) * pousa - 14 * math.sin(angulo) * (1 - pousa), _parte(s, .08) * fica,
                      luz=.75 + .25 * perto, atras=math.cos(angulo) <= 0)


def _anel(plano, t):
    v, s, some = V['anel'], t * plano['ritmo'], 1 - _some(plano, t)
    abre = _freia(s, .7)
    raio, gira = plano['raio'] * abre * (1 + .5 * some), v['gira'] * t + 2.4 * (1 - _freia(s, 1.3))
    for copia in range(plano['vezes']):
        for i, meio in enumerate(plano['meios']):
            angulo = meio + 2 * math.pi * copia / plano['vezes'] - gira
            seno, cosseno = math.sin(angulo), math.cos(angulo)
            perto = (cosseno + 1) / 2
            yield _estado(i, plano['cx'] + raio * seno, plano['cy'] + (v['fundo'] * cosseno + v['inclina'] * seno) * abre, plano['altura'],
                          abre * (.7 + .42 * perto), -6, 1 - some, volta=math.degrees(angulo) % 360, luz=.45 + .55 * perto,
                          atras=cosseno <= 0, copia=copia)


def _espia(plano, t):
    volta = 1 - _macio(t - plano['volta'], .22)
    for grupo in plano['grupos']:
        s = t - grupo['entra']
        if s <= 0 or volta <= 0:
            continue
        fora = _mola(s, 9, 15) * volta
        escala, giro = .55 + .45 * fora, grupo['giro'] * fora
        a = math.radians(giro)
        for k, (dx, dy, altura) in enumerate(grupo['lugares']):
            dx, dy = dx * escala, dy * escala
            yield _estado(grupo['de'] + k, plano['cx'] + (grupo['x'] - plano['cx']) * fora + dx * math.cos(a) + dy * math.sin(a),
                          grupo['y'] + 60 * (1 - fora) - dx * math.sin(a) + dy * math.cos(a), altura, escala, giro,
                          _parte(s, .05), atras=True)
    n = sum(len(grupo['lugares']) for grupo in plano['grupos'])
    for i, (dx, dy, altura) in enumerate(plano['soltas']):
        s = t - plano['cai'] - i * plano['passo']
        if s <= 0:
            continue
        pulo = altura * .1 * math.sin(7 * s + i * .7) * _macio(s - .5, .4)
        yield _estado(n + i, LARGURA / 2 + dx, plano['pouso'] + dy - .06 * dx - 90 * (1 - _freia(s, .3)) + pulo, altura,
                      _mola(s + 1 / FPS, 11, 20), (5 if i % 2 else -5) + 3.4, _some(plano, t))


def _paredao(plano, t):
    v, vao, fica = V['paredao'], plano['vao'], _some(plano, t)
    for linha in range(-plano['lados'], plano['lados'] + 1):
        lado, s = 1 if linha % 2 else -1, t - .07 * (linha + plano['lados']) + 1 / FPS
        if s <= 0:
            continue
        chega = (1 - _freia(s, .5)) * 1500 * -lado
        # Cada linha começa num ponto da frase, e as cópias cobrem a tela de ponta a ponta.
        x = (LARGURA / 2 + lado * (v['corre'] * t - 330) + linha * vao * .37) % vao - vao
        copia = 0
        while x < LARGURA + plano['meia']:
            if x > -plano['meia']:
                yield _estado(0, x + chega, plano['cy'] + linha * plano['entre'], plano['altura'], alfa=fica, atras=True, vazado=linha % 2 != 0,
                              copia=100 * (linha + plano['lados']) + copia)
            x, copia = x + vao, copia + 1


def _leque(plano, t):
    s, fica, lados = t + 1 / FPS, _some(plano, t), plano['lados']
    abre = _freia(s - .16, .6)
    # As cópias primeiro: a do meio, cheia, fica por cima delas.
    for linha in sorted(range(-lados, lados + 1), key=lambda k: (-abs(k), k)):
        if linha and abre <= .02:
            continue
        onda = V['leque']['onda'] * math.sin(2.1 * s + linha * .9) * _macio(s - .3, 1.0)
        yield _estado(0, LARGURA / 2 + onda, plano['cy'] + linha * plano['entre'] * abre, plano['altura'], 1.0 if linha else 2.4 - 1.4 * _freia(s, .22),
                      alfa=(min(1.0, abre * 3) if linha else _parte(s, .06)) * fica, atras=True, vazado=linha != 0, copia=linha + lados)


def _quique(plano, t):
    sai = 1 - _macio(t - (plano['duracao'] - plano['saida']), plano['saida'])
    for i, (x, y, altura) in enumerate(plano['lugares']):
        # Dois quadros adiantada: na hora dela, a palavra já aparece.
        yield _estado(i, LARGURA / 2 + x, plano['centro'] + y, altura, _mola(t - plano['quando'][i] + 2 / FPS) * sai)


def _subindo(plano, t):
    sai = _macio(t - (plano['duracao'] - plano['saida']), plano['saida'])
    for i, (x, y, altura) in enumerate(plano['lugares']):
        meio, curso = plano['centro'] + y, altura * V['curso']
        desvio = (1 - _freia(t - plano['quando'][i], .38)) * curso - sai * curso
        # A janela deixa passar os acentos e corta a palavra na linha de baixo, de onde ela sai.
        yield _estado(i, LARGURA / 2 + x, meio + desvio, altura, janela=(meio - altura * .8, meio + altura * .58))


def _camera(plano, t):
    """(desvio x, y do cartaz no meio, zoom, giro): vai de linha em linha com a fala e no fim abre no cartaz todo."""
    perto = min(V['cartaz_perto'], 1.12)
    y, zoom, giro = plano['meios'][0], perto, 0.0
    paradas = [(plano['quando'][linha[0]] - .04, plano['meios'][k], perto, (0, -3, 3)[k % 3] if k else 0, .42)
               for k, linha in enumerate(plano['linhas'])][1:]
    if len(plano['linhas']) == 1:
        zoom = plano['zoom']
    else:
        paradas.append((plano['abre'], 0.0, plano['zoom'], 0.0, .75))
    for quando, *alvo, dura in paradas:
        if t >= quando:
            k = _freia(t - quando, dura * max(.35, plano['ritmo']))
            y, zoom, giro = y + (alvo[0] - y) * k, zoom + (alvo[1] - zoom) * k, giro + (alvo[2] - giro) * k
    bate = t - plano['quando'][-1] - .13
    treme = 26 * math.exp(-11 * bate) if bate > 0 else 0.0
    return treme * math.sin(bate * 95), y + treme * math.cos(bate * 80) * .8, zoom, giro


def _montada(plano, t):
    dx_camera, y_camera, zoom, giro = _camera(plano, t)
    a, some = math.radians(giro), 1 - _macio(t - (plano['duracao'] - plano['saida']), plano['saida'])
    linha_de = {i: k for k, linha in enumerate(plano['linhas']) for i in linha}
    for i, (x, y, altura) in enumerate(plano['lugares']):
        s = t - plano['quando'][i]
        if s < 0:
            continue
        escala, dx, alfa, torto = 1.0, 0.0, 1.0, 0.0
        entrada = 'bate' if i == len(plano['lugares']) - 1 else ('mola', 'cai', 'esquerda', 'direita')[linha_de[i] % 4]
        if entrada == 'mola':
            escala = _mola(s + 2 / FPS)
        elif entrada == 'cai':
            escala, alfa = 1.9 - .9 * _freia(s, .3), _parte(s, .08)
        elif entrada == 'bate':
            p = _parte(s, .13)
            escala, alfa, torto = 3.4 - 2.4 * p * p, _parte(s, .06), 9 * (1 - p)
        else:
            dx = (1 - _freia(s, .4)) * (-1250 if entrada == 'esquerda' else 1250)
        px, py = x + dx - dx_camera, y - y_camera
        yield _estado(i, LARGURA / 2 + zoom * (px * math.cos(a) + py * math.sin(a)),
                      plano['centro'] + zoom * (-px * math.sin(a) + py * math.cos(a)),
                      altura, escala * zoom, giro + torto, alfa * some)


_DESENHAR = {'quique': _quique, 'subindo': _subindo, 'montada': _montada, 'volta': _dando_a_volta, 'anel': _anel, 'espia': _espia,
             'paredao': _paredao, 'leque': _leque}


def no_instante(plano, t):
    """O que aparece ``t`` segundos depois do começo: um estado por peça à vista (o meio dela na tela, a altura das
    maiúsculas, a escala, o giro anti-horário em graus, a opacidade, a janela que a corta e o resto de ``_estado``)."""
    visiveis = []
    for estado in _DESENHAR[plano['movimento']](plano, t):
        cima, baixo = estado['janela'] or (-math.inf, math.inf)
        meia = estado['altura'] * estado['escala'] * .8
        if estado['escala'] > .02 and estado['alfa'] > .01 and estado['y'] + meia > cima and estado['y'] - meia < baixo:
            visiveis.append(estado)
    return visiveis


# ------------------------------------------------------------------------------------------------- vídeo

def _medida(fonte):
    """(arquivo da fonte no Pillow, altura das maiúsculas, soma e desvio das medidas do Windows, em unidades da fonte)."""
    from PIL import ImageFont
    arquivo = arquivo_da_fonte(FONTES[fonte][1])
    medidas = medidas_da_fonte(arquivo)
    letra = ImageFont.truetype(str(arquivo), medidas['upm'])
    maiuscula = -letra.getbbox('H', anchor='ls')[1]
    cima, baixo = medidas['win']
    # O libass centraliza a linha inteira: o meio das maiúsculas fica este tanto abaixo do meio dela.
    return letra, maiuscula, cima + baixo, (cima - baixo) / 2 - maiuscula / 2


def _escurecer(rgb, luz):
    return ''.join(f'{round(int(rgb[k:k + 2], 16) * luz):02X}' for k in (0, 2, 4))


def eventos(efeito, a, b, tempo=_tempo):
    """Linhas ``Dialogue`` do efeito, de ``a`` a ``b`` (s, no tempo do corte): {'atras': [...], 'frente': [...]}."""
    lista, letras, frente = pecas(efeito['movimento'], efeito['texto'], efeito.get('texto_frente', ''))
    letra, maiuscula, corpo, desvio = _medida(efeito['fonte'])
    plano = montar(efeito['movimento'], efeito['tamanho'], efeito.get('y', V['cabeca']), [letra.getlength(p) / maiuscula for p in lista],
                   letras, b - a, efeito.get('x', 50), frente)
    nome, cor = FONTES[efeito['fonte']][0], CORES[efeito['cor']]
    ultima = len(lista) - 1
    # O contorno separado do miolo: nas letras soltas, que ficam encostadas umas nas outras.
    soltas = efeito['movimento'] in POR_LETRA

    def comando(e):
        giro = math.radians(e['giro'])
        baixo = desvio / maiuscula * e['altura'] * e['escala']
        x, y = e['x'] - baixo * math.sin(giro), e['y'] - baixo * math.cos(giro)
        janela = '\\clip(0,%d,%d,%d)' % (round(e['janela'][0]), LARGURA, round(e['janela'][1])) if e['janela'] else ''
        volta = f"\\fry{e['volta']:.2f}" if e['volta'] else ''
        lugar = (f"\\an5\\pos({x:.2f},{y:.2f})\\fn{nome}\\fs{e['altura'] * corpo / maiuscula:.2f}"
                 f"\\fscx{e['escala'] * 100:.2f}\\fscy{e['escala'] * 100:.2f}\\frz{e['giro']:.2f}{volta}\\shad0"
                 f"\\alpha&H{round(255 * (1 - e['alfa'])):02X}&{janela}")
        borda = e['altura'] * V['contorno'] * min(1.3, e['escala'])
        if e['vazado']:
            return [(1, f"{lugar}\\1a&HFF&\\bord{borda * .45:.2f}\\3c{cor_ass(BRANCO)}")]
        tinta = cor_ass(_escurecer(cor if e['i'] in plano['fortes'] else BRANCO, e['luz']))
        if soltas or e['i'] >= len(letras) and frente:
            return [(1, f'{lugar}\\bord{borda:.2f}\\1c&H000000&\\3c&H000000&'), (2, f'{lugar}\\bord0\\1c{tinta}')]
        return [(2 if e['i'] == ultima else 1, f'{lugar}\\bord{borda:.2f}\\1c{tinta}\\3c&H000000&')]
    linhas, abertos = {'atras': [], 'frente': []}, {}

    def fechar(chave, ate):
        de, comandos = abertos.pop(chave)
        if tempo(de) != tempo(ate):
            linhas['atras' if chave[2] else 'frente'] += [
                f'Dialogue: {camada},{tempo(de)},{tempo(ate)},Default,,0,0,0,,{{{tags}}}{lista[chave[0]]}\n' for camada, tags in comandos]
    # Cada fatia começa no meio do intervalo entre dois quadros; as iguais seguidas viram uma só.
    for quadro in range(math.ceil((b - a) * FPS)):
        de = a + max(0.0, (quadro - .5) / FPS)
        atual = {(e['i'], e['copia'], e['atras']): comando(e) for e in no_instante(plano, quadro / FPS)}
        for chave in list(abertos):
            if atual.get(chave) != abertos[chave][1]:
                fechar(chave, de)
        for chave, comandos in atual.items():
            abertos.setdefault(chave, (de, comandos))
    for chave in list(abertos):
        fechar(chave, b)
    return linhas


def por_tras(efeitos):
    """Os textos animados que passam por trás da pessoa."""
    return [e for e in efeitos if e['tipo'] == 'animado' and e['movimento'] in ATRAS]


def escrever(pasta, efeitos, partes):
    """Grava em ``pasta`` os textos animados do corte: {'atras' ou 'frente': (arquivo, fontes usadas)}, só com as camadas que
    têm texto."""
    from core.efeitos import no_corte
    linhas, fontes = {'atras': [], 'frente': []}, set()
    for efeito, a, b in no_corte(efeitos, partes, ('animado',)):
        fontes.add(efeito['fonte'])
        for camada, novas in eventos(efeito, a, b).items():
            linhas[camada] += novas
    camadas = {}
    for camada, do_corte in linhas.items():
        if do_corte:
            arquivo = Path(pasta) / f'animado_{camada}.ass'
            arquivo.write_text(CABECALHO + ''.join(do_corte), encoding='utf-8')
            camadas[camada] = (arquivo, fontes)
    return camadas
