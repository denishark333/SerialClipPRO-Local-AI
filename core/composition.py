"""Composição vertical com áreas independentes de webcam e conteúdo."""
from fractions import Fraction
import math

from core.efeitos_valores import VALORES


def retangulo(box, largura, altura):
    valores = [float(box.get(k, v)) for k, v in [('w', 100), ('h', 100), ('x', 0), ('y', 0)]]
    w, h, x, y = valores
    if w > 100 or h > 100:  # Presets antigos em pixels de uma fonte 1920x1080.
        w, h, x, y = w/1920*100, h/1080*100, x/1920*100, y/1080*100
    x = max(0, min(int(x/100*largura) & ~1, (largura-2) & ~1))
    y = max(0, min(int(y/100*altura) & ~1, (altura-2) & ~1))
    w = max(2, min(int(w/100*largura) & ~1, (largura-x) & ~1))
    h = max(2, min(int(h/100*altura) & ~1, (altura-y) & ~1))
    return w, h, x, y


def foco_horizontal(config):
    """O foco horizontal do recorte, de 0 (esquerda) a 100 (direita); inválido ou ausente, o centro."""
    try:
        foco = float(config.get('foco_conteudo', 50))
    except (TypeError, ValueError):
        foco = 50.0
    if not math.isfinite(foco):
        foco = 50.0
    return min(100.0, max(0.0, foco))


def posicao_x(config):
    """Expressão do FFmpeg para o x do recorte, conforme o foco horizontal."""
    return f'(iw-ow)*{foco_horizontal(config) / 100:.4f}'


#: Espaço da webcam no corte com webcam + conteúdo: 1080 x 608 (16:9).
ALTURA_WEBCAM = 608
#: Quadros de webcam até 3% fora do 16:9 preenchem o espaço; além disso, a webcam entra inteira
#: e as sobras recebem a própria webcam desfocada (sem faixas finas de desfoque por imprecisão).
TOLERANCIA_16_9 = .03


def cadeia_webcam(w, h, x, y, entrada, saida, prefixo='', so_a_pessoa=False):
    """Webcam no espaço 16:9 do corte: preenche se o quadro é 16:9; senão, inteira e centrada,
    com as sobras (laterais numa webcam vertical, topo e base numa panorâmica) desfocadas."""
    recorte = f'[{entrada}]crop={w}:{h}:{x}:{y}'
    if abs((w / h) / (16 / 9) - 1) <= TOLERANCIA_16_9:
        return (f'{recorte},scale=1080:{ALTURA_WEBCAM}:force_original_aspect_ratio=increase,'
                f'crop=1080:{ALTURA_WEBCAM},setsar=1[{saida}]')
    if so_a_pessoa:
        return (f'{recorte},scale=1080:{ALTURA_WEBCAM}:force_original_aspect_ratio=decrease,'
                f'pad=1080:{ALTURA_WEBCAM}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[{saida}]')
    return (f'{recorte},split=2[{prefixo}cam_f][{prefixo}cam_c];'
            f'[{prefixo}cam_f]scale=1080:{ALTURA_WEBCAM}:force_original_aspect_ratio=increase,crop=1080:{ALTURA_WEBCAM},'
            f'boxblur=20:2,eq=brightness=-0.08,setsar=1[{prefixo}cam_fundo];'
            f'[{prefixo}cam_c]scale=1080:{ALTURA_WEBCAM}:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1[{prefixo}cam_frente];'
            f'[{prefixo}cam_fundo][{prefixo}cam_frente]overlay=(W-w)/2:(H-h)/2[{saida}]')


