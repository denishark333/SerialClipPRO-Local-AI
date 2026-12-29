"""O corte desmontado em faixas, para continuar a edição em outro programa.

Transforma a base da Revisão (``original.mp4`` + ``dados.json``) numa linha do tempo: que pedaço do original
aparece, quando, e em que lugar da tela, mais os textos editáveis. Não sabe nada do programa de destino: quem
grava o formato de cada um é outro módulo (``core/capcut.py``).

As posições saem das mesmas regras do render (``core/composition``, ``core/titulo``, ``core/branding``). Cada
faixa de vídeo é uma lista de clipes, um por plano:

* ``fonte``: ``video`` (o original), ``fundo`` (o original desfocado; ``desfoque`` diz quantas vezes menor é a cópia
  em que o desfoque é feito), ``quadro`` (a ``imagem`` video ou fundo parada no ``instante``), ``marca`` ou ``cor``
  (uma cor lisa, ``cor`` em RRGGBBAA);
* ``origem`` (início e fim no original, em s), ``inicio`` e ``duracao`` no corte, ``velocidade`` (2 = o dobro);
* ``recorte`` (w, h, x, y em px da fonte) e ``caixa`` (w, h, x, y em px da tela 1080 x 1920);
* ``animacao``: [(s do clipe, x e y do centro na tela, ampliação da caixa)] quando a imagem acompanha um rosto, no
  zoom e no tremor.

A primeira faixa cobre o corte inteiro, sem buracos; o som vem só da faixa ``video``. Cada texto já vem com as
linhas quebradas e a altura da linha de base.
"""
from bisect import bisect_left
from itertools import pairwise
import math

import numpy as np

from core.branding import caixa_da_marca
from core.cenas_fala import janelas, lugar_da_legenda
from core.composition import (ALTURA_PODCAST, ALTURA_WEBCAM, LIMITES_LADO, TOLERANCIA_16_9, foco_horizontal,
                              medidas_do_template, modo_podcast, modo_template, opcoes_no_template, posicao_da_legenda,
                              quadros_do_plano, retangulo, template_do_config, trechos_sem_divisao)
from core.efeitos import camera_em_pontos, duracao_final, duracao_parte, no_corte, trechos_do_titulo
from core.subtitles import CORES, FONTES, LARGURA_UTIL, fonte_do_titulo, texto_titulo
from core.titulo import (ENTRELINHA_ESTILO, arquivo_da_fonte, largura_texto, linhas_do_titulo, medidas_da_fonte,
                         palavra_destacada, quebrar, texto_escuro)

LARGURA, ALTURA = 1080, 1920
#: Pixels de uma unidade do ASS (área 384 x 288) na vertical, que é a escala das letras, e na horizontal.
PX_LETRA, PX_LARGURA = ALTURA / 288, LARGURA / 384
#: Margem do estilo do ASS (10 unidades) para a legenda no topo e embaixo.
MARGEM = 10 * PX_LETRA
#: Contorno da legenda e do título simples (Outline=2.5 no render), em px.
CONTORNO = 2.5 * PX_LETRA
TELA = (LARGURA, ALTURA, 0, 0)
#: A barra atrás do título no estilo tarja (RRGGBBAA).
COR_TARJA = '000000EF'


def preencher(area, largura, altura, foco=.5, centro=None):
    """A parte da ``area`` (w, h, x, y em px da fonte) que enche ``largura`` x ``altura`` sem distorcer: a mesma
    que sobra do scale=increase + crop do render. A sobra lateral é repartida pelo ``foco`` (0 a 1) ou deixa o
    ``centro`` (px da fonte) no meio, sem sair da área."""
    w, h, x, y = area
    if w * altura > h * largura:
        nova = h * largura / altura
        if centro is not None:
            return nova, h, min(x + w - nova, max(x, centro - nova / 2)), y
        return nova, h, x + (w - nova) * foco, y
    nova = w * altura / largura
    return w, nova, x, y + (h - nova) / 2


def caber(area, largura, altura):
    """(w, h) da ``area`` inteira dentro de ``largura`` x ``altura``, sem distorcer."""
    escala = min(largura / area[0], altura / area[1])
    return area[0] * escala, area[1] * escala


def _camada(nome, fonte, recorte, caixa, **resto):
    return {'nome': nome, 'fonte': fonte, 'recorte': recorte, 'caixa': caixa, 'som': False, **resto}


