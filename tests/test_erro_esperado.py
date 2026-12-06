"""Desfechos conhecidos (nenhum momento bom, a plataforma recusou) viram aviso de uma linha no errors.log."""
import contextlib
import io
import logging
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from api import routes
from core import pipeline, registro, review
from core.config import estado_pipeline
from core.erros import ErroEsperado


class Coletor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.registros = []

    def emit(self, registro_log):
        self.registros.append(registro_log)


class DownloadError(Exception):
    pass


DownloadError.__module__ = 'yt_dlp.utils'


class ErroEsperadoTests(unittest.TestCase):
    def setUp(self):
        self.coletor = Coletor()
        logging.getLogger('clippro').addHandler(self.coletor)
        self.addCleanup(logging.getLogger('clippro').removeHandler, self.coletor)
        idioma = patch('core.textos.interface.idioma', return_value='pt-BR')
        idioma.start()
        self.addCleanup(idioma.stop)

    def test_responsabilidade_vem_do_proprio_erro(self):
        self.assertEqual(registro.categoria_de(ErroEsperado('x', categoria='fonte')), 'fonte')
        self.assertEqual(registro.categoria_de(ErroEsperado('x')), 'pipeline')

    def rodar_pipeline(self, **cortes):
        """Roda o pipeline com um arquivo local; ``cortes`` configura o mock da preparação dos cortes."""
        with ExitStack() as stack, tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / 'finais').mkdir()
            origem = raiz / 'video.mp4'
            origem.write_bytes(b'x')
            for nome, valor in (('PASTA_TEMP', str(raiz)), ('PASTA_DESTINO', str(raiz / 'finais')),
                                ('REPORT_DIR', raiz / 'relatorios')):
                stack.enter_context(patch.object(pipeline, nome, valor))
            stack.enter_context(patch.object(review, 'ROOT', raiz / 'cache_revisao'))
            stack.enter_context(patch.object(pipeline, 'verificar_ollama'))
            stack.enter_context(patch.object(pipeline, 'tem_audio', return_value=True))
            stack.enter_context(patch.object(pipeline, 'obter_dimensoes_video', return_value=(1920, 1080)))
            stack.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={}))
            stack.enter_context(patch.object(pipeline, 'preparar_cortes_contextuais', **cortes))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            pipeline.executar_pipeline_background(str(origem), 3)
        return [r for r in self.coletor.registros if r.getMessage().startswith('Execução')]

    def test_bloqueio_do_youtube_em_qualquer_etapa_e_aviso_de_fonte(self):
        # Em 06/12 o bloqueio veio numa consulta depois da curadoria e saiu como ERRO do pipeline.
        from core.downloader import BloqueioYoutube
        avisos = self.rodar_pipeline(side_effect=BloqueioYoutube())
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0].levelno, logging.WARNING)
        self.assertEqual(avisos[0].name, 'clippro.fonte')
        self.assertIsNone(avisos[0].exc_info)
        self.assertIn('Execução encerrada: O YouTube bloqueou temporariamente', avisos[0].getMessage())

    def test_nenhum_momento_bom_e_aviso_de_uma_linha_sem_traceback(self):
        avisos = self.rodar_pipeline(return_value=[])
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0].levelno, logging.WARNING)
        self.assertEqual(avisos[0].name, 'clippro.pipeline')
        self.assertIsNone(avisos[0].exc_info)
        self.assertIn('Execução encerrada', avisos[0].getMessage())
        # Na tela, a mesma frase clara de antes.
        self.assertEqual(estado_pipeline['etapa'], -1)

    def test_youtube_recusou_e_esperado_e_um_bug_continua_com_a_causa(self):
        with tempfile.TemporaryDirectory() as pasta:
            with patch.object(pipeline, 'obter_stream_youtube', side_effect=DownloadError('Video unavailable')):
                with self.assertRaises(ErroEsperado) as recusa:
                    pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)
            self.assertEqual(recusa.exception.categoria, 'fonte')
            self.assertIsInstance(recusa.exception.__cause__, DownloadError)
            with patch.object(pipeline, 'obter_stream_youtube', side_effect=TypeError('bug do app')):
                with self.assertRaises(RuntimeError) as bug:
                    pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)
            self.assertNotIsInstance(bug.exception, ErroEsperado)
            self.assertIsInstance(bug.exception.__cause__, TypeError)

    def test_bloqueio_do_youtube_tem_frase_propria_na_consulta_e_no_download(self):
        from core.downloader import BloqueioYoutube
        bloqueio_no_download = DownloadError("ERROR: [youtube] abc: Sign in to confirm you’re not a bot")
        for onde, consulta, download in [('consulta', BloqueioYoutube(), None),
                                          ('download', 'https://cdn/video', bloqueio_no_download)]:
            with self.subTest(onde=onde), tempfile.TemporaryDirectory() as pasta, \
                    patch.object(pipeline, 'obter_stream_youtube',
                                 side_effect=consulta if isinstance(consulta, Exception) else None,
                                 return_value=consulta), \
                    patch.object(pipeline.yt_dlp, 'YoutubeDL') as ydl:
                ydl.return_value.__enter__.return_value.download.side_effect = download
                with self.assertRaises(ErroEsperado) as contexto:
                    pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)
                self.assertEqual(contexto.exception.categoria, 'fonte')
                # Só a frase do bloqueio, sem o prefixo "Falha ao preparar YouTube" nem o texto do yt-dlp.
                self.assertTrue(str(contexto.exception).startswith('O YouTube bloqueou temporariamente'))
                self.assertNotIn('Sign in', str(contexto.exception))


class FalhasDoPreviewTests(unittest.TestCase):
    def test_guarda_so_as_falhas_mais_recentes(self):
        with patch.object(routes, 'previews_erros', {}):
            for numero in range(routes.MAXIMO_PREVIEWS_ERROS + 5):
                routes._registrar_falha_preview(f'preview_{numero}.mp4', f'motivo {numero}')
            routes._registrar_falha_preview('preview_7.mp4', 'motivo novo')
            self.assertEqual(len(routes.previews_erros), routes.MAXIMO_PREVIEWS_ERROS)
            self.assertNotIn('preview_0.mp4', routes.previews_erros)
            # Uma falha repetida vai para o fim da fila, com o motivo mais novo.
            self.assertEqual(list(routes.previews_erros)[-1], 'preview_7.mp4')
            self.assertEqual(routes.previews_erros['preview_7.mp4'], 'motivo novo')


if __name__ == '__main__':
    unittest.main()
