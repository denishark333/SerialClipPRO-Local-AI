"""Efeitos da Revisão (aba ③ do Editar Corte): velocidade (direta ou em rampa), remover um pedaço, replay,
congelar, zoom de impacto (num ponto da tela), tremor e transições (flash, escurecer, desfoque, glitch).

Os efeitos ficam como uma lista na base do corte, com os tempos do vídeo original da base
(``original.mp4``); o Aplicar renderiza sempre a partir dele, então desfazer é tirar o efeito da lista.

- Efeitos de tempo (velocidade, remover, replay, congelar) refazem o recorte do original como uma lista de
  pedaços (``pedacos``): cada pedaço mantido entra com a própria velocidade, o removido sai, o replay repete
  o trecho logo depois dele e o congelar insere a imagem parada, sem som. A legenda palavra por palavra passa
  pela mesma conta (``mapear``) e some durante o replay e o congelado.
- Efeitos de câmera (zoom, tremor) entram na composição logo antes da legenda (``filtro_camera``): a
  imagem amplia e treme, a legenda e o título continuam firmes.
- Transições (flash, escurecer, desfoque, glitch) entram no mesmo ponto (``filtro_transicoes``). Escurecer no
  começo do corte é um fade de entrada, no fim um fade de saída e no meio um "piscar" no preto.
- Clima (raiva) também: o tremor contínuo vai com a câmera, o vermelho, o rastro e o escurecido das bordas
  em ``filtro_clima``, e os rabiscos são desenhos no arquivo da legenda (``rabiscos_ass``), por cima da imagem.
"""
import math
from array import array
from collections import namedtuple
import subprocess

from core import sobreposicoes
from core.efeitos_valores import VALORES
from core.textos import tr

# Os números ficam em efeitos.json, o mesmo arquivo que a tela usa.
TIPOS = VALORES['tipos']
TEMPO = tuple(TIPOS['tempo'])
CAMERA = tuple(TIPOS['camera'])
TRANSICAO = tuple(TIPOS['transicao'])
#: Clima: um momento pronto que dura o trecho marcado. Raiva: imagem avermelhada e estremecida, com
#: rastro de movimento e rabiscos brancos riscando das bordas.
CLIMA = tuple(TIPOS['clima'])
#: Imagens e memes (seta e círculo, num ponto da tela), o título temporário e o texto animado: por cima da imagem.
SOBREPOSICAO = tuple(TIPOS['imagens'] + TIPOS['texto'])
#: To Be Continued: quanto tempo a imagem fica congelada (o corte termina nela).
SEGUNDOS_CONTINUA = tuple(VALORES['continua']['segundos'])
#: Áudio escolhido pela pessoa para o To Be Continued: guardado no app com um nome próprio.
AUDIO_VALIDO = r'^[0-9a-f]{16}\.(mp3|m4a|aac|wav|ogg|opus|flac)$'
EXTENSOES_AUDIO = ('mp3', 'm4a', 'aac', 'wav', 'ogg', 'opus', 'flac')
TAMANHO_MAXIMO_AUDIO = 40 * 1024 * 1024
#: Tremor contínuo da Raiva (px): mais leve e mais rápido que o Tremor.
TREMOR_RAIVA = VALORES['raiva']['tremor']
#: Rabiscos da Raiva: quantos por instante e quanto tempo cada leva fica na tela (s).
RABISCOS_POR_LEVA, LEVA_RABISCOS = VALORES['raiva']['rabiscos_por_leva'], VALORES['raiva']['leva']
#: Efeitos de um ponto só (sem duração no original): o congelar insere a pausa naquele instante.
PONTO = tuple(TIPOS['ponto'])
#: Desfoque em degraus (raio, parte central da janela em que vale): sobe até o meio e desce.
DESFOQUE = tuple(tuple(degrau) for degrau in VALORES['desfoque'])
#: Onda do áudio: picos por segundo do original, para a linha do tempo da aba ③.
PICOS_POR_SEGUNDO = 20
#: Fatores oferecidos na biblioteca; o atempo do FFmpeg aceita de 0,5 a 100 numa passada só.
FATORES = tuple(VALORES['velocidade']['fatores'])
#: Velocidade em rampa: cada ponta do bloco muda aos poucos, em degraus curtos (tempo do original).
RAMPA_MAXIMA = VALORES['velocidade']['rampa_maxima']
DEGRAUS_RAMPA = VALORES['velocidade']['degraus_rampa']
#: Replay: repete em velocidade normal ou em câmera lenta.
FATORES_REPLAY = tuple(VALORES['replay']['fatores'])
#: Congelar: quanto tempo (s) a imagem fica parada.
SEGUNDOS_CONGELAR = tuple(VALORES['congelar']['segundos'])
ZOOM = VALORES['zoom']
#: Tremor: deslocamento máximo, em pixels do corte vertical (1080 de largura).
TREMOR = VALORES['tremor']
#: O zoom chega ao alvo neste tempo (s): um "soco" rápido, sem o salto seco de um quadro para outro.
RAMPA_ZOOM = 0.12
#: Glitch: as cores se separam e a imagem chia, alternando o lado a cada fatia deste tamanho (s).
FATIA_GLITCH = 0.06
DURACAO_MINIMA = VALORES['duracao_minima']
MAXIMO = VALORES['maximo']
#: O corte precisa continuar com algo depois dos efeitos de tempo.
SOBRA_MINIMA = VALORES['sobra_minima']

#: Um pedaço do corte final: de ``a`` até ``b`` do original, no ``fator`` de velocidade. ``papel``: 'normal',
#: 'replay' (a repetição) ou 'congelado' (a imagem de ``a`` parada por ``segundos``, sem som).
Parte = namedtuple('Parte', 'a b fator papel segundos', defaults=('normal', 0.0))
#: Papéis que não andam no relógio do original: o tempo do original nunca cai neles.
INSERIDOS = ('replay', 'congelado')
#: Um efeito que começa a menos que isto (s) do fim de um replay começa na emenda, e vem depois da repetição.
FOLGA_EMENDA = 0.05


