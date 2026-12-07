"""Falhas de desenho da interface chegam ao errors.log (categoria interface)."""
import logging
import unittest

from fastapi.testclient import TestClient

from main import app


class Coletor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.registros = []

    def emit(self, registro_log):
        self.registros.append(registro_log)


class ErroDaTelaTests(unittest.TestCase):
    def setUp(self):
        self.coletor = Coletor()
        logging.getLogger('clippro').addHandler(self.coletor)
        self.addCleanup(logging.getLogger('clippro').removeHandler, self.coletor)
        self.client = TestClient(app, base_url='http://127.0.0.1', headers={'Origin': 'http://127.0.0.1'})

    def test_registra_onde_a_mensagem_e_a_pilha(self):
        resposta = self.client.post('/api/interface/erro', json={
            'mensagem': 'Cannot read properties of undefined', 'onde': 'revisao', 'pilha': 'at ReviewTab'})
        self.assertEqual(resposta.status_code, 200)
        [registro] = self.coletor.registros
        self.assertEqual(registro.name, 'clippro.interface')
        self.assertEqual(registro.levelno, logging.ERROR)
        self.assertIn('Tela com erro (revisao): Cannot read properties of undefined', registro.getMessage())
        self.assertIn('at ReviewTab', registro.getMessage())

    def test_tamanhos_limitados_e_site_de_fora_recusado(self):
        self.assertEqual(self.client.post('/api/interface/erro', json={'mensagem': 'x' * 1001}).status_code, 422)
        self.assertEqual(self.client.post('/api/interface/erro', json={'mensagem': 'x'},
                                          headers={'Origin': 'https://site-qualquer.example'}).status_code, 403)
        self.assertEqual(self.coletor.registros, [])


if __name__ == '__main__':
    unittest.main()
