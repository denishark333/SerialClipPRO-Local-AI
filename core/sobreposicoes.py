"""Desenhos do Editor (aba ③) por cima da imagem, no arquivo da legenda (ASS), no tempo do corte final.

- Seta: vermelha, com contorno preto, apontando para um ponto da tela e rondando em volta dele.
- Círculo: um traço vermelho desenhado do começo ao fim, imperfeito, como um rabisco à mão.
- Título temporário: o título no estilo da Marca do Canal, só num trecho, com uma entrada (instantânea,
  digitando, descendo com fade ou glitch).
- To Be Continued: a seta escura com o texto entrando pelo canto de baixo, durante a imagem congelada.

O desenho usa a tela da legenda (384 x 288 sobre o corte 1080 x 1920): as contas são feitas em pixels do
corte e convertidas para cada eixo, porque a escala horizontal e a vertical são diferentes.
"""
import math
import re

from core.efeitos_valores import VALORES

LARGURA, ALTURA = 1080, 1920
ESCALA_X, ESCALA_Y = 384 / LARGURA, 288 / ALTURA
#: Os desenhos que se mexem saem em fatias deste tamanho (s): um evento por fatia, 30 por segundo.
FATIA = 1 / 30
#: Seta: comprimento, largura da haste, largura e comprimento da ponta (px do corte), e como ela se mexe.
SETA = VALORES['seta']
#: Círculo: raio horizontal por tamanho (fração da largura do corte) e quanto tempo leva para ser desenhado.
TAMANHOS_CIRCULO = VALORES['circulo']['tamanhos']
DESENHO_CIRCULO = VALORES['circulo']['desenho']
#: Título temporário: entradas possíveis e o tempo de cada uma (s).
ENTRADAS = tuple(VALORES['titulo']['entradas'])
DIGITACAO_MAXIMA, DESCIDA, GLITCH = (VALORES['titulo'][nome] for nome in ('digitacao_maxima', 'descida', 'glitch'))
FATIA_GLITCH = 0.05
#: To Be Continued: posição da ponta da seta (px do corte) e o tempo da entrada pelo lado direito (no meme, ~0,13 s).
PONTA_CONTINUA, ENTRADA_CONTINUA = tuple(VALORES['continua']['ponta']), VALORES['continua']['entrada']
TEXTO_CONTINUA = 'To Be Continued'


def _ass(x, y):
    return x * ESCALA_X, y * ESCALA_Y


def _desenho(pontos):
    """Polígono em px do corte → comando de desenho do ASS."""
    convertidos = [_ass(x, y) for x, y in pontos]
    inicio, *resto = convertidos
    return f'm {inicio[0]:.2f} {inicio[1]:.2f} l ' + ' '.join(f'{x:.2f} {y:.2f}' for x, y in resto)


def _contorno(px):
    """Borda de ``px`` pixels do corte nos dois eixos (a tela da legenda tem escalas diferentes)."""
    return f'\\xbord{px * ESCALA_X:.2f}\\ybord{px * ESCALA_Y:.2f}'


def _linha(camada, de, ate, tempo, tags, texto):
    return f'Dialogue: {camada},{tempo(de)},{tempo(ate)},Default,,0,0,0,,{{{tags}}}{texto}\n'


def _fatias(a, b):
    instante = a
    while instante < b - 1e-3:
        proximo = min(b, instante + FATIA)
        yield instante, proximo
        instante = proximo


# ----------------------------------------------------------------------------------------------- seta

def _forma_da_seta(alvo, angulo, distancia):
    """Pontos da seta com a ponta a ``distancia`` px do ``alvo``, apontando na direção ``angulo``."""
    c, h, p, k = SETA['comprimento'], SETA['haste'] / 2, SETA['ponta'] / 2, SETA['cabeca']
    local = [(0, 0), (-k, -p), (-k, -h), (-c, -h), (-c, h), (-k, h), (-k, p)]
    ux, uy = math.cos(angulo), math.sin(angulo)
    tx, ty = alvo[0] - ux * distancia, alvo[1] - uy * distancia
    return [(tx + x * ux - y * uy, ty + x * uy + y * ux) for x, y in local]


def _direcao_da_seta(alvo):
    """A seta vem do lado do meio da tela (onde há espaço); com o alvo no meio, de cima e da direita."""
    vx, vy = LARGURA / 2 - alvo[0], ALTURA / 2 - alvo[1]
    if math.hypot(vx, vy) < 160:
        vx, vy = 1, -1
    return math.atan2(-vy, -vx)


