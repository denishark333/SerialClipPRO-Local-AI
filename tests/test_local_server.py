import asyncio
import os
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import AsyncMock, patch
from urllib.request import urlopen

import uvicorn
from fastapi import FastAPI

from core.local_server import LocalServer


class LocalServerTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Sinal de console do Windows')
    def test_conexoes_resetadas_seguidas_de_sinal_de_console(self):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        script = '''
import logging
import sys
# A mensagem de encerramento sai pelo registro do app (INFO), como no desktop e no main.
logging.basicConfig(level=logging.INFO)
from fastapi import FastAPI
from starlette.responses import StreamingResponse
import asyncio
import uvicorn
from core.local_server import LocalServer
app = FastAPI()
@app.get('/')
def status():
    return {'ok': True}
@app.get('/video')
async def video():
    async def chunks():
        for _ in range(1000):
            yield b'x' * 65536
            await asyncio.sleep(.01)
    return StreamingResponse(chunks())
LocalServer(uvicorn.Config(app, host='127.0.0.1', port=int(sys.argv[1]), log_level='error')).run()
'''
        with tempfile.TemporaryFile(mode='w+b') as log:
            process = subprocess.Popen([sys.executable, '-c', script, str(port)],
                                       creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                                       stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 10
                while True:
                    try:
                        with urlopen(f'http://127.0.0.1:{port}/', timeout=.5):
                            break
                    except OSError:
                        if time.monotonic() >= deadline or process.poll() is not None:
                            self.fail('Servidor de teste não iniciou')
                        time.sleep(.05)
                for _ in range(20):
                    with socket.create_connection(('127.0.0.1', port), timeout=2) as client:
                        client.sendall(b'GET /video HTTP/1.1\r\nHost: localhost\r\n\r\n')
                        client.recv(1024)
                        client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('HH', 1, 0))
                with urlopen(f'http://127.0.0.1:{port}/', timeout=2) as response:
                    self.assertEqual(response.status, 200)
                process.send_signal(signal.CTRL_BREAK_EVENT)
                process.wait(timeout=10)
                log.seek(0)
                output = log.read().decode('utf-8', errors='replace')
                self.assertIn('Encerrando ClipPRO', output)
                self.assertNotIn('_ProactorBasePipeTransport', output)
                with socket.socket() as reopened:
                    reopened.bind(('127.0.0.1', port))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)

    def test_cancelamento_antes_de_aguardar_tarefas(self):
        events = []

        async def shutdown(sockets=None):
            events.append('aguardar')

        with patch('core.local_server.solicitar_cancelamento', side_effect=lambda: events.append('cancelar')):
            with patch.object(uvicorn.Server, 'shutdown', new=AsyncMock(side_effect=shutdown)):
                asyncio.run(LocalServer(uvicorn.Config(FastAPI())).shutdown())
        self.assertEqual(events, ['cancelar', 'aguardar'])

    def test_encerrar_e_reabrir_mesma_porta(self):
        app = FastAPI()

        @app.get('/')
        def status():
            return {'ok': True}

        port = 0
        for _ in range(3):
            with socket.socket() as sock:
                if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                sock.bind(('127.0.0.1', port))
                port = sock.getsockname()[1]
                server = LocalServer(uvicorn.Config(app, log_level='error'))
                thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
                thread.start()
                try:
                    deadline = time.monotonic() + 10
                    while not server.started and thread.is_alive() and time.monotonic() < deadline:
                        time.sleep(.02)
                    self.assertTrue(server.started)
                    with urlopen(f'http://127.0.0.1:{port}', timeout=3) as response:
                        self.assertEqual(response.status, 200)
                finally:
                    server.should_exit = True
                    thread.join(timeout=10)
                self.assertFalse(thread.is_alive())

    def test_porta_ocupada_nao_abre_navegador(self):
        import main
        with patch('main.socket.socket') as factory, patch('main.webbrowser.open') as browser:
            factory.return_value.__enter__.return_value.bind.side_effect = OSError('ocupada')
            with self.assertRaisesRegex(SystemExit, 'porta 8765'):
                main.run()
            browser.assert_not_called()


if __name__ == '__main__':
    unittest.main()
