"""Envia um corte para o CapCut como um projeto editável (experimental).

O CapCut guarda cada projeto numa pasta com ``draft_content.json`` (a linha do tempo) e ``draft_meta_info.json``
(o nome e as mídias), e acha sozinho uma pasta nova. O formato não é documentado: ``assets/capcut/molde.json`` é
o esqueleto de um projeto vazio gravado pelo próprio CapCut, sem nenhum dado de quem o gravou, e aqui ele é
preenchido a partir de ``core/linha_do_tempo.py``. Testado no CapCut 9.9.0 e 10.1.0 (Windows).

O app só cria pastas novas: nunca abre, muda ou apaga outro projeto, nem o índice do CapCut.

O que o formato tem de particular:

* tempos em microssegundos; posições com origem no centro, em meias telas, com o Y para cima;
* escala 1 é o recorte inteiro cabendo na tela;
* ao abrir, ele empurra o começo de cada trecho em velocidade normal para o quadro inteiro seguinte (conta em
  1/fps do projeto); os trechos com outra velocidade ficam onde estão;
* o tempo de um quadro-chave conta no vídeo original, não no começo do clipe;
* posição animada leva X e Y: só com o X, dois clipes animados ao mesmo tempo trocam de altura a cada quadro;
* legenda marcada como automática cobra o plano Pro: as nossas são texto comum (``add_type`` 0);
* o fundo do texto só aparece com o valor 16 somado em ``check_flag``.
"""
import copy
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from core import efeitos, linha_do_tempo, review
from core.branding import config_legenda
from core.config import BASE_DIR, DATA_DIR, PASTA_DESTINO
from core.disco import conferir_espaco
from core.encoders import ganho_do_volume, medir_volume
from core.erros import ErroEsperado, ErroFFmpeg
from core.execution import executar_comando
from core.linha_do_tempo import ALTURA, LARGURA
from core.planos import segmentos_do_corte
from core.subtitles import FONTES
from core.textos import tr
from core.titulo import arquivo_da_fonte, medidas_da_fonte

MOLDE = BASE_DIR / 'assets' / 'capcut' / 'molde.json'
PASTA_CAPCUT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'CapCut' / 'User Data'
#: Versões (o primeiro número) em que os projetos foram abertos e conferidos.
VERSOES_TESTADAS = (9, 10)
CONTEUDO, META = 'draft_content.json', 'draft_meta_info.json'
#: Altura (px) que o CapCut dá a cada ponto do tamanho da letra, medida pelas alturas tipográficas da fonte.
#: Medido num vídeo exportado: 6,17 a 6,24 na Anton, Bangers, Orbitron e Permanent Marker.
PX_POR_PONTO = 6.2
#: check_flag de um texto com fundo: o do molde (47) mais 16.
TEXTO_COM_FUNDO = 63
#: Duração que o CapCut dá a uma imagem parada (3 h), em microssegundos.
DURACAO_IMAGEM = 10_800_000_000
TAXAS = (24, 25, 30, 50, 60)


def pasta_projetos():
    """A pasta de projetos do CapCut (a escolhida nas configurações dele, ou a padrão); None se não existir."""
    try:
        config = (PASTA_CAPCUT / 'Config' / 'globalSetting').read_text(encoding='utf-8', errors='replace')
        achado = re.search(r'^currentCustomDraftPath=(.+)$', config, re.MULTILINE)
        if achado:
            escolhida = Path(achado.group(1).strip().replace('\\\\', '\\'))
            if escolhida.is_absolute() and escolhida.is_dir():
                return escolhida
    except OSError:
        pass
    padrao = PASTA_CAPCUT / 'Projects' / 'com.lveditor.draft'
    return padrao if padrao.is_dir() else None