def percurso(caminho, janela, minimo, maximo, largura):
    """[(t, x)] em px da fonte: a borda esquerda da ``janela`` que segue o rosto sem sair de ``minimo`` a ``maximo``.

    ``caminho``: [(t, centro do rosto em fração da largura)], ligado por retas. Onde uma reta cruza um limite entra
    um ponto a mais: a janela encosta e para ali, como no render.
    """
    livre = [(t, cx * largura - janela / 2) for t, cx in caminho]
    limites, pontos = (minimo, maximo - janela), livre[:1]
    for (t0, x0), (t1, x1) in pairwise(livre):
        cruzados = [t0 + (t1 - t0) * (limite - x0) / (x1 - x0) for limite in limites if (x0 - limite) * (x1 - limite) < 0]
        pontos += [(t, x0 + (x1 - x0) * (t - t0) / (t1 - t0)) for t in sorted(cruzados)] + [(t1, x1)]
    return [(t, min(limites[1], max(limites[0], x))) for t, x in pontos]


def _acompanhando(nome, recorte, caixa, pontos, **resto):
    """A camada que segue um rosto: o recorte cobre todo o percurso e a imagem desliza, com a sobra fora da tela.
    Só serve para caixas da largura da tela."""
    w, h, _, y = recorte
    esquerda, direita = min(x for _, x in pontos), max(x for _, x in pontos) + w
    if direita - esquerda - w < 1:   # o rosto anda, mas a janela está encostada no limite: imagem parada
        return _camada(nome, 'video', (w, h, esquerda, y), caixa, **resto)
    escala = caixa[0] / w
    largura = (direita - esquerda) * escala
    movimento = [(t, (esquerda - x) * escala + largura / 2) for t, x in pontos]
    return _camada(nome, 'video', (direita - esquerda, h, esquerda, y),
                   (largura, caixa[1], movimento[0][1] - largura / 2, caixa[3]), movimento=movimento, **resto)


def _tela_cheia(config, dados, largura, altura):
    """Um corte vertical único: no rosto do plano, acompanhando se ele anda, ou na posição escolhida."""
    dados, tela = dados or {}, (largura, altura, 0, 0)
    rosto, caminho = dados.get('rosto'), dados.get('caminho')
    recorte = preencher(tela, LARGURA, ALTURA, foco_horizontal(config) / 100, rosto['cx'] * largura if rosto else None)
    if rosto and caminho:
        return [_acompanhando('video', recorte, TELA, percurso(caminho, recorte[0], 0, largura, largura), som=True)]
    return [_camada('video', 'video', recorte, TELA, som=True)]


def _podcast_dividido(config, dados, largura, altura):
    """As duas pessoas empilhadas, cada uma numa metade da tela."""
    ordem = ('direita', 'esquerda') if config.get('podcast_direita_em_cima') else ('esquerda', 'direita')
    quadros = quadros_do_plano(config, 'dividido', dados, largura, altura)
    caminhos, camadas = (dados or {}).get('caminho') or {}, []
    for lado, nome, y in zip(ordem, ('video', 'pessoa_baixo'), (0, ALTURA_PODCAST), strict=True):
        recorte, caixa = preencher(quadros[lado], LARGURA, ALTURA_PODCAST), (LARGURA, ALTURA_PODCAST, 0, y)
        if caminhos.get(lado):
            minimo, maximo = (round(v / 100 * largura) for v in LIMITES_LADO[lado])
            pontos = percurso(caminhos[lado], recorte[0], minimo, maximo, largura)
            camadas.append(_acompanhando(nome, recorte, caixa, pontos, som=y == 0))
        else:
            camadas.append(_camada(nome, 'video', recorte, caixa, som=y == 0))
    return camadas


