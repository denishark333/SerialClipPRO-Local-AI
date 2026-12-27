"""Como uma execução terminou (core/resultado.py) e o enquadramento próprio de cada vídeo da fila."""
import contextlib
import errno
import io
import tempfile
import unittest
from collections import namedtuple
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx
import yt_dlp

from core import curation_status, disco, downloader, estudio, pipeline, review
from core import resultado as r
from core.config import estado_pipeline
from core.curation_status import verificar_ollama
from core.erros import ErroEsperado, ErroFFmpeg
from core.execution import ConexaoTravada, reservar_execucao, solicitar_cancelamento
from core.provedores import ErroProvedor


class MotivoTests(unittest.TestCase):
    def ao_abrir(self, texto, url='https://www.twitch.tv/videos/1'):
        """O erro que ``extrair_info`` levanta quando o yt-dlp falha com este texto."""
        with patch.object(downloader.yt_dlp, 'YoutubeDL') as ydl:
            ydl.return_value.__enter__.return_value.extract_info.side_effect = yt_dlp.utils.DownloadError(texto)
            with self.assertRaises(ValueError) as recusa:
                downloader.extrair_info({}, url)
        return recusa.exception

    def test_links_que_nao_abrem(self):
        for texto, motivo in (
                ('ERROR: Video 1 does not exist', r.VIDEO),
                ('ERROR: Private video. Sign in if you have access', r.VIDEO),
                ('ERROR: The channel is not currently live', r.VIDEO),
                ('ERROR: Unsupported URL', r.VIDEO),
                ("ERROR: Sign in to confirm you’re not a bot", r.BLOQUEIO),
                ('ERROR: Unable to download webpage: [Errno 11001] getaddrinfo failed', r.REDE),
                ('ERROR: Unable to download JSON metadata: HTTP Error 503: Service Unavailable', r.REDE),
                ('ERROR: Read timed out.', r.REDE)):
            with self.subTest(texto):
                self.assertEqual(r.motivo_da_falha(self.ao_abrir(texto)), motivo)

    def test_youtube_mantem_o_motivo_ao_trocar_a_frase(self):
        for texto, motivo in (("confirm you're not a bot", r.BLOQUEIO), ('Private video', r.VIDEO), ('getaddrinfo failed', r.REDE)):
            with self.subTest(texto), tempfile.TemporaryDirectory() as pasta:
                with patch.object(pipeline, 'obter_stream_youtube', side_effect=self.ao_abrir(texto, 'https://youtu.be/abc')):
                    with self.assertRaises(ErroEsperado) as recusa:
                        pipeline.preparar_origem_youtube('https://youtu.be/abc', pasta)
                self.assertEqual(r.motivo_da_falha(recusa.exception), motivo)

    def test_ia_fora_do_ar_modelo_ausente_e_limite_da_conta(self):
        import ollama
        for causa in (ConnectionError('recusou'), httpx.ConnectTimeout('demorou'), ollama.ResponseError('sem modelo', 404)):
            with self.subTest(type(causa).__name__), patch.object(curation_status.ollama, 'Client') as cliente:
                cliente.return_value.__enter__.return_value.show.side_effect = causa
                execucao = reservar_execucao()
                try:
                    with self.assertRaises(RuntimeError) as falha:
                        verificar_ollama(execucao, 'modelo')
                finally:
                    pipeline.finalizar_execucao(execucao)
                self.assertEqual(r.motivo_da_falha(falha.exception), r.IA)
        limite = ErroProvedor('limite_dia', 'Gemini')
        self.assertEqual(r.motivo_da_falha(limite), r.IA)
        try:
            raise ErroEsperado('com os blocos guardados', 'ia') from limite
        except ErroEsperado as erro:
            self.assertEqual(r.motivo_da_falha(erro), r.IA)

    def test_disco_vale_mesmo_dentro_de_outra_falha(self):
        cheio = OSError(errno.ENOSPC, 'cheio')
        try:
            raise ErroEsperado('o YouTube falhou', 'fonte') from cheio
        except ErroEsperado as erro:
            self.assertEqual(r.motivo_da_falha(erro), r.DISCO)
        self.assertEqual(r.motivo_da_falha(ErroFFmpeg('render', 'No space left on device')), r.DISCO)
        Uso = namedtuple('Uso', 'total used free')
        with patch('core.disco.shutil.disk_usage', return_value=Uso(10, 9, 1)), self.assertRaises(ErroEsperado) as pouco:
            disco.conferir_espaco('C:/dados')
        self.assertEqual(r.motivo_da_falha(pouco.exception), r.DISCO)

    def test_conexao_travada_link_vencido_e_defeito_desconhecido(self):
        self.assertEqual(r.motivo_da_falha(ConexaoTravada('parou')), r.REDE)
        self.assertEqual(r.motivo_da_falha(ErroFFmpeg('trecho', 'Server returned 403 Forbidden')), r.REDE)
        self.assertEqual(r.motivo_da_falha(ErroFFmpeg('render', 'Invalid argument')), r.OUTRO)
        self.assertEqual(r.motivo_da_falha(KeyError('bug')), r.OUTRO)

    def test_a_frase_e_o_tipo_do_erro_nao_mudam(self):
        with self.assertRaises(FileNotFoundError) as falta:
            pipeline.arquivo_local('Z:/nao-existe.mp4')
        self.assertIn('nao-existe.mp4', str(falta.exception))
        self.assertEqual(r.motivo_da_falha(falta.exception), r.VIDEO)


