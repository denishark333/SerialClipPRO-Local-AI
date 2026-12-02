"""Vídeos servidos ao player: sem cópia no cache do WebView e sem prender o arquivo com o player pausado."""
import os
import socket
import threading
import time
import unittest
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from core.config import PASTA_DESTINO, PASTA_EXPORTADOS, PASTA_TEMP
from core.local_server import LocalServer
from main import app

PASTAS = {'videos': PASTA_DESTINO, 'temp_clip_cache': PASTA_TEMP, 'exportados': PASTA_EXPORTADOS}


class MidiaTests(unittest.TestCase):
    def setUp(self):
        self.arquivos = []
        for rota, pasta in PASTAS.items():
            Path(pasta).mkdir(parents=True, exist_ok=True)
            arquivo = Path(pasta) / f'teste_midia_{rota}.mp4'
            arquivo.write_bytes(os.urandom(64 * 1024))
            self.arquivos.append(arquivo)
            self.addCleanup(arquivo.unlink, missing_ok=True)

    def test_as_tres_rotas_de_video_nao_vao_para_o_cache_do_webview(self):
        cliente = TestClient(app, base_url='http://127.0.0.1')
        for rota in PASTAS:
            with self.subTest(rota=rota):
                resposta = cliente.get(f'/{rota}/teste_midia_{rota}.mp4', headers={'Range': 'bytes=0-1023'})
                self.assertEqual(resposta.status_code, 206)
                self.assertEqual(resposta.headers['cache-control'], 'no-store')

    @unittest.skipUnless(os.name == 'nt', 'A trava de arquivo aberto é do Windows')
    def test_player_pausado_nao_impede_apagar_o_preview_nem_o_exportado(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            sock.listen(8)
            porta = sock.getsockname()[1]
            servidor = LocalServer(uvicorn.Config(app, host='127.0.0.1', port=porta, log_level='warning', log_config=None))
            thread = threading.Thread(target=servidor.run, kwargs={'sockets': [sock]}, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 10)
            self.addCleanup(setattr, servidor, 'should_exit', True)
            while not servidor.started:
                time.sleep(.05)
            for rota in ('temp_clip_cache', 'exportados'):
                with self.subTest(rota=rota):
                    arquivo = Path(PASTAS[rota]) / f'teste_midia_{rota}.mp4'
                    arquivo.write_bytes(os.urandom(8 * 1024 * 1024))
                    # Player pausado: pediu o vídeo, leu o começo e parou de ler, com a conexão aberta.
                    player = socket.create_connection(('127.0.0.1', porta))
                    player.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                    player.sendall(f'GET /{rota}/{arquivo.name} HTTP/1.1\r\nHost: 127.0.0.1\r\n'
                                   f'Range: bytes=0-\r\n\r\n'.encode())
                    player.recv(4096)
                    time.sleep(.3)
                    try:
                        arquivo.unlink()  # com o servidor padrão: PermissionError (arquivo em uso)
                    finally:
                        player.close()
                    self.assertFalse(arquivo.exists())


if __name__ == '__main__':
    unittest.main()