def _webcam_conteudo(config, cena, largura, altura):
    """A webcam em cima e o conteúdo embaixo. ``cena``: o quadro da webcam neste plano, se ela mudou de lugar."""
    conteudo = retangulo(config.get('crop_jogo') or {}, largura, altura)
    foco = (cena or {}).get('foco_conteudo')
    restante = ALTURA - ALTURA_WEBCAM
    camadas = [_camada('video', 'video', preencher(conteudo, LARGURA, restante, foco_horizontal(config) / 100,
                                                   None if foco is None else foco * largura),
                       (LARGURA, restante, 0, ALTURA_WEBCAM), som=True)]
    camera = retangulo(cena or config.get('crop_webcam') or {}, largura, altura)
    faixa, cheia = (LARGURA, ALTURA_WEBCAM, 0, 0), preencher(camera, LARGURA, ALTURA_WEBCAM)
    if abs((camera[0] / camera[1]) / (16 / 9) - 1) <= TOLERANCIA_16_9:
        return [*camadas, _camada('webcam', 'video', cheia, faixa)]
    w, h = caber(camera, LARGURA, ALTURA_WEBCAM)
    return [*camadas, _camada('fundo_webcam', 'fundo', cheia, faixa, desfoque=2),
            _camada('webcam', 'video', camera, (w, h, (LARGURA - w) / 2, (ALTURA_WEBCAM - h) / 2))]


def _sobre_fundo(config, largura, altura):
    """O vídeo inteiro no meio da tela (Vídeo inteiro) ou no template, com o recorte da tela se estiver ligado."""
    tela, desfocado = (largura, altura, 0, 0), _camada('fundo', 'fundo', preencher((largura, altura, 0, 0), LARGURA, ALTURA),
                                                       TELA, desfoque=4)
    def liso(cor):
        return _camada('fundo', 'cor', None, TELA, cor=f'{cor}FF')
    if not modo_template(config):
        w, h = caber(tela, LARGURA, ALTURA)
        return [liso('000000') if config.get('fundo_inteiro') == 'preto' else desfocado,
                _camada('video', 'video', tela, (w, h, (LARGURA - w) / 2, (ALTURA - h) / 2), som=True)]
    cor, medidas = template_do_config(config)['fundo'], medidas_do_template(config, largura, altura)
    camadas = [liso(cor) if cor else desfocado, _camada('video', 'video', tela, medidas['video'], som=True)]
    if medidas['recorte']:
        camadas.append(_camada('recorte', 'video', medidas['origem'], medidas['recorte']))
    return camadas


def camadas(config, largura, altura, perfil=None, dados=None):
    """As imagens de um plano, de baixo para cima. ``perfil`` e ``dados``: os do segmento, como no render."""
    if modo_podcast(config):
        if (perfil or config.get('perfil_podcast')) == 'centralizado':
            return _tela_cheia(config, dados, largura, altura)
        return _podcast_dividido(config, dados, largura, altura)
    if perfil in ('close', 'conteudo'):
        return _tela_cheia(config, dados, largura, altura)
    if config.get('modo_estudio_ativo') and (config.get('crop_webcam') or {}).get('w', 0) > 0:
        return _webcam_conteudo(config, dados, largura, altura)
    if config.get('enquadramento_vertical') == 'inteiro' or modo_template(config):
        return _sobre_fundo(config, largura, altura)
    return _tela_cheia(config, None, largura, altura)


def linhas_equilibradas(texto, arquivo, tamanho, largura_maxima):
    """As linhas da legenda como o libass quebra: em duas, a divisão com as linhas mais parecidas."""
    linhas = quebrar(texto, arquivo, tamanho, largura_maxima)
    if len(linhas) != 2:
        return linhas
    palavras = texto.split()
    opcoes = [(' '.join(palavras[:n]), ' '.join(palavras[n:])) for n in range(1, len(palavras))]
    return list(min(opcoes, key=lambda par: max(largura_texto(linha, arquivo, tamanho) for linha in par)))


def _bloco(texto, fonte, tamanho, linhas, passo, centro, **resto):
    """Um texto pronto: ``base`` é a altura média das linhas de base (px), que não depende de como cada
    programa mede a caixa da letra. ``centro`` é o meio do bloco no render, em px."""
    cima, baixo = medidas_da_fonte(arquivo_da_fonte(FONTES[fonte][1]))['win']
    corpo = tamanho * PX_LETRA
    return {'texto': texto, 'fonte': fonte, 'corpo': corpo, 'linhas': linhas, 'passo': passo * PX_LETRA,
            'base': centro + (cima / (cima + baixo) - .5) * corpo, **resto}


