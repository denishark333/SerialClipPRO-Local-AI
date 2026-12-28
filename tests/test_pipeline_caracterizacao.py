"""Caracterização do pipeline completo: o que ele faz hoje, registrado para comparar depois.

Cada cenário roda ``executar_pipeline_background`` com o FFmpeg e a curadoria simulados e guarda
tudo o que sai dele: comandos, progresso mostrado na interface, arquivos publicados, bases de
revisão, relatório e estado final. A referência fica em ``tests/dados/pipeline_caracterizacao.json``.
Uma reorganização do código não pode mudar nada disso; uma mudança de comportamento intencional
regrava a referência com ``CLIPPRO_GRAVAR_CARACTERIZACAO=1``.
"""
import contextlib
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import encoders, pipeline, review, subtitles
from core.config import BASE_DIR, estado_pipeline
from core.execution import solicitar_cancelamento

REFERENCIA = Path(__file__).parent / 'dados' / 'pipeline_caracterizacao.json'

WEBCAM = {'modo_estudio_ativo': True, 'layout_estudio': 'webcam', 'crop_jogo': {'w': 100, 'h': 100, 'x': 0, 'y': 0},
          'crop_webcam': {'w': 35, 'h': 35, 'x': 60, 'y': 55}, 'foco_conteudo': 50}
PODCAST = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'auto',
           'crop_esquerda': {'w': 40, 'h': 80, 'x': 5, 'y': 10}, 'crop_direita': {'w': 40, 'h': 80, 'x': 55, 'y': 10},
           'crop_jogo': {'w': 100, 'h': 100, 'x': 0, 'y': 0}, 'crop_webcam': {'w': 35, 'h': 35, 'x': 60, 'y': 55},
           'foco_conteudo': 50}
MARCA = {'ativo': True, 'tem_imagem': True, 'largura_pct': 20, 'x_pct': 90, 'y_pct': 5, 'posicao': 'divisao',
         'aspecto': 2.0}
ROSTO_E = {'x': .15, 'y': .3, 'w': .12, 'h': .2, 'cx': .21}
ROSTO_D = {'x': .65, 'y': .3, 'w': .12, 'h': .2, 'cx': .71}
ROSTO_GRANDE = {'x': .4, 'y': .2, 'w': .25, 'h': .4, 'cx': .525}
SEGMENTOS_PODCAST = [(0.0, 12.0, 'dividido', {'esquerda': ROSTO_E, 'direita': ROSTO_D}),
                     (12.0, 30.0, 'centralizado', {'rosto': ROSTO_GRANDE})]
MEDICAO = ('[Parsed_loudnorm_0 @ 0]\n{\n"input_i" : "-21.90",\n"input_tp" : "-6.31",\n"input_lra" : "4.20",\n'
           '"input_thresh" : "-32.10",\n"target_offset" : "0.05"\n}\n')


class Normalizador:
    """Troca o que muda a cada execução (pastas temporárias, sessão, ids) por marcadores fixos."""

    def __init__(self, raiz):
        self.trocas = []
        for nome, caminho in (('<raiz>', str(raiz)), ('<app>', str(BASE_DIR)), ('<fontes>', str(subtitles.PASTA_FONTES))):
            barras = caminho.replace('\\', '/')
            for variante in (caminho, barras, barras.replace(':', '\\:'), barras.replace(':', '\\\\:'),
                             caminho.replace('\\', '\\\\')):
                self.trocas.append((variante, nome))
        self.trocas.sort(key=lambda par: -len(par[0]))

    def texto(self, valor):
        for antigo, novo in self.trocas:
            valor = valor.replace(antigo, novo)
        # A pasta do progresso do render fica no temporário do Windows, com o nome do usuário no caminho.
        valor = re.sub(r'.*clippro_render_[a-z0-9_]+', '<tmp>/render', valor)
        valor = re.sub(r'pipeline_[a-z0-9_]{6,}', 'pipeline_<tmp>', valor)
        valor = re.sub(r'\d{8}_\d{6}_[0-9a-f]{8}', '<sessao>', valor)
        return re.sub(r'(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])', '<id>', valor)

    def __call__(self, valor):
        if isinstance(valor, str):
            return self.texto(valor)
        if isinstance(valor, dict):
            return {self.texto(str(k)): self(v) for k, v in valor.items()}
        if isinstance(valor, (list, tuple)):
            return [self(v) for v in valor]
        if callable(valor):
            return {f'{t:g}s': valor(t) for t in (0, 5, 11.9, 12, 20, 29.9)}
        return valor


class CaracterizacaoPipelineTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        encoders.redefinir()
        self.addCleanup(encoders.redefinir)

    def rodar(self, entrada='local', cortes=2, config=None, marca=False, segmentos=None, falha_render_no_corte=None,
              cancelar_no_corte=None, modo='hibrido', sem_audio=False,
              nenhum_aprovado=False, estilo='destaque'):
        with tempfile.TemporaryDirectory() as pasta, contextlib.ExitStack() as pilha:
            raiz = Path(pasta)
            normalizar = Normalizador(raiz)
            temp, destino, relatorios = raiz / 'temp', raiz / 'videos', raiz / 'relatorios'
            for p in (temp, destino, relatorios):
                p.mkdir()
            local = raiz / 'live.mp4'
            local.write_bytes(b'video local')
            registro = {'comandos': [], 'progresso': [], 'fontes': [], 'curadoria': [], 'legendas': [],
                        'segmentos': [], 'composicao': [], 'marca': []}
            render = {'corte': 0}

            def executar(cmd, **kwargs):
                registro['comandos'].append(list(cmd))
                if cmd[-1] == '-':
                    render['corte'] += 1
                    if cancelar_no_corte == render['corte']:
                        solicitar_cancelamento()
                    return subprocess.CompletedProcess(cmd, 0, '', MEDICAO)
                if '-filter_complex' in cmd and falha_render_no_corte == render['corte']:
                    return subprocess.CompletedProcess(cmd, 1, '', f'falha do encoder no corte {render["corte"]}')
                Path(cmd[-1]).write_bytes(b'x' * 11000)
                return subprocess.CompletedProcess(cmd, 0, '', '')

            def curadoria(entrada_, fonte_audio, fonte_video, pasta_temp, max_cortes, execucao, ignorar, termos,
                          resolver_video=None, **kwargs):
                relatorio = relatorios / 'rel.json'
                relatorio.write_text(json.dumps({'entrada': entrada_, 'estado': 'extraindo'}), encoding='utf-8')
                estado_pipeline['relatorio_curadoria'] = '/api/relatorios-curadoria/rel.json'
                estado_pipeline['resumo_curadoria'] = None
                registro['curadoria'].append(dict(
                    entrada=entrada_, fonte_audio=fonte_audio, fonte_video=fonte_video, max_cortes=max_cortes,
                    ignorar=ignorar, termos=termos, resolver=resolver_video() if resolver_video else None,
                    pasta_temp_e_do_pipeline=Path(pasta_temp).parent == temp, **kwargs))
                resultado = []
                for i in range(0 if nenhum_aprovado else max_cortes):
                    trecho = Path(pasta_temp) / f'trecho_{i}.mp4'
                    trecho.write_bytes(b'x' * 11000)
                    corte = {'inicio': 600.0 + 100 * i, 'duracao': 30.0, 'trecho_path': str(trecho),
                             'palavras': [{'word': 'olha', 'start': 1.0, 'end': 1.4},
                                          {'word': 'isso', 'start': 1.4, 'end': 1.9}]}
                    if i == 0:
                        corte['curadoria'] = {'nota': 8, 'motivo': 'reação forte'}
                    resultado.append(corte)
                return resultado

            def fontes_cdn(url):
                registro['fontes'].append(('cdn', url))
                return 'cdn-audio', 'cdn-video'

            def stream_youtube(url):
                registro['fontes'].append(('stream_youtube', url))
                return 'yt-audio-stream', 'yt-video-stream'

            def origem_youtube(url, pasta_temp, execucao=None):
                registro['fontes'].append(('baixar_youtube', url))
                return 'yt-audio.m4a', 'yt-video-stream'

            original_legenda = pipeline.escrever_legenda

            def legenda(caminho, palavras, estilo, centro=False, titulo=''):
                # O título só entra no registro quando existe: a referência sem título não muda.
                registro['legendas'].append({'arquivo': caminho, 'palavras': palavras, 'estilo': estilo, 'centro': centro,
                                             **({'titulo': titulo} if titulo else {})})
                return original_legenda(caminho, palavras, estilo, centro=centro, titulo=titulo)

            original_compor = pipeline.compor_video

            def compor(config_, largura, altura, legenda_, segmentos_):
                saida = original_compor(config_, largura, altura, legenda_, segmentos_)
                registro['composicao'].append({'largura': largura, 'altura': altura, 'legenda': legenda_,
                                               'segmentos': segmentos_, 'altura_webcam': saida[1],
                                               **({'zoom_da_fala': config_['zoom_da_fala']} if 'zoom_da_fala' in config_ else {})})
                return saida

            original_marca = pipeline.filtro_marca

            def filtro_marca(marca_, altura_webcam=0, topo=False, sem_divisao=()):
                registro['marca'].append({'altura_webcam': altura_webcam, 'topo': topo})
                return original_marca(marca_, altura_webcam, topo=topo, sem_divisao=sem_divisao)

            def segmentos_do_corte(config_, video, duracao, executar_, largura, altura):
                registro['segmentos'].append({'video': video, 'duracao': duracao, 'largura': largura, 'altura': altura})
                return segmentos

            original_estado = pipeline.atualizar_estado

            def atualizar(status, etapa, pct):
                registro['progresso'].append([status, etapa, pct])
                return original_estado(status, etapa, pct)

            def snapshot_marca(pasta_temp):
                if not marca:
                    return None
                arquivo = Path(pasta_temp) / 'marca.png'
                arquivo.write_bytes(b'png')
                return {**MARCA, 'arquivo': str(arquivo)}

            for nome, valor in [('PASTA_TEMP', str(temp)), ('PASTA_DESTINO', str(destino)), ('REPORT_DIR', relatorios),
                                ('verificar_ollama', lambda *a, **k: None), ('modelo_ia', lambda: 'gemma4:12b'),
                                ('obter_dimensoes_video', lambda *a, **k: (1920, 1080)),
                                ('preparar_cortes_contextuais', curadoria),
                                ('carregar_config_estudio', lambda: dict(config or {})),
                                ('executar_comando', executar), ('validar_video', lambda *a, **k: None),
                                ('tem_audio', lambda *a, **k: not sem_audio), ('obter_fontes_cdn', fontes_cdn),
                                ('obter_stream_youtube', stream_youtube), ('preparar_origem_youtube', origem_youtube),
                                ('escrever_legenda', legenda), ('compor_video', compor), ('filtro_marca', filtro_marca),
                                ('segmentos_do_corte', segmentos_do_corte), ('atualizar_estado', atualizar),
                                ('snapshot_marca', snapshot_marca), ('config_legenda', lambda: dict(estilo_legenda=estilo))]:
                pilha.enter_context(patch.object(pipeline, nome, valor))
            pilha.enter_context(patch.object(review, 'ROOT', raiz / 'cache_revisao'))
            # Sem relatório herdado de outro teste: o pipeline só atualiza o que a curadoria criou.
            estado_pipeline['relatorio_curadoria'] = None
            alvo = {'local': str(local), 'youtube': 'https://www.youtube.com/watch?v=abc123',
                    'twitch': 'https://www.twitch.tv/videos/123456'}[entrada]
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.executar_pipeline_background(f' "{alvo}" ', cortes, ignorar_inicio_segundos=120,
                                                      modo_curadoria=modo, termos_jogo='clutch', limite_amostras=12,
                                                      idioma='pt', foco='jogadas')

            publicados = {}
            for arquivo in sorted(destino.iterdir()):
                publicados[arquivo.name] = (json.loads(arquivo.read_text(encoding='utf-8'))
                                            if arquivo.suffix == '.json' else arquivo.stat().st_size)
            bases = []
            for dados in sorted((raiz / 'cache_revisao').glob('*/dados.json')):
                base = json.loads(dados.read_text(encoding='utf-8'))
                base.pop('id')
                base['arquivos'] = sorted(p.name for p in dados.parent.iterdir())
                bases.append(base)
            bases.sort(key=lambda b: b['nome'])
            relatorio = relatorios / 'rel.json'
            relatorio = json.loads(relatorio.read_text(encoding='utf-8')) if relatorio.exists() else None
            if relatorio:
                relatorio['tempos_etapas'] = sorted(relatorio.get('tempos_etapas', {}))
            final = {k: estado_pipeline.get(k) for k in ('status', 'etapa', 'progresso_pct', 'videos', 'encoder',
                                                       'encoder_tentativa', 'executando', 'cancelando', 'cancelado')}
            final['tempos_etapas'] = sorted(estado_pipeline.get('tempos_etapas') or {})
            final['tempo_total_preenchido'] = bool(estado_pipeline.get('tempo_total'))
            self.assertEqual(list(temp.iterdir()), [], 'sobrou pasta temporária do pipeline')
            return normalizar({**registro, 'publicados': publicados, 'bases_revisao': bases,
                               'relatorio': relatorio, 'estado_final': final})

    def cenarios(self):
        return {
            'local_webcam_com_marca': self.rodar(config=WEBCAM, marca=True),
            'podcast_com_planos': self.rodar(cortes=1, config=PODCAST, marca=True, segmentos=SEGMENTOS_PODCAST),
            'erro_do_ffmpeg_no_corte_2': self.rodar(falha_render_no_corte=2),
            'cancelado_no_corte_2': self.rodar(cancelar_no_corte=2),
            'youtube_hibrido_por_streaming': self.rodar(entrada='youtube', cortes=1, modo='hibrido'),
            'youtube_contexto_com_download': self.rodar(entrada='youtube', cortes=1, modo='contexto'),
            'twitch_picos': self.rodar(entrada='twitch', cortes=1, modo='picos'),
            'local_sem_audio': self.rodar(cortes=1, sem_audio=True),
            'curadoria_sem_nenhum_corte': self.rodar(cortes=3, nenhum_aprovado=True),
        }

    def test_pipeline_faz_exatamente_o_que_a_referencia_registrou(self):
        atual = self.cenarios()
        if os.environ.get('CLIPPRO_GRAVAR_CARACTERIZACAO') == '1':
            REFERENCIA.parent.mkdir(exist_ok=True)
            REFERENCIA.write_text(json.dumps(atual, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
            self.skipTest(f'referência regravada em {REFERENCIA.name}')
        esperado = json.loads(REFERENCIA.read_text(encoding='utf-8'))
        self.assertEqual(sorted(atual), sorted(esperado))
        for nome in esperado:
            with self.subTest(cenario=nome):
                self.assertEqual(json.loads(json.dumps(atual[nome])), esperado[nome])

    def test_palavra_forte_vai_no_proprio_arquivo_e_divide_a_base_do_mesmo_jeito(self):
        with patch.object(review, 'grupos_para_revisao', wraps=review.grupos_para_revisao) as grupos:
            rodada = self.rodar(cortes=1, estilo='forte')
        legenda, = [c['legenda'] for c in rodada['composicao']]
        self.assertIn('legenda_forte.ass', legenda)
        # Sem título, só o arquivo dela; o da legenda comum sai vazio.
        self.assertEqual(legenda.count('subtitles='), 1)
        self.assertEqual(rodada['legendas'][0]['palavras'], [])
        self.assertEqual(grupos.call_args.args[1], 'forte')
        self.assertEqual(rodada['estado_final']['status'], self.rodar(cortes=1)['estado_final']['status'])

    def test_fala_na_cena_leva_o_recorte_da_pessoa_no_corte_e_cancela_no_meio(self):
        def olhar(fonte, trechos, avisar=None):
            [area] = fonte.areas[0][2]
            return {k: [pipeline.pessoa.Vista(area, [.5, .5, .2], [1.0] * 22 + [.4] * 20 + [1.0] * 22)] for k in pipeline.pessoa.olhadas(fonte, trechos)}
        frases = [[{'word': 'assinaturas', 'start': 1.0, 'end': 1.4}], [{'word': 'olha', 'start': 1.4, 'end': 1.9}]]
        contexto = patch.object(pipeline, 'agrupar_palavras', lambda *resto: frases)
        contexto.start()
        self.addCleanup(contexto.stop)
        chamadas = []

        def usar(base, pasta, lista, video, *resto):
            chamadas.append(resto)
            return lista, (['trilha.mkv'], '[recorte]', 'mapa')
        with patch.object(pipeline.pessoa, 'vistas', olhar), patch.object(pipeline.pessoa, 'usar_no_corte', usar), \
                patch.object(pipeline.pessoa, 'filtro_por_tras', lambda filtro, mapa: f'{filtro}|por_tras({mapa})'):
            rodada = self.rodar(cortes=1, estilo='cena', marca=True)
        legenda, = [c['legenda'] for c in rodada['composicao']]
        self.assertRegex(legenda, r"fala_atras\.ass.*\|por_tras\(mapa\).*fala_frente\.ass")
        render = next(c for c in rodada['comandos'] if '-filter_complex' in c)
        self.assertEqual(render[render.index('trilha.mkv') - 1], '-i')
        self.assertTrue(render[render.index('-filter_complex') + 1].endswith(';[recorte]'))
        # A trilha do recorte entra depois do vídeo e da marca do canal.
        self.assertEqual(chamadas[0][6], 2)

        def cancelar(*resto):
            solicitar_cancelamento()
            raise pipeline.PipelineCancelado('parou')
        with patch.object(pipeline.pessoa, 'vistas', olhar), patch.object(pipeline.pessoa, 'usar_no_corte', cancelar):
            self.assertEqual(self.rodar(cortes=1, estilo='cena')['estado_final']['status'], self.rodar(cortes=1, cancelar_no_corte=1)['estado_final']['status'])
        # Sem o recorte, tudo na frente; o zoom na palavra forte continua, no filtro da imagem e no do recorte.
        frases[:] = [[{'word': 'assinaturas', 'start': 2.0, 'end': 3.4}]]
        with patch.object(pipeline.pessoa, 'vistas', olhar), patch.object(pipeline.pessoa, 'usar_no_corte', lambda base, pasta, lista, *resto: (lista, None)):
            corte, = self.rodar(cortes=1, estilo='cena')['composicao']
        self.assertNotIn('fala_atras', corte['legenda'])
        self.assertIn('fala_frente.ass', corte['legenda'])
        self.assertEqual([zoom['inicio'] for zoom in corte['zoom_da_fala']['zooms']], [2.0])
        with patch.object(pipeline.pessoa, 'vistas', olhar), patch.object(pipeline.pessoa, 'usar_no_corte', usar), \
                patch.object(pipeline.pessoa, 'filtro_por_tras', lambda *resto: ''):
            corte, = self.rodar(cortes=1, estilo='cena')['composicao']
        self.assertEqual(chamadas[-1][1]['zoom_da_fala'], corte['zoom_da_fala'])

    def test_duas_rodadas_iguais_dao_o_mesmo_registro(self):
        # Garante que a referência não depende de nada que mude entre execuções.
        primeira = json.dumps(self.rodar(config=WEBCAM, marca=True), sort_keys=True)
        encoders.redefinir()
        self.assertEqual(primeira, json.dumps(self.rodar(config=WEBCAM, marca=True), sort_keys=True))


if __name__ == '__main__':
    unittest.main()