def nome_do_projeto(titulo):
    """O nome do projeto a partir do título do corte, válido como pasta do Windows."""
    limpo = ' '.join(re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', titulo).split())[:60].rstrip('. ')
    return f'Serial ClipPRO - {limpo}' if limpo else 'Serial ClipPRO'


def nome_livre(raiz, titulo):
    """O nome do projeto ou, se já houver um, o próximo número: um projeto já editado nunca é trocado."""
    base = nome = nome_do_projeto(titulo)
    n = 2
    while (raiz / nome).exists():
        nome, n = f'{base} ({n})', n + 1
    return nome


def _titulo(dados):
    return dados.get('titulo') or Path(dados['nome']).stem


def _id():
    return str(uuid.uuid4()).upper()


def _us(segundos):
    return round(segundos * 1_000_000)


def _rgb(cor):
    return [int(cor[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def _tamanho_png(caminho):
    with open(caminho, 'rb') as arquivo:
        return struct.unpack('>II', arquivo.read(24)[16:])


def taxa_do_projeto(taxa):
    """A taxa de quadros que o CapCut oferece mais perto da do vídeo (29,97 vira 30)."""
    return float(min(TAXAS, key=lambda t: abs(t - taxa)))


class Projeto:
    """Um projeto do CapCut em montagem. ``destino`` é a pasta final, que entra nos caminhos das mídias."""

    def __init__(self, nome, raiz, taxa=30.0):
        self.molde = json.loads(MOLDE.read_text(encoding='utf-8'))
        self.nome, self.raiz, self.destino = nome, raiz, raiz / nome
        self.conteudo, self.meta = self._novo('projeto'), self._novo('meta')
        self.taxa = self.conteudo['fps'] = taxa_do_projeto(taxa)
        self.midias = {}
        self.fontes = set()

    def _novo(self, parte):
        return copy.deepcopy(self.molde[parte])

    def _caminho(self, arquivo):
        return (self.destino / 'midia' / arquivo).as_posix()

    def midia(self, fonte, arquivo, largura, altura, duracao=None):
        """Registra uma mídia do projeto; sem ``duracao`` (s) é uma imagem parada."""
        agora, item = time.time(), self._novo('item')
        tempo = _us(duracao) if duracao else 5_000_000
        item.update(id=_id().lower(), file_Path=self._caminho(arquivo), extra_info=arquivo,
                    metetype='video' if duracao else 'photo', width=largura, height=altura, duration=tempo,
                    create_time=int(agora), import_time=int(agora), import_time_ms=int(agora * 1e6),
                    roughcut_time_range={'duration': tempo, 'start': 0})
        self.meta['draft_materials'][0]['value'].append(item)
        self.midias[fonte] = {'arquivo': arquivo, 'id': item['id'], 'largura': largura, 'altura': altura,
                              'duracao': _us(duracao) if duracao else None}

    @staticmethod
    def _quadros_chave(tipo, pontos):
        """``pontos``: [(tempo no original em microssegundos, valor)], ligados por retas."""
        zero = {'x': 0.0, 'y': 0.0}
        return {'id': _id(), 'material_id': '', 'property_type': tipo, 'keyframe_list': [
            {'id': _id(), 'curveType': 'Line', 'graphID': '', 'left_control': dict(zero), 'right_control': dict(zero),
             'string_value': '', 'time_offset': tempo, 'values': [valor]} for tempo, valor in dict(pontos).items()]}

    def _faixa(self, tipo, nome, segmentos):
        ordem, trilha = len(self.conteudo['tracks']), self._novo('trilha')
        for segmento in segmentos:
            segmento['track_render_index'] = ordem
            segmento['render_index'] = 14000 + ordem if tipo == 'text' else ordem
        trilha.update(id=_id(), type=tipo, name=nome, is_default_name=False, flag=0, segments=segmentos)
        self.conteudo['tracks'].append(trilha)

    def _clipe(self, clipe, volume):
        midia, material, segmento = self.midias[chave_da_midia(clipe)], self._novo('video'), self._novo('segmento')
        foto, largura, altura = midia['duracao'] is None, midia['largura'], midia['altura']
        # O fundo já é gravado com o recorte da webcam: entra inteiro, como as imagens.
        inteiro = not clipe['recorte'] or 'fundo' in (clipe['fonte'], clipe.get('imagem'))
        w, h, x, y = (largura, altura, 0, 0) if inteiro else clipe['recorte']
        x0, x1, y0, y1 = x / largura, (x + w) / largura, y / altura, (y + h) / altura
        material.update(id=_id(), path=self._caminho(midia['arquivo']), material_name=midia['arquivo'],
                        local_material_id=midia['id'], width=largura, height=altura, type='photo' if foto else 'video',
                        duration=DURACAO_IMAGEM if foto else midia['duracao'], has_audio=clipe['fonte'] == 'video')
        material['crop'] = {'upper_left_x': x0, 'upper_left_y': y0, 'upper_right_x': x1, 'upper_right_y': y0,
                            'lower_left_x': x0, 'lower_left_y': y1, 'lower_right_x': x1, 'lower_right_y': y1}
        materiais = self.conteudo['materials']
        materiais['videos'].append(material)
        duracao, (cw, ch, cx, cy) = _us(clipe['duracao']), clipe['caixa']
        escala = cw / min(LARGURA, ALTURA * w / h)
        # Uma imagem esticada (a tarja) tem outra proporção na tela: a altura ganha a própria escala.
        escala_y = ch / min(ALTURA, LARGURA * h / w)
        uniforme = abs(escala_y / escala - 1) < .01
        som, velocidade = volume if clipe['som'] else 0.0, clipe['velocidade']
        # Em velocidade normal o começo já vem num quadro inteiro (linha_do_tempo.na_grade): truncado, como o CapCut
        # grava, senão ele empurra para o seguinte. Nas outras, meio passo deixa cada quadro no lugar do render.
        meio = 0.0 if velocidade == 1 else (.5 * velocidade - .01) / self.taxa
        comeco = 0 if foto else int((clipe['origem'][0] + meio) * 1e6 + .01)
        usado = duracao if foto else min(round(duracao * velocidade), midia['duracao'] - comeco)
        segmento.update(id=_id(), material_id=material['id'], volume=som,
                        source_timerange={'start': comeco, 'duration': usado}, speed=velocidade,
                        target_timerange={'start': _us(clipe['inicio']), 'duration': duracao},
                        uniform_scale={'on': uniforme, 'value': 1.0})
        if som:
            segmento['last_nonzero_volume'] = som
        segmento['clip'].update(scale={'x': escala, 'y': escala if uniforme else escala_y},
                                transform={'x': (cx + cw / 2) / (LARGURA / 2) - 1, 'y': 1 - (cy + ch / 2) / (ALTURA / 2)})
        if clipe.get('animacao'):
            self._animar(segmento, clipe['animacao'], comeco, usado, velocidade)
        for tipo, referencia in self.molde['refs'].items():
            nova = {**copy.deepcopy(referencia), 'id': _id()}
            if tipo == 'speeds':
                nova['speed'] = velocidade
            materiais[tipo].append(nova)
            segmento['extra_material_refs'].append(nova['id'])
        return segmento

    def _animar(self, segmento, pontos, comeco, usado, velocidade):
        """Os quadros-chave de um clipe. Posição leva sempre X e Y, mesmo que só um mude (ver o alto do arquivo)."""
        tempos = [comeco + min(usado, round(_us(t) * velocidade)) for t, *_ in pontos]
        escala, uniforme = dict(segmento['clip']['scale']), segmento['uniform_scale']['on']
        curvas = {'KFTypePositionX': [x / (LARGURA / 2) - 1 for _, x, _, _ in pontos],
                  'KFTypePositionY': [1 - y / (ALTURA / 2) for _, _, y, _ in pontos]}
        fatores = [f for *_, f in pontos]
        if max(fatores) - min(fatores) > 1e-5:
            curvas['KFTypeScaleX'] = [escala['x'] * f for f in fatores]
            if not uniforme:
                curvas['KFTypeScaleY'] = [escala['y'] * f for f in fatores]
        segmento['clip'].update(scale={eixo: v * fatores[0] for eixo, v in escala.items()},
                                transform={'x': curvas['KFTypePositionX'][0], 'y': curvas['KFTypePositionY'][0]})
        segmento['common_keyframes'] = [self._quadros_chave(tipo, zip(tempos, valores, strict=True))
                                        for tipo, valores in curvas.items()]

    def _texto(self, bloco):
        arquivo = arquivo_da_fonte(FONTES[bloco['fonte']][1])
        self.fontes.add(arquivo)
        medidas = medidas_da_fonte(arquivo)
        cima, baixo = medidas['typo']
        # Mesma altura de letra do render: lá ela vai do winAscent ao winDescent; no CapCut, pelas tipográficas.
        tamanho = bloco['corpo'] * (cima + baixo) / sum(medidas['win']) / PX_POR_PONTO
        altura = tamanho * PX_POR_PONTO
        centro = bloco['base'] - (cima / (cima + baixo) - .5) * altura
        contorno = bloco.get('contorno')
        espessura = contorno[1] / altura if contorno else 0.0
        texto, caminho = '\n'.join(bloco['linhas']), self._caminho(arquivo.name)

        def estilo(cor, de, ate):
            resultado = {'fill': {'content': {'render_type': 'solid', 'solid': {'color': _rgb(cor)}}},
                         'font': {'path': caminho, 'id': ''}, 'size': tamanho, 'range': [de, ate]}
            if contorno:
                resultado['strokes'] = [{'content': {'render_type': 'solid', 'solid': {'color': _rgb(contorno[0])}},
                                         'width': espessura, 'mode': 0}]
            return resultado
        estilos = [estilo(cor, _utf16(texto[:de]), _utf16(texto[:ate])) for cor, de, ate in _cores(texto, bloco)]
        material = self._novo('texto')
        material.update(id=_id(), type='text', add_type=0, font_size=tamanho, font_path=caminho,
                        content=json.dumps({'text': texto, 'styles': estilos}, ensure_ascii=False),
                        text_color=f"#{bloco['cor'].lower()}", border_width=espessura, border_alpha=1.0,
                        border_color=f'#{contorno[0].lower()}' if contorno else '', line_max_width=1.0,
                        line_spacing=round(bloco['passo'] / altura - 1, 4))
        if bloco.get('fundo'):
            material.update(check_flag=TEXTO_COM_FUNDO, background_style=2, background_color=f"#{bloco['fundo'].lower()}",
                            background_alpha=1.0, background_round_radius=.3)
        if bloco.get('sombra'):
            material.update(has_shadow=True, shadow_color='#000000ff', shadow_alpha=.55, shadow_distance=6.0,
                            shadow_angle=-90.0, shadow_smoothing=.3)
        animacao, segmento = {**self._novo('animacao'), 'id': _id()}, self._novo('seg_texto')
        self.conteudo['materials']['texts'].append(material)
        self.conteudo['materials']['material_animations'].append(animacao)
        segmento.update(id=_id(), material_id=material['id'], extra_material_refs=[animacao['id']], source_timerange=None,
                        target_timerange={'start': _us(bloco['inicio']), 'duration': _us(bloco['duracao'])})
        segmento['clip'].update(scale={'x': 1.0, 'y': 1.0}, transform={'x': 0.0, 'y': 1 - centro / (ALTURA / 2)})
        return segmento

    def preencher(self, linha, volume=1.0):
        """Põe a linha do tempo (core/linha_do_tempo.montar) no projeto; as mídias já devem estar registradas."""
        for faixa in linha['faixas']:
            self._faixa('video', tr(f"capcut.faixa_{faixa['nome']}"), [self._clipe(c, volume) for c in faixa['clipes']])
        for faixa in linha['textos']:
            segmentos = [self._texto(bloco) for bloco in faixa['textos']]
            # O arredondamento para microssegundos não pode fazer uma frase invadir a seguinte.
            for antes, depois in zip(segmentos, segmentos[1:], strict=False):
                tempo = antes['target_timerange']
                tempo['duration'] = min(tempo['duration'], depois['target_timerange']['start'] - tempo['start'])
            self._faixa('text', tr(f"capcut.faixa_{faixa['nome']}"), segmentos)
        self.conteudo.update(id=_id(), duration=_us(linha['duracao']))
        self.conteudo['canvas_config'].update(ratio='9:16', width=LARGURA, height=ALTURA)

    def gravar(self, pasta, tamanho):
        """Grava os dois arquivos do projeto em ``pasta`` (a provisória, que depois vira ``destino``)."""
        agora = int(time.time() * 1e6)
        self.meta.update(draft_id=_id(), draft_name=self.nome, draft_fold_path=self.destino.as_posix(),
                         draft_root_path=str(self.raiz), draft_cover='draft_cover.jpg', tm_draft_create=agora,
                         tm_draft_modified=agora, tm_duration=self.conteudo['duration'],
                         draft_timeline_materials_size_=tamanho)
        for arquivo, dados in ((META, self.meta), (CONTEUDO, self.conteudo)):
            (pasta / arquivo).write_text(json.dumps(dados, ensure_ascii=False), encoding='utf-8')


def _utf16(texto):
    """O CapCut conta as posições do texto em unidades UTF-16 (um emoji vale 2)."""
    return len(texto.encode('utf-16-le')) // 2


def _cores(texto, bloco):
    """[(cor, de, até)] do texto: uma cor só, ou a palavra em destaque da tarja com a dela."""
    indice, cor = bloco.get('destaque') or (None, None)
    palavras = list(re.finditer(r'\S+', texto))
    if indice is None or not 0 <= indice < len(palavras):
        return [(bloco['cor'], 0, len(texto))]
    de, ate = palavras[indice].span()
    return [p for p in ((bloco['cor'], 0, de), (cor, de, ate), (bloco['cor'], ate, len(texto))) if p[2] > p[1]]


def _executar(comando, binario=False, **opcoes):
    return executar_comando(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=not binario, **opcoes)


def _ffmpeg(argumentos, **opcoes):
    resultado = _executar(['ffmpeg', '-v', 'error', '-y', *argumentos], **opcoes)
    if resultado.returncode:
        raise ErroFFmpeg(tr('capcut.falhou'), resultado.stderr)


def ligar_ou_copiar(origem, destino):
    """O vídeo dentro do projeto sem ocupar espaço de novo: um segundo nome do mesmo arquivo (hard link), que
    sobrevive se o corte for apagado aqui ou o projeto lá. Em outro disco, uma cópia."""
    try:
        os.link(origem, destino)
    except OSError:
        conferir_espaco(destino.parent, origem.stat().st_size + 64 * 1024 * 1024)
        shutil.copyfile(origem, destino)


def _desfocar(original, clipe, destino, instante=None):
    """O vídeo inteiro (ou só o quadro do ``instante``) com o recorte do fundo, desfocado e escurecido como no render.
    O desfoque é feito numa cópia ``desfoque`` vezes menor que a caixa, que o CapCut amplia. Devolve o tamanho."""
    w, h, x, y = (int(v) & ~1 for v in clipe['recorte'])
    largura, altura = (round(v / clipe['desfoque'] / 2) * 2 for v in clipe['tela'])
    filtro = (f'crop={max(2, w)}:{max(2, h)}:{x}:{y},scale={largura}:{altura},boxblur=10:2,eq=brightness=-0.08,setsar=1')
    if instante is not None:
        _ffmpeg(['-ss', f'{instante:.3f}', '-i', str(original), '-frames:v', '1', '-vf', filtro, str(destino)], timeout=60)
    else:
        _ffmpeg(['-i', str(original), '-map', '0:v:0', '-an', '-vf', filtro, '-c:v', 'libx264', '-preset', 'veryfast',
                 '-crf', '16', '-pix_fmt', 'yuv420p', str(destino)], timeout=600)
    return largura, altura


def chave_da_midia(clipe):
    """O que identifica a mídia de um clipe: planos com o mesmo fundo dividem o mesmo arquivo."""
    fundo = ('fundo', clipe['recorte'], clipe.get('desfoque'))
    return {'fundo': fundo, 'cor': ('cor', clipe.get('cor'), clipe['caixa'][:2]),
            'quadro': ('quadro', clipe.get('instante'), fundo if clipe.get('imagem') == 'fundo' else 'video'),
            }.get(clipe['fonte'], clipe['fonte'])


def _preparar_midias(projeto, linha, dados, base, pasta):
    """Põe em ``pasta`` cada mídia que a linha do tempo usa e a registra no projeto."""
    for clipe in (c for faixa in linha['faixas'] for c in faixa['clipes']):
        chave, n = chave_da_midia(clipe), len(projeto.midias) + 1
        if chave in projeto.midias:
            continue
        if clipe['fonte'] == 'video':
            ligar_ou_copiar(base / 'original.mp4', pasta / 'video.mp4')
            projeto.midia(chave, 'video.mp4', dados['largura'], dados['altura'], dados['duracao'])
        elif clipe['fonte'] == 'fundo':
            tamanho = _desfocar(base / 'original.mp4', clipe, pasta / f'fundo_{n}.mp4')
            projeto.midia(chave, f'fundo_{n}.mp4', *tamanho, dados['duracao'])
        elif clipe['fonte'] == 'quadro':
            # Pouco antes do quadro: o FFmpeg entrega o primeiro a partir dali.
            instante, arquivo = max(0.0, clipe['instante'] - .25 / projeto.taxa), f'congelado_{n}.png'
            if clipe['imagem'] == 'fundo':
                tamanho = _desfocar(base / 'original.mp4', clipe, pasta / arquivo, instante)
            else:
                tamanho = dados['largura'], dados['altura']
                _ffmpeg(['-ss', f'{instante:.3f}', '-i', str(base / 'original.mp4'), '-frames:v', '1',
                         str(pasta / arquivo)], timeout=60)
            projeto.midia(chave, arquivo, *tamanho)
        elif clipe['fonte'] == 'marca':
            shutil.copyfile(base / 'marca.png', pasta / 'marca.png')
            projeto.midia(chave, 'marca.png', *_tamanho_png(pasta / 'marca.png'))
        else:
            from PIL import Image
            tamanho = tuple(max(1, round(v)) for v in clipe['caixa'][:2])
            Image.new('RGBA', tamanho, f"#{clipe['cor']}").save(pasta / f'cor_{n}.png')
            projeto.midia(chave, f'cor_{n}.png', *tamanho)


def _instantes_dos_quadros(original):
    """Os instantes (s) dos quadros do vídeo, em ordem, contados como o FFmpeg conta o -ss; [] se não der para ler."""
    resultado = _executar(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                           'packet=pts_time:format=start_time', '-of', 'json', str(original)])
    try:
        dados = json.loads(resultado.stdout)
        zero = float(dados.get('format', {}).get('start_time') or 0)
        return sorted(float(p['pts_time']) - zero for p in dados['packets'] if p.get('pts_time'))
    except (KeyError, TypeError, ValueError):
        return []


def _selecao(original, inicio, fim, lista, partes, taxa, destino):
    """O corte sem enquadramento, como a Revisão o prepara: a mesma compressão, para o rosto não sair alguns
    pixels para o lado, e já com os efeitos de tempo."""
    if efeitos.tem_tempo(lista):
        # Um quarto de quadro antes: o arredondamento dos tempos no filtro não pode perder o primeiro quadro.
        folga = .25 / taxa
        efeitos.recortar(original, destino, [p._replace(a=max(0.0, p.a - folga), b=max(0.0, p.b - folga)) for p in partes],
                         executar_comando)
    else:
        _ffmpeg(['-ss', str(inicio), '-i', str(original), '-t', str(fim - inicio), '-c:v', 'libx264', '-preset',
                 'ultrafast', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', str(destino)], timeout=300)


def _capa(nome, original, inicio, destino):
    """A miniatura do projeto: um quadro do corte pronto ou, sem ele, do original. Falhar não impede o envio."""
    pronto = Path(PASTA_DESTINO) / nome
    entrada = ['-ss', '1', '-i', str(pronto)] if pronto.is_file() else ['-ss', str(inicio), '-i', str(original)]
    try:
        _ffmpeg([*entrada, '-frames:v', '1', '-vf', 'scale=540:-2', str(destino)], timeout=60)
    except (ErroFFmpeg, OSError, subprocess.SubprocessError):
        pass


def versao_testada():
    """False se a versão mais nova do CapCut neste computador não é uma das conferidas; sem saber, True."""
    versoes = [int(p.name.split('.')[0]) for p in PASTA_CAPCUT.parent.glob('Apps/*') if re.match(r'\d+\.\d', p.name)]
    return not versoes or max(versoes) in VERSOES_TESTADAS


def _efeitos(dados, inicio, fim):
    """Os efeitos da Edição que valem no intervalo do corte, conferidos."""
    return efeitos.validar(efeitos.ajustar(dados.get('efeitos') or [], inicio, fim), inicio, fim)


def _frases(dados, lista, partes, inicio, fim):
    """As palavras das legendas no tempo do corte."""
    if efeitos.tem_tempo(lista):
        return efeitos.remapear_palavras(dados['legendas'], partes)
    return review.palavras_no_intervalo(dados['legendas'], inicio, fim)


def resumo(nome, lista=None):
    """O que a tela mostra antes de enviar o corte: o que ``vai``, o que fica de ``fora`` e o espaço (``bytes``, zero
    quando o vídeo não precisa ser copiado). Sai da mesma linha do tempo do envio e não grava nada. ``lista``: os
    efeitos como estão na Edição aberta; ausente, os salvos."""
    raiz, base = pasta_projetos(), review.base_do_corte(nome)
    resposta = {'capcut': raiz is not None, 'base': base is not None, 'versao_testada': versao_testada(),
                'vai': [], 'fora': [], 'bytes': 0, 'projeto': None}
    if base is None:
        return resposta
    dados = review.carregar(base)
    if lista is not None:
        dados['efeitos'] = efeitos.normalizar(lista, dados['duracao'])
    inicio, fim = review.limites(dados)
    lista = _efeitos(dados, inicio, fim)
    partes = efeitos.pedacos(lista, inicio, fim)
    linha = linha_do_tempo.montar(dados, config_legenda(), _frases(dados, lista, partes, inicio, fim), partes, efeitos=lista)
    nomes = {faixa['nome'] for faixa in linha['faixas'] + linha['textos']}
    tipos = {e['tipo'] for e in lista}
    resposta['vai'] = ['video', *(n for n in ('webcam', 'marca', 'titulo', 'legendas') if n in nomes),
                       *(f'efeito_{tipo}' for tipo in linha_do_tempo.EFEITOS_LEVADOS if tipo in tipos)]
    resposta['fora'] = linha['fora']
    original = review.pasta(base) / 'original.mp4'
    if raiz is not None:
        novo = nome_livre(raiz, _titulo(dados))
        # Só quando já há projeto com o nome do corte: a tela avisa que este vai à parte.
        resposta['projeto'] = novo if novo != nome_do_projeto(_titulo(dados)) else None
        if os.stat(raiz).st_dev != original.stat().st_dev:
            resposta['bytes'] = original.stat().st_size
    return resposta


def enviar(identificador, avisar=lambda etapa: None):
    """Cria no CapCut um projeto novo com o corte como está salvo; devolve {'nome', 'fora'}.

    ``fora``: o que este corte tem e não foi levado (ver ``linha_do_tempo.montar``). ``avisar`` recebe a etapa em
    que o envio está: 'analisando' (imagem e som) e 'criando' (a pasta do projeto).
    """
    avisar('analisando')
    raiz = pasta_projetos()
    if raiz is None:
        raise ErroEsperado(tr('capcut.nao_encontrado'), 'arquivos')
    dados = review.carregar(identificador)
    inicio, fim = review.limites(dados)
    base = review.pasta(identificador)
    original = base / 'original.mp4'
    lista = _efeitos(dados, inicio, fim)
    numerador, _, denominador = efeitos.taxa_de_quadros(original, _executar).partition('/')
    taxa = float(numerador) / float(denominador or 1)
    quadros, grade = _instantes_dos_quadros(original), taxa_do_projeto(taxa)
    partes = linha_do_tempo.alinhar(efeitos.pedacos(lista, inicio, fim), quadros, grade, dados['duracao'])
    segmentos, medido, trecho = None, original, (inicio, fim)
    with tempfile.TemporaryDirectory(prefix='capcut_', dir=DATA_DIR) as pasta_temporaria:
        if efeitos.tem_tempo(lista) or dados['config'].get('modo_estudio_ativo'):
            medido, trecho = Path(pasta_temporaria) / 'selecao.mp4', None
            _selecao(original, inicio, fim, lista, partes, taxa, medido)
        if dados['config'].get('modo_estudio_ativo'):
            segmentos = segmentos_do_corte(dados['config'], medido, efeitos.duracao_final(partes), _executar,
                                           dados['largura'], dados['altura'])
        volume = ganho_do_volume(medir_volume(medido, _executar, trecho))
    linha = linha_do_tempo.montar(dados, config_legenda(), _frases(dados, lista, partes, inicio, fim), partes, grade,
                                  segmentos, lista, quadros)
    avisar('criando')
    # O ponto na frente e os arquivos do projeto por último: o CapCut não lê um projeto pela metade.
    provisoria = raiz / f'.serialclippro_{uuid.uuid4().hex}'
    try:
        (provisoria / 'midia').mkdir(parents=True)
        midia = provisoria / 'midia'
        projeto = Projeto(nome_livre(raiz, _titulo(dados)), raiz, taxa)
        _preparar_midias(projeto, linha, dados, base, midia)
        projeto.preencher(linha, volume)
        for fonte in projeto.fontes:
            shutil.copyfile(fonte, midia / fonte.name)
        _capa(dados['nome'], original, inicio, provisoria / 'draft_cover.jpg')
        projeto.gravar(provisoria, sum(f.stat().st_size for f in midia.iterdir()))
        os.rename(provisoria, projeto.destino)
    except BaseException:
        shutil.rmtree(provisoria, ignore_errors=True)
        raise
    return {'nome': projeto.nome, 'fora': linha['fora']}