def titulo(dados, opcoes, duracao):
    """(texto do título, tarja, o que mudou): o título editável, a barra preta atrás dele (caixa ou None) e os
    detalhes do estilo que ficam de fora."""
    texto = texto_titulo(dados.get('titulo'))
    if not texto or not opcoes.get('mostrar_titulo') or duracao <= 0:
        return None, None, []
    if opcoes.get('maiusculas_titulo'):
        texto = texto.upper()
    fonte, estilo = fonte_do_titulo(opcoes), opcoes.get('estilo_titulo', 'simples')
    arquivo = arquivo_da_fonte(FONTES[fonte][1])
    tamanho = 24 * opcoes.get('tamanho_titulo', 100) / 100
    altura = min(95.0, max(5.0, float(opcoes.get('altura_titulo', 22)))) / 100
    rgb = opcoes.get('cor_titulo_rgb') or CORES.get(opcoes.get('cor_titulo'), CORES['branco'])
    if estilo == 'simples':
        linhas = linhas_equilibradas(texto, arquivo, tamanho, LARGURA_UTIL * PX_LARGURA / PX_LETRA)
        visual = {'cor': rgb, 'contorno': None if opcoes.get('cor_titulo_rgb') else ('000000', CONTORNO)}
    else:
        linhas = linhas_do_titulo(texto, arquivo, tamanho, estilo)
        letra = '000000' if texto_escuro(rgb) else 'FFFFFF'
        visual = {
            'adesivo': {'cor': '111111' if rgb.upper() == 'FFFFFF' else rgb,
                        'contorno': ('FFFFFF', tamanho * .24 * PX_LETRA), 'sombra': True},
            'tarja': {'cor': 'FFFFFF', 'destaque': (palavra_destacada(texto.split(), dados.get('destaque_titulo')),
                                                   'FFFF00' if rgb.upper() == 'FFFFFF' else rgb)},
        }.get(estilo, {'cor': letra, 'fundo': rgb})   # caixa; a faixa rasgada vira caixa
    passo = tamanho * ENTRELINHA_ESTILO.get(estilo, 1)
    bloco = _bloco(texto, fonte, tamanho, linhas, passo, ALTURA * altura, inicio=0.0, duracao=duracao, **visual)
    tarja = None
    if estilo == 'tarja':
        barra = (passo * (len(linhas) - 1) + tamanho * 1.55) * PX_LETRA
        tarja = (LARGURA, barra, 0, ALTURA * altura - barra / 2)
    return bloco, tarja, ['titulo_faixa'] if estilo == 'faixa' else []


def legendas(grupos, opcoes, posicao):
    """Uma frase por texto, no lugar e no tamanho do render. ``grupos``: palavras no tempo do corte."""
    fonte = opcoes.get('fonte_legenda', 'bangers')
    arquivo = arquivo_da_fonte(FONTES[fonte][1])
    escala = opcoes.get('tamanho_legenda', 100) / 100
    tamanho = 24 * escala
    util = LARGURA_UTIL * min(1.0, escala) * PX_LARGURA / PX_LETRA
    cor, blocos, livre = CORES[opcoes.get('cor_legenda', 'amarelo')], [], 0.0
    for palavras in grupos:
        texto = ' '.join(p['word'].strip() for p in palavras).strip()
        if not texto:
            continue
        # Na mesma faixa, uma frase nunca começa antes de a anterior acabar.
        inicio, fim = max(livre, palavras[0]['start']), max(p['end'] for p in palavras)
        if fim - inicio < .02:
            continue
        lugar = posicao(palavras[0]['start']) if callable(posicao) else posicao
        linhas = linhas_equilibradas(texto, arquivo, tamanho, util)
        altura = len(linhas) * tamanho * PX_LETRA
        if lugar == 'topo':
            centro = MARGEM + altura / 2
        elif lugar is True:
            centro = ALTURA / 2
        elif lugar:
            centro = ALTURA * lugar
        else:
            centro = ALTURA - MARGEM - altura / 2
        blocos.append(_bloco(texto, fonte, tamanho, linhas, tamanho, centro, inicio=inicio, duracao=fim - inicio,
                             cor=cor, contorno=('000000', CONTORNO)))
        livre = fim
    return blocos


#: A ordem das faixas de imagem, de baixo para cima.
ORDEM = ('fundo', 'video', 'pessoa_baixo', 'recorte', 'fundo_webcam', 'webcam')