def _parte(p):
    return p if isinstance(p, Parte) else Parte(*p)


def curto(duracao):
    """Curto demais: abaixo do mínimo, com folga para o arredondamento (10.6 - 10.3 dá 0.29999...).
    Toda comparação com o mínimo passa por aqui, igual a ``curto`` de frontend/src/efeitosCorte.js."""
    return duracao < DURACAO_MINIMA - 1e-6


def ajustar(efeitos, inicio, fim):
    """Efeitos já salvos depois de o corte mudar de tamanho: aparados ao novo intervalo; os que ficaram de
    fora (ou curtos demais) saem. Assim mudar o início ou o fim na aba ① nunca trava o Aplicar."""
    ajustados = []
    for efeito in efeitos:
        if efeito.get('tipo') in PONTO:
            if inicio <= efeito.get('inicio', -1) < fim:
                ajustados.append(dict(efeito))
            continue
        a, b = max(efeito.get('inicio', 0), inicio), min(efeito.get('fim', 0), fim)
        if not curto(b - a):
            ajustados.append({**efeito, 'inicio': a, 'fim': b})
    return ajustados


def _conferir(efeito, inicio, fim):
    """Um efeito conferido (tipo, tempos dentro de [inicio, fim], parâmetros); ValueError se não serve."""
    tipo, a, b = efeito.get('tipo'), efeito.get('inicio'), efeito.get('fim')
    if tipo not in TEMPO + CAMERA + TRANSICAO + CLIMA + SOBREPOSICAO or not all(isinstance(t, (int, float)) and math.isfinite(t) for t in (a, b)):
        raise ValueError(tr('efeitos.invalido'))
    if tipo in PONTO:
        # Um instante só: precisa cair dentro do corte, antes do fim.
        if not inicio - .01 <= a < fim:
            raise ValueError(tr('efeitos.fora_do_corte'))
        if efeito.get('segundos') not in (SEGUNDOS_CONTINUA if tipo == 'continua' else SEGUNDOS_CONGELAR):
            raise ValueError(tr('efeitos.invalido'))
        ponto = round(max(a, inicio), 3)
        item = {'tipo': tipo, 'inicio': ponto, 'fim': ponto, 'segundos': float(efeito['segundos'])}
        if tipo == 'continua':
            item.update(_audio_do_efeito(efeito))
        return item
    if curto(b - a):
        from core.interface import idioma
        minimo = f'{DURACAO_MINIMA:g}'
        raise ValueError(tr('efeitos.curto', minimo=minimo if idioma() == 'en' else minimo.replace('.', ',')))
    if a < inicio - .01 or b > fim + .01:
        raise ValueError(tr('efeitos.fora_do_corte'))
    item = {'tipo': tipo, 'inicio': round(max(a, inicio), 3), 'fim': round(min(b, fim), 3)}
    if tipo == 'velocidade':
        if efeito.get('fator') not in FATORES or efeito.get('rampa') not in (None, True, False):
            raise ValueError(tr('efeitos.invalido'))
        item['fator'] = float(efeito['fator'])
        if efeito.get('rampa'):
            item['rampa'] = True
    elif tipo == 'replay':
        if efeito.get('fator', 1.0) not in FATORES_REPLAY:
            raise ValueError(tr('efeitos.invalido'))
        item['fator'] = float(efeito.get('fator', 1.0))
    elif tipo == 'zoom':
        if efeito.get('intensidade') not in ZOOM:
            raise ValueError(tr('efeitos.invalido'))
        item['intensidade'] = efeito['intensidade']
        # Ponto da tela para onde o zoom aproxima (%, do corte vertical); sem ele, o centro.
        for eixo in ('x', 'y'):
            valor = efeito.get(eixo)
            if valor is None:
                continue
            if not isinstance(valor, (int, float)) or not 0 <= valor <= 100:
                raise ValueError(tr('efeitos.invalido'))
            if valor != 50:
                item[eixo] = float(valor)
    elif tipo == 'tremor':
        if efeito.get('intensidade') not in TREMOR:
            raise ValueError(tr('efeitos.invalido'))
        item['intensidade'] = efeito['intensidade']
    elif tipo in ('seta', 'circulo'):
        # Ponto da tela (%, do corte vertical): para onde a seta aponta, ou o centro do círculo.
        for eixo in ('x', 'y'):
            valor = efeito.get(eixo, 50)
            if not isinstance(valor, (int, float)) or not 0 <= valor <= 100:
                raise ValueError(tr('efeitos.invalido'))
            item[eixo] = float(valor)
        if tipo == 'circulo':
            if efeito.get('tamanho', 'medio') not in sobreposicoes.TAMANHOS_CIRCULO:
                raise ValueError(tr('efeitos.invalido'))
            item['tamanho'] = efeito.get('tamanho', 'medio')
    elif tipo == 'texto':
        from core.subtitles import texto_titulo
        texto = texto_titulo(efeito.get('texto') if isinstance(efeito.get('texto'), str) else '')
        if not texto or efeito.get('entrada', 'instantanea') not in sobreposicoes.ENTRADAS:
            raise ValueError(tr('efeitos.invalido'))
        item.update(texto=texto, entrada=efeito.get('entrada', 'instantanea'))
    elif tipo == 'animado':
        from core import texto_animado
        item.update(texto_animado.conferir(efeito))
    return item


def _audio_do_efeito(efeito):
    """Áudio do To Be Continued (opcional): o arquivo guardado, o nome para mostrar e o ápice (s)."""
    import re
    audio = efeito.get('audio')
    if audio is None:
        return {}
    apice = efeito.get('apice')
    if not isinstance(audio, str) or not re.match(AUDIO_VALIDO, audio) or \
            (apice is not None and (not isinstance(apice, (int, float)) or not 0 <= apice <= 3600)):
        raise ValueError(tr('efeitos.invalido'))
    nome = ' '.join(str(efeito.get('nome_audio') or audio).split())[:120]
    return {'audio': audio, 'nome_audio': nome, **({'apice': float(apice)} if apice is not None else {})}