class ExecucaoTests(unittest.TestCase):
    def rodar(self, cortes=2, falhar_no=None, cancelar_no=None, erro=None, **opcoes):
        """Roda o pipeline com a preparação e a renderização simuladas; devolve o resultado e as configs usadas."""
        configs = []
        self.origens = []

        def renderizar(idx, corte, *, config_estudio, video_origem, **_):
            configs.append(config_estudio)
            self.origens.append(Path(video_origem).name)
            if cancelar_no == idx:
                solicitar_cancelamento()
                raise pipeline.PipelineCancelado()
            if falhar_no == idx:
                raise ErroFFmpeg('render', 'Invalid argument')
            return f'/videos/corte_{idx + 1}.mp4'

        with ExitStack() as stack, tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            origem = raiz / 'video.mp4'
            origem.write_bytes(b'x')
            for nome, valor in (('PASTA_TEMP', str(raiz)), ('PASTA_DESTINO', str(raiz)), ('REPORT_DIR', raiz / 'relatorios')):
                stack.enter_context(patch.object(pipeline, nome, valor))
            stack.enter_context(patch.object(review, 'ROOT', raiz / 'cache_revisao'))
            stack.enter_context(patch.object(pipeline, 'verificar_ollama', side_effect=erro))
            stack.enter_context(patch.object(pipeline, 'tem_audio', return_value=True))
            stack.enter_context(patch.object(pipeline, 'obter_dimensoes_video', return_value=(1920, 1080)))
            self.salvo = stack.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={'salvo': True}))
            stack.enter_context(patch.object(pipeline, 'preparar_cortes_contextuais', return_value=[{} for _ in range(cortes)]))
            stack.enter_context(patch.object(pipeline, '_renderizar_corte', side_effect=renderizar))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            return pipeline.executar_pipeline_background(str(origem), 3, **opcoes), configs

    def test_concluido_traz_os_cortes(self):
        resultado, configs = self.rodar()
        self.assertEqual(resultado, r.Resultado(r.CONCLUIDO, ['corte_1.mp4', 'corte_2.mp4']))
        self.assertEqual(configs, [{'salvo': True}] * 2)
        self.assertEqual(self.origens, ['video.mp4'] * 2)   # cada corte sabe de que vídeo veio

    def test_nenhum_momento_bom_e_concluido_sem_cortes(self):
        resultado, _ = self.rodar(cortes=0)
        self.assertEqual((resultado.situacao, resultado.cortes, resultado.motivo), (r.CONCLUIDO, [], r.SEM_CORTES))
        self.assertTrue(resultado.mensagem)
        # Na tela, nada muda: continua a frase de sempre.
        self.assertIn(resultado.mensagem, estado_pipeline['status'])

    def test_falha_no_meio_guarda_os_que_ficaram_prontos(self):
        resultado, _ = self.rodar(falhar_no=1)
        self.assertEqual((resultado.situacao, resultado.cortes, resultado.motivo), (r.FALHOU, ['corte_1.mp4'], r.PARCIAL))

    def test_falha_antes_de_comecar(self):
        resultado, configs = self.rodar(erro=ErroProvedor('limite_dia', 'Gemini'))
        self.assertEqual((resultado.situacao, resultado.motivo, configs), (r.FALHOU, r.IA, []))

    def test_cancelado_nao_e_falha(self):
        resultado, _ = self.rodar(cancelar_no=1)
        self.assertEqual(resultado, r.Resultado(r.CANCELADO, ['corte_1.mp4']))

    def test_cada_video_sai_com_o_seu_enquadramento(self):
        a = {**estudio.padrao(), 'crop_webcam': {'x': 0, 'y': 0, 'w': 20, 'h': 20}}
        b = {**estudio.padrao(), 'crop_webcam': {'x': 70, 'y': 70, 'w': 30, 'h': 30}}
        for esperado in (a, b):
            _, configs = self.rodar(cortes=1, enquadramento=esperado)
            self.assertEqual(configs[0]['crop_webcam'], esperado['crop_webcam'])
            self.salvo.assert_not_called()

    def test_enquadramento_que_nao_serve_falha_em_vez_de_usar_outro(self):
        resultado, configs = self.rodar(enquadramento={'crop_webcam': 'quebrado'})
        self.assertEqual((resultado.situacao, configs), (r.FALHOU, []))
        self.salvo.assert_not_called()


if __name__ == '__main__':
    unittest.main()