def _da_marca(marca, config, segmentos, duracao):
    """[(início, fim, caixa)] da marca: ela sobe para o topo nos planos sem a divisão da webcam."""
    com_webcam = (not modo_podcast(config) and config.get('modo_estudio_ativo')
                  and (config.get('crop_webcam') or {}).get('w', 0) > 0)
    caixa = caixa_da_marca(marca, ALTURA_WEBCAM if com_webcam else 0, topo=modo_podcast(config))
    if marca['posicao'] != 'divisao' or not com_webcam:
        return [(0.0, duracao, caixa)]
    no_topo, trechos, livre = caixa_da_marca(marca, topo=True), [], 0.0
    for inicio, fim in trechos_sem_divisao(config, segmentos):
        trechos += [(livre, inicio, caixa), (inicio, min(fim, duracao), no_topo)]
        livre = min(fim, duracao)
    return [t for t in (*trechos, (livre, duracao, caixa)) if t[1] - t[0] > 1e-3]


#: Efeitos da Edição que viram trechos, quadros-chave ou texto; os outros ficam de fora do projeto.
EFEITOS_LEVADOS = ('velocidade', 'remover', 'replay', 'congelar', 'zoom', 'tremor', 'texto')


def na_grade(instante, taxa):
    """O primeiro múltiplo de 1/taxa a partir do ``instante``: é onde o CapCut põe o começo de um trecho em
    velocidade normal, e ali o quadro daquele instante já é o que aparece."""
    return math.ceil(instante * taxa - 1e-3) / taxa


def alinhar(partes, quadros, taxa, limite):
    """Os pedaços (core/efeitos.pedacos) acertados nos quadros do vídeo: cada um começa no primeiro quadro que o
    render mostra e dura um número inteiro de quadros do projeto. Sem isso, a cada emenda poderia piscar um quadro
    do pedaço vizinho. ``quadros``: instantes (s) dos quadros do original; ``taxa``: quadros por segundo do
    projeto; ``limite``: até onde o vídeo vai.

    Pedaços que continuam o vídeo sem salto (os degraus da rampa) são arredondados juntos: um a um, o corte ficaria
    alguns quadros mais longo que o do render."""
    if not quadros:
        return list(partes)

    def normais(*vizinhas):
        return all(p.papel == 'normal' for p in vizinhas) and abs(vizinhas[0].b - vizinhas[1].a) < 1e-3
    alinhadas, fim, soma, usados = [], None, 0.0, 0   # do trecho sem saltos: onde parou, duração e quadros
    for n, parte in enumerate(partes):
        seguido = n > 0 and normais(partes[n - 1], parte)
        continua = n + 1 < len(partes) and normais(parte, partes[n + 1])
        comeco = quadros[min(len(quadros) - 1, bisect_left(quadros, parte.a - 1e-6))]
        if parte.papel == 'congelado':
            alinhadas.append(parte._replace(a=comeco, b=comeco, segundos=max(1, round(parte.segundos * taxa)) / taxa))
            continue
        if seguido:
            # Em velocidade normal o trecho sempre começa num quadro; nos degraus da rampa, onde o anterior parou.
            comeco = fim if parte.fator != 1 else min(quadros, key=lambda q: abs(q - fim))
        else:
            soma, usados = 0.0, 0
        soma += (parte.b - parte.a) / parte.fator
        inicio, passo = na_grade(comeco, taxa) if parte.fator == 1 else comeco, parte.fator / taxa
        if continua:
            quantos = round(soma * taxa) - usados
        elif parte.fator == 1:
            depois = bisect_left(quadros, parte.b - 1e-6)   # o primeiro quadro que já não é deste pedaço
            quantos = math.ceil(((quadros[depois] if depois < len(quadros) else parte.b) - inicio) / passo - 1e-3)
        else:
            quantos = max(1, round((parte.b - comeco) / passo))
        quantos = max(0, min(quantos, math.floor((limite - inicio) / passo + 1e-3)))
        usados, fim = usados + quantos, comeco + quantos * passo
        if quantos:
            alinhadas.append(parte._replace(a=comeco, b=fim))
    return alinhadas