def zoom_da_fala(config, area, altura, inicio=0.0, fim=math.inf):
    """Sufixo de filtros que aproxima a imagem da pessoa nas palavras fortes da legenda Fala na cena; vazio sem zooms nesta ``area``.

    ``config['zoom_da_fala']``: {'taxa', 'desde', 'zooms'}, com os zooms de fala_na_cena.planejar no tempo do corte. ``inicio`` e
    ``fim``: a cena nele (só entram os zooms que chegam nela), e ``desde``: onde o vídeo do filtro começa (o recorte da pessoa entra
    no meio do corte). O ``perspective`` amplia sem tremer num zoom lento, porque não arredonda para pontos inteiros; ele conta
    quadros (``in``), e não segundos."""
    dados = config.get('zoom_da_fala')
    if not dados:
        return ''
    v, taxa, desde, filtros = VALORES['fala_na_cena']['zoom'], Fraction(dados['taxa']), dados.get('desde', 0.0), []
    # O primeiro quadro desta cena: o mesmo que o corte por tempo (instante_da_troca) deixa passar.
    primeiro = math.ceil((max(0.0, inicio - .002) + desde) * taxa - Fraction(1, 100))
    for zoom in dados['zooms']:
        if zoom['area'] != area:
            continue
        # O tempo de um quadro é o do começo dele: um centésimo de quadro de folga para o arredondamento.
        de, ate = (math.ceil(Fraction(zoom[k]) * taxa - Fraction(1, 100)) - primeiro for k in ('inicio', 'acaba'))
        if ate <= 0 or zoom['inicio'] > desde + fim + 1:
            continue
        # O ``in`` do perspective começa em 1; o ``n`` do enable, em 0.
        agora = f'({primeiro - 1}+in)*{float(1 / taxa):.8f}'
        passou = f"({agora}-{zoom['inicio']:.4f})"
        volta = f"clip({agora}-{zoom['ate']:.4f},0,{v['sai']})/{v['sai']}"
        fator = (f"st(0,{passou});st(1,{volta});st(2,1+({zoom['quanto']:.4f}*(1-pow(1-min(1,ld(0)/{v['entra']}),4))"
                 f"+{v['avanca']}*min({v['avanca_ate']},ld(0)))*(1-ld(1)*ld(1)*(3-2*ld(1))))")
        x, y = zoom['x'], zoom['y']
        esquerda, direita = f"'{fator};{x:.2f}-{x:.2f}/ld(2)'", f"'{fator};{x:.2f}+{1080 - x:.2f}/ld(2)'"
        cima, baixo = f"'{fator};{y:.2f}-{y:.2f}/ld(2)'", f"'{fator};{y:.2f}+{altura - y:.2f}/ld(2)'"
        filtros.append(f",perspective=x0={esquerda}:y0={cima}:x1={direita}:y1={cima}:x2={esquerda}:y2={baixo}:x3={direita}:y3={baixo}"
                       f":interpolation=cubic:sense=source:eval=frame:enable='between(n,{de},{ate - 1})'")
    return ''.join(filtros)


#: Cada pessoa do Modo Podcast ocupa metade do corte: 1080 x 960 (proporção 9:8).
ALTURA_PODCAST = 960
#: Padrão do plano aberto quando o Podcast ainda não tem os lados marcados (porcentagem de um
#: vídeo 16:9): as duas metades lado a lado, cada uma 9:8 com a maior altura possível.
LADOS_PADRAO = {'esquerda': {'x': 0, 'y': 10.4938, 'w': 50, 'h': 79.0123},
                'direita': {'x': 50, 'y': 10.4938, 'w': 50, 'h': 79.0123}}
#: Cada lado fica preso à sua metade do vídeo (em %), então as duas áreas nunca se sobrepõem.
LIMITES_LADO = {'esquerda': (0, 50), 'direita': (50, 100)}
#: Zoom automático no rosto (áreas no padrão): a área tem ~6x a largura do rosto, entre 30% e 50%
#: da tela. Medido num podcast real: 36% ficou o melhor; 28% cortava a cabeça e borrava.
FATOR_AREA_ROSTO, AREA_MINIMA, AREA_MAXIMA = 6.0, .30, .50
#: Topo do rosto a 15% da altura da área: sobra espaço acima da cabeça.
MARGEM_CABECA = .15


def modo_podcast(config):
    """Podcast: duas pessoas empilhadas, metade do corte para cada uma."""
    return bool(config.get('modo_estudio_ativo')) and config.get('layout_estudio') == 'podcast'