def pontos_da_seta(alvo, t):
    """A seta ``t`` segundos depois de aparecer: entra rápido, aponta para o ponto e fica rondando (balança em
    volta dele e chega perto e longe), sempre com a ponta virada para ele. Igual a setaNoTempo da tela."""
    s = SETA
    entrada = min(1.0, t / s['entrada'])
    angulo = _direcao_da_seta(alvo) + s['balanco'] * math.sin(2 * math.pi * t / s['periodo_balanco'])
    distancia = (s['distancia'] + s['ronda'] * (1 + math.sin(2 * math.pi * t / s['periodo_ronda'])) / 2
                 + (1 - entrada) ** 2 * s['chegada'])
    return _forma_da_seta(alvo, angulo, distancia)


def seta(efeito, a, b, tempo):
    """A seta no vídeo, do começo ao fim do bloco (veja ``pontos_da_seta``)."""
    alvo = (efeito.get('x', 50) / 100 * LARGURA, efeito.get('y', 50) / 100 * ALTURA)
    linhas = []
    for de, ate in _fatias(a, b):
        desenho = _desenho(pontos_da_seta(alvo, de - a))
        linhas.append(_linha(4, de, ate, tempo, f'\\an7\\pos(0,0)\\1c&H1A1AFF&\\3c&H000000&{_contorno(11)}\\shad0\\p1', desenho))
    return linhas


# --------------------------------------------------------------------------------------------- círculo

def _caminho_do_circulo(centro, raio):
    """O traço de um círculo à mão: um pouco mais de uma volta, com o raio ondulando e abrindo no fim (não
    fecha certinho) — [(x, y)] em px."""
    pontos, total = [], 84
    for k in range(total + 1):
        f = k / total
        angulo = math.radians(-110) - 2 * math.pi * 1.1 * f
        onda = 1 + 0.05 * math.sin(3 * angulo + 1.3) + 0.03 * math.sin(5 * angulo) + 0.07 * f
        pontos.append((centro[0] + raio * onda * math.cos(angulo), centro[1] + raio * 0.82 * onda * math.sin(angulo)))
    return pontos


def _traco(pontos, largura):
    """Polígono de um traço com ``largura`` px, afinando nas pontas, ao longo de ``pontos``."""
    if len(pontos) < 2:
        return []
    esquerda, direita, n = [], [], len(pontos)
    for i, (x, y) in enumerate(pontos):
        ax, ay = pontos[max(0, i - 1)]
        bx, by = pontos[min(n - 1, i + 1)]
        dx, dy = bx - ax, by - ay
        tamanho = math.hypot(dx, dy) or 1
        nx, ny = -dy / tamanho, dx / tamanho
        meia = largura / 2 * max(0.3, min(1.0, i / 6, (n - 1 - i) / 6))
        esquerda.append((x + nx * meia, y + ny * meia))
        direita.append((x - nx * meia, y - ny * meia))
    return esquerda + direita[::-1]


def circulo(efeito, a, b, tempo):
    """O círculo sendo desenhado em DESENHO_CIRCULO segundos (ou na metade do bloco, se ele for curto) e
    depois parado até o fim do bloco."""
    centro = (efeito.get('x', 50) / 100 * LARGURA, efeito.get('y', 50) / 100 * ALTURA)
    caminho = _caminho_do_circulo(centro, TAMANHOS_CIRCULO.get(efeito.get('tamanho'), TAMANHOS_CIRCULO['medio']) * LARGURA)
    tags = '\\an7\\pos(0,0)\\1c&H2020F0&\\bord0\\shad0\\blur0.6\\p1'
    desenho = min(DESENHO_CIRCULO, (b - a) / 2)
    linhas = []
    for de, ate in _fatias(a, a + desenho):
        parte = caminho[:max(2, round(len(caminho) * min(1.0, (ate - a) / desenho)))]
        linhas.append(_linha(4, de, ate, tempo, tags, _desenho(_traco(parte, 26))))
    linhas.append(_linha(4, a + desenho, b, tempo, tags, _desenho(_traco(caminho, 26))))
    return linhas


# ---------------------------------------------------------------------------------- título temporário

_TEMPO_ASS = re.compile(r'(\d+):(\d\d):(\d\d)\.(\d\d)')


def _segundos(texto):
    h, m, s, cs = map(int, _TEMPO_ASS.fullmatch(texto).groups())
    return h * 3600 + m * 60 + s + cs / 100


def _partes(linha):
    """Dialogue → (camada, início, fim, cabeçalho até o texto, texto)."""
    cabeca, texto = linha.split(',,0,0,0,,', 1)
    camada, de, ate = cabeca.split(': ', 1)[1].split(',')[:3]
    return int(camada), _segundos(de), _segundos(ate), texto.rstrip('\n')