def sobrepostos(um, outro):
    """Dois efeitos de tempo que se atrapalham: blocos que se cruzam, ou um congelar dentro de um bloco."""
    if um['tipo'] in PONTO and outro['tipo'] in PONTO:
        return False
    if um['tipo'] in PONTO or outro['tipo'] in PONTO:
        ponto, bloco = (um, outro) if um['tipo'] in PONTO else (outro, um)
        return bloco['inicio'] + 1e-6 < ponto['inicio'] < bloco['fim'] - 1e-6
    return max(um['inicio'], outro['inicio']) < min(um['fim'], outro['fim']) - 1e-6


def normalizar(efeitos, duracao):
    """A lista guardada na base: cada efeito conferido dentro do original inteiro, em ordem.

    Fica guardada inteira, mesmo com efeitos fora do intervalo atual do corte: encurtar o corte na aba ① e
    depois aumentar de novo traz os efeitos de volta. O render usa ``validar(ajustar(...))``.
    """
    if len(efeitos) > MAXIMO:
        raise ValueError(tr('efeitos.muitos', maximo=MAXIMO))
    return sorted((_conferir(e, 0, duracao) for e in efeitos), key=lambda e: (e['inicio'], e['fim']))


def validar(efeitos, inicio, fim):
    """Lista conferida e em ordem; ValueError com a frase para a tela se algum efeito não serve."""
    if len(efeitos) > MAXIMO:
        raise ValueError(tr('efeitos.muitos', maximo=MAXIMO))
    conferidos = sorted((_conferir(e, inicio, fim) for e in efeitos), key=lambda e: (e['inicio'], e['fim']))
    tempo = [e for e in conferidos if e['tipo'] in TEMPO]
    if any(sobrepostos(um, outro) for n, um in enumerate(tempo) for outro in tempo[n + 1:]):
        raise ValueError(tr('efeitos.sobrepostos'))
    if duracao_final(pedacos(conferidos, inicio, fim)) < SOBRA_MINIMA:
        raise ValueError(tr('efeitos.sem_sobra'))
    return conferidos


def degraus_da_rampa(a, b, fator):
    """Velocidade em rampa: [(de, até, fator)] do bloco, subindo de 1x ao ``fator`` em degraus na entrada e
    descendo na saída; no meio, o ``fator`` cheio. Cada ponta dura até RAMPA_MAXIMA (ou um terço do bloco)."""
    ponta = min(RAMPA_MAXIMA, (b - a) / 3)
    passo = ponta / DEGRAUS_RAMPA
    subida = [fator ** ((k + 1) / (DEGRAUS_RAMPA + 1)) for k in range(DEGRAUS_RAMPA)]
    degraus = [(a + k * passo, a + (k + 1) * passo, f) for k, f in enumerate(subida)]
    degraus.append((a + ponta, b - ponta, fator))
    degraus += [(b - ponta + k * passo, b - ponta + (k + 1) * passo, f) for k, f in enumerate(reversed(subida))]
    return [(round(de, 4), round(ate, 4), round(f, 4)) for de, ate, f in degraus]


def pedacos(efeitos, inicio, fim):
    """O corte final como pedaços do original, em ordem (lista de ``Parte``); sem efeito de tempo, o corte
    inteiro. O congelar entra antes de um bloco que comece no mesmo instante."""
    partes, cursor = [], inicio
    ordem = sorted((e for e in efeitos if e['tipo'] in TEMPO),
                   key=lambda e: (e['inicio'], 0 if e['tipo'] in PONTO else 1))
    for efeito in ordem:
        if efeito['tipo'] in PONTO:
            ponto = min(max(efeito['inicio'], inicio), fim)
            if ponto < cursor:
                continue
            if ponto > cursor:
                partes.append(Parte(cursor, ponto, 1.0))
            partes.append(Parte(ponto, ponto, 1.0, 'congelado', efeito['segundos']))
            cursor = ponto
            if efeito['tipo'] == 'continua':
                # To Be Continued: o corte termina na imagem congelada.
                return [p for p in partes if p.papel == 'congelado' or p.b - p.a > 1e-3]
            continue
        a, b = max(efeito['inicio'], inicio), min(efeito['fim'], fim)
        if b <= cursor:
            continue
        if a > cursor:
            partes.append(Parte(cursor, a, 1.0))
        a = max(a, cursor)
        if efeito['tipo'] == 'velocidade':
            if efeito.get('rampa'):
                partes += [Parte(de, ate, f) for de, ate, f in degraus_da_rampa(a, b, efeito['fator'])]
            else:
                partes.append(Parte(a, b, efeito['fator']))
        elif efeito['tipo'] == 'replay':
            partes += [Parte(a, b, 1.0), Parte(a, b, efeito.get('fator', 1.0), 'replay')]
        cursor = b
    if cursor < fim:
        partes.append(Parte(cursor, fim, 1.0))
    return [p for p in partes if p.papel == 'congelado' or p.b - p.a > 1e-3]


def tem_tempo(efeitos):
    return any(e['tipo'] in TEMPO for e in efeitos)


def duracao_parte(parte):
    parte = _parte(parte)
    return parte.segundos if parte.papel == 'congelado' else (parte.b - parte.a) / parte.fator


def duracao_final(partes):
    return sum(duracao_parte(p) for p in partes)


