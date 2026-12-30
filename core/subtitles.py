"""Legendas queimadas no corte, com fontes distribuídas com o aplicativo.

As legendas são gravadas em ASS. No estilo "destaque", a frase inteira aparece
e a palavra que está sendo falada fica maior; no "clássico", a frase aparece
inteira, como nas versões anteriores. Fonte, cor e contorno são os mesmos nos
dois estilos (definidos em ``filtro_legenda``). Os estilos "forte" e "cena" têm as
próprias contas e os próprios arquivos ASS (``core/legenda_forte.py`` e ``core/fala_na_cena.py``).
"""
from core.config import BASE_DIR, DATA_DIR
from core.efeitos_valores import VALORES
from core.textos import tr
from itertools import pairwise
import math
import os
import re
import shutil
import threading
import uuid
from pathlib import Path

ESTILOS = ("destaque", "classico", "forte", "cena")
PADRAO = "destaque"
#: Tamanho da palavra falada no estilo destaque, em % do tamanho normal.
ESCALA_DESTAQUE = 122

FONTES = {
    'bangers': ('Bangers', 'Bangers/Bangers-Regular.ttf'),
    'anton': ('Anton', 'Anton/Anton-Regular.ttf'),
    'oswald': ('Oswald SemiBold', 'Oswald/Oswald-SemiBold.ttf'),
    'spacegrotesk': ('Space Grotesk', 'SpaceGrotesk/SpaceGrotesk-Bold.ttf'),
    'orbitron': ('Orbitron SemiBold', 'Orbitron/Orbitron-SemiBold.ttf'),
    'audiowide': ('Audiowide', 'Audiowide/Audiowide-Regular.ttf'),
    'freckleface': ('Freckle Face', 'FreckleFace/FreckleFace-Regular.ttf'),
    'permanentmarker': ('Permanent Marker', 'PermanentMarker/PermanentMarker-Regular.ttf'),
    'schoolbell': ('Schoolbell', 'Schoolbell/Schoolbell-Regular.ttf'),
    'sora': ('Sora', 'Sora/Sora-Bold.ttf'),
    'eduqldhand': ('Edu QLD Hand', 'EduQLDHand/EduQLDHand-Bold.ttf'),
}
#: O libass só procura fontes na pasta indicada, sem olhar subpastas, e em assets/fonts cada fonte tem a sua
#: (com a licença). O render usa uma cópia de todas numa pasta só, para legenda e título terem fontes diferentes.
PASTA_FONTES = DATA_DIR / 'fontes'
_lock_fontes = threading.Lock()
CORES = {'amarelo': 'FFFF00', 'branco': 'FFFFFF', 'ciano': '00FFFF',
         'lima': 'B3FF33', 'rosa': 'FF69B4', 'laranja': 'FF9500', 'vermelho': 'FF4D4D',
         'azul': '60A5FA', 'lilas': 'C4B5FD', 'dourado': 'FFD166'}