def _planos(segmentos, trechos, duracao, taxa, quadros=()):
    """[(início, fim, perfil, dados)] dos planos, em quadros inteiros. Cada um começa onde o anterior acaba e o
    último vai até o fim: a primeira faixa não pode ter buracos. A troca a um quadro de uma emenda vai para ela; as outras, para
    o instante em que o quadro da câmera nova aparece no projeto."""
    emendas, planos, livre = [de for de, _, _ in trechos] + [duracao], [], 0.0
    segmentos = segmentos or [(0.0, duracao, None, None)]
    for n, (_, fim, perfil, *resto) in enumerate(segmentos):
        parte, comeco = next(((p, de) for de, ate, p in trechos if de <= fim < ate), (None, 0.0))
        if quadros and parte is not None and parte.papel != 'congelado' and parte.fator == 1:
            troca = min(quadros, key=lambda q: abs(q - parte.a - (fim - comeco)))
            fim = comeco + math.ceil((troca - na_grade(parte.a, taxa)) * taxa - 1e-3) / taxa
        fim = min(duracao, round(fim * taxa) / taxa)
        perto = min(emendas, key=lambda e: abs(e - fim))
        fim = duracao if n == len(segmentos) - 1 else perto if abs(perto - fim) < 1.5 / taxa else fim
        if fim - livre > 1e-3:
            planos.append((livre, fim, perfil, resto[0] if resto else None))
            livre = fim
    return planos


def _animar(clipe, movimento, inicio_do_plano, instantes, em):
    """Junta no clipe o percurso do rosto e a câmera (zoom e tremor): ``animacao``, ou só a caixa, se nada anda."""
    de, ate = clipe['inicio'], clipe['inicio'] + clipe['duracao']
    w, h, x, y = clipe['caixa']
    tempos = {de, ate, *(t for t in instantes if de < t < ate)}
    if movimento:
        horas, centros = [inicio_do_plano + t for t, _ in movimento], [c for _, c in movimento]
        tempos |= {t for t in horas if de < t < ate}

    def ponto(t):
        # Nas pontas valem os valores de dentro do clipe: o que muda na emenda já é do clipe vizinho.
        dentro = min(max(t, de), ate - 1e-4)
        fator, dx, dy = em(dentro)
        centro = float(np.interp(dentro, horas, centros)) if movimento else x + w / 2
        return t - de, centro * fator - dx, (y + h / 2) * fator - dy, fator
    pontos = [ponto(t) for t in sorted(tempos)]

    def igual(um, outro):
        return all(abs(a - b) < tolerancia for a, b, tolerancia in zip(um[1:], outro[1:], (.05, .05, 1e-5), strict=True))
    pontos = [p for n, p in enumerate(pontos) if n in (0, len(pontos) - 1)
              or not (igual(p, pontos[n - 1]) and igual(p, pontos[n + 1]))]
    if all(igual(p, pontos[0]) for p in pontos):
        _, cx, cy, fator = pontos[0]
        return {**clipe, 'caixa': (w * fator, h * fator, cx - w * fator / 2, cy - h * fator / 2)}
    return {**clipe, 'animacao': pontos}


def _titulos_temporarios(efeitos, partes, opcoes):
    """([(texto, tarja)] dos títulos temporários no tempo do corte, detalhes que ficam de fora)."""
    itens, fora = [], []
    for efeito, a, b in no_corte(efeitos, partes, ('texto',)):
        texto, tarja, mudou = titulo({'titulo': efeito['texto']}, {**opcoes, 'mostrar_titulo': True}, b - a)
        if texto:
            itens.append(({**texto, 'inicio': a}, tarja))
            fora += mudou + (['texto_entrada'] if efeito.get('entrada', 'instantanea') != 'instantanea' else [])
    return itens, fora


