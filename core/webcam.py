"""Webcam + conteúdo, cena a cena, pelo rosto do streamer.

O quadro desenhado pelo usuário é a referência. Em cada cena (troca de câmera, como no Podcast),
três quadros dizem onde está o rosto:
1. dentro do quadro ou perto dele: webcam + conteúdo (o quadro desliza até o rosto, se preciso);
2. um rosto grande na tela (câmera em tela cheia): close vertical centrado nele;
3. em outro lugar da tela, parado nas três amostras e de tamanho compatível com a webcam: a webcam
   mudou de lugar e o quadro vai junto (personagens de jogo se movem e têm outros tamanhos);
4. nenhum desses: a webcam saiu, e a cena fica só com o conteúdo, no corte vertical inteiro.
O tamanho do quadro nunca muda. Errar para "só conteúdo" (streamer de lado) não estraga o corte.
"""
from core import planos

#: Largura do rosto em relação à do quadro da webcam para ele contar como o streamer.
RAZAO_ROSTO = (.15, .8)
#: Margem em volta do quadro (fração do tamanho dele, de cada lado) para o rosto que só se deslocou.
MARGEM_BUSCA = .5
#: Quanto o centro do rosto pode variar entre as amostras (fração da tela) para ser o mesmo rosto parado
#: (rosto longe do quadro: personagens de jogo se movem). Perto do quadro, o streamer pode se mexer mais.
ESTABILIDADE = .03
ESTABILIDADE_PERTO = .1
#: Posição do rosto dentro do quadro quando nenhuma cena do corte serve de referência.
POSICAO_PADRAO = (.5, .42)
#: Largura mínima do rosto (fração da tela) para a cena ser a câmera em tela cheia (close).
ROSTO_TELA_CHEIA = .10


def _caixa(config):
    box = config.get('crop_webcam') or {}
    try:
        x, y, w, h = (float(box.get(k, 0)) / 100 for k in ('x', 'y', 'w', 'h'))
    except (TypeError, ValueError):
        return None
    return (x, y, w, h) if w > 0 and h > 0 else None


def modo_webcam(config):
    return bool(config.get('modo_estudio_ativo')) and config.get('layout_estudio', 'webcam') != 'podcast' \
        and _caixa(config) is not None


def _dentro(rosto, caixa, margem=0.0):
    x, y, w, h = caixa
    cy = rosto['y'] + rosto['h'] / 2
    return (x - margem * w <= rosto['cx'] <= x + w + margem * w) and (y - margem * h <= cy <= y + h + margem * h)


def _rostos_estaveis(amostras, caixa, minimo, tolerancia=ESTABILIDADE):
    """Rostos de tamanho compatível com a webcam presentes em pelo menos ``minimo`` amostras, no mesmo lugar."""
    w_caixa = caixa[2]
    validos = [[r for r in a if RAZAO_ROSTO[0] <= r['w'] / w_caixa <= RAZAO_ROSTO[1]] for a in amostras]
    grupos = []
    for amostra in validos:
        for rosto in amostra:
            for grupo in grupos:
                ref = grupo[0]
                if abs(rosto['cx'] - ref['cx']) <= tolerancia and abs(rosto['y'] - ref['y']) <= tolerancia \
                        and len(grupo) < len(amostras):
                    grupo.append(rosto)
                    break
            else:
                grupos.append([rosto])
    return [{k: sum(r[k] for r in g) / len(g) for k in ('x', 'y', 'w', 'h', 'cx')}
            for g in grupos if len(g) >= minimo]


def _rosto_tela_cheia(amostras):
    """O maior rosto da cena se ele ocupa a tela (câmera em tela cheia) em pelo menos duas amostras."""
    grandes = [max(a, key=lambda r: r['w']) for a in amostras if a and max(r['w'] for r in a) >= ROSTO_TELA_CHEIA]
    if len(grandes) < 2:
        return None
    return {k: sum(r[k] for r in grandes) / len(grandes) for k in ('x', 'y', 'w', 'h', 'cx')}


