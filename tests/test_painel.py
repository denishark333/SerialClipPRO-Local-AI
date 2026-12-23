"""Os controles compartilhados entre o PC e o celular (core/painel.py)."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.painel import MAXIMO, Painel, videos_citados
from main import app

ARQUIVO = r'C:\videos\live.mp4'


class PainelTests(unittest.TestCase):
    def test_so_uma_mudanca_de_verdade_troca_a_versao(self):
        painel = Painel()
        antes = painel.versao()
        self.assertEqual(painel.mudar({'modo': 'picos', 'foco': ''})['versao'], 1)
        self.assertEqual(painel.mudar({'modo': 'picos'})['versao'], 1)
        self.assertEqual(painel.mudar({'modo': 'hibrido'})['valores'], {'modo': 'hibrido', 'foco': ''})
        self.assertNotEqual(painel.versao(), antes)
        self.assertNotEqual(Painel().versao().split(':')[0], painel.versao().split(':')[0])

    def test_recusa_chave_desconhecida_do_servidor_ou_valor_enorme(self):
        painel = Painel()
        for mudancas in ({'outra': 1}, {'estudio_salvo': {}}, {'foco': 'x' * MAXIMO}):
            with self.subTest(chave=next(iter(mudancas))), self.assertRaises(ValueError):
                painel.mudar(mudancas)
        self.assertEqual(painel.estado()['valores'], {})

    def test_videos_citados(self):
        fila = {'campos': [{'entrada': ARQUIVO, 'trechos': [{'fonte': 'D:/b.mp4'}], 'videos': ['E:/c.mp4']}]}
        self.assertEqual(set(videos_citados(fila)), {ARQUIVO, 'D:/b.mp4'})
        self.assertEqual(set(videos_citados(fila, listas=True)), {ARQUIVO, 'D:/b.mp4', 'E:/c.mp4'})

    def test_rotas_e_enquadramento_salvo(self):
        cliente = TestClient(app, base_url='http://127.0.0.1')
        with patch('api.painel.painel', Painel()) as painel, patch('api.routes.painel', painel), \
                patch('api.routes.salvar_config_estudio'):
            versao = cliente.get('/api/status').json()['painel']
            self.assertEqual(versao, painel.versao())
            self.assertEqual(cliente.post('/api/painel', json={'mudancas': {'modo': 'picos'}}).json()['valores'], {'modo': 'picos'})
            self.assertEqual(cliente.post('/api/painel', json={'mudancas': {'nada': 1}}).status_code, 422)
            self.assertEqual(cliente.post('/api/studio-config', json=cliente.get('/api/studio-config').json()).status_code, 200)
            valores = cliente.get('/api/painel').json()['valores']
            self.assertTrue(valores['estudio_salvo']['enquadramento_feito'])
            self.assertNotEqual(cliente.get('/api/status').json()['painel'], versao)


if __name__ == '__main__':
    unittest.main()