# Mesma área de referência que o FFmpeg usa ao converter SRT: o tamanho da fonte
# e do contorno continua idêntico ao das legendas antigas.
CABECALHO = """[Script Info]
ScriptType: v4.00+
PlayResX: 384
PlayResY: 288
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,16,&Hffffff,&Hffffff,&H0,&H0,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,0

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


#: Palavras numa frase. Seis só entram quando são curtas (letras) e isso evita separar um número do que ele conta, ou um nome.
_PALAVRAS, _LETRAS_DE_SEIS = 5, 28


def _em_frases(trecho, juntas):
    """O trecho em frases de até cinco palavras, de tamanho parecido. ``juntas``: para cada palavra, se a seguinte não pode ser separada
    dela (core/palavras_juntas.py)."""
    quantidade = math.ceil(len(trecho) / _PALAVRAS)
    tamanho, extras = divmod(len(trecho), quantidade)
    cortes = [0]
    for indice in range(quantidade):
        cortes.append(cortes[-1] + tamanho + (indice < extras))
    if any(juntas[c - 1] for c in cortes[1:-1]):
        ideal = len(trecho) / quantidade
        melhores = [(0., [0])]
        for fim in range(1, len(trecho) + 1):
            opcoes = []
            for a in range(max(0, fim - _PALAVRAS - 1), fim):
                n, na_tela = fim - a, trecho[fim - 1]['end'] - trecho[a]['start']
                if n > _PALAVRAS and len(' '.join(p['word'] for p in trecho[a:fim])) > _LETRAS_DE_SEIS:
                    continue
                custo = (n - ideal) ** 2 + 10 * max(0, .7 - na_tela) + (100 if a and juntas[a - 1] else 0)
                opcoes.append((melhores[a][0] + custo, a))
            custo, a = min(opcoes)
            melhores.append((custo, [*melhores[a][1], fim]))
        cortes = melhores[-1][1]
    return [trecho[a:b] for a, b in pairwise(cortes)]


def agrupar_palavras(palavras, estilo=PADRAO):
    """Até cinco palavras, quebrando em pausas e finais de frase; sem preencher silêncios. Um número não se separa do que ele conta, nem
    as partes de um nome (core/palavras_juntas.py). Os estilos "forte" e "cena" dividem do jeito deles."""
    if estilo in ('forte', 'cena'):
        from core import fala_na_cena, legenda_forte
        return (legenda_forte if estilo == 'forte' else fala_na_cena).dividir(_validas(palavras))
    from core.palavras_juntas import presas
    validas = _validas(palavras)
    juntas = [*presas([p['word'] for p in validas]), False]
    grupos, de = [], 0
    def fechar(ate):
        nonlocal de
        if ate > de:
            grupos.extend(_em_frases(validas[de:ate], juntas[de:ate]))
        de = ate
    for i, item in enumerate(validas):
        if i > de and item['start'] - validas[i - 1]['end'] >= .45:
            fechar(i)
        elif i > de and item['end'] - validas[de]['start'] > 3.5:
            # O tempo acabou no meio de um número ou de um nome: ele vai inteiro para a frase seguinte.
            fechar(next((k for k in range(i, de, -1) if not juntas[k - 1]), i))
        if item['word'].endswith(('.', '!', '?')):
            fechar(i + 1)
    fechar(len(validas))
    return grupos


#: O pedaço que continua a palavra anterior ("-vindos", "'s", ".c."), e o que continua um número (",30", ".000", "%"). "'cause" e "'em" são
#: palavras inteiras, e uma fala que começa com travessão vem depois de uma pontuação.
_PEDACO, _DO_NUMERO = re.compile(r"-\w|['’](?:s|t|re|ve|ll|d|m|all)\b|\.\w\."), re.compile(r'[.,]\d|%')
#: Entre os pedaços de uma palavra não há pausa (s).
_SEM_PAUSA = .25


def _continua(antes, palavra):
    """A ``palavra`` é um pedaço da de ``antes``?"""
    anterior, texto = str(antes['word']).rstrip(), str(palavra['word']).strip()
    if not anterior[-1:].isalnum() or palavra['start'] - antes['end'] > _SEM_PAUSA:
        return False
    return bool(_PEDACO.match(texto) or anterior[-1].isdigit() and _DO_NUMERO.match(texto))


def juntar_partidas(palavras):
    """As palavras que a transcrição entrega em pedaços, inteiras de novo: "Bem" e "-vindos" viram "Bem-vindos", e "6" e ".000", "6.000"."""
    inteiras = []
    for palavra in palavras:
        if inteiras and _continua(inteiras[-1], palavra):
            antes = inteiras[-1]
            inteiras[-1] = {**antes, 'word': str(antes['word']).rstrip() + str(palavra['word']).strip(), 'end': max(antes['end'], palavra['end'])}
        else:
            inteiras.append(palavra)
    return inteiras


def _validas(palavras):
    """As palavras com texto e com um tempo que faz sentido."""
    validas = []
    for palavra in palavras:
        inicio, fim = float(palavra['start']), float(palavra['end'])
        texto = palavra['word'].strip()
        if texto and math.isfinite(inicio) and math.isfinite(fim) and fim > max(0, inicio):
            validas.append(dict(start=max(0, inicio), end=fim, word=texto))
    return validas


def grupos_para_revisao(palavras, estilo=PADRAO):
    """Frases editáveis na revisão, guardando o tempo de cada palavra."""
    return [{'start': g[0]['start'], 'end': max(p['end'] for p in g),
             'text': ' '.join(p['word'] for p in g), 'palavras': g} for g in agrupar_palavras(palavras, estilo)]


def palavras_estimadas(grupo):
    """Tempos de cada palavra de uma frase sem marcação por palavra.

    Divide a duração da frase proporcionalmente ao tamanho de cada palavra:
    acontece em bases antigas e quando o texto é editado na revisão.
    """
    termos = grupo['text'].split()
    if not termos:
        return []
    inicio, fim = float(grupo['start']), float(grupo['end'])
    pesos = [len(t) + 1 for t in termos]
    total, acumulado, palavras = sum(pesos), 0, []
    for termo, peso in zip(termos, pesos, strict=True):
        a = inicio + (fim - inicio) * acumulado / total
        acumulado += peso
        palavras.append({'start': a, 'end': inicio + (fim - inicio) * acumulado / total, 'word': termo})
    return palavras


def palavras_da_frase(grupo, anteriores=()):
    """Palavras com tempo real quando a frase não mudou; estimadas quando mudou."""
    for antigo in anteriores:
        palavras = antigo.get('palavras')
        if (palavras and antigo['text'].split() == grupo['text'].split()
                and abs(antigo['start'] - grupo['start']) < .01 and abs(antigo['end'] - grupo['end']) < .01):
            return palavras
    return palavras_estimadas(grupo)


def _tempo(valor):
    cs = max(0, round(valor * 100))
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def _limpar(texto):
    # Chaves e barra invertida são comandos no ASS; uma fala nunca deve virar formatação.
    return texto.replace('\\', '/').replace('{', '(').replace('}', ')')


def eventos(grupo, estilo):
    """(início, fim, texto ASS) de uma frase."""
    palavras = [_limpar(p['word']) for p in grupo]
    fim_frase = max(p['end'] for p in grupo)
    if estilo == 'classico':
        return [(grupo[0]['start'], fim_frase, ' '.join(palavras))]
    saida = []
    for i, palavra in enumerate(grupo):
        # Cada palavra fica destacada até a próxima começar: sem buracos na frase.
        inicio = palavra['start'] if i else grupo[0]['start']
        fim = grupo[i + 1]['start'] if i + 1 < len(grupo) else fim_frase
        if fim <= inicio:
            continue
        texto = ' '.join(
            f'{{\\fscx{ESCALA_DESTAQUE}\\fscy{ESCALA_DESTAQUE}}}{p}{{\\fscx100\\fscy100}}' if n == i else p
            for n, p in enumerate(palavras))
        saida.append((inicio, fim, texto))
    return saida


#: Estilo padrão: alinhada embaixo (2) ou no meio da tela (5), na numeração do ASS v4+.
_ESTILO_BAIXO = 'Style: Default,Arial,16,&Hffffff,&Hffffff,&H0,&H0,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,0'
_ESTILO_CENTRO = 'Style: Default,Arial,16,&Hffffff,&Hffffff,&H0,&H0,0,0,0,0,100,100,0,0,1,1,0,5,10,10,0,0'


#: Tamanho máximo do título (cabe em duas linhas no tamanho padrão).
LIMITE_TITULO = VALORES['titulo']['limite']


def texto_titulo(texto):
    """O título pronto para o ASS: uma linha só, sem comandos, no máximo LIMITE_TITULO caracteres.

    Passando do limite, corta na última palavra inteira (a sugestão da IA pode vir um pouco longa).
    """
    texto = ' '.join(_limpar(str(texto or '')).split())
    if len(texto) > LIMITE_TITULO:
        inicio = texto[:LIMITE_TITULO + 1]
        corte = inicio.rsplit(' ', 1)[0] if ' ' in inicio else ''
        texto = corte if len(corte) >= LIMITE_TITULO // 2 else texto[:LIMITE_TITULO]
    return texto.strip()


def linha_titulo(texto, duracao, opcoes, destaque=None):
    """Linha(s) do título no ASS, do começo ao fim do corte; vazio se ele estiver desligado ou sem texto.

    Usa o estilo da legenda, com fonte (``fonte_titulo``; "igual" fica com a da legenda), cor e tamanho
    próprios, centralizado na altura escolhida (``altura_titulo``, em %). Fica numa camada acima da legenda.
    ``estilo_titulo`` diferente de "simples" desenha o título com forma (``core.titulo``); ``destaque`` é a
    palavra da tarja escolhida na Revisão (índice; None = automática). ``maiusculas_titulo`` passa tudo para
    maiúsculas.
    """
    from core import titulo as estilos_titulo
    texto = texto_titulo(texto)
    if not texto or not opcoes.get('mostrar_titulo') or duracao <= 0:
        return ''
    if opcoes.get('maiusculas_titulo'):
        texto = texto.upper()
    altura = min(95.0, max(5.0, float(opcoes.get('altura_titulo', 22)))) / 100
    # ``cor_titulo_rgb``: a cor imposta pelo template do corte vertical (core/composition.opcoes_no_template).
    rgb = opcoes.get('cor_titulo_rgb') or CORES.get(opcoes.get('cor_titulo'), CORES['branco'])
    tamanho = 24 * opcoes.get('tamanho_titulo', 100) / 100
    estilo = opcoes.get('estilo_titulo', 'simples')
    if estilo in estilos_titulo.ESTILOS_TITULO and estilo != 'simples':
        nome, arquivo = FONTES[fonte_do_titulo(opcoes)]
        return estilos_titulo.eventos(texto, 0, duracao, estilo=estilo, fonte_ass=nome,
                                      arquivo=estilos_titulo.arquivo_da_fonte(arquivo), tamanho=tamanho, rgb=rgb,
                                      altura=altura, destaque=destaque, tempo=_tempo)
    fonte = f'\\fn{FONTES[fonte_do_titulo(opcoes)][0]}' if opcoes.get('fonte_titulo', 'igual') in FONTES else ''
    # Sobre o fundo liso de um template o contorno não faz falta (e engrossa o texto escuro no branco).
    contorno = '\\bord0\\shad0' if opcoes.get('cor_titulo_rgb') else ''
    return (f'Dialogue: 1,{_tempo(0)},{_tempo(duracao)},Default,,0,0,0,,'
            f'{{\\an5\\pos(192,{288 * altura:.3f}){fonte}\\fs{tamanho:g}{contorno}\\1c&H{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}&}}{texto}\n')


def _com_margem_propria(linhas):
    """As linhas do título e das sobreposições com a margem lateral normal no próprio evento.

    Com a legenda abaixo de 100%, filtro_legenda aumenta a margem do estilo, e ela vale para o arquivo
    todo: o libass quebraria de novo as linhas do título, fora da caixa ou da faixa de cada uma.
    """
    margem = round(margem_lateral(1))
    return linhas.replace(',Default,,0,0,0,,', f',Default,,{margem},{margem},0,,')


def escrever_ass(caminho, grupos, estilo=PADRAO, centro=False, titulo=''):
    """Grava a legenda; ``centro`` a põe no meio da tela, na emenda do Modo Podcast.

    ``titulo``: a linha pronta de linha_titulo (vazia sem título), no fim do arquivo.

    ``centro`` também pode ser uma função do instante (s), quando o Podcast troca de perfil
    plano a plano: cada frase fica onde pede o plano em que ela começa.
    """
    estilo = estilo if estilo in ESTILOS else PADRAO
    por_frase = callable(centro)
    cabecalho = CABECALHO.replace(_ESTILO_BAIXO, _ESTILO_CENTRO) if centro is True else CABECALHO
    linhas = []
    for grupo in grupos:
        if not grupo:
            continue
        # \an5: no meio da tela, só nesta frase (o estilo continua embaixo).
        posicao = centro(grupo[0]['start']) if por_frase else centro
        if posicao == 'topo':
            prefixo = '{\\an8}'
        elif isinstance(posicao, float):
            prefixo = f'{{\\an5\\pos(192,{288 * posicao:.3f})}}'
        else:
            prefixo = '{\\an5}' if por_frase and posicao else ''
        linhas += [f'Dialogue: 0,{_tempo(a)},{_tempo(b)},Default,,0,0,0,,{prefixo}{texto}\n'
                   for a, b, texto in eventos(grupo, estilo)]
    Path(caminho).write_text(cabecalho + ''.join(linhas) + _com_margem_propria(titulo), encoding='utf-8')


def escrever_legenda(caminho, palavras, estilo=PADRAO, centro=False, titulo=''):
    escrever_ass(caminho, agrupar_palavras(palavras), estilo, centro, titulo)


#: Largura útil da legenda no tamanho 100% (PlayResX 384 menos as margens de 10 do estilo).
LARGURA_UTIL = 364


def margem_lateral(escala):
    """Margem de cada lado, em unidades do ASS, para a largura acompanhar o tamanho da letra.

    Abaixo de 100%, a legenda encolhe por inteiro e continua centralizada: quebra a linha nos
    mesmos pontos, só menor, deixando borda dos lados (longe da coluna de botões das plataformas).
    Acima de 100%, a largura fica a da tela: só a letra cresce.
    """
    return round((384 - LARGURA_UTIL * min(1.0, escala)) / 2, 2)


def pasta_fontes(usadas=()):
    """A pasta com uma cópia de todas as fontes do app, para o ``fontsdir`` do filtro.

    Copia só o que falta, mudou ou estragou. ``usadas`` são os ids que o corte vai usar: sem uma delas, levanta
    FileNotFoundError; as outras, se faltarem, só ficam de fora.
    """
    origem = BASE_DIR / 'assets' / 'fonts'
    for fonte in usadas:
        if not (origem / FONTES[fonte][1]).is_file():
            raise FileNotFoundError(tr('pipeline.fonte_ausente'))
    with _lock_fontes:
        PASTA_FONTES.mkdir(parents=True, exist_ok=True)
        for _, arquivo in FONTES.values():
            original, copia = origem / arquivo, PASTA_FONTES / Path(arquivo).name
            # Pelo conteúdo: numa queda de energia a cópia pode ficar só com zeros, no tamanho certo. Sem o filecmp, que
            # guarda a resposta pelo tamanho e pela hora: a cópia refeita no mesmo instante ainda contava como estragada.
            if not original.is_file() or (copia.is_file() and copia.read_bytes() == original.read_bytes()):
                continue
            temporario = copia.with_name(f'{copia.name}.{uuid.uuid4().hex}.tmp')
            try:
                shutil.copyfile(original, temporario)
                os.replace(temporario, copia)
            finally:
                temporario.unlink(missing_ok=True)
    return PASTA_FONTES


def fonte_do_titulo(opcoes):
    """Id da fonte do título: a própria, ou a da legenda quando é "igual" (o padrão)."""
    fonte = opcoes.get('fonte_titulo', 'igual')
    return fonte if fonte in FONTES else opcoes.get('fonte_legenda', 'bangers')


def _no_filtro(valor):
    """Um caminho dentro das aspas de um filtro do FFmpeg."""
    return str(valor).replace('\\', '/').replace(':', '\\:').replace("'", "'\\\\\\''")


def filtro_desenhado(caminho, fontes):
    """Filtro de um ASS que já traz o estilo de cada linha (core/texto_animado.py); ``fontes``: os ids que ele usa."""
    return f",subtitles=filename='{_no_filtro(caminho)}':fontsdir='{_no_filtro(pasta_fontes(fontes))}'"


def filtro_legenda(caminho, opcoes=None):
    opcoes = opcoes or {}
    nome, _ = FONTES[opcoes.get('fonte_legenda', 'bangers')]
    usadas = {opcoes.get('fonte_legenda', 'bangers')}
    if opcoes.get('mostrar_titulo'):
        usadas.add(fonte_do_titulo(opcoes))
    fontes = pasta_fontes(usadas)
    rgb = CORES[opcoes.get('cor_legenda', 'amarelo')]
    cor_ass = rgb[4:6] + rgb[2:4] + rgb[0:2]
    escala = opcoes.get('tamanho_legenda', 100) / 100
    tamanho = 24 * escala
    # Em 100% ou mais a margem é a do próprio estilo (10): o comando fica igual ao de antes.
    margens = f",MarginL={margem_lateral(escala):g},MarginR={margem_lateral(escala):g}" if escala < 1 else ''
    return (f",subtitles=filename='{_no_filtro(caminho)}':fontsdir='{_no_filtro(fontes)}':"
            f"force_style='FontName={nome},FontSize={tamanho:g},PrimaryColour=&H{cor_ass}&,Outline=2.5,Shadow=1"
            f"{margens}'")