def localizar(caixa, amostras):
    """('dentro' | 'perto' | 'tela_cheia' | 'longe' | None, rosto) do streamer numa cena."""
    # Dentro do quadro desenhado basta aparecer numa amostra: o quadro já diz que é a webcam, e o
    # streamer pode abaixar a cabeça ou se mexer entre as amostras.
    for rosto in _rostos_estaveis(amostras, caixa, 1, tolerancia=1):
        if _dentro(rosto, caixa):
            return 'dentro', rosto
    perto = [r for r in _rostos_estaveis(amostras, caixa, 2, ESTABILIDADE_PERTO) if _dentro(r, caixa, MARGEM_BUSCA)]
    centro = (caixa[0] + caixa[2] / 2, caixa[1] + caixa[3] / 2)
    if perto:
        return 'perto', min(perto, key=lambda r: abs(r['cx'] - centro[0]) + abs(r['y'] - centro[1]))
    if (grande := _rosto_tela_cheia(amostras)) is not None:
        return 'tela_cheia', grande
    longe = _rostos_estaveis(amostras, caixa, len(amostras))
    if longe:
        # O mais parecido em tamanho com um rosto típico de webcam no quadro (~40% da largura).
        return 'longe', min(longe, key=lambda r: abs(r['w'] / caixa[2] - .4))
    return None, None


def _mover(caixa, rosto, posicao):
    """Quadro do mesmo tamanho com o rosto na posição relativa ``posicao``, dentro da tela."""
    x, y, w, h = caixa
    nx = rosto['cx'] - posicao[0] * w
    ny = rosto['y'] + rosto['h'] / 2 - posicao[1] * h
    return (min(1 - w, max(0, nx)), min(1 - h, max(0, ny)), w, h)


def segmentos(config, video, duracao, executar, largura=1920, altura=1080):
    """[(início, fim, caixa em %)] das cenas em que a webcam saiu do quadro desenhado, ou None se ela
    não saiu em nenhuma (o corte segue com o quadro desenhado, como sempre)."""
    if not modo_webcam(config):
        return None
    quadros = quadros_por_cena(config, planos.amostrar(video, duracao, executar, largura, altura, regiao=_caixa(config)))
    if all(perfil == 'webcam' and not movida for _, _, perfil, _, movida in quadros):
        return None
    return [(inicio, fim, perfil, dados) for inicio, fim, perfil, dados, _ in quadros]


def quadros_por_cena(config, cenas_amostradas):
    """[(início, fim, perfil, dados, movida)] para todas as cenas (de ``planos.amostrar``).

    Perfis: 'webcam' (dados: caixa em %), 'close' ({'rosto': ...}) e 'conteudo' (None).
    """
    caixa = _caixa(config)
    if caixa is None or not cenas_amostradas:
        return []
    cenas = [[inicio, fim, *localizar(caixa, amostras)] for inicio, fim, amostras in cenas_amostradas]
    # Onde o rosto fica no quadro do usuário: média das cenas em que ele estava dentro.
    dentro = [r for *_, onde, r in cenas if onde == 'dentro']
    posicao = POSICAO_PADRAO if not dentro else (
        sum(r['cx'] - caixa[0] for r in dentro) / len(dentro) / caixa[2],
        sum(r['y'] + r['h'] / 2 - caixa[1] for r in dentro) / len(dentro) / caixa[3])
    resultado = []
    for inicio, fim, onde, rosto in cenas:
        if onde in ('perto', 'longe'):
            atual = ('webcam', _mover(caixa, rosto, posicao))
        elif onde == 'dentro':
            atual = ('webcam', caixa)
        elif onde == 'tela_cheia':
            atual = ('close', (round(rosto['cx'], 3),))
        else:
            atual = ('conteudo', None)  # a webcam saiu (ou o streamer não está de frente)
        if fim - inicio < planos.TRECHO_MINIMO and resultado:
            atual = resultado[-1][2]  # cena curta segue a anterior: a tela não pisca
        if resultado and resultado[-1][2] == atual:
            resultado[-1] = (resultado[-1][0], fim, atual)
        else:
            resultado.append((inicio, fim, atual))
    saida = []
    for inicio, fim, (perfil, valor) in resultado:
        if perfil == 'webcam':
            dados = {'x': valor[0] * 100, 'y': valor[1] * 100, 'w': valor[2] * 100, 'h': valor[3] * 100}
            saida.append((inicio, fim, 'webcam', dados, valor != caixa))
        elif perfil == 'close':
            saida.append((inicio, fim, 'close', {'rosto': {'cx': valor[0]}}, False))
        else:
            saida.append((inicio, fim, 'conteudo', None, False))
    return saida