def _digitado(texto, duracao_ms, antes=0, total=None):
    """O texto com cada letra aparecendo na sua vez: transparente até o seu instante (as transparências
    originais, como a sombra do adesivo, voltam no fim). Num título de várias linhas, cada linha é um evento:
    ``antes`` é quantas letras vêm nas linhas de cima e ``total`` as letras do título todo, para a digitação
    seguir de uma linha para a outra em vez de todas começarem juntas."""
    sombra = re.search(r'\\4a&H([0-9A-F]{2})&', texto)
    volta = f'\\1a&H00&\\3a&H00&\\4a&H{sombra.group(1) if sombra else "00"}&'
    passo = duracao_ms / max(1, total if total is not None else len(_letras(texto)))
    saida, n, i = [], antes, 0
    while i < len(texto):
        if texto[i] == '{':
            fim = texto.index('}', i) + 1
            saida.append(texto[i:fim])
            i = fim
            continue
        if texto.startswith('\\N', i):
            saida.append('\\N')
            i += 2
            continue
        instante = round(n * passo)
        saida.append(f'{{\\1a&HFF&\\3a&HFF&\\4a&HFF&\\t({instante},{instante + 1},{volta})}}{texto[i]}')
        n += 1
        i += 1
    return ''.join(saida)


def _letras(texto):
    return re.sub(r'\{[^}]*\}', '', texto).replace('\\N', '')


def _linhas_digitadas(linhas):
    """Letras antes de cada linha do título e o total: {altura da linha: letras antes}, total. As camadas de
    uma mesma linha (o contorno e a letra do adesivo) ficam na mesma altura e contam uma vez."""
    por_altura = {}
    for linha in linhas:
        texto = _partes(linha)[3]
        posicao = re.search(r'\\pos\([\d.]+,([\d.]+)\)', texto)
        if '\\p1' not in texto and posicao:
            por_altura.setdefault(float(posicao.group(1)), len(_letras(texto)))
    antes, soma = {}, 0
    for altura in sorted(por_altura):
        antes[altura] = soma
        soma += por_altura[altura]
    return antes, soma


def titulo_nos_trechos(linhas, trechos, tempo):
    """As linhas do título do corte (que cobrem o corte inteiro) só nos ``trechos`` [(de, até)]."""
    saida = []
    for linha in linhas.splitlines():
        camada, _, _, texto = _partes(linha)
        saida += [f'Dialogue: {camada},{tempo(a)},{tempo(b)},Default,,0,0,0,,{texto}\n' for a, b in trechos]
    return ''.join(saida)


def texto_temporario(efeito, a, b, tempo, opcoes, linha_titulo):
    """O título temporário no estilo do título da Marca do Canal (``opcoes``), de ``a`` a ``b``, com a
    entrada escolhida. ``linha_titulo`` monta as linhas do título (core.subtitles)."""
    linhas = linha_titulo(efeito['texto'], b - a, {**opcoes, 'mostrar_titulo': True}).splitlines()
    entrada = efeito.get('entrada', 'instantanea')
    letras_antes, letras = _linhas_digitadas(linhas)
    saida = []
    for linha in linhas:
        camada, de, ate, texto = _partes(linha)
        de, ate = de + a, ate + a
        forma = '\\p1' in texto
        tags_extra = ''
        if entrada == 'descendo':
            posicao = re.search(r'\\pos\(([\d.]+),([\d.]+)\)', texto)
            x, y = posicao.groups()
            texto = texto.replace(posicao.group(0), f'\\move({x},{float(y) - 120:.2f},{x},{y},0,{round(DESCIDA * 1000)})', 1)
            tags_extra = '\\fad(350,150)'
        elif entrada == 'digitando' and not forma:
            altura = float(re.search(r'\\pos\([\d.]+,([\d.]+)\)', texto).group(1))
            texto = _digitado(texto, min(DIGITACAO_MAXIMA, (ate - de) * 0.6) * 1000, letras_antes.get(altura, 0), letras)
        elif entrada == 'glitch':
            saida += _glitch(camada, de, min(ate, de + GLITCH), texto, tempo, forma)
            de = min(ate, de + GLITCH)
        if tags_extra:
            texto = '{' + tags_extra + '}' + texto
        saida.append(f'Dialogue: {camada + 4},{tempo(de)},{tempo(ate)},Default,,0,0,0,,{texto}\n')
    return saida


