"""O Ollama abre e fecha junto com o app. Nenhum teste abre, fecha ou consulta o Ollama deste PC."""
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.ia import router
from core import ia, motor_local

PROPRIO = 4321
BANDEJA = (77, motor_local.CLASSE_DA_BANDEJA, False)


class ProcessoFalso:
    def __init__(self, sai_quando_pedem=True):
        self.pid, self.codigo, self.sai_quando_pedem = PROPRIO, None, sai_quando_pedem

    def poll(self):
        return self.codigo

    def wait(self, timeout):
        if self.codigo is None:
            raise subprocess.TimeoutExpired('ollama', timeout)
        return self.codigo


class MotorLocalTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.programa = Path(pasta.name) / motor_local.APLICATIVO
        self.programa.write_bytes(b'x')
        self.processo = ProcessoFalso()
        self.no_ar = False
        self.processos, self.janelas, self.conectados = [(PROPRIO, 1, motor_local.APLICATIVO)], [BANDEJA], set()
        self.usuario = MagicMock()
        self.usuario.PostMessageW.side_effect = self.pedido_de_fechar

        def executar(caminho):
            self.no_ar = True
            return self.processo
        self.executar = MagicMock(side_effect=executar)
        self.encerrar = MagicMock(side_effect=lambda processo: setattr(processo, 'codigo', 1))
        for alvo, nome, valor in (
                (ia, 'CONFIG_PATH', Path(pasta.name) / 'config_ia.json'),
                (motor_local, '_vinculado', True), (motor_local, '_abrindo', False), (motor_local, '_encerrando', False),
                (motor_local, '_processo', None), (motor_local, 'ESPERA_FECHAR', .05), (motor_local, 'ESPERA_ABRIR', 1),
                (motor_local, 'localizar', lambda: self.programa), (motor_local, '_responde', lambda: self.no_ar),
                (motor_local, '_processos', lambda: self.processos), (motor_local, '_janelas', lambda pid: self.janelas),
                (motor_local, '_conectados', lambda: self.conectados), (motor_local, '_executar', self.executar),
                (motor_local, 'encerrar_arvore', self.encerrar),
                (motor_local.ctypes, 'windll', MagicMock(user32=self.usuario))):
            troca = patch.object(alvo, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def pedido_de_fechar(self, *_):
        if self.processo.sai_quando_pedem:
            self.processo.codigo, self.processos = 0, []

    def abrir(self):
        motor_local.iniciar()
        for tarefa in threading.enumerate():
            if tarefa.name == 'abrir-ollama':
                tarefa.join(5)
        self.assertFalse(motor_local.abrindo())

    def test_abre_e_fecha_pedindo_sem_forcar(self):
        self.abrir()
        self.executar.assert_called_once_with(self.programa)
        motor_local.fechar()
        self.usuario.PostMessageW.assert_called_once()
        self.assertEqual(self.usuario.PostMessageW.call_args.args[1], motor_local.WM_CLOSE)
        self.encerrar.assert_not_called()

    def test_ollama_ja_aberto_nao_e_aberto_nem_fechado(self):
        self.no_ar = True
        self.abrir()
        motor_local.fechar()
        self.executar.assert_not_called()
        self.usuario.PostMessageW.assert_not_called()

    def test_nao_abre_sem_precisar(self):
        casos = {'outra IA': ia.ConfigIA(provedor='gemini'), 'opção desligada': ia.ConfigIA(abrir_ollama=False)}
        for caso, config in casos.items():
            with self.subTest(caso):
                ia.salvar(config)
                self.abrir()
                self.executar.assert_not_called()
        ia.salvar(ia.ConfigIA())
        with patch.object(motor_local, '_vinculado', False):  # servidor de desenvolvimento
            self.abrir()
        self.processos = [(9, 1, motor_local.ATUALIZADOR)]  # o Ollama está se atualizando
        self.abrir()
        self.executar.assert_not_called()

    def test_pessoa_fechou_ou_reabriu_o_ollama(self):
        self.abrir()
        self.processo.codigo = 0
        motor_local.fechar()
        self.usuario.PostMessageW.assert_not_called()
        self.encerrar.assert_not_called()

    def test_em_uso_continua_aberto(self):
        casos = {'janela aberta': {'janelas': [BANDEJA, (78, 'webview', True)]},
                 'terminal': {'processos': [(PROPRIO, 1, motor_local.APLICATIVO), (50, PROPRIO, motor_local.MOTOR),
                                            (60, 7, motor_local.MOTOR)]},
                 'outro programa': {'conectados': {999}}}
        for caso, mudanca in casos.items():
            with self.subTest(caso), patch.multiple(motor_local, _encerrando=False, _processo=self.processo):
                antes = self.janelas, self.processos, self.conectados
                for nome, valor in mudanca.items():
                    setattr(self, nome, valor)
                motor_local.fechar()
                self.usuario.PostMessageW.assert_not_called()
                self.encerrar.assert_not_called()
                self.janelas, self.processos, self.conectados = antes

    def test_o_proprio_app_e_os_filhos_do_ollama_nao_contam_como_uso(self):
        self.processos = [(PROPRIO, 1, motor_local.APLICATIVO), (50, PROPRIO, motor_local.MOTOR), (51, 50, motor_local.MOTOR)]
        self.conectados = {PROPRIO, 50, 51, motor_local.os.getpid()}
        self.assertIsNone(motor_local._em_uso(PROPRIO))

    def test_travado_e_encerrado_a_forca_com_o_que_sobrou(self):
        self.processo.sai_quando_pedem = False
        self.abrir()
        self.processos = [(50, PROPRIO, motor_local.MOTOR)]
        with patch.object(motor_local.subprocess, 'run') as comando:
            motor_local.fechar()
        self.encerrar.assert_called_once_with(self.processo)
        self.assertEqual(comando.call_args.args[0], ['taskkill', '/PID', '50', '/T', '/F'])

    def test_opcao_desligada_com_o_app_aberto_deixa_o_ollama_aberto(self):
        self.abrir()
        ia.salvar(ia.ConfigIA(abrir_ollama=False))
        motor_local.fechar()
        self.usuario.PostMessageW.assert_not_called()

    def test_erro_do_windows_nao_impede_o_app_de_fechar(self):
        self.abrir()
        with patch.object(motor_local, '_em_uso', side_effect=OSError('negado')), \
                patch.object(motor_local.registro, 'aviso') as aviso:
            motor_local.fechar()
        aviso.assert_called_once()

    def test_fechar_durante_a_abertura_nao_deixa_nada_aberto(self):
        chegou, segue = threading.Event(), threading.Event()

        def demora():
            chegou.set()
            segue.wait(5)
            return False
        with patch.object(motor_local, '_responde', demora):
            motor_local.iniciar()
            self.assertTrue(chegou.wait(5))
            motor_local.fechar()
            segue.set()
            for tarefa in threading.enumerate():
                if tarefa.name == 'abrir-ollama':
                    tarefa.join(5)
        self.executar.assert_not_called()

    def test_opcao_pela_api(self):
        app = FastAPI()
        app.include_router(router, prefix='/api')
        cliente = TestClient(app)
        with patch.object(ia, 'modelos_instalados', return_value=[]), patch.object(ia, 'memoria_gpu_gb', return_value=None):
            self.assertIs(cliente.get('/api/ia').json()['abrir_ollama'], True)
            self.assertIs(cliente.put('/api/ia/ollama', json={'ligado': False}).json()['abrir_ollama'], False)
            self.assertFalse(ia.carregar().abrir_ollama)
            with patch.object(motor_local, '_vinculado', False):
                self.assertIsNone(cliente.get('/api/ia').json()['abrir_ollama'])


class AmbienteTests(unittest.TestCase):
    def test_o_ollama_nao_herda_as_pastas_do_app(self):
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(motor_local, 'DATA_DIR', Path(pasta) / 'dados'), \
                patch.dict(motor_local.os.environ, {'PATH': motor_local.os.pathsep.join(
                    [str(Path(pasta) / 'dados' / 'tools' / 'cuda'), 'C:\\Windows'])}), \
                patch.object(motor_local.subprocess, 'Popen') as abrir:
            motor_local._executar(Path(pasta) / motor_local.APLICATIVO)
        self.assertEqual(abrir.call_args.kwargs['env']['PATH'], 'C:\\Windows')
        self.assertEqual(abrir.call_args.args[0][1:], list(motor_local.ARGUMENTOS))


@unittest.skipUnless(sys.platform == 'win32', 'consulta do Windows')
class WindowsTests(unittest.TestCase):
    def test_lista_os_programas_abertos(self):
        self.assertIn(motor_local.os.getpid(), {pid for pid, _, _ in motor_local._processos()})
        self.assertIsInstance(motor_local._janelas(motor_local.os.getpid()), list)

    def test_acha_quem_esta_conectado(self):
        import socket
        with socket.create_server(('127.0.0.1', 0)) as servidor:
            porta = servidor.getsockname()[1]
            with socket.create_connection(('127.0.0.1', porta)), \
                    patch.object(ia, 'URL_OLLAMA', f'http://127.0.0.1:{porta}'):
                self.assertEqual(motor_local._conectados(), {motor_local.os.getpid()})


if __name__ == '__main__':
    unittest.main()
