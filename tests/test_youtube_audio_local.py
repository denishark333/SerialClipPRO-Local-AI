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

    def _baixar_com(self, respostas, execucao=None, tentativas=None):
        """Roda a preparação com uma resposta por download (exceção ou bytes); devolve (caminho, chamadas)."""
        fila = iter(respostas)
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(pipeline, 'obter_stream_youtube', return_value='video'), \
                patch.object(pipeline.time, 'sleep'), \
                patch.object(pipeline.yt_dlp, 'YoutubeDL') as ydl:
            def baixar(_):
                if tentativas is not None:
                    tentativas.append(sorted(p.name for p in Path(pasta).iterdir()))
                resposta = next(fila)
                if isinstance(resposta, Exception):
                    (Path(pasta) / 'origem.webm.part').write_bytes(b'resto')
                    raise resposta
                (Path(pasta) / 'origem.m4a').write_bytes(resposta)
            ydl.return_value.__enter__.return_value.download.side_effect = baixar
            caminho, video = pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta, execucao)
            self.assertEqual((Path(caminho).name, video), ('origem.m4a', 'video'))

    RECUSA = pipeline.yt_dlp.utils.DownloadError('ERROR: unable to download video data: HTTP Error 403: Forbidden')

    def test_recusa_403_pede_link_novo_e_tenta_de_novo_sem_o_resto_do_anterior(self):
        tentativas = []
        with patch.object(pipeline, 'atualizar_estado') as estado, patch.object(pipeline.registro, 'aviso') as aviso:
            self._baixar_com([self.RECUSA, self.RECUSA, b'audio'], tentativas=tentativas)
        self.assertEqual(tentativas, [[], [], []])
        self.assertEqual(aviso.call_count, 2)
        self.assertTrue(any('(3 de 5)' in chamada.args[0] for chamada in estado.call_args_list))

    def test_recusa_403_que_nao_passa_termina_no_limite(self):
        tentativas = []
        with self.assertRaises(pipeline.ErroEsperado) as erro:
            self._baixar_com([self.RECUSA] * 9, tentativas=tentativas)
        self.assertEqual(len(tentativas), pipeline.TENTATIVAS_AUDIO_YOUTUBE)
        self.assertIn('403', str(erro.exception))

    def test_outra_falha_nao_e_repetida(self):
        tentativas = []
        with self.assertRaises(pipeline.ErroEsperado):
            self._baixar_com([pipeline.yt_dlp.utils.DownloadError('ERROR: Video unavailable')] * 2, tentativas=tentativas)
        self.assertEqual(len(tentativas), 1)

    def test_cancelar_entre_as_tentativas_para_na_hora(self):
        execucao, tentativas = Execucao(), []
        with patch.object(pipeline.registro, 'aviso', side_effect=lambda *_: execucao.cancelamento.set()):
            with self.assertRaises(PipelineCancelado):
                self._baixar_com([self.RECUSA, b'audio'], execucao, tentativas)
        self.assertEqual(len(tentativas), 1)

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