def legenda_no_centro(config):
    """Legenda no meio só na tela dividida do Podcast (na emenda); no corte único ela cobriria o rosto."""
    return modo_podcast(config) and config.get('perfil_podcast') != 'centralizado'


def posicao_da_legenda(config, segmentos=None, posicao='automatica', altura=50):
    """Posição automática, embaixo, na divisão, no topo ou manual; uma função quando varia por plano.

    True centraliza, False alinha embaixo, 'topo' alinha em cima e uma fração indica a altura do
    centro da frase (a divisão ou a altura arrastada, ``altura`` em %). Sem webcam (close ou só
    conteúdo), a opção Divisão volta para embaixo. A manual vale igual em qualquer montagem.
    """
    if posicao == 'manual':
        return min(95.0, max(5.0, float(altura))) / 100
    if posicao == 'topo':
        return 'topo'
    if posicao == 'embaixo':
        return False
    if modo_podcast(config) and segmentos:
        if len(segmentos) == 1:
            return segmentos[0][2] == 'dividido'
        return lambda instante: next((s[2] for s in segmentos if instante < s[1]), segmentos[-1][2]) == 'dividido'
    if modo_podcast(config):
        return legenda_no_centro(config)
    if (posicao == 'divisao' and config.get('modo_estudio_ativo')
            and (config.get('crop_webcam') or {}).get('w', 0) > 0):
        divisao = ALTURA_WEBCAM / 1920
        if segmentos:
            return lambda instante: next((s[2] for s in segmentos if instante < s[1]), segmentos[-1][2]) == 'webcam' and divisao
        return divisao
    return False


def trechos_sem_divisao(config, segmentos):
    """Intervalos do corte, [(início, fim)], em que a Webcam + Conteúdo troca de cena e a tela não tem
    a divisão entre webcam e conteúdo (só conteúdo, ou close na câmera).

    Segue a mesma regra de tempo da legenda (posicao_da_legenda): cada cena vai até o seu fim, e a
    última até o fim do corte. Fora da Webcam + Conteúdo por cenas, não há troca: lista vazia.
    """
    if not segmentos or modo_podcast(config):
        return []
    trechos, inicio = [], 0.0
    for i, (_, fim, perfil, *_resto) in enumerate(segmentos):
        final = fim if i < len(segmentos) - 1 else math.inf
        if perfil != 'webcam':
            trechos.append((inicio, final))
        inicio = fim
    return trechos


def area_lado(config, lado):
    """Área salva de um lado; fora da sua metade (ou inválida) volta ao padrão."""
    box = config.get(f'crop_{lado}') or {}
    minimo, maximo = LIMITES_LADO[lado]
    try:
        x, w = float(box.get('x', -1)), float(box.get('w', 0))
        y, h = float(box.get('y', -1)), float(box.get('h', 0))
    except (TypeError, ValueError):
        return LADOS_PADRAO[lado]
    if w > 0 and h > 0 and x >= minimo - .001 and x + w <= maximo + .001 and y >= 0 and y + h <= 100.001:
        return box
    return LADOS_PADRAO[lado]


def _area_padrao(box, lado):
    padrao = LADOS_PADRAO[lado]
    try:
        return all(abs(float(box.get(k, -1)) - padrao[k]) < .5 for k in ('x', 'y', 'w', 'h'))
    except (TypeError, ValueError):
        return False


def area_no_rosto(config, lado, rosto, largura, altura):
    """(w, h, x, y) em px da área de um lado centrada no rosto ({x, y, w, cx} em fração da tela).

    Área no padrão: zoom automático no rosto, com margem acima da cabeça. Área ajustada pelo
    usuário: mantém tamanho e altura e só desliza na horizontal até o rosto. Sempre na sua metade.
    """
    box = area_lado(config, lado)
    minimo, maximo = (round(v / 100 * largura) for v in LIMITES_LADO[lado])
    if _area_padrao(box, lado):
        w = min(AREA_MAXIMA, max(AREA_MINIMA, FATOR_AREA_ROSTO * rosto['w'])) * largura
        h = w * 8 / 9
        if h > altura:
            h, w = altura, altura * 9 / 8
        y = min(altura - h, max(0, rosto['y'] * altura - MARGEM_CABECA * h))
    else:
        w, h, _, y = retangulo(box, largura, altura)
    x = min(maximo - w, max(minimo, rosto['cx'] * largura - w / 2))
    return int(w) & ~1, int(h) & ~1, int(x) & ~1, int(y) & ~1


