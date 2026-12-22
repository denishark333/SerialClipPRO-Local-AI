"""O corte desmontado em faixas, para continuar a edição em outro programa.

Transforma a base da Revisão (``original.mp4`` + ``dados.json``) numa linha do tempo: que pedaço do original
aparece, quando, e em que lugar da tela, mais os textos editáveis. Não sabe nada do programa de destino: quem
grava o formato de cada um é outro módulo (``core/capcut.py``).

As posições saem das mesmas regras do render (``core/composition``, ``core/titulo``, ``core/branding``). Cada
faixa de vídeo é uma lista de clipes: ``fonte`` (video, fundo, marca ou tarja), ``origem`` (início e fim no
original, em s), ``inicio`` e ``duracao`` no corte, ``recorte`` (w, h, x, y em px da fonte) e ``caixa`` (w, h, x,
y em px da tela 1080 x 1920). Cada texto já vem com as linhas quebradas e a altura da linha de base.
"""
from core.branding import caixa_da_marca
from core.composition import (ALTURA_WEBCAM, TOLERANCIA_16_9, foco_horizontal, modo_podcast, modo_template,
                              opcoes_no_template, posicao_da_legenda, retangulo)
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


class LayoutNaoSuportado(ValueError):
    """O enquadramento deste corte ainda não vira linha do tempo."""


def preencher(area, largura, altura, foco=.5):
    """A parte da ``area`` (w, h, x, y em px da fonte) que enche ``largura`` x ``altura`` sem distorcer: a mesma
    que sobra do scale=increase + crop do render, com a sobra lateral repartida pelo ``foco`` (0 a 1)."""
    w, h, x, y = area
    if w * altura > h * largura:
        nova = h * largura / altura
        return nova, h, x + (w - nova) * foco, y
    nova = w * altura / largura
    return w, nova, x, y + (h - nova) / 2


def caber(area, largura, altura):
    """(w, h) da ``area`` inteira dentro de ``largura`` x ``altura``, sem distorcer."""
    escala = min(largura / area[0], altura / area[1])
    return area[0] * escala, area[1] * escala


def camadas(config, largura, altura):
    """As imagens de uma cena, de baixo para cima: (nome, fonte, recorte, caixa, com_som)."""
    foco, tela = foco_horizontal(config) / 100, (largura, altura, 0, 0)
    webcam = config.get('crop_webcam') or {}
    if modo_podcast(config):
        raise LayoutNaoSuportado('podcast')
    if not config.get('modo_estudio_ativo') or webcam.get('w', 0) <= 0:
        if config.get('enquadramento_vertical') == 'inteiro' or modo_template(config):
            raise LayoutNaoSuportado(config['enquadramento_vertical'])
        return [('video', 'video', preencher(tela, LARGURA, ALTURA, foco), (LARGURA, ALTURA, 0, 0), True)]
    restante = ALTURA - ALTURA_WEBCAM
    conteudo = retangulo(config.get('crop_jogo') or {}, largura, altura)
    resultado = [('conteudo', 'video', preencher(conteudo, LARGURA, restante, foco),
                  (LARGURA, restante, 0, ALTURA_WEBCAM), True)]
    camera = retangulo(webcam, largura, altura)
    faixa = (LARGURA, ALTURA_WEBCAM, 0, 0)
    if abs((camera[0] / camera[1]) / (16 / 9) - 1) <= TOLERANCIA_16_9:
        return [*resultado, ('webcam', 'video', preencher(camera, LARGURA, ALTURA_WEBCAM), faixa, False)]
    w, h = caber(camera, LARGURA, ALTURA_WEBCAM)
    return [*resultado, ('fundo_webcam', 'fundo', preencher(camera, LARGURA, ALTURA_WEBCAM), faixa, False),
            ('webcam', 'video', camera, (w, h, (LARGURA - w) / 2, (ALTURA_WEBCAM - h) / 2), False)]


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


def montar(dados, opcoes, grupos, inicio, fim, segmentos=None):
    """A linha do tempo do corte entre ``inicio`` e ``fim`` (s do original).

    ``opcoes``: branding.config_legenda(); ``grupos``: review.palavras_no_intervalo(...); ``segmentos``:
    planos.segmentos_do_corte(...), None quando o enquadramento é um só. Levanta LayoutNaoSuportado.
    """
    if segmentos:
        raise LayoutNaoSuportado('segmentos')
    config, duracao = dados['config'], fim - inicio
    largura, altura = dados['largura'], dados['altura']
    opcoes = opcoes_no_template(config, opcoes, largura, altura)

    def clipe(fonte, recorte, caixa, som=False):
        return {'fonte': fonte, 'origem': (inicio, fim) if fonte in ('video', 'fundo') else None, 'inicio': 0.0,
                'duracao': duracao, 'recorte': recorte, 'caixa': caixa, 'som': som}
    imagens = camadas(config, largura, altura)
    faixas = [{'nome': nome, 'clipes': [clipe(fonte, recorte, caixa, som)]} for nome, fonte, recorte, caixa, som in imagens]
    if dados.get('marca'):
        altura_webcam = ALTURA_WEBCAM if any(nome == 'webcam' for nome, *_ in imagens) else 0
        faixas.append({'nome': 'marca', 'clipes': [clipe('marca', None, caixa_da_marca(dados['marca'], altura_webcam))]})
    fora = [f"efeito_{tipo}" for tipo in sorted({e['tipo'] for e in dados.get('efeitos') or []})]
    texto, tarja, mudou = titulo(dados, opcoes, duracao)
    if tarja:
        faixas.append({'nome': 'tarja', 'clipes': [clipe('tarja', None, tarja)]})
    textos = [{'nome': 'titulo', 'textos': [texto]}] if texto else []
    if opcoes.get('mostrar_legenda', True):
        altura_legenda = dados.get('altura_legenda')
        lugar = (('manual', altura_legenda) if altura_legenda is not None
                 else (opcoes.get('posicao_legenda', 'automatica'), opcoes.get('altura_legenda', 50)))
        frases = legendas(grupos, opcoes, posicao_da_legenda(config, None, *lugar))
        if frases:
            textos.append({'nome': 'legendas', 'textos': frases})
            if opcoes.get('estilo_legenda') == 'destaque':
                mudou = [*mudou, 'legenda_destaque']
    return {'duracao': duracao, 'faixas': faixas, 'textos': textos, 'fora': fora + mudou}
