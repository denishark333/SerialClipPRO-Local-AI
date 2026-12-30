"""Legenda "Palavra forte": a frase entra pequena e branca, palavra por palavra junto com a fala, e uma palavra
chega grande, na cor escolhida. O bloco sobe devagar enquanto está na tela.

A palavra forte é a escolhida na Revisão ou, sem escolha, a mais longa fora das palavras comuns ("para", "with").
Dois ou três nomes próprios seguidos ("Pirate Bay") contam como uma palavra só.

Como no Texto animado (``core/texto_animado.py``), a legenda vai num ASS próprio, em pixels do corte (1080 x 1920). A
prévia da tela faz as mesmas contas em ``frontend/src/legendaForte.js``; ``tests/dados/efeitos_contas.json`` confere os
dois lados. As larguras do texto entram em vezes a altura das maiúsculas, para as contas não dependerem da fonte.
"""
import math
from pathlib import Path
import unicodedata

from core.efeitos_valores import VALORES
from core.palavras_juntas import presas
from core.subtitles import CORES, FONTES, _limpar, _tempo, filtro_desenhado
from core.texto_animado import ALTURA, BRANCO, CABECALHO, FPS, LARGURA, _medida
from core.titulo import cor_ass

V = VALORES['legenda_forte']
COMUNS = frozenset(V['comuns'].split())
#: Tamanho da letra da legenda em 100%, e a margem de cima e de baixo, em pixels do corte (24 e 10 de 288 da altura).
LETRA, MARGEM = 24 * ALTURA / 288, 10 * ALTURA / 288
#: Quanto custa separar um número do que ele conta: mais do que qualquer outra coisa na nota da frase.
SEPARAR = 60
#: Depois de entrar, a palavra só sobe: um evento a cada tantos quadros, com o \move no meio.
PASSO = 6


# ------------------------------------------------------------------------------------------------- texto

def forca(palavra):
    """Quanto a palavra serve para ser a forte: o número de letras, ou zero nas comuns e nas muito curtas."""
    letras = ''.join(c for c in unicodedata.normalize('NFD', palavra.lower()) if c.isalnum())
    return 0 if letras in COMUNS or len(letras) < 3 else len(letras)


def unidades(textos):
    """Os índices das palavras que andam juntas: cada uma sozinha, ou dois ou três nomes próprios seguidos."""
    def nome(i):
        return textos[i][:1].isupper() and forca(textos[i]) > 0
    saida, i = [], 0
    while i < len(textos):
        fim = i + 1
        while nome(i) and fim < len(textos) and nome(fim) and textos[fim - 1][-1] not in '.!?,;:':
            fim += 1
        # Uma fileira maior que isso é um título com iniciais maiúsculas, não um nome.
        junta = fim - i <= V['nomes']
        saida += [list(range(i, fim))] if junta else [[n] for n in range(i, fim)]
        i = fim
    return saida


def palavra_forte(textos, escolhida=None):
    """Posição, em ``unidades(textos)``, da palavra forte: a que tem o índice ``escolhida`` ou, sem escolha, a mais longa
    fora das comuns (a última, no empate)."""
    grupos = unidades(textos)
    if isinstance(escolhida, int) and 0 <= escolhida < len(textos):
        return next(k for k, indices in enumerate(grupos) if escolhida in indices)
    return max(range(len(grupos)), key=lambda k: (sum(forca(textos[i]) for i in grupos[k]), k))


def pecas(textos, escolhida=None):
    """O que se move, na ordem da fala: [(texto, índice da primeira palavra, 'antes' | 'forte' | 'depois')]. O fim de cada
    linha perde a vírgula e o ponto."""
    grupos = unidades(textos)
    k = palavra_forte(textos, escolhida)
    primeira, ultima = grupos[k][0], grupos[k][-1]

    def sem_ponto(texto):
        return texto.rstrip('.,;:') or texto
    return ([(sem_ponto(textos[i]) if i == primeira - 1 else textos[i], i, 'antes') for i in range(primeira)]
            + [(sem_ponto(' '.join(textos[i] for i in grupos[k])), primeira, 'forte')]
            + [(sem_ponto(textos[i]) if i == len(textos) - 1 else textos[i], i, 'depois') for i in range(ultima + 1, len(textos))])


def _termina(palavra, sinais='.!?'):
    """Fim de frase. As reticências não contam: a transcrição as usa quando a fala hesita ("de... de streaming")."""
    return palavra[-1] in sinais and not palavra.endswith('...')


