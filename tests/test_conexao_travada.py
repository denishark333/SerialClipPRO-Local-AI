"""Etapas que leem a fonte pela rede: uma queda da CDN encerra com frase clara, em vez de travar para sempre."""
import http.server
import io
import logging
import shutil
import struct
import sys
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core import audio, execution
from core.execution import ConexaoTravada, Execucao, SemAvanco, executar_vigiado


class Coletor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.linhas = []

    def emit(self, registro):
        self.linhas.append((registro.name, registro.getMessage()))


class ExecutarVigiadoTests(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.avisos = Coletor()
        logging.getLogger('clippro').addHandler(self.avisos)
        self.addCleanup(logging.getLogger('clippro').removeHandler, self.avisos)
        espera = patch.object(execution, 'ESPERA_NOVA_TENTATIVA_REDE', 0)
        espera.start()
        self.addCleanup(espera.stop)

    def vigiado(self, **opcoes):
        return executar_vigiado(['ffmpeg', '-i', 'fonte', 'saida.wav'], execucao=Execucao(),
                                arquivo_progresso=self.pasta / 'progresso.txt', rotulo='[Teste]',
                                etapa='rede.etapa_amostra', **opcoes)

    def test_progresso_entra_logo_depois_do_ffmpeg_e_a_saida_fica_no_fim(self):
        with patch.object(execution, 'executar_comando',
                          return_value=subprocess.CompletedProcess([], 0)) as comando:
            self.vigiado()
        cmd = comando.call_args.args[0]
        self.assertEqual(cmd[:4], ['ffmpeg', '-nostats', '-progress', str(self.pasta / 'progresso.txt')])
        self.assertEqual(cmd[-1], 'saida.wav')
        self.assertIsNotNone(comando.call_args.kwargs['monitor'])

    def test_travou_uma_vez_tenta_de_novo_e_segue(self):
        resultado = subprocess.CompletedProcess([], 0)
        with patch.object(execution, 'executar_comando', side_effect=[SemAvanco('parado'), resultado]) as comando:
            self.assertIs(self.vigiado(), resultado)
        self.assertEqual(comando.call_count, 2)
        self.assertEqual([nome for nome, _ in self.avisos.linhas], ['clippro.fonte'])
        self.assertIn('tentativa 1/2', self.avisos.linhas[0][1])

    def test_travou_em_todas_encerra_com_frase_clara(self):
        with patch.object(execution, 'executar_comando', side_effect=SemAvanco('parado')) as comando, \
                patch('core.textos.interface.idioma', return_value='pt-BR'):
            with self.assertRaises(ConexaoTravada) as erro:
                self.vigiado()
        self.assertEqual(comando.call_count, execution.TENTATIVAS_REDE)
        self.assertIn('a transcrição das amostras', str(erro.exception))
        self.assertIn('90 s sem dados', str(erro.exception))
        self.assertEqual(len(self.avisos.linhas), execution.TENTATIVAS_REDE)

    def test_cancelamento_nao_vira_nova_tentativa(self):
        execucao = Execucao()

        def cancelar_e_travar(*_args, **_kwargs):
            execucao.cancelamento.set()
            raise SemAvanco('parado')
        with patch.object(execution, 'executar_comando', side_effect=cancelar_e_travar) as comando:
            with self.assertRaises(execution.PipelineCancelado):
                executar_vigiado(['ffmpeg', 'x'], execucao=execucao, arquivo_progresso=self.pasta / 'p.txt',
                                 rotulo='[Teste]', etapa='rede.etapa_amostra')
        self.assertEqual(comando.call_count, 1)

    def test_monitor_extra_roda_junto_com_o_vigia(self):
        chamadas = []

        def executar(cmd, monitor=None, **kwargs):
            monitor(1)
            return subprocess.CompletedProcess(cmd, 0)
        with patch.object(execution, 'executar_comando', side_effect=executar):
            self.vigiado(monitor_extra=chamadas.append)
        self.assertEqual(chamadas, [1])


class ArvoreDeProcessosTests(unittest.TestCase):
    """O FFmpeg do Chocolatey é um atalho que abre o FFmpeg verdadeiro como filho: parar só o atalho deixava
    o filho segurando a saída, e o vigia e o cancelamento esperavam até ele terminar sozinho."""

    # Atalho: abre um filho que herda a saída e fica 30 s parado, e espera por ele.
    ATALHO = [sys.executable, '-c', 'import subprocess, sys; subprocess.run([sys.executable, "-c", '
                                    '"import time; print(1, flush=True); time.sleep(30)"])']

    def test_vigia_encerra_o_filho_do_atalho(self):
        def vigia(_decorrido):
            raise SemAvanco('parado')
        inicio = time.monotonic()
        with self.assertRaises(SemAvanco):
            execution.executar_comando(self.ATALHO, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       monitor=vigia, intervalo_monitor=.5)
        self.assertLess(time.monotonic() - inicio, 8)

    def test_cancelar_encerra_o_filho_do_atalho(self):
        execucao = Execucao()
        threading.Timer(.5, execucao.cancelamento.set).start()
        inicio = time.monotonic()
        with self.assertRaises(execution.PipelineCancelado):
            execution.executar_comando(self.ATALHO, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertLess(time.monotonic() - inicio, 8)


def wav_cabecalho(segundos_declarados, taxa=16000):
    dados = segundos_declarados * taxa * 2
    return (b'RIFF' + struct.pack('<I', 36 + dados) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, taxa, taxa * 2, 2, 16)
            + b'data' + struct.pack('<I', dados))


class FonteQueTrava:
    """Servidor local que entrega 2 s de áudio de uma fonte de 10 min e depois para de responder,
    como uma CDN que cai no meio (a conexão fica aberta, sem dados e sem erro)."""

    def __init__(self):
        self.liberar = threading.Event()
        liberar = self.liberar

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                corpo = wav_cabecalho(600)
                self.send_response(200)
                self.send_header('Content-Type', 'audio/wav')
                self.send_header('Content-Length', str(len(corpo) + 600 * 16000 * 2))
                self.end_headers()
                try:
                    self.wfile.write(corpo + b'\0\0' * 16000 * 2)
                    self.wfile.flush()
                    liberar.wait(60)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        self.servidor = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.servidor.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.servidor.server_address[1]}/audio.wav'
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def fechar(self):
        self.liberar.set()
        self.servidor.shutdown()
        self.servidor.server_close()


@unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class QuedaDeRedeRealTests(unittest.TestCase):
    """FFmpeg de verdade lendo uma fonte que trava: sem o vigia, estes testes não terminariam."""

    def setUp(self):
        self.fonte = FonteQueTrava()
        self.addCleanup(self.fonte.fechar)
        self.pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.pasta, True)
        for nome, valor in (('LIMITE_SEM_AVANCO_REDE', 2), ('INTERVALO_MONITOR_REDE', .5),
                            ('ESPERA_NOVA_TENTATIVA_REDE', 0)):
            alteracao = patch.object(execution, nome, valor)
            alteracao.start()
            self.addCleanup(alteracao.stop)
        idioma = patch('core.textos.interface.idioma', return_value='pt-BR')
        idioma.start()
        self.addCleanup(idioma.stop)

    def test_amostra_que_trava_encerra_o_ffmpeg_e_explica(self):
        with self.assertRaises(ConexaoTravada) as erro:
            executar_vigiado(['ffmpeg', '-y', '-i', self.fonte.url, '-t', '60', '-vn', '-ac', '1', '-ar', '16000',
                              '-c:a', 'pcm_s16le', str(self.pasta / 'amostra.wav')],
                             execucao=Execucao(), arquivo_progresso=self.pasta / 'p.txt', rotulo='[Teste]',
                             etapa='rede.etapa_amostra', stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIn('a transcrição das amostras', str(erro.exception))

    def test_varredura_de_audio_que_trava_encerra_e_explica(self):
        with patch('sys.stdout', io.StringIO()), self.assertRaises(ConexaoTravada) as erro:
            audio.detectar_segmentos_narrativos(self.fonte.url, execucao=Execucao(), ignorar_inicio_segundos=0,
                                                retornar_detalhes=True, duracao=600, ao_progresso=lambda *a: None)
        self.assertIn('a análise do áudio', str(erro.exception))


if __name__ == '__main__':
    unittest.main()