def mapear(t, partes, lado='inicio'):
    """Tempo do original no corte final (a primeira vez que ele aparece). Num pedaço removido, ``lado``
    decide: 'inicio' vai para o começo do que vem depois, 'fim' para o fim do que veio antes. Fora dos
    pedaços: None. Replay e congelado contam na duração, mas o original nunca cai neles.

    Na emenda, o início segue a ordem da linha do tempo e da prévia: o que começa onde um replay termina
    vem depois da repetição, e o que começa num congelar aparece junto com a imagem parada."""
    partes = [_parte(p) for p in partes]
    saida = 0.0
    for n, parte in enumerate(partes):
        if parte.papel in INSERIDOS:
            if lado == 'inicio' and parte.papel == 'congelado' and t <= parte.a + 1e-6:
                return saida
            saida += duracao_parte(parte)
            continue
        if t < parte.a:
            return saida if lado == 'inicio' else (saida if saida > 0 else None)
        repete = n + 1 < len(partes) and partes[n + 1].papel == 'replay'
        na_emenda = lado == 'inicio' and repete and parte.b - t <= FOLGA_EMENDA
        if t <= parte.b and not na_emenda:
            return saida + (t - parte.a) / parte.fator
        saida += duracao_parte(parte)
    return saida if lado == 'fim' else None


def inseridos(partes):
    """Intervalos do corte final com replay ou imagem congelada: [(de, até)]."""
    intervalos, saida = [], 0.0
    for parte in map(_parte, partes):
        duracao = duracao_parte(parte)
        if parte.papel in INSERIDOS:
            intervalos.append((saida, saida + duracao))
        saida += duracao
    return intervalos


def remapear_palavras(grupos, partes):
    """As palavras de cada frase no tempo do corte final (como ``palavras_no_intervalo``); as que caem num
    pedaço removido saem. Uma frase que atravessa um replay ou um congelado vira duas: a legenda some
    durante a repetição e volta depois. Uma palavra que atravessa fica só no lado em que dura mais."""
    pausas = inseridos(partes)
    resultado = []
    for grupo in grupos:
        palavras = []
        for p in grupo['palavras']:
            de, ate = mapear(p['start'], partes, 'inicio'), mapear(p['end'], partes, 'fim')
            for a, b in pausas if de is not None and ate is not None else ():
                if de < b - 1e-6 and ate > a + 1e-6:
                    de, ate = (b, ate) if ate - b >= a - de else (de, a)
            if de is not None and ate is not None and ate - de > 0.02:
                anterior = palavras[-1] if palavras else None
                if anterior and any(anterior['end'] - 1e-6 <= a and a < de for a, _ in pausas):
                    resultado.append(palavras)
                    palavras = []
                palavras.append({'start': round(de, 3), 'end': round(ate, 3), 'word': p['word']})
        resultado.append(palavras)
    return resultado


#: Áudio de todos os pedaços no mesmo formato: o concat junta trechos do original e silêncios.
AUDIO_PADRAO = 'aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo'


def filtro_recorte(partes, fps):
    """filter_complex que monta o corte com as velocidades, as repetições, as pausas e sem os pedaços
    removidos: saídas [v] e [a].

    O ``fps`` fixo no fim evita quadros faltando na câmera lenta (cada quadro passa a durar o dobro)."""
    cadeias, juntar = [], ''
    for i, parte in enumerate(map(_parte, partes)):
        a, b, fator = parte.a, parte.b, parte.fator
        if parte.papel == 'congelado':
            # O quadro do instante, repetido pela duração da pausa; o som para junto.
            video = (f'[0:v]trim=start={a:.3f},setpts=PTS-STARTPTS,trim=end_frame=1,'
                     f'tpad=stop_mode=clone:stop_duration={parte.segundos:g},trim=duration={parte.segundos:g},'
                     f'setpts=PTS-STARTPTS[v{i}]')
            audio = f'anullsrc=r=48000:cl=stereo,atrim=duration={parte.segundos:g},{AUDIO_PADRAO}[a{i}]'
        else:
            video = f'[0:v]trim={a:.3f}:{b:.3f},setpts=(PTS-STARTPTS)/{fator:g}[v{i}]'
            audio = (f'[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS' + (f',atempo={fator:g}' if fator != 1 else '')
                     + f',{AUDIO_PADRAO}[a{i}]')
        cadeias += [video, audio]
        juntar += f'[v{i}][a{i}]'
    cadeias.append(f'{juntar}concat=n={len(partes)}:v=1:a=1[vc][a]')
    cadeias.append(f'[vc]fps={fps}[v]')
    return ';'.join(cadeias)


def taxa_de_quadros(caminho, executar):
    """Quadros por segundo do vídeo (como o ffprobe dá: '30000/1001'); 30 se não der para ler."""
    resultado = executar(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=avg_frame_rate',
                          '-of', 'default=noprint_wrappers=1:nokey=1', str(caminho)])
    taxa = (getattr(resultado, 'stdout', '') or '').strip().splitlines()
    try:
        numerador, _, denominador = taxa[0].partition('/')
        if float(numerador) / float(denominador or 1) > 0:
            return taxa[0]
    except (IndexError, ValueError, ZeroDivisionError):
        pass
    return '30'