def _nota(bloco, proxima):
    """Uma frase boa: a palavra forte no fim, umas quatro palavras e tempo para ler."""
    forcas = [sum(map(forca, p['word'].split())) for p in bloco]
    k = max(range(len(bloco)), key=lambda i: (forcas[i], i))
    n = len(bloco)
    na_tela = (proxima['start'] if proxima else bloco[-1]['end'] + .6) - bloco[0]['start']
    return (min(9, forcas[k]) + (3 if k == n - 1 else -(n - 1 - k)) - .8 * abs(n - 3.5) ** 1.3 - 6
            - 14 * max(0, .8 - na_tela) + (2 if _termina(bloco[-1]['word'], ',.!?') else 0))


def dividir(palavras, nota_da_frase=_nota, maximo=V['palavras']):
    """As frases deste estilo. Pausa e fim de frase sempre separam; entre eles, a divisão com a melhor soma das notas, com até
    ``maximo`` palavras em cada uma."""
    trechos, trecho, presa = [], [], [*presas([p['word'] for p in palavras]), False]
    for i, palavra in enumerate(palavras):
        trecho.append(palavra)
        proxima = palavras[i + 1] if i + 1 < len(palavras) else None
        if proxima is None or proxima['start'] - palavra['end'] >= V['pausa'] or _termina(palavra['word']):
            trechos.append((trecho, proxima, presa[i + 1 - len(trecho):i + 1]))
            trecho = []
    frases = []
    for trecho, depois, juntos in trechos:
        # Um nome de duas palavras nunca fica em duas frases.
        juntas = [{'start': trecho[u[0]]['start'], 'end': trecho[u[-1]]['end'], 'word': ' '.join(trecho[i]['word'] for i in u),
                   'de': trecho[u[0]:u[-1] + 1], 'presa': juntos[u[-1]]} for u in unidades([p['word'] for p in trecho])]
        melhores = [(0.0, [])]
        for fim in range(1, len(juntas) + 1):
            proxima = juntas[fim] if fim < len(juntas) else depois
            opcoes = [(melhores[a][0] + nota_da_frase(juntas[a:fim], proxima) - (SEPARAR if a and juntas[a - 1]['presa'] else 0), a)
                      for a in range(max(0, fim - maximo), fim)]
            nota, a = max(opcoes, key=lambda opcao: opcao[0])
            melhores.append((nota, [*melhores[a][1], juntas[a:fim]]))
        frases += [[p for junta in bloco for p in junta['de']] for bloco in melhores[-1][1]]
    return frases


def marcar(grupo):
    """As palavras da frase, com a marca na que foi escolhida na Revisão (``forte``: o índice dela no texto)."""
    escolhida, antes, marcadas = grupo.get('forte'), 0, []
    for palavra in grupo['palavras']:
        depois = antes + len(palavra['word'].split())
        marcadas.append({**palavra, 'forte': True} if isinstance(escolhida, int) and antes <= escolhida < depois else palavra)
        antes = depois
    return marcadas


# ------------------------------------------------------------------------------------------------- contas

def _quebrar(larguras, maximo):
    linhas, soma = [], 0.0
    for i, largura in enumerate(larguras):
        if linhas and soma + V['espaco'] + largura <= maximo:
            linhas[-1].append(i)
            soma += V['espaco'] + largura
        else:
            linhas.append([i])
            soma = largura
    return linhas


def _linhas(larguras, altura, maximo):
    """Linhas e altura da letra da frase pequena: numa linha só, se couber apertando um pouco; senão, em linhas parecidas."""
    if not larguras:
        return [], altura
    total = sum(larguras) + V['espaco'] * (len(larguras) - 1)
    if total * altura <= maximo / V['aperta']:
        return [list(range(len(larguras)))], min(altura, maximo / total)
    altura = min(altura, maximo / max(larguras))
    cabe = maximo / altura
    linhas = _quebrar(larguras, cabe)
    while cabe * .97 >= max(larguras) and len(_quebrar(larguras, cabe * .97)) == len(linhas):
        cabe *= .97
        linhas = _quebrar(larguras, cabe)
    return linhas, altura


