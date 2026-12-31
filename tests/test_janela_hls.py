"""VOD com mais de 26,5 horas: o relógio do MPEG-TS volta ao zero e o -ss do FFmpeg não acha o instante."""
import functools
import http.server
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from core import hybrid, janela_hls, pipeline
from core.erros import ErroFFmpeg
from core.execution import Execucao

HORA = 3600
URL = 'https://cdn.exemplo/vod/audio/lista.m3u8?token=x'


def lista(total, extra=''):
    return ('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:10\n#EXT-X-MEDIA-SEQUENCE:7\n' + extra
            + ''.join(f'#EXT-X-PROGRAM-DATE-TIME:2026-01-01T00:00:00Z\n#EXTINF:10.000,\n{n}.ts\n' for n in range(total))
            + '#EXT-X-ENDLIST\n')


class AbrirEmTests(unittest.TestCase):
    def setUp(self):
        janela_hls._baixar.cache_clear()
        self.addCleanup(janela_hls._baixar.cache_clear)
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = pasta.name

    def abrir(self, inicio, fim, *respostas, fonte=URL):
        with patch.object(janela_hls.httpx, 'get', side_effect=list(respostas)) as get, \
                patch.object(janela_hls.time, 'sleep'):
            try:
                return janela_hls.abrir_em(fonte, inicio, fim, self.pasta)
            finally:
                self.pedidos = get.call_count

    def test_vod_comum_arquivo_local_e_mp4_nao_mudam(self):
        for fonte, inicio in ((URL, 5 * HORA), (r'C:\videos\live.mp4', 30 * HORA), ('https://cdn.exemplo/v.mp4', 30 * HORA)):
            self.assertEqual(self.abrir(inicio, inicio + 60, fonte=fonte), ([], fonte, inicio))
            self.assertEqual(self.pedidos, 0)

    def test_so_os_segmentos_do_trecho_com_link_completo(self):
        opcoes, fonte, inicio = self.abrir(108003, 108025, httpx.Response(200, text=lista(16500)))
        linhas = Path(fonte).read_text(encoding='utf-8').splitlines()
        self.assertEqual([linha for linha in linhas if not linha.startswith('#')],
                         [f'https://cdn.exemplo/vod/audio/{n}.ts' for n in range(10799, 10804)])
        self.assertIn('#EXT-X-MEDIA-SEQUENCE:10806', linhas)
        self.assertEqual(inicio, 13)
        self.assertIn('https', opcoes[1])

    def test_cabecalho_e_chave_declarados_la_atras_vao_junto(self):
        extra = '#EXT-X-KEY:METHOD=AES-128,URI="chave.key"\n#EXT-X-MAP:URI="init.mp4"\n'
        _, fonte, _ = self.abrir(108003, 108025, httpx.Response(200, text=lista(16500, extra)))
        texto = Path(fonte).read_text(encoding='utf-8')
        self.assertIn('URI="https://cdn.exemplo/vod/audio/chave.key"', texto)
        self.assertIn('URI="https://cdn.exemplo/vod/audio/init.mp4"', texto)

    def test_live_em_andamento_le_a_lista_de_novo(self):
        self.abrir(100000, 100060, httpx.Response(200, text=lista(10010)))
        _, fonte, _ = self.abrir(108003, 108025, httpx.Response(200, text=lista(16500)))
        self.assertEqual(self.pedidos, 1)
        self.assertIn('10800.ts', Path(fonte).read_text(encoding='utf-8'))

    def test_queda_de_rede_tenta_de_novo_e_recusa_nao(self):
        self.abrir(108003, 108025, httpx.ConnectError('caiu'), httpx.Response(200, text=lista(16500)))
        self.assertEqual(self.pedidos, 2)
        janela_hls._baixar.cache_clear()
        with self.assertRaises(ErroFFmpeg) as recusado:
            self.abrir(108003, 108025, httpx.Response(403))
        self.assertEqual(self.pedidos, 1)
        self.assertIn('403', str(recusado.exception))


class AmostraVaziaTests(unittest.TestCase):
    def test_leitura_sem_audio_nao_fica_no_cache(self):
        plano = [{'inicio': 0, 'fim': 60, 'origem': 'cobertura'}]
        vazia = {'versao': 1, 'duracao': 0., 'segmentos': []}
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(hybrid.transcription, 'CACHE_DIR', Path(pasta)), \
                patch.object(hybrid, 'mapear_audio', return_value={'picos': [], 'duracao': 60}), \
                patch.object(hybrid, 'planejar_janelas', return_value=plano), \
                patch.object(hybrid, 'carregar_modelo'), patch.object(hybrid, 'atualizar_estado'), \
                patch.object(hybrid, '_transcrever_amostra', return_value=vazia) as transcrever:
            for _ in range(2):
                hybrid.transcrever_hibrido('f', pasta, Execucao(), '', 0, 1, lambda d: None, entrada='https://x/v')
            # Cada execução lê de novo (duas vezes: com o detector de fala e, sem achar nada, sem ele).
            self.assertEqual(transcrever.call_count, 4)
            self.assertEqual(list(Path(pasta).rglob('*.json')), [])


@unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class DepoisDaVoltaDoRelogioTests(unittest.TestCase):
    """VOD falso de 45 h servido por HTTP: só existem os segmentos lidos."""

    def test_preview_sai_dos_seis_pontos_com_imagem(self):
        duracao = 45 * HORA
        precisos = {int(duracao * p) // 10 + k for p in pipeline.PONTOS_PREVIEW for k in (-1, 0, 1, 2)} | {0}

        class Silencioso(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        with tempfile.TemporaryDirectory() as pasta:
            base = Path(pasta)
            (base / 'v.m3u8').write_text(lista(duracao // 10), encoding='utf-8')
            for n in precisos:
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=160x90:r=10:d=10',
                                '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '20', '-output_ts_offset', str(n * 10),
                                '-muxdelay', '0', '-f', 'mpegts', str(base / f'{n}.ts')], check=True, timeout=30)
            servidor = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Silencioso, directory=pasta))
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                saida = str(base / 'preview.mp4')
                comando = pipeline._comando_preview_trechos(
                    f'http://127.0.0.1:{servidor.server_port}/v.m3u8', duracao, saida, pasta)
                subprocess.run(comando, check=True, capture_output=True, timeout=60)
            finally:
                servidor.shutdown()
                servidor.server_close()
            medida = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', saida],
                                    check=True, capture_output=True, text=True, timeout=20).stdout
        self.assertAlmostEqual(float(medida), 60, delta=1)


if __name__ == '__main__':
    unittest.main()
