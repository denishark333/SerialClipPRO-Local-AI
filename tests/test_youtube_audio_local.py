"""Regressões da leitura local do áudio do YouTube."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import pipeline
from core.context_pipeline import renovar_fontes
from core.execution import Execucao, PipelineCancelado


class YoutubeAudioLocalTests(unittest.TestCase):
    def test_renovacao_de_video_preserva_audio_local_em_todos_os_modos(self):
        for modo in ('hibrido', 'picos', 'contexto'):
            with self.subTest(modo=modo), patch.object(pipeline, 'obter_stream_youtube', return_value='video-novo') as stream:
                resolver = pipeline._resolvedor_de_links('https://youtu.be/abc', modo)
                self.assertEqual(renovar_fontes(resolver, 'origem.webm', 'video-antigo'),
                                 ('origem.webm', 'video-novo'))
                stream.assert_called_once_with('https://youtu.be/abc')

    def test_cancelamento_no_download_nao_vira_erro_da_plataforma(self):
        execucao = Execucao()
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(pipeline, 'obter_stream_youtube', return_value='video'), \
                patch.object(pipeline.yt_dlp, 'YoutubeDL') as ydl:
            def baixar(_):
                execucao.cancelamento.set()
                ydl.call_args.args[0]['progress_hooks'][0]({'status': 'downloading'})
            ydl.return_value.__enter__.return_value.download.side_effect = baixar
            with self.assertRaises(PipelineCancelado):
                pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta, execucao)

    def test_download_parcial_nao_e_aceito_como_audio_pronto(self):
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(pipeline, 'obter_stream_youtube', return_value='video'), \
                patch.object(pipeline.yt_dlp, 'YoutubeDL') as ydl:
            def baixar(_):
                (Path(pasta) / 'origem.webm.part').write_bytes(b'incompleto')
            ydl.return_value.__enter__.return_value.download.side_effect = baixar
            with self.assertRaises(pipeline.ErroEsperado):
                pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)

    def test_progresso_do_download_exibe_percentual(self):
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(pipeline, 'obter_stream_youtube', return_value='video'), \
                patch.object(pipeline, 'atualizar_estado') as estado, \
                patch.object(pipeline.yt_dlp, 'YoutubeDL') as ydl:
            def baixar(_):
                ydl.call_args.args[0]['progress_hooks'][0](
                    {'status': 'downloading', 'downloaded_bytes': 50, 'total_bytes': 100})
                (Path(pasta) / 'origem.m4a').write_bytes(b'audio')
            ydl.return_value.__enter__.return_value.download.side_effect = baixar
            pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)
            self.assertTrue(any('50%' in call.args[0] for call in estado.call_args_list))
