"""Falha do preview chega ao estúdio, em vez de deixá-lo esperando três minutos."""
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import routes

KICK = 'https://kick.com/canal/videos/00000000-0000-7000-8000-000000000001'


class PreviewErroTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        for nome, valor in (('PASTA_TEMP', pasta.name), ('previews_ativos', set()), ('previews_erros', {})):
            patcher = patch.object(routes, nome, valor)
            patcher.start()
            self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router, prefix='/api')
        self.client = TestClient(app)

    def frame(self):
        return self.client.get('/api/studio/frame-base', params={'entrada': KICK}).json()

    def test_falha_vira_mensagem_e_novo_pedido_limpa_o_erro(self):
        def falhar(entrada, nome, ao_falhar=None):
            ao_falhar('A Kick recusou a consulta ao VOD.')
            return False
        with patch.object(routes, 'gerar_preview_estudio', side_effect=falhar):
            self.assertEqual(self.client.post('/api/gerar-preview', json={'entrada': KICK}).status_code, 200)
        resposta = self.frame()
        self.assertEqual(resposta['tipo'], 'erro')
        self.assertIn('Kick recusou', resposta['mensagem'])
        # Pedir de novo (por exemplo, depois de corrigir o problema) volta a esperar o preview.
        with patch.object(routes.BackgroundTasks, 'add_task'):
            self.client.post('/api/gerar-preview', json={'entrada': KICK})
        self.assertEqual(self.frame()['tipo'], 'processando')

    def test_processando_enquanto_gera_e_estatico_quando_nada_gera(self):
        # Enquanto o preview está sendo gerado, o estúdio espera sem limite: uma VOD longa passa de 3 min.
        with patch.object(routes.BackgroundTasks, 'add_task'):
            self.client.post('/api/gerar-preview', json={'entrada': KICK})
        self.assertEqual(self.frame()['tipo'], 'processando')
        # Terminou sem arquivo e sem motivo registrado (o servidor reiniciou, por exemplo): volta a ser
        # estático, e o estúdio usa a espera limitada.
        routes.previews_ativos.clear()
        self.assertEqual(self.frame()['tipo'], 'estatico')


if __name__ == '__main__':
    unittest.main()