def montar(dados, opcoes, grupos, partes, taxa=30.0, segmentos=None, efeitos=(), quadros=()):
    """A linha do tempo do corte.

    ``opcoes``: branding.config_legenda(); ``grupos``: as palavras de cada frase, no tempo do corte; ``partes``:
    efeitos.pedacos(...) já passados por ``alinhar``; ``segmentos``: planos.segmentos_do_corte(...), None quando o
    enquadramento é um só; ``efeitos``: os da Edição, conferidos; ``taxa`` e ``quadros``: como em ``alinhar``.
    """
    config, duracao = dados['config'], duracao_final(partes)
    largura, altura = dados['largura'], dados['altura']
    opcoes = opcoes_no_template(config, opcoes, largura, altura)
    trechos, faixas, saida = [], {}, 0.0
    for parte in partes:
        trechos.append((saida, saida + duracao_parte(parte), parte))
        saida += duracao_parte(parte)
    planos = _planos(segmentos, trechos, duracao, taxa, quadros)
    instantes, em = camera_em_pontos(efeitos, partes, taxa)

    def por(nome, camada, de, ate, **resto):
        clipe = {**{k: v for k, v in camada.items() if k not in ('nome', 'movimento')}, 'inicio': de, 'duracao': ate - de,
                 'origem': None, 'velocidade': 1.0, **resto}
        faixas.setdefault(nome, []).append(clipe)
        return clipe
    for de, ate, perfil, enquadramento in planos:
        for camada in camadas(config, largura, altura, perfil, enquadramento):
            if camada['fonte'] == 'cor':   # uma cor lisa não muda com a câmera nem com a velocidade
                por(camada['nome'], camada, de, ate)
                continue
            for comeco, final, parte in trechos:
                x, y = max(de, comeco), min(ate, final)
                if y - x <= 1e-3:
                    continue
                if parte.papel == 'congelado':
                    resto = {'fonte': 'quadro', 'imagem': camada['fonte'], 'instante': parte.a, 'som': False}
                else:
                    zero = na_grade(parte.a, taxa) if parte.fator == 1 else parte.a
                    resto = {'origem': tuple(zero + (t - comeco) * parte.fator for t in (x, y)), 'velocidade': parte.fator}
                if camada['fonte'] == 'fundo':
                    resto['tela'] = camada['caixa'][:2]   # o tamanho dele sem o zoom
                clipe = por(camada['nome'], camada, x, y, **resto)
                faixas[camada['nome']][-1] = _animar(clipe, camada.get('movimento'), de, instantes, em)
    faixas = {nome: faixas[nome] for nome in ORDEM if nome in faixas}
    if dados.get('marca'):
        for de, ate, caixa in _da_marca(dados['marca'], config, planos if segmentos else None, duracao):
            por('marca', _camada('marca', 'marca', None, caixa), de, ate)
    fora = [f"efeito_{tipo}" for tipo in sorted({e['tipo'] for e in efeitos} - set(EFEITOS_LEVADOS))]
    texto, tarja, mudou = titulo(dados, opcoes, duracao)
    # Como no render: o título do corte sai enquanto um temporário está no lugar dele.
    do_titulo = trechos_do_titulo(efeitos, partes, duracao) if texto else []
    if tarja:
        for de, ate in do_titulo:
            por('tarja', _camada('tarja', 'cor', None, tarja, cor=COR_TARJA), de, ate)
    textos = [{'nome': 'titulo', 'textos': [{**texto, 'inicio': de, 'duracao': ate - de} for de, ate in do_titulo]}] if do_titulo else []
    if opcoes.get('mostrar_legenda', True):
        altura_legenda = dados.get('altura_legenda')
        lugar = (('manual', altura_legenda) if altura_legenda is not None
                 else (opcoes.get('posicao_legenda', 'automatica'), opcoes.get('altura_legenda', 50)))
        frases = legendas(grupos, opcoes, lugar_da_legenda(posicao_da_legenda(config, planos if segmentos else None, *lugar),
                                                           janelas(dados.get('cenas'), partes, altura_legenda is None)))
        if frases:
            textos.append({'nome': 'legendas', 'textos': frases})
            if opcoes.get('estilo_legenda') in ('destaque', 'forte', 'cena'):
                mudou = [*mudou, f"legenda_{opcoes['estilo_legenda']}"]
    lista = [{'nome': nome, 'clipes': clipes} for nome, clipes in faixas.items()]
    temporarios, detalhes = _titulos_temporarios(efeitos, partes, opcoes)
    livres = []   # dois ao mesmo tempo vão em faixas diferentes
    for texto, tarja in temporarios:
        de, ate = texto['inicio'], texto['inicio'] + texto['duracao']
        faixa = next((f for f in livres if f['fim'] <= de + 1e-6), None)
        if faixa is None:
            faixa = {'textos': [], 'tarjas': []}
            livres.append(faixa)
        faixa['fim'] = ate
        faixa['textos'].append(texto)
        if tarja:
            faixa['tarjas'].append({**_camada('tarja', 'cor', None, tarja, cor=COR_TARJA), 'inicio': de, 'duracao': ate - de,
                                    'origem': None, 'velocidade': 1.0})
    lista += [{'nome': 'tarja_temporaria', 'clipes': f['tarjas']} for f in livres if f['tarjas']]
    textos += [{'nome': 'texto_temporario', 'textos': f['textos']} for f in livres]
    return {'duracao': duracao, 'faixas': lista, 'textos': textos, 'fora': list(dict.fromkeys(fora + mudou + detalhes))}
