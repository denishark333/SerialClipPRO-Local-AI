"""Integração local com mídia sintética: não baixa vídeos nem carrega modelos."""
import contextlib
import io
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json

from PIL import Image
from core import pipeline, review
from core import transcription, curation, context_pipeline, hybrid
from core.config import estado_pipeline
from core.execution import executar_comando


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg/ffprobe ausentes')
class FFmpegTests(unittest.TestCase):
    def setUp(self):
        preflight = patch.object(pipeline, 'verificar_ollama')
        preflight.start()
        self.addCleanup(preflight.stop)

    def test_contexto_com_transcricao_simulada_e_legendas_renderizadas(self):
        self.executar_contexto_real('contexto')

    def test_hibrido_com_audio_sob_demanda_e_legendas_renderizadas(self):
        self.executar_contexto_real('hibrido')

    def executar_contexto_real(self, modo):
        with tempfile.TemporaryDirectory() as pasta, contextlib.ExitStack() as stack:
            root = Path(pasta)
            cache, destino = root / 'cache', root / 'videos'
            cache.mkdir()
            destino.mkdir()
            origem = root / 'origem.mp4'
            executar_comando([
                'ffmpeg', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=2',
                '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=16000',
                '-t', '18', '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', str(origem),
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30)
            stack.enter_context(patch.object(review, 'ROOT', root / 'cache_revisao'))
            stack.enter_context(patch.object(pipeline, 'PASTA_TEMP', str(cache)))
            stack.enter_context(patch.object(pipeline, 'PASTA_DESTINO', str(destino)))
            stack.enter_context(patch.object(pipeline, 'REPORT_DIR', root / 'relatorios'))
            stack.enter_context(patch.object(transcription, 'CACHE_DIR', root / 'transcricoes'))
            stack.enter_context(patch.object(context_pipeline, 'REPORT_DIR', root / 'relatorios'))
            stack.enter_context(patch.object(pipeline, 'REPORT_DIR', root / 'relatorios'))
            modulo = hybrid if modo == 'hibrido' else transcription
            modelo = stack.enter_context(patch.object(modulo, 'carregar_modelo'))
            modelo.return_value.transcribe.return_value = (iter([
                SimpleNamespace(start=0, end=8, text='O chat pediu para apagar', words=[SimpleNamespace(start=1, end=2, word='chat')]),
                SimpleNamespace(start=8, end=16, text='Cinco subs e eu apago tudo', words=[SimpleNamespace(start=9, end=10, word='subs')]),
            ]), None)
            cliente = stack.enter_context(patch.object(curation.ollama, 'Client'))
            cliente.return_value.chat.return_value = {'message': {'content': json.dumps({'momentos': [{
                'inicio_id': 's000001', 'fim_id': 's000002', 'categoria': 'chat_humor', 'avaliacao': 'recomendado',
                'interesse': 4, 'clareza': 4, 'desfecho': 4, 'motivo': 'Pedido e resposta ao chat.', 'titulo': 'O chat pediu para apagar', 'fala_chave': 'O chat pediu para apagar',
            }]})}}
            stack.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={}))
            marca = root / 'marca.png'
            Image.new('RGBA', (100, 100), (255, 0, 0, 255)).save(marca)
            stack.enter_context(patch.object(pipeline, 'snapshot_marca', return_value={
                'arquivo': str(marca), 'aspecto': 1, 'largura_pct': 10, 'x_pct': 0, 'y_pct': 0, 'posicao': 'manual'}))
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.executar_pipeline_background(str(origem), 1, modo_curadoria=modo, ignorar_inicio_segundos=0)
            self.assertEqual(estado_pipeline['progresso_pct'], 100, estado_pipeline['status'])
            arquivo = next(destino.glob('*.mp4'))
            pipeline.validar_video(str(arquivo))
            pixels = executar_comando(['ffmpeg', '-v', 'error', '-i', str(arquivo), '-frames:v', '1',
                '-vf', 'crop=2:2:10:10', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
            self.assertGreater(pixels[0], 220)
            self.assertLess(pixels[1], 30)
            self.assertEqual(pipeline.obter_dimensoes_video(str(arquivo)), (1080, 1920))
            meta = json.loads(Path(str(arquivo) + '.json').read_text(encoding='utf-8'))
            self.assertEqual(meta['categoria'], 'chat_humor')
            self.assertEqual(meta['inicio'], 0)
            self.assertEqual(meta['fim'], 16)
            report = json.loads((root / 'relatorios' / meta['relatorio']).read_text(encoding='utf-8'))
            self.assertIn('renderizacao', report['tempos_etapas'])
            self.assertEqual(report['modo'], modo)
            if modo == 'hibrido':
                # Sem transcrição integral; só checkpoints por amostra e por bloco.
                self.assertEqual(list((root / 'transcricoes').glob('*.json')), [])
                self.assertTrue(list((root / 'transcricoes' / 'amostras').glob('*.json')))
                self.assertTrue(list((root / 'transcricoes' / 'curadoria').glob('*.json')))
                self.assertLessEqual(report['segundos_audio_planejados'], 90)
            self.assertEqual(list(cache.iterdir()), [])

    def test_video_curto_renderizacao_e_preview_reais(self):
        with tempfile.TemporaryDirectory() as pasta, contextlib.ExitStack() as stack:
            root = Path(pasta)
            cache, destino = root / 'cache', root / 'videos'
            cache.mkdir()
            destino.mkdir()
            origem = root / 'origem.mp4'
            executar_comando([
                'ffmpeg', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=10',
                '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=16000',
                '-t', '2', '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', str(origem),
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30)
            stack.enter_context(patch.object(review, 'ROOT', root / 'cache_revisao'))
            stack.enter_context(patch.object(pipeline, 'PASTA_TEMP', str(cache)))
            stack.enter_context(patch.object(pipeline, 'PASTA_DESTINO', str(destino)))
            stack.enter_context(patch.object(pipeline, 'REPORT_DIR', root / 'relatorios'))
            def curadoria(entrada, fonte_audio, fonte_video, pasta_temp, *args, **kwargs):
                trecho = Path(pasta_temp) / 'trecho.mp4'
                shutil.copyfile(fonte_video, trecho)
                return [{'inicio': 0.0, 'duracao': 2.0, 'trecho_path': str(trecho),
                         'palavras': [{'word': 'teste', 'start': 0.2, 'end': 0.8}]}]
            stack.enter_context(patch.object(pipeline, 'preparar_cortes_contextuais', side_effect=curadoria))
            stack.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={}))
            marca = root / 'marca.png'
            Image.new('RGBA', (100, 100), (255, 0, 0, 255)).save(marca)
            stack.enter_context(patch.object(pipeline, 'snapshot_marca', return_value={
                'arquivo': str(marca), 'aspecto': 1, 'largura_pct': 10, 'x_pct': 0, 'y_pct': 0, 'posicao': 'manual'}))
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.executar_pipeline_background(str(origem), 1)
            self.assertEqual(estado_pipeline['progresso_pct'], 100, estado_pipeline['status'])
            arquivos = list(destino.glob('*.mp4'))
            self.assertEqual(len(arquivos), 1)
            pipeline.validar_video(str(arquivos[0]))
            self.assertEqual(pipeline.obter_dimensoes_video(str(arquivos[0])), (1080, 1920))
            self.assertTrue(pipeline.gerar_preview_estudio(str(origem), 'preview_curto.mp4'))
            pipeline.validar_video(str(cache / 'preview_curto.mp4'))
            self.assertFalse(any(p.is_dir() for p in cache.iterdir()))


if __name__ == '__main__':
    unittest.main()