def montar(papeis, larguras, maiuscula, escala=1.0):
    """Onde cada peça fica: {'lugares': [(x, y, altura das maiúsculas)], 'total': altura do bloco}, em pixels a partir do
    meio do bloco. ``maiuscula``: a altura das maiúsculas da legenda em 100%; ``larguras``: em vezes essa altura."""
    pequena, maximo = V['pequena'] * maiuscula * escala, V['largura'] * min(1.0, escala)
    k = papeis.index('forte')
    grande = min(V['forte'] * maiuscula * escala, maximo / larguras[k])
    blocos = [_linhas(larguras[:k], pequena, maximo), _linhas(larguras[k + 1:], pequena, maximo)]
    total = grande + sum(len(linhas) * altura * V['entrelinha'] for linhas, altura in blocos)
    lugares, y = [None] * len(papeis), -total / 2
    for n, (linhas, altura) in enumerate(blocos):
        passo = altura * V['entrelinha']
        for linha in linhas:
            meio = y + (altura / 2 if n == 0 else passo - altura / 2)
            soltas = [larguras[(k + 1 if n else 0) + i] for i in linha]
            x = -(sum(soltas) + V['espaco'] * (len(soltas) - 1)) * altura / 2
            for i, largura in zip(linha, soltas, strict=True):
                lugares[(k + 1 if n else 0) + i] = (x + largura * altura / 2, meio, altura)
                x += (largura + V['espaco']) * altura
            y += passo
        if n == 0:
            lugares[k] = (0.0, y + grande / 2, grande)
            y += grande
    return {'lugares': lugares, 'total': total, 'escala': escala}


def no_instante(plano, i, forte, entrada, ate, t):
    """Como a peça ``i`` está em ``t`` (s desde o começo da frase); None antes de ela ser falada ou depois de ``ate``."""
    s = t - entrada + 1 / FPS
    if s <= 0 or t > ate:
        return None
    x, y, altura = plano['lugares'][i]
    escala = plano['escala']
    entrou = 1 - (1 - min(1.0, s / V['entra'][forte])) ** 3
    some = max(0.0, 1 - (ate - t) / V['sai'])
    return {'x': x, 'y': y + (V['comeca'] - V['sobe'] * (1 - math.exp(-t / V['ritmo'])) + (1 - entrou) * V['vem'][forte]) * escala,
            'altura': altura, 'escala': V['cresce'] + (1 - V['cresce']) * entrou if forte else 1.0,
            'alfa': min(1.0, s / V['aparece'][forte]) * (1 - some),
            'desfoque': ((1 - entrou) * V['desfoque'][forte] + some * V['desfoque_saida']) * escala,
            'brilho': .5 + .5 * math.exp(-3 * max(0.0, s - .1))}


# ------------------------------------------------------------------------------------------------- vídeo

def _comandos(e, forte, cor, brilho, nome, corpo, desvio, seguinte=None):
    """[(camada, comandos do ASS)] de uma peça: a sombra, o brilho e o texto. ``seguinte``: o estado no fim do evento."""
    altura = e['altura']

    def y(estado):
        # O libass centraliza a linha inteira; ``desvio`` leva o meio das maiúsculas para o lugar.
        return estado['cy'] - desvio * altura * estado['escala']
    lugar = (f"\\pos({e['cx']:.2f},{y(e):.2f})" if seguinte is None
             else f"\\move({e['cx']:.2f},{y(e):.2f},{e['cx']:.2f},{y(seguinte):.2f})")
    comeco = (f"\\an5{lugar}\\fn{nome}\\fs{altura * corpo:.2f}\\fscx{e['escala'] * 100:.1f}\\fscy{e['escala'] * 100:.1f}\\shad0")

    def alfa(quanto):
        valores = [f"\\alpha&H{round(255 * (1 - max(0.0, min(1.0, estado['alfa'] * quanto(estado))))):02X}&"
                   for estado in (e, seguinte or e)]
        return valores[0] + (f'\\t({valores[1]})' if valores[1] != valores[0] else '')
    saida = [(0, f"{comeco}{alfa(lambda _: .62)}\\bord{altura * .07:.1f}\\blur{altura * .13:.1f}\\1c&H000000&\\3c&H000000&")]
    if forte and brilho:
        saida += [(1, f"{comeco}{alfa(lambda q: .75 * q['brilho'] + .12)}\\bord{altura * .05:.1f}\\blur{altura * .2:.1f}\\1c{cor}\\3c{cor}"),
                  (1, f"{comeco}{alfa(lambda q: .8 * q['brilho'])}\\bord{altura * .02:.1f}\\blur{altura * .06:.1f}\\1c{cor}\\3c{cor}")]
    tinta = cor if forte else cor_ass(BRANCO)
    return [*saida, (3 if forte else 2, f"{comeco}{alfa(lambda _: 1)}\\bord{altura * .028:.1f}\\blur{max(.6, e['desfoque']):.1f}"
                                        f"\\1c{tinta}\\3c&H101010&")]


