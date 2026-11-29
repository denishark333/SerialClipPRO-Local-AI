"""Webcam + conteúdo: reencontra a webcam pelo rosto quando ela muda de lugar numa cena.

O quadro desenhado pelo usuário é a referência. Em cada cena (troca de câmera, como no Podcast),
três quadros dizem onde está o rosto do streamer:
1. dentro do quadro: o quadro fica onde está;
2. perto dele (margem em volta): o quadro desliza até o rosto;
3. em outro lugar da tela: só um rosto parado nas três amostras e de tamanho compatível com a
   webcam, para personagens de jogo (que se movem e têm outros tamanhos) não contarem.
Sem rosto confiável, vale o quadro desenhado. O tamanho do quadro nunca muda.
"""
from core import planos

#: Largura do rosto em relação à do quadro da webcam para ele contar como o streamer.
RAZAO_ROSTO = (.15, .8)
#: Margem em volta do quadro (fração do tamanho dele, de cada lado) para o rosto que só se deslocou.
MARGEM_BUSCA = .5
#: Quanto o centro do rosto pode variar entre as amostras (fração da tela) para ser o mesmo rosto parado.
ESTABILIDADE = .03
#: Posição do rosto dentro do quadro quando nenhuma cena do corte serve de referência.
POSICAO_PADRAO = (.5, .42)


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


def _rostos_estaveis(amostras, caixa, minimo):
    """Rostos de tamanho compatível com a webcam presentes em pelo menos ``minimo`` amostras, no mesmo lugar."""
    w_caixa = caixa[2]
    validos = [[r for r in a if RAZAO_ROSTO[0] <= r['w'] / w_caixa <= RAZAO_ROSTO[1]] for a in amostras]
    grupos = []
    for amostra in validos:
        for rosto in amostra:
            for grupo in grupos:
                ref = grupo[0]
                if abs(rosto['cx'] - ref['cx']) <= ESTABILIDADE and abs(rosto['y'] - ref['y']) <= ESTABILIDADE \
                        and len(grupo) < len(amostras):
                    grupo.append(rosto)
                    break
            else:
                grupos.append([rosto])
    return [{k: sum(r[k] for r in g) / len(g) for k in ('x', 'y', 'w', 'h', 'cx')}
            for g in grupos if len(g) >= minimo]


def localizar(caixa, amostras):
    """('dentro' | 'perto' | 'longe' | None, rosto) do streamer numa cena, pelas amostras de rostos."""
    perto = []
    for rosto in _rostos_estaveis(amostras, caixa, 2):
        if _dentro(rosto, caixa):
            return 'dentro', rosto
        if _dentro(rosto, caixa, MARGEM_BUSCA):
            perto.append(rosto)
    centro = (caixa[0] + caixa[2] / 2, caixa[1] + caixa[3] / 2)
    if perto:
        return 'perto', min(perto, key=lambda r: abs(r['cx'] - centro[0]) + abs(r['y'] - centro[1]))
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
    quadros = quadros_por_cena(config, planos.amostrar(video, duracao, executar, largura, altura))
    if not any(movida for *_, movida in quadros):
        return None
    return [(inicio, fim, caixa) for inicio, fim, caixa, _ in quadros]


def quadros_por_cena(config, cenas_amostradas):
    """[(início, fim, caixa em %, movida)] para todas as cenas (de ``planos.amostrar``)."""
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
    anterior = caixa
    for inicio, fim, onde, rosto in cenas:
        if onde in ('perto', 'longe'):
            atual = _mover(caixa, rosto, posicao)
        elif onde == 'dentro':
            atual = caixa
        else:
            atual = anterior  # sem rosto (streamer saiu, câmera escondida): segue a cena anterior
        if fim - inicio < planos.TRECHO_MINIMO and resultado:
            atual = resultado[-1][2]  # cena curta segue a anterior: o quadro não pisca
        if resultado and resultado[-1][2] == atual:
            resultado[-1] = (resultado[-1][0], fim, atual)
        else:
            resultado.append((inicio, fim, atual))
        anterior = atual
    return [(inicio, fim, {'x': c[0] * 100, 'y': c[1] * 100, 'w': c[2] * 100, 'h': c[3] * 100}, c != caixa)
            for inicio, fim, c in resultado]
