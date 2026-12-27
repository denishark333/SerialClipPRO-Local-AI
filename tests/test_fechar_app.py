"""Fechar o app: a prévia do estúdio e a cópia do player param junto; só o que a pessoa perderia segura a janela."""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

import uvicorn
from fastapi import FastAPI

import desktop
from api import routes, video_local
from core import execution, pipeline, registro
from core.local_server import LocalServer

#: No lugar do FFmpeg: um programa de verdade que ficaria um minuto rodando.
DEMORADO = [sys.executable, '-c', 'import time; time.sleep(60)']


class Processos:
    """Guarda os processos que o app abriu, para conferir que nenhum ficou para trás."""

    def __init__(self):
        self.abertos = []

    def __call__(self, *args, **kwargs):
        processo = POPEN(*args, **kwargs)
        self.abertos.append(processo)
        return processo

    def esperar(self, prazo=10):
        limite = time.monotonic() + prazo
        while not self.abertos and time.monotonic() < limite:
            time.sleep(.02)
        return self.abertos

    def vivos(self):
        return [p.args for p in self.abertos if p.poll() is None]


POPEN = subprocess.Popen


class FecharTests(unittest.TestCase):
    def setUp(self):
        self.pilha = ExitStack()
        self.addCleanup(self.pilha.close)
        self.temp = Path(self.pilha.enter_context(tempfile.TemporaryDirectory()))
        self.video = self.temp / 'live.mp4'
        self.video.write_bytes(b'x')
        self.processos = Processos()
        # O taskkill do encerramento também passa por aqui: só os demorados contam como trabalho do app.
        self.pilha.enter_context(patch.object(execution.subprocess, 'Popen', side_effect=self.processos))
        self.pilha.enter_context(patch.object(pipeline, 'PASTA_TEMP', str(self.temp)))
        self.pilha.enter_context(patch('core.config.PASTA_TEMP', str(self.temp)))
        self.pilha.enter_context(patch.object(routes, 'PASTA_TEMP', str(self.temp)))
        self.pilha.enter_context(patch.object(pipeline, 'medir_duracao', return_value=None))
        self.pilha.enter_context(patch.object(pipeline.cores, 'filtro_do_arquivo', return_value='null'))
        original = execution.executar_comando
        self.pilha.enter_context(patch.object(
            pipeline, 'executar_comando', side_effect=lambda comando, **opcoes: original(DEMORADO, **opcoes)))
        self.avisos = self.pilha.enter_context(patch.object(registro, 'aviso'))
        self.addCleanup(lambda: [p.kill() for p in self.processos.abertos if p.poll() is None])

    def test_a_previa_para_e_nao_deixa_sobras(self):
        resultado = []
        tarefa = threading.Thread(target=lambda: resultado.append(pipeline.gerar_preview_estudio(str(self.video), 'preview.mp4')))
        tarefa.start()
        self.assertTrue(self.processos.esperar())
        execution.encerrar_dispensaveis()
        tarefa.join(8)
        self.assertFalse(tarefa.is_alive())
        self.assertEqual((resultado, self.processos.vivos()), ([False], []))
        self.assertEqual([p.name for p in self.temp.iterdir()], ['live.mp4'])
        # Fechar o app não é defeito: nada vai para o registro de erros.
        self.avisos.assert_not_called()

    def test_a_copia_do_player_para_e_nao_deixa_sobras(self):
        video_local._copias.clear()
        self.addCleanup(video_local._copias.clear)
        with patch.object(video_local, 'comando_da_copia', return_value=DEMORADO), \
                patch('core.audio.medir_duracao', return_value=60), \
                patch.object(pipeline, 'obter_dimensoes_video', return_value=(1920, 1080)):
            tarefa = video_local._copias[str(self.video)] = {'estado': 'gerando', 'progresso': 0}
            threading.Thread(target=video_local._gerar_copia, args=(str(self.video), tarefa), daemon=True).start()
            self.assertTrue(self.processos.esperar())
            execution.encerrar_dispensaveis()
            self.assertTrue(execution.esperar_dispensaveis(8))
        self.assertEqual(self.processos.vivos(), [])
        self.assertEqual([p.name for p in self.temp.iterdir()], ['live.mp4'])
        self.avisos.assert_not_called()

    def test_fechar_com_a_previa_no_meio_termina_em_segundos(self):
        app = FastAPI()
        app.include_router(routes.router, prefix='/api')
        with socket.socket() as porta:
            porta.bind(('127.0.0.1', 0))
            porta.listen(16)
            numero = porta.getsockname()[1]
            servidor = LocalServer(uvicorn.Config(app, host='127.0.0.1', port=numero, log_level='error', log_config=None))
            rodando = threading.Thread(target=servidor.run, kwargs={'sockets': [porta]}, daemon=True)
            rodando.start()
            limite = time.monotonic() + 10
            while not servidor.started and time.monotonic() < limite:
                time.sleep(.02)
            pedido = Request(f'http://127.0.0.1:{numero}/api/gerar-preview', method='POST',
                             data=('{"entrada": "%s"}' % str(self.video).replace(os.sep, '/')).encode(),
                             headers={'Content-Type': 'application/json'})
            threading.Thread(target=lambda: urlopen(pedido, timeout=30).read(), daemon=True).start()
            self.assertTrue(self.processos.esperar())
            self.assertTrue(routes.previews_ativos)
            # O X da janela: a prévia não segura mais, e o servidor encerra o FFmpeg dela antes de esperar as tarefas.
            self.assertTrue(desktop.pode_fechar())
            inicio = time.monotonic()
            servidor.should_exit = True
            rodando.join(12)
            self.assertFalse(rodando.is_alive())
        self.assertLess(time.monotonic() - inicio, 10)
        self.assertEqual((self.processos.vivos(), routes.previews_ativos), ([], set()))

    def test_o_que_a_pessoa_perderia_continua_segurando(self):
        self.assertTrue(desktop.pode_fechar())
        execucao = execution.reservar_execucao()
        try:
            self.assertFalse(desktop.pode_fechar())
        finally:
            execution.finalizar_execucao(execucao)
        execution.reservar_manutencao()   # uma revisão sendo aplicada
        try:
            self.assertFalse(desktop.pode_fechar())
        finally:
            execution.liberar_manutencao()


if __name__ == '__main__':
    unittest.main()