def area_do_close(rosto, largura, altura):
    """(w, h, x, y) em px do close: recorte 9:16 da altura inteira, centrado no rosto."""
    w = min(largura, altura * 9 / 16)
    x = min(largura - w, max(0, rosto['cx'] * largura - w / 2))
    return int(w) & ~1, int(altura) & ~1, int(x) & ~1, 0


def quadros_do_plano(config, perfil, enquadramento, largura, altura):
    """Quadros (w, h, x, y) em px que o render usa num plano: 'esquerda' e 'direita', ou 'centro'."""
    enquadramento = enquadramento or {}
    if perfil == 'centralizado' and enquadramento.get('rosto'):
        return {'centro': area_do_close(enquadramento['rosto'], largura, altura)}
    return {lado: (area_no_rosto(config, lado, enquadramento[lado], largura, altura) if enquadramento.get(lado)
                   else retangulo(area_lado(config, lado), largura, altura)) for lado in ('esquerda', 'direita')}


def expressao_do_caminho(caminho):
    """cx(t) da caixa que acompanha o rosto: retas entre os pontos ``[(t, cx), ...]``, numa soma sem
    aninhar (o filtro cresce em linha reta com os pontos). ``t`` é o tempo do trecho, que começa em 0."""
    (_, inicial), *resto = caminho
    termos, (antes_t, antes_v) = [f'{inicial:.4f}'], caminho[0]
    for instante, valor in resto:
        if abs(valor - antes_v) > 1e-5:
            termos.append(f'{valor - antes_v:+.4f}*clip((t-{antes_t:.3f})/{max(instante - antes_t, .001):.3f}\\,0\\,1)')
        antes_t, antes_v = instante, valor
    return ''.join(termos)


def _x_da_metade(lado, caminho, w, largura):
    """x (expressão do crop) da metade que acompanha o rosto: o centro segue o caminho, sempre na sua metade."""
    minimo, maximo = (round(v / 100 * largura) for v in LIMITES_LADO[lado])
    return f'max({minimo}\\,min({maximo - w}\\,iw*({expressao_do_caminho(caminho)})-{w / 2:.1f}))'


def _cadeia_dividida(config, largura, altura, entrada, saida, prefixo='', enquadramento=None):
    """Perfil 1: os dois lados empilhados, cada um numa metade 1080 x 960, no rosto quando houver."""
    ordem = ('direita', 'esquerda') if config.get('podcast_direita_em_cima') else ('esquerda', 'direita')
    partes = [f'[{entrada}]split=2[{prefixo}p0][{prefixo}p1]']
    quadros = quadros_do_plano(config, 'dividido', enquadramento, largura, altura)
    for indice, (lado, rotulo) in enumerate(zip(ordem, ('cima', 'baixo'), strict=True)):
        w, h, x, y = quadros[lado]
        caminho = ((enquadramento or {}).get('caminho') or {}).get(lado)
        if caminho:
            x = _x_da_metade(lado, caminho, w, largura)
        partes.append(f'[{prefixo}p{indice}]crop={w}:{h}:{x}:{y},'
                      f'scale=1080:{ALTURA_PODCAST}:force_original_aspect_ratio=increase,'
                      f'crop=1080:{ALTURA_PODCAST},setsar=1[{prefixo}{rotulo}]')
    partes.append(f'[{prefixo}cima][{prefixo}baixo]vstack=inputs=2[{saida}]')
    return ';'.join(partes)