def filtro_camera(efeitos, partes, largura=1080, altura=1920):
    """Sufixo de filtros (",scale=...,crop=...") com zoom e tremor no tempo do corte final; vazio sem eles.

    A imagem é ampliada quadro a quadro e recortada de volta ao tamanho do corte: no zoom, pelo centro; no
    tremor, com o centro oscilando. O tremor amplia um pouco a imagem para ter de onde oscilar.
    """
    zoom, dx, dy, px, py = [], [], [], [], []
    for i, efeito in enumerate(e for e in efeitos if e['tipo'] in CAMERA + ('raiva',)):
        a, b = mapear(efeito['inicio'], partes, 'inicio'), mapear(efeito['fim'], partes, 'fim')
        if a is None or b is None or b - a < 0.05:
            continue
        janela = f'between(t,{a:.3f},{b:.3f})'
        if efeito['tipo'] == 'zoom':
            zoom.append(f'{ZOOM[efeito["intensidade"]] - 1:g}*{janela}*clip((t-{a:.3f})/{RAMPA_ZOOM},0,1)')
            # Zoom num ponto: o recorte ampliado se ancora nele (o ponto fica no mesmo lugar da tela).
            if efeito.get('x', 50) != 50:
                px.append(f'{(efeito["x"] - 50) / 100:g}*{janela}')
            if efeito.get('y', 50) != 50:
                py.append(f'{(efeito["y"] - 50) / 100:g}*{janela}')
        else:
            # Tremor; a Raiva treme o trecho todo, mais leve e mais rápido.
            raiva = efeito['tipo'] == 'raiva'
            amplitude = TREMOR_RAIVA if raiva else TREMOR[efeito['intensidade']]
            rapidez = (97, 83) if raiva else (71, 53)
            zoom.append(f'{(2 * amplitude + 8) / largura:.4f}*{janela}')
            dx.append(f'{amplitude}*{janela}*sin(t*{rapidez[0]}+{i})')
            dy.append(f'{amplitude}*{janela}*cos(t*{rapidez[1]}+{i})')
    if not zoom:
        return ''
    fator = '(1+' + '+'.join(zoom) + ')'

    def recorte(lado, ancoras, desvios):
        # A sobra (quanto a imagem ampliada passa do corte) é calculada aqui: o in_w e o in_h do crop ficam no
        # tamanho do primeiro quadro (FFmpeg 8), dariam sempre zero e o zoom iria para o canto de cima à esquerda.
        ancora = '(0.5' + ''.join(f'+{p}' for p in ancoras) + ')'
        return (f'st(0,trunc({lado}*{fator}/2)*2-{lado});clip(ld(0)*{ancora}' + ''.join(f'+{d}' for d in desvios)
                + ',0,ld(0))')
    x, y = recorte(largura, px, dx), recorte(altura, py, dy)
    return (f",scale=w='trunc(iw*{fator}/2)*2':h='trunc(ih*{fator}/2)*2':eval=frame"
            f",crop={largura}:{altura}:x='{x}':y='{y}'")


#: Quadros-chave do tremor por segundo, no máximo: acima disso a linha do tempo do CapCut só fica mais pesada.
TREMOR_POR_SEGUNDO = 30


def camera_em_pontos(efeitos, partes, taxa, largura=1080, altura=1920):
    """O zoom e o tremor de ``filtro_camera`` em números, para quem anima por quadros-chave: (instantes, em).

    ``em(t)`` dá (fator, dx, dy) no tempo do corte final: o ponto (x, y) da tela aparece em (x * fator - dx,
    y * fator - dy). ``instantes``: onde os valores mudam de rumo; entre eles, uma reta serve. O tremor é medido
    nos próprios quadros do vídeo (``taxa``), como no render. A Raiva não entra.
    """
    janelas, instantes = [], set()
    for i, efeito in enumerate(e for e in efeitos if e['tipo'] in CAMERA + ('raiva',)):
        a, b = mapear(efeito['inicio'], partes, 'inicio'), mapear(efeito['fim'], partes, 'fim')
        if efeito['tipo'] == 'raiva' or a is None or b is None or b - a < 0.05:
            continue
        janelas.append((efeito, i, a, b))
        instantes |= {a, b - .001, b}
        if efeito['tipo'] == 'zoom':
            instantes.add(min(b - .001, a + RAMPA_ZOOM))
        else:
            instantes.add(max(0.0, a - .001))
            passo = max(1, math.ceil(taxa / TREMOR_POR_SEGUNDO - .01))
            instantes |= {k / taxa for k in range(math.ceil(a * taxa), math.ceil(b * taxa), passo)}

    def em(t):
        fator, ancora_x, ancora_y, dx, dy = 1.0, .5, .5, 0.0, 0.0
        for efeito, i, a, b in janelas:
            if not a <= t < b:
                continue
            if efeito['tipo'] == 'zoom':
                fator += (ZOOM[efeito['intensidade']] - 1) * min(1.0, (t - a) / RAMPA_ZOOM)
                ancora_x += (efeito.get('x', 50) - 50) / 100
                ancora_y += (efeito.get('y', 50) - 50) / 100
            else:
                amplitude = TREMOR[efeito['intensidade']]
                fator += (2 * amplitude + 8) / largura
                dx += amplitude * math.sin(t * 71 + i)
                dy += amplitude * math.cos(t * 53 + i)
        sobra_x, sobra_y = largura * (fator - 1), altura * (fator - 1)
        return fator, min(sobra_x, max(0.0, sobra_x * ancora_x + dx)), min(sobra_y, max(0.0, sobra_y * ancora_y + dy))
    return sorted(instantes), em


def _janela_da_transicao(efeito, partes):
    """(início, fim) de uma transição no corte final; None se ela não aparece. Ela é um instante de passagem:
    um replay ou uma imagem congelada no meio não a estica (um clarão de 0,3 s cobriria a repetição inteira).
    A que termina no fim do corte continua terminando nele."""
    a, b = mapear(efeito['inicio'], partes, 'inicio'), mapear(efeito['fim'], partes, 'fim')
    if a is None or b is None:
        return None
    parada = sum(ate - de for de, ate in inseridos(partes) if de >= a - 1e-6 and ate <= b + 1e-6)
    if b > duracao_final(partes) - 0.05:
        a += parada
    else:
        b -= parada
    return (a, b) if b - a >= 0.05 else None


