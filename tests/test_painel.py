"""Os controles compartilhados entre o PC e o celular (core/painel.py)."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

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

    def test_marca_salva_chega_nas_outras_telas_com_a_imagem_nova(self):
        cliente = TestClient(app, base_url='http://127.0.0.1')
        png = io.BytesIO()
        Image.new('RGBA', (10, 10)).save(png, format='PNG')
        with tempfile.TemporaryDirectory() as pasta, patch('core.branding.BRAND_DIR', Path(pasta)), \
                patch('api.painel.painel', Painel()) as painel, patch('api.branding.painel', painel):
            salva = cliente.put('/api/marca', json={**cliente.get('/api/marca').json(), 'cor_legenda': 'ciano'}).json()
            self.assertEqual(painel.estado()['valores']['marca_salva'], {**salva, 'imagem': 0, 'perfil': 0})
            versao = painel.versao()
            resposta = cliente.put('/api/marca/imagem', content=png.getvalue())
            self.assertEqual(resposta.status_code, 200, resposta.text)
            self.assertGreater(painel.estado()['valores']['marca_salva']['imagem'], 0)
            self.assertNotEqual(painel.versao(), versao)
            cliente.delete('/api/marca')
            self.assertEqual(painel.estado()['valores']['marca_salva']['imagem'], 0)


if __name__ == '__main__':
    unittest.main()