def _centro(lugar, total):
    """Altura do meio do bloco na tela, para a posição de composition.posicao_da_legenda."""
    if lugar == 'topo':
        return MARGEM + total / 2
    if lugar is True:
        return ALTURA / 2
    return ALTURA * lugar if lugar else ALTURA - MARGEM - total / 2


def eventos(palavras, ate, opcoes, lugar):
    """Linhas ``Dialogue`` de uma frase; ``ate``: quando ela sai da tela (s, no tempo do corte)."""
    fonte = opcoes.get('fonte_legenda', 'bangers')
    letra, maiuscula, corpo, desvio = _medida(fonte)
    marcada = next((i for i, p in enumerate(palavras) if p.get('forte')), None)
    lista = pecas([p['word'].strip() for p in palavras], marcada)
    papeis = [papel for _, _, papel in lista]
    plano = montar(papeis, [max(.1, letra.getlength(texto) / maiuscula) for texto, _, _ in lista], LETRA * maiuscula / corpo,
                   opcoes.get('tamanho_legenda', 100) / 100)
    meio, inicio = _centro(lugar, plano['total']), palavras[0]['start']
    cor, linhas = cor_ass(CORES[opcoes.get('cor_legenda', 'amarelo')]), []

    def estado(i, entrada, quadro):
        e = no_instante(plano, i, papeis[i] == 'forte', entrada, ate - inicio, min(quadro / FPS, ate) - inicio)
        return e and {**e, 'cx': LARGURA / 2 + e['x'], 'cy': meio + e['y']}
    for i, (texto, primeira, papel) in enumerate(lista):
        forte = papel == 'forte'
        entrada = max(0.0, palavras[primeira]['start'] - inicio)
        q, ultimo = math.ceil((inicio + entrada) * FPS), math.ceil(ate * FPS)
        parada = q + math.ceil(V['entra'][forte] * FPS)
        saida = math.floor((ate - V['sai']) * FPS)
        while q < ultimo:
            # A entrada e a saída vão quadro a quadro; no meio, em que a peça só sobe, um evento serve para vários.
            anda = PASSO if q >= parada and q + PASSO <= saida else 1
            de, fim = max(0.0, (q - .5) / FPS), min(ate, (q + anda - .5) / FPS)
            agora = estado(i, entrada, q - .5 if anda > 1 else q)
            if agora and _tempo(de) != _tempo(fim):
                linhas += [f'Dialogue: {camada},{_tempo(de)},{_tempo(fim)},Default,,0,0,0,,{{{comandos}}}{_limpar(texto)}\n'
                           for camada, comandos in _comandos(agora, forte, cor, opcoes.get('brilho_legenda'), FONTES[fonte][0],
                                                             corpo / maiuscula, desvio / maiuscula,
                                                             estado(i, entrada, q + anda - .5) if anda > 1 else None)]
            q += anda
    return linhas


def filtro(pasta, grupos, opcoes, centro, duracao, pausas=()):
    """Grava em ``pasta`` a legenda do corte e devolve o filtro que a desenha; vazio sem nenhuma frase.

    ``grupos``: as palavras de cada frase, no tempo do corte; ``centro``: o de ``subtitles.escrever_ass``; ``pausas``: as
    repetições e os congelados (efeitos.inseridos), em que a legenda some."""
    grupos, linhas = [grupo for grupo in grupos if grupo], []
    for n, palavras in enumerate(grupos):
        fala = max(p['end'] for p in palavras)
        limites = [fala + V['fica'], duracao, *(a for a, _ in pausas if a >= fala - .05)]
        if n + 1 < len(grupos):
            limites.append(grupos[n + 1][0]['start'])
        inicio = palavras[0]['start']
        if min(limites) > inicio:
            linhas += eventos(palavras, min(limites), opcoes, centro(inicio) if callable(centro) else centro)
    if not linhas:
        return ''
    arquivo = Path(pasta) / 'legenda_forte.ass'
    arquivo.write_text(CABECALHO + ''.join(linhas), encoding='utf-8')
    return filtro_desenhado(arquivo, {opcoes.get('fonte_legenda', 'bangers')})