def filtro_transicoes(efeitos, partes):
    """Sufixo de filtros com as transições no tempo do corte final (",eq=...,boxblur=..."); vazio sem elas.

    Flash e escurecer mexem no brilho e na saturação quadro a quadro (branco: brilho +1; preto: brilho -1;
    sem cor nos dois); o desfoque liga desfoques em degraus pela janela, mais forte no meio; o glitch separa
    as cores (chromashift, sem sair do YUV) e põe chiado.
    """
    total = duracao_final(partes)
    luz, cor, desfoques = [], [], []
    for efeito in (e for e in efeitos if e['tipo'] in TRANSICAO):
        janela = _janela_da_transicao(efeito, partes)
        if not janela:
            continue
        a, b = janela
        d = b - a
        if efeito['tipo'] == 'glitch':
            # Cores separadas para um lado e para o outro, alternando a cada fatia, com chiado por cima.
            janela = f'between(t,{a:.3f},{b:.3f})'
            fatia = f'lt(mod(t-{a:.3f},{2 * FATIA_GLITCH:g}),{FATIA_GLITCH:g})'
            desfoques.append(f",chromashift=cbh=18:crh=-18:cbv=4:enable='{janela}*{fatia}'"
                             f",chromashift=cbh=-14:crh=14:cbv=-6:enable='{janela}*(1-{fatia})'"
                             f",noise=alls=28:allf=t:enable='{janela}'")
            continue
        if efeito['tipo'] == 'desfoque':
            for raio, parte in DESFOQUE:
                sobra = d * (1 - parte) / 2
                desfoques.append(f",boxblur={raio}:enable='between(t,{a + sobra:.3f},{b - sobra:.3f})'")
            continue
        if efeito['tipo'] == 'flash':
            pico = a + d * 0.2   # acende rápido e apaga devagar
            forma, sinal = f'min(clip((t-{a:.3f})/{pico - a:.3f},0,1),clip(({b:.3f}-t)/{b - pico:.3f},0,1))', '+'
        elif a < 0.05:           # começo do corte: sai do preto
            forma, sinal = f'clip(({b:.3f}-t)/{d:.3f},0,1)', '-'
        elif b > total - 0.05:   # fim do corte: vai para o preto
            forma, sinal = f'clip((t-{a:.3f})/{d:.3f},0,1)', '-'
        else:
            meio = (a + b) / 2
            forma, sinal = f'min(clip((t-{a:.3f})/{meio - a:.3f},0,1),clip(({b:.3f}-t)/{b - meio:.3f},0,1))', '-'
        luz.append(f'{sinal}{forma}')
        cor.append(f'-{forma}')
    filtro = ''
    if luz:
        filtro += f",eq=brightness='0{''.join(luz)}':saturation='max(0,1{''.join(cor)})':eval=frame"
    return filtro + ''.join(desfoques)


def _janelas_do_clima(efeitos, partes, tipo):
    """[(a, b)] no tempo do corte final de cada bloco ``tipo`` do Clima."""
    janelas = []
    for efeito in (e for e in efeitos if e['tipo'] == tipo):
        a, b = mapear(efeito['inicio'], partes, 'inicio'), mapear(efeito['fim'], partes, 'fim')
        if a is not None and b is not None and b - a >= 0.05:
            janelas.append((a, b))
    return janelas


def janela_continua(efeitos, partes):
    """(início, fim) da imagem congelada do To Be Continued no corte final; None sem ele."""
    for efeito in (e for e in efeitos if e['tipo'] == 'continua'):
        inicio = mapear(efeito['inicio'], partes, 'inicio')
        if inicio is not None:
            return inicio, inicio + efeito['segundos']
    return None


def filtro_clima(efeitos, partes):
    """Sufixo de filtros do Clima no tempo do corte final; vazio sem ele. Raiva: rastro de movimento (um
    desfoque mais largo que alto, que com o tremor parece borrão), a imagem avermelhada e mais dura, e as
    bordas escurecidas."""
    filtro = ''
    janela = janela_continua(efeitos, partes)
    if janela:
        # To Be Continued: a imagem congelada vira papel velho (sépia, contraste lavado, grão e bordas escuras).
        # O format volta ao YUV antes do eq (depois do misturador a imagem é RGB).
        quando = f"enable='between(t,{janela[0]:.3f},{janela[1] + 1:.3f})'"
        filtro += (f",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131:{quando}"
                   f",format=yuv420p,eq=contrast=.82:brightness=.05:saturation=.8:{quando}"
                   f",noise=alls=16:allf=t:{quando},vignette=angle=PI/4:{quando}")
    for a, b in _janelas_do_clima(efeitos, partes, 'raiva'):
        janela = f"enable='between(t,{a:.3f},{b:.3f})'"
        # O eq vem antes do vermelho: depois do misturador a imagem é RGB, e o eq trataria um canal de cor
        # como brilho (cores estouradas). O format devolve o YUV para o escurecido e para o resto. O rastro é
        # um desfoque mais largo que alto: o tmix, ligado só num trecho, corrompe os quadros.
        filtro += (f",avgblur=sizeX=7:sizeY=2:{janela}"
                   f",eq=contrast=1.12:saturation=1.25:{janela}"
                   f",colorchannelmixer=rr=1:rg=.35:rb=.3:gr=.08:gg=.28:gb=.08:br=.16:bg=.08:bb=.36:{janela}"
                   f",format=yuv420p,vignette=angle=PI/4.5:{janela}")
    return filtro


def _rabisco(sorteio, largura=1080, altura=1920):
    """Um rabisco: uma cunha branca fina que sai de uma borda e afina em direção ao meio, em px do corte."""
    lado = sorteio.choice(('cima', 'baixo', 'esquerda', 'direita', 'cima', 'baixo'))
    if lado in ('cima', 'baixo'):
        x0, y0 = sorteio.uniform(.05, .95) * largura, (0 if lado == 'cima' else altura)
    else:
        x0, y0 = (0 if lado == 'esquerda' else largura), sorteio.uniform(.08, .92) * altura
    alvo_x = largura / 2 + sorteio.uniform(-.18, .18) * largura
    alvo_y = altura / 2 + sorteio.uniform(-.15, .15) * altura
    dx, dy = alvo_x - x0, alvo_y - y0
    distancia = math.hypot(dx, dy)
    comprimento = sorteio.uniform(.22, .42) * distancia
    ux, uy = dx / distancia, dy / distancia
    base = sorteio.uniform(7, 15)
    px, py = -uy * base / 2, ux * base / 2
    return [(x0 + px, y0 + py), (x0 - px, y0 - py), (x0 + ux * comprimento, y0 + uy * comprimento)]