def _cadeia_vertical(config, entrada, saida, enquadramento=None, inicio=0.0, fim=math.inf):
    """Perfil 2 (e modo normal): um corte vertical único, centrado no rosto ou na posição escolhida."""
    rosto = (enquadramento or {}).get('rosto')
    caminho = (enquadramento or {}).get('caminho')
    x = (f"max(0\\,min(iw-ow\\,iw*({expressao_do_caminho(caminho)})-ow/2))" if rosto and caminho
         else f"max(0\\,min(iw-ow\\,iw*{rosto['cx']:.4f}-ow/2))" if rosto else posicao_x(config))
    return (f'[{entrada}]scale=1080:1920:force_original_aspect_ratio=increase,'
            f"crop=1080:1920:{x}:(ih-oh)/2,setsar=1{zoom_da_fala(config, 'cheia', 1920, inicio, fim)}[{saida}]")


def compor_podcast(config, largura, altura, legenda=''):
    return _cadeia_dividida(config, largura, altura, '0:v', 'v_div') + f';[v_div]null{legenda}[v_final]', ALTURA_PODCAST


def compor_vertical(config, legenda=''):
    """Um corte vertical único do vídeo inteiro, na posição horizontal escolhida."""
    return (f'[0:v]scale=1080:1920:force_original_aspect_ratio=increase,'
            f"crop=1080:1920:{posicao_x(config)}:(ih-oh)/2,setsar=1{zoom_da_fala(config, 'cheia', 1920)}{legenda}[v_final]"), 0


#: Templates do corte vertical: o vídeo inteiro, menor, sobre um fundo liso; o título vai para a faixa
#: de cima e a legenda para a de baixo. ``largura``: fração da tela que o vídeo ocupa; ``texto``: a cor
#: do título Simples sobre esse fundo (o branco sumiria na moldura branca).
TEMPLATES = {
    'moldura_branca': {'fundo': 'FFFFFF', 'largura': .92, 'texto': '111111'},
    'moldura_preta': {'fundo': '000000', 'largura': .92, 'texto': 'FFFFFF'},
    # Sem cor de fundo: o próprio vídeo, desfocado. O título mantém a cor e o contorno da Marca do Canal,
    # que garantem a leitura sobre qualquer imagem.
    'fundo_desfocado': {'fundo': None, 'largura': 1, 'texto': None},
}
#: Altura máxima do vídeo no template (fração da tela): um vídeo alto deixa faixas para o título e a legenda.
ALTURA_MAXIMA_TEMPLATE = .6
#: Recorte da tela no template, acima do vídeo: altura máxima e o espaço entre os dois, em px.
ALTURA_RECORTE, ESPACO_RECORTE = 480, 24


#: O próprio vídeo como fundo da tela vertical: ampliado até enchê-la, desfocado e um pouco escurecido. O
#: desfoque é feito numa cópia pequena (270 x 480) e ampliada depois: o mesmo visual com uma fração do trabalho.
FUNDO_DESFOCADO = ('scale=270:480:force_original_aspect_ratio=increase,crop=270:480,'
                   'boxblur=10:2,eq=brightness=-0.08,scale=1080:1920,setsar=1')


def modo_template(config):
    """Corte vertical sem o estúdio (ou sem quadro da webcam) com um template escolhido."""
    webcam = config.get('crop_webcam') or {}
    sem_estudio = not config.get('modo_estudio_ativo') or webcam.get('w', 0) <= 0
    return sem_estudio and not modo_podcast(config) and config.get('enquadramento_vertical') == 'template'


def template_do_config(config):
    return TEMPLATES.get(config.get('template_vertical'), TEMPLATES['moldura_branca'])


def recorte_da_tela(config):
    """A parte da tela escolhida à mão para aparecer à parte na montagem, em %, ou None (desligado)."""
    box = config.get('crop_recorte') or {}
    return box if config.get('recorte_ativo') and box.get('w', 0) > 0 and box.get('h', 0) > 0 else None