#: Glitch: deslocamento de cada faixa do título (unidades da tela da legenda) em cada fatia; a fatia com
#: todas em zero deixa o título inteiro por um instante, como o sinal voltando.
SALTOS_GLITCH = ((-14, 9, -5), (11, -7, 13), (0, 0, 0), (-8, 15, -11), (16, -12, 6), (-5, 4, -15), (0, 0, 0),
                 (9, -16, 8), (-12, 6, 14), (5, -9, -6), (0, 0, 0), (-3, 7, -4))
#: As três faixas do título, em altura (unidades da tela da legenda, a partir do meio da linha).
FAIXAS_GLITCH = ((-60, -6), (-6, 7), (7, 60))


def _so_tags(texto, extra):
    """O texto com ``extra`` no fim do primeiro bloco de comandos (vale por cima dos dele) e sem as trocas de cor
    no meio da frase (a cópia colorida fica toda de uma cor)."""
    corpo = re.sub(r'\\[13]c&H[0-9A-Fa-f]+&', '', texto)
    return corpo.replace('}', extra + '}', 1)


def _glitch(camada, de, ate, texto, tempo, forma):
    """Entrada em glitch, como uma falha de sinal: em fatias curtas, o título se parte em três faixas que
    escorregam para lados diferentes (a caixa ou a tarja junto) e, no texto, cópias vermelha e ciano saem por
    cima, deslocadas. De vez em quando o título volta inteiro por uma fatia."""
    posicao = re.search(r'\\pos\(([\d.]+),([\d.]+)\)', texto)
    x, y = map(float, posicao.groups())
    linhas, k, instante = [], 0, de
    while instante < ate - 1e-3:
        proximo = min(ate, instante + FATIA_GLITCH)
        saltos = SALTOS_GLITCH[k % len(SALTOS_GLITCH)]
        quando = f'{tempo(instante)},{tempo(proximo)}'
        for (topo, base), salto in zip(FAIXAS_GLITCH, saltos, strict=True):
            faixa = texto.replace(posicao.group(0), f'\\pos({x + salto:.2f},{y:.2f})', 1)
            faixa = faixa.replace('}', f'\\clip(0,{y + topo:.2f},384,{y + base:.2f})}}', 1)
            linhas.append(f'Dialogue: {camada + 4},{quando},Default,,0,0,0,,{faixa}\n')
        if not forma and any(saltos):
            for cor, lado in (('&H3030FF&', 7), ('&HFFFF30&', -7)):
                copia = texto.replace(posicao.group(0), f'\\pos({x + saltos[1] + lado:.2f},{y:.2f})', 1)
                copia = _so_tags(copia, f'\\1c{cor}\\1a&H50&\\3a&HFF&\\4a&HFF&\\bord0\\shad0')
                linhas.append(f'Dialogue: {camada + 5},{quando},Default,,0,0,0,,{copia}\n')
        instante = proximo
        k += 1
    return linhas


# --------------------------------------------------------------------------------------- to be continued

def formas_continua():
    """A seta do To Be Continued como no meme, apontando para a esquerda, com a ponta em (0, 0) e o meio da
    altura em y = 0: o corpo com a cabeça e os dois recortes inclinados depois dele ([pontos] em px)."""
    return [[tuple(ponto) for ponto in forma] for forma in VALORES['continua']['formas']]


#: Meio do texto na seta (px, a partir da ponta).
TEXTO_NA_SETA = (452, 2)


def continua(inicio_congelado, fim_congelado, tempo, fonte):
    """A seta preta de contorno branco com 'To Be Continued' entra rápido pela direita e para no canto de
    baixo, à esquerda, enquanto a imagem está congelada (o fim da entrada é a virada da música). ``fonte``: o
    nome da fonte de letra à mão no ASS."""
    px, py = PONTA_CONTINUA
    desenho = ' '.join(_desenho([(px + x, py + y) for x, y in forma]) for forma in formas_continua())
    caminho = (LARGURA - px + 60) * ESCALA_X
    movimento = round(ENTRADA_CONTINUA * 1000)
    tx, ty = _ass(px + TEXTO_NA_SETA[0], py + TEXTO_NA_SETA[1])
    return [
        _linha(5, inicio_congelado, fim_congelado, tempo,
               f'\\an7\\move({caminho:.2f},0,0,0,0,{movimento})\\1c&H000000&\\3c&HFFFFFF&{_contorno(6)}\\shad0\\p1', desenho),
        _linha(6, inicio_congelado, fim_congelado, tempo,
               f'\\an5\\move({tx + caminho:.2f},{ty:.2f},{tx:.2f},{ty:.2f},0,{movimento})\\fn{fonte}\\fs15.5'
               f'\\1c&HFFFFFF&\\bord0\\shad0', TEXTO_CONTINUA),
    ]