def rabiscos_ass(efeitos, partes, tempo, largura=1080, altura=1920):
    """Linhas do arquivo da legenda com os rabiscos da Raiva: a cada LEVA_RABISCOS segundos, uma leva nova
    de cunhas brancas saindo das bordas, sorteadas sempre do mesmo jeito (o render se repete igual).
    ``tempo`` formata os instantes como o resto do arquivo. O desenho usa a escala da tela da legenda
    (384 x 288 sobre o corte)."""
    import random
    escala_x, escala_y = 384 / largura, 288 / altura
    linhas = []
    for n, (a, b) in enumerate(_janelas_do_clima(efeitos, partes, 'raiva')):
        sorteio = random.Random(f'raiva:{n}:{a:.3f}')
        leva = a
        while leva < b - 0.02:
            fim_leva = min(b, leva + LEVA_RABISCOS)
            for _ in range(RABISCOS_POR_LEVA):
                pontos = [(x * escala_x, y * escala_y) for x, y in _rabisco(sorteio, largura, altura)]
                desenho = 'm {:.1f} {:.1f} l {:.1f} {:.1f} {:.1f} {:.1f}'.format(*pontos[0], *pontos[1], *pontos[2])
                linhas.append(f'Dialogue: 3,{tempo(leva)},{tempo(fim_leva)},Default,,0,0,0,,'
                              f'{{\\an7\\pos(0,0)\\bord0\\shad0\\blur0.4\\1c&HFFFFFF&\\1a&H18&\\p1}}{desenho}\n')
            leva = fim_leva
    return ''.join(linhas)


def no_corte(efeitos, partes, tipos):
    """(efeito, de, até) no tempo do corte final, para os efeitos destes ``tipos`` que aparecem nele."""
    for efeito in (e for e in efeitos if e['tipo'] in tipos):
        a, b = mapear(efeito['inicio'], partes, 'inicio'), mapear(efeito['fim'], partes, 'fim')
        if a is not None and b is not None and b - a >= 0.05:
            yield efeito, a, b


#: Um pedaço do título do corte mais curto que isto (s), entre dois temporários, seria só um piscar.
TITULO_MINIMO = 0.3


def trechos_do_titulo(efeitos, partes, duracao):
    """[(de, até)] em que o título do corte fica na tela. O temporário usa o mesmo lugar dele: enquanto um
    temporário está na tela, o do corte sai, e depois volta."""
    livres, de = [], 0.0
    for a, b in sorted((a, b) for _, a, b in no_corte(efeitos, partes, ('texto',))):
        livres.append((de, a))
        de = max(de, b)
    livres.append((de, duracao))
    return [(a, b) for a, b in livres if b - a >= min(TITULO_MINIMO, duracao)]


def desenhos_ass(efeitos, partes, tempo, opcoes, linha_titulo, fonte_continua):
    """Todas as linhas desenhadas por cima da imagem, no tempo do corte final: rabiscos da Raiva, seta,
    círculo, título temporário (no estilo do título da Marca, ``opcoes``) e a seta do To Be Continued."""
    linhas = [rabiscos_ass(efeitos, partes, tempo)]
    for efeito, a, b in no_corte(efeitos, partes, SOBREPOSICAO):
        if efeito['tipo'] == 'seta':
            linhas += sobreposicoes.seta(efeito, a, b, tempo)
        elif efeito['tipo'] == 'circulo':
            linhas += sobreposicoes.circulo(efeito, a, b, tempo)
        elif efeito['tipo'] == 'texto':   # o Texto animado tem o arquivo dele (core/texto_animado.py)
            linhas += sobreposicoes.texto_temporario(efeito, a, b, tempo, opcoes, linha_titulo)
    janela = janela_continua(efeitos, partes)
    if janela:
        linhas += sobreposicoes.continua(janela[0], janela[1] + 1, tempo, fonte_continua)
    return ''.join(linhas)


def pasta_audios():
    from core.config import DATA_DIR
    return DATA_DIR / 'audios_efeitos'


def renovar_uso(arquivo):
    """Marca o áudio como usado agora: o Limpar cache só leva os parados há tempo (core/review.py).

    Uma vez por dia basta: a data faz parte da identidade do arquivo para o player, e trocá-la a cada pedido
    faria uma música que já começou parecer outra.
    """
    import os
    import time
    try:
        if time.time() - arquivo.stat().st_mtime > 86400:
            os.utime(arquivo)
    except OSError:
        pass  # só a data: o áudio continua valendo


def guardar_audio(nome, conteudo, executar):
    """Guarda o áudio escolhido para o To Be Continued e devolve {id, nome, duracao}. ValueError (frase para
    a tela) se não for um áudio que o FFmpeg leia, for grande demais ou de um tipo não aceito."""
    import hashlib
    extensao = nome.rsplit('.', 1)[-1].lower() if '.' in nome else ''
    if extensao not in EXTENSOES_AUDIO:
        raise ValueError(tr('efeitos.audio_tipo'))
    if not conteudo or len(conteudo) > TAMANHO_MAXIMO_AUDIO:
        raise ValueError(tr('efeitos.audio_tamanho'))
    pasta = pasta_audios()
    pasta.mkdir(parents=True, exist_ok=True)
    identificador = f'{hashlib.sha1(conteudo).hexdigest()[:16]}.{extensao}'
    destino = pasta / identificador
    if not destino.exists():
        temporario = destino.with_suffix('.parcial')
        temporario.write_bytes(conteudo)
        temporario.replace(destino)
    duracao = duracao_do_audio(destino, executar)
    if duracao is None:
        destino.unlink(missing_ok=True)
        raise ValueError(tr('efeitos.audio_invalido'))
    renovar_uso(destino)
    virada = virada_da_musica(destino)
    return {'id': identificador, 'nome': ' '.join(nome.split())[:120], 'duracao': round(duracao, 3),
            'virada': None if virada is None else round(virada, 2)}


#: Achar a virada: o volume do grave medido em fatias deste tamanho (s), comparado nas janelas antes e
#: depois de cada ponto (s); um degrau precisa subir pelo menos DEGRAU_VIRADA dB e ficar lá.
FATIA_VOLUME, JANELA_VIRADA, DEGRAU_VIRADA = 0.05, 1.5, 5.0