def medidas_do_template(config, largura, altura):
    """Onde cada parte fica no template 1080 x 1920, em px: ``video`` e ``recorte`` (w, h, x, y; o
    recorte é None se desligado), ``origem`` (a área do recorte no vídeo) e ``faixa``, a altura livre
    em cima e embaixo. O vídeo entra inteiro; o recorte, acima dele, mantém o formato que tem. O bloco
    nunca passa de ALTURA_MAXIMA_TEMPLATE: as faixas do título e da legenda sobram sempre."""
    modelo = template_do_config(config)
    largura_util, altura_util = 1080 * modelo['largura'], 1920 * ALTURA_MAXIMA_TEMPLATE
    box, origem, recorte, ocupado = recorte_da_tela(config), None, None, 0
    if box:
        origem = retangulo(box, largura, altura)
        escala = min(largura_util / origem[0], ALTURA_RECORTE / origem[1])
        recorte = [max(2, int(lado * escala) & ~1) for lado in origem[:2]]
        ocupado = recorte[1] + ESPACO_RECORTE
        # O vídeo conta com o recorte na altura máxima: o tamanho dele não muda ao ajustar o quadro.
        altura_util -= ALTURA_RECORTE + ESPACO_RECORTE
    escala = min(largura_util / largura, altura_util / altura)
    w, h = int(largura * escala) & ~1, int(altura * escala) & ~1
    faixa = (1920 - ocupado - h) / 2
    topo = int(faixa) & ~1
    if recorte:
        recorte = (*recorte, (1080 - recorte[0]) // 2 & ~1, topo)
    return {'video': (w, h, (1080 - w) // 2 & ~1, topo + ocupado), 'recorte': recorte, 'origem': origem, 'faixa': faixa}


def opcoes_no_template(config, opcoes, largura, altura):
    """As opções de legenda e título ajustadas ao template: o título no meio da faixa de cima (no
    Simples, na cor que aparece sobre o fundo) e a legenda automática no meio da faixa de baixo.
    Fora do template, as opções voltam como vieram."""
    if not modo_template(config) or largura <= 0 or altura <= 0:
        return opcoes
    modelo = template_do_config(config)
    faixa = medidas_do_template(config, largura, altura)['faixa'] / 1920
    novas = {**opcoes, 'altura_titulo': round(faixa / 2 * 100, 3)}
    if modelo['texto'] and opcoes.get('estilo_titulo', 'simples') == 'simples':
        novas['cor_titulo_rgb'] = modelo['texto']
    if opcoes.get('posicao_legenda', 'automatica') == 'automatica':
        novas.update(posicao_legenda='manual', altura_legenda=round((1 - faixa / 2) * 100, 3))
    return novas


def compor_template(config, largura, altura, legenda=''):
    """O vídeo inteiro, menor, sobre o fundo do template; com o recorte da tela ligado, ele fica
    acima do vídeo, e os dois juntos no centro."""
    medidas = medidas_do_template(config, largura, altura)
    w, h, x, y = medidas['video']
    fundo = '000000' if config.get('so_a_pessoa') else template_do_config(config)['fundo']
    video = f'scale={w}:{h}:flags=lanczos,setsar=1'
    if fundo:
        montagem = f'{video},pad=1080:1920:{x}:{y}:color=0x{fundo}'
    else:
        montagem = (f'split=2[tpl_f][tpl_c];[tpl_f]{FUNDO_DESFOCADO}[tpl_fundo];[tpl_c]{video}[tpl_frente];'
                    f'[tpl_fundo][tpl_frente]overlay={x}:{y}')
    if not medidas['recorte']:
        return f'[0:v]{montagem}{legenda}[v_final]', 0
    rw, rh, rx, ry = medidas['recorte']
    ow, oh, ox, oy = medidas['origem']
    return (f'[0:v]split=2[tpl_v][tpl_r];[tpl_v]{montagem}[tpl_base];'
            f'[tpl_r]crop={ow}:{oh}:{ox}:{oy},scale={rw}:{rh}:flags=lanczos,setsar=1[tpl_rec];'
            f'[tpl_base][tpl_rec]overlay={rx}:{ry}{legenda}[v_final]'), 0


def compor_inteiro(config, legenda=''):
    """O vídeo todo, sem cortar as laterais, no meio da tela vertical; em cima e embaixo, o fundo.

    Desfocado (padrão): o próprio vídeo, ampliado até encher a tela, desfocado e um pouco escurecido
    (o mesmo tratamento da webcam inteira). O desfoque é feito numa cópia pequena (270 x 480) e
    ampliada depois: o mesmo visual com uma fração do trabalho. Preto: faixas pretas.
    """
    frente = 'scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos'
    if config.get('fundo_inteiro') == 'preto' or config.get('so_a_pessoa'):
        return f'[0:v]{frente},pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1{legenda}[v_final]', 0
    return ('[0:v]split=2[int_f][int_c];'
            f'[int_f]{FUNDO_DESFOCADO}[int_fundo];'
            f'[int_c]{frente},setsar=1[int_frente];'
            f'[int_fundo][int_frente]overlay=(W-w)/2:(H-h)/2{legenda}[v_final]'), 0


def instante_da_troca(instante):
    """O instante de uma troca de plano para os filtros: um pouco antes do quadro. No tempo exato, o arredondamento
    para milésimos podia cair depois dele, e a câmera nova aparecia por um quadro no enquadramento antigo."""
    return f'{max(0.0, instante - .002):.3f}'


def compor_planos(config, largura, altura, legenda, segmentos):
    """Podcast automático: cada trecho com o seu perfil e enquadramento, juntados num vídeo só.

    O último trecho vai até o fim real do vídeo, para a imagem não terminar antes do áudio.
    """
    total = len(segmentos)
    partes = ['[0:v]split=' + str(total) + ''.join(f'[s{i}]' for i in range(total))]
    for i, (inicio, fim, perfil, *resto) in enumerate(segmentos):
        enquadramento = resto[0] if resto else None
        limite = f':end={instante_da_troca(fim)}' if i < total - 1 else ''
        partes.append(f'[s{i}]trim=start={instante_da_troca(inicio)}{limite},setpts=PTS-STARTPTS[t{i}]')
        partes.append(_cadeia_dividida(config, largura, altura, f't{i}', f'r{i}', f'g{i}', enquadramento)
                      if perfil == 'dividido' else _cadeia_vertical(config, f't{i}', f'r{i}', enquadramento, inicio, fim if limite else math.inf))
    partes.append(''.join(f'[r{i}]' for i in range(total)) + f'concat=n={total}:v=1:a=0{legenda}[v_final]')
    # Com perfis misturados não existe uma divisão fixa para a marca d'água.
    return ';'.join(partes), 0


def compor_video(config, largura, altura, legenda='', segmentos=None):
    """Filtro do corte vertical. ``segmentos`` ([(início, fim, perfil, enquadramento)]) vem do Podcast automático.

    Com ``so_a_pessoa`` na config, a mesma montagem para o recorte da pessoa (core/pessoa.py): os fundos ficam pretos. Com
    ``zoom_da_fala``, a imagem se aproxima da pessoa em algumas palavras."""
    filtro, divisao = _compor(config, largura, altura, legenda, segmentos)
    if config.get('zoom_da_fala'):
        # O zoom conta os quadros: num vídeo de taxa variável, a conta se perderia.
        filtro = f"[0:v]fps={config['zoom_da_fala']['taxa']}[zoom_entra];{filtro.replace('[0:v]', '[zoom_entra]')}"
    return filtro, divisao


def _compor(config, largura, altura, legenda, segmentos):
    if modo_podcast(config):
        perfil = config.get('perfil_podcast')
        if segmentos:
            return compor_planos(config, largura, altura, legenda, segmentos)
        # Perfil 2 do Podcast: corte vertical único (closes); perfil 1: tela dividida.
        if perfil == 'centralizado':
            return compor_vertical(config, legenda)
        return compor_podcast(config, largura, altura, legenda)
    webcam = config.get('crop_webcam') or {}
    if not config.get('modo_estudio_ativo') or webcam.get('w', 0) <= 0:
        if config.get('enquadramento_vertical') == 'inteiro':
            return compor_inteiro(config, legenda)
        if modo_template(config):
            return compor_template(config, largura, altura, legenda)
        return compor_vertical(config, legenda)
    if segmentos:
        return compor_webcam_planos(config, largura, altura, legenda, segmentos), ALTURA_WEBCAM
    return _cadeia_webcam_conteudo(config, largura, altura, '0:v', 'v_mont') + f';[v_mont]null{legenda}[v_final]', ALTURA_WEBCAM


def _cadeia_webcam_conteudo(config, largura, altura, entrada, saida, prefixo='', caixa=None, inicio=0.0, fim=math.inf):
    """Webcam no espaço 16:9 em cima e conteúdo embaixo. ``caixa``: quadro da webcam nesta cena (em %),
    com ``foco_conteudo`` (centro do rosto do conteúdo, em fração da tela) quando a cena tiver um."""
    w, h, x, y = retangulo(caixa or config.get('crop_webcam') or {}, largura, altura)
    restante = 1920 - ALTURA_WEBCAM
    gw, gh, gx, gy = retangulo(config.get('crop_jogo') or {}, largura, altura)
    foco = (caixa or {}).get('foco_conteudo')
    if foco is not None and gw > 0:
        # O rosto do conteúdo no centro do recorte, dentro da área do conteúdo.
        relativo = min(1.0, max(0.0, (foco * largura - gx) / gw))
        x_conteudo = f'max(0\\,min(iw-ow\\,iw*{relativo:.4f}-ow/2))'
    else:
        x_conteudo = posicao_x(config)
    zoom = zoom_da_fala(config, 'webcam', ALTURA_WEBCAM, inicio, fim)
    return (
        f'[{entrada}]split=2[{prefixo}orig_cam][{prefixo}orig_jogo];'
        + cadeia_webcam(w, h, x, y, f'{prefixo}orig_cam', f'{prefixo}cam', prefixo, bool(config.get('so_a_pessoa'))) + ';'
        f'[{prefixo}orig_jogo]crop={gw}:{gh}:{gx}:{gy},scale=1080:{restante}:force_original_aspect_ratio=increase,'
        f'crop=1080:{restante}:{x_conteudo}:(ih-oh)/2,setsar=1[{prefixo}jogo];'
        + (f'[{prefixo}cam]{zoom[1:]}[{prefixo}cam_perto];[{prefixo}cam_perto]' if zoom else f'[{prefixo}cam]')
        + f'[{prefixo}jogo]vstack=inputs=2[{saida}]'
    )


def compor_webcam_planos(config, largura, altura, legenda, segmentos):
    """Webcam + conteúdo cena a cena ([(início, fim, perfil, dados)]), num vídeo só: 'webcam' com o
    quadro da cena, 'close' no rosto (câmera em tela cheia) ou 'conteudo' no vertical inteiro."""
    total = len(segmentos)
    partes = ['[0:v]split=' + str(total) + ''.join(f'[s{i}]' for i in range(total))]
    for i, (inicio, fim, perfil, dados) in enumerate(segmentos):
        limite = f':end={instante_da_troca(fim)}' if i < total - 1 else ''
        partes.append(f'[s{i}]trim=start={instante_da_troca(inicio)}{limite},setpts=PTS-STARTPTS[t{i}]')
        ate = fim if limite else math.inf
        if perfil == 'webcam':
            partes.append(_cadeia_webcam_conteudo(config, largura, altura, f't{i}', f'r{i}', f'w{i}', dados, inicio, ate))
        else:
            # Close no rosto do streamer; só conteúdo no rosto do conteúdo, se a cena tiver um.
            partes.append(_cadeia_vertical(config, f't{i}', f'r{i}', dados if perfil in ('close', 'conteudo') else None, inicio, ate))
    partes.append(''.join(f'[r{i}]' for i in range(total)) + f'concat=n={total}:v=1:a=0{legenda}[v_final]')
    return ';'.join(partes)