def volume_por_fatia(caminho, filtro='lowpass=f=200'):
    """Volume (dB) do áudio (por padrão só o grave: baixo e bateria) a cada FATIA_VOLUME segundos; [] se não
    der para ler."""
    import array
    from core.execution import executar_comando
    resultado = executar_comando(['ffmpeg', '-v', 'error', '-i', str(caminho), '-af', filtro, '-ac', '1', '-ar', '8000',
                                  '-f', 's16le', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if resultado.returncode:
        return []
    amostras = array.array('h')
    amostras.frombytes(resultado.stdout[:len(resultado.stdout) // 2 * 2])
    passo = round(8000 * FATIA_VOLUME)
    volumes = []
    for inicio in range(0, len(amostras) - passo + 1, passo):
        fatia = amostras[inicio:inicio + passo]
        volumes.append(10 * math.log10(sum(x * x for x in fatia) / passo / 32768 ** 2 + 1e-12))
    return volumes


def virada_da_musica(caminho, volumes=None):
    """O instante (s) em que a música vira, para cair no congelamento do To Be Continued: o último degrau em
    que o grave sobe e fica (a introdução acabou e a banda toda entrou), acertado na fatia do maior salto ali
    perto. No Roundabout, ~9,8 s do trecho do meme. None se não houver degrau."""
    volumes = volume_por_fatia(caminho) if volumes is None else volumes
    janela = round(JANELA_VIRADA / FATIA_VOLUME)
    degraus = [sum(volumes[k:k + janela]) / janela - sum(volumes[k - janela:k]) / janela
               for k in range(janela, len(volumes) - janela + 1)]
    picos = [k for k, d in enumerate(degraus) if d >= DEGRAU_VIRADA
             and d == max(degraus[max(0, k - 10):k + 11])]
    if not picos:
        return None
    centro = picos[-1] + janela
    perto = range(max(2, centro - 6), min(len(volumes), centro + 7))
    return max(perto, key=lambda k: volumes[k] - min(volumes[k - 2:k])) * FATIA_VOLUME


def duracao_do_audio(caminho, executar):
    """Duração (s) do primeiro áudio do arquivo; None se não houver áudio que o FFmpeg leia."""
    resultado = executar(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'format=duration:stream=codec_type',
                          '-of', 'default=noprint_wrappers=1:nokey=1', str(caminho)])
    linhas = (getattr(resultado, 'stdout', '') or '').split()
    if getattr(resultado, 'returncode', 1) or 'audio' not in linhas:
        return None
    try:
        return float(linhas[-1])
    except ValueError:
        return None


def misturar_musica(origem, destino, efeitos, partes, executar):
    """Com o To Be Continued e um áudio escolhido: grava em ``destino`` o corte com a música misturada, de
    modo que o ápice dela (``apice``; sem ele, o áudio termina junto com a imagem congelada) caia no
    instante em que a imagem congela. Devolve False se não há nada a misturar."""
    from core.erros import ErroFFmpeg
    efeito = next((e for e in efeitos if e['tipo'] == 'continua' and e.get('audio')), None)
    janela = janela_continua(efeitos, partes)
    if not efeito or not janela:
        return False
    musica = pasta_audios() / efeito['audio']
    sondar = lambda comando: executar(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)  # noqa: E731
    duracao = duracao_do_audio(musica, sondar) if musica.exists() else None
    if duracao is None:
        return False
    apice = efeito.get('apice')
    if apice is None:
        apice = virada_da_musica(musica)
    apice = min(duracao, max(0.0, duracao - efeito['segundos'] if apice is None else apice))
    # A virada cai quando a seta termina de entrar, como no meme.
    atraso = janela[0] + sobreposicoes.ENTRADA_CONTINUA - apice
    musica_filtro = (f'[1:a]atrim=start={max(0.0, -atraso):.3f},asetpts=PTS-STARTPTS'
                     + (f',adelay={round(atraso * 1000)}:all=1' if atraso > 0 else '') + f',{AUDIO_PADRAO}[m]')
    resultado = executar(['ffmpeg', '-y', '-i', str(origem), '-i', str(musica), '-filter_complex',
                          f'{musica_filtro};[0:a]{AUDIO_PADRAO}[o];[o][m]amix=inputs=2:duration=first:normalize=0[a]',
                          '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', str(destino)],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=600)
    if resultado.returncode:
        raise ErroFFmpeg(tr('ffmpeg.revisao'), resultado.stderr)
    return True


def picos_do_audio(caminho, executar, por_segundo=PICOS_POR_SEGUNDO):
    """Onda do áudio para a linha do tempo: o pico de cada fatia (0 a 1, relativo ao maior do vídeo)."""
    amostras_por_segundo = 8000
    resultado = executar(['ffmpeg', '-v', 'error', '-i', str(caminho), '-vn', '-ac', '1', '-ar', str(amostras_por_segundo),
                          '-f', 's16le', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    if resultado.returncode:
        return []
    dados = array('h')
    dados.frombytes(resultado.stdout[:len(resultado.stdout) // 2 * 2])
    passo = amostras_por_segundo // por_segundo
    picos = [max(map(abs, dados[i:i + passo]), default=0) for i in range(0, len(dados), passo)]
    maior = max(picos, default=0) or 1
    return [round(p / maior, 3) for p in picos]


def recortar(origem, destino, partes, executar):
    """Grava em ``destino`` o corte com os efeitos de tempo; levanta ErroFFmpeg se falhar."""
    from core.erros import ErroFFmpeg
    fps = taxa_de_quadros(origem, lambda comando: executar(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    resultado = executar(['ffmpeg', '-y', '-i', str(origem), '-filter_complex', filtro_recorte(partes, fps),
                          '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '18',
                          '-c:a', 'aac', '-b:a', '192k', str(destino)],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=600)
    if resultado.returncode:
        raise ErroFFmpeg(tr('ffmpeg.revisao'), resultado.stderr)
