"""A tela recebe frases claras; o texto técnico de uma exceção fica no log."""
import errno
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class ErrosDaApiTests(unittest.TestCase):
    def setUp(self):
        idioma = patch('core.interface.idioma', return_value='pt-BR')
        idioma.start()
        self.addCleanup(idioma.stop)
        # Endereço do próprio computador (TrustedHost) e origem da interface (filtro dos POST).
        self.client = TestClient(app, base_url='http://127.0.0.1', raise_server_exceptions=False,
                                 headers={'Origin': 'http://127.0.0.1'})

    def test_falha_inesperada_vira_frase_clara_sem_o_texto_tecnico(self):
        with patch('api.routes.os.listdir', side_effect=KeyError('campo_interno_xyz')):
            resposta = self.client.get('/api/clips')
        self.assertEqual(resposta.status_code, 500)
        detalhe = resposta.json()['detail']
        self.assertIn('Algo deu errado', detalhe)
        self.assertIn('errors.log', detalhe)
        self.assertNotIn('campo_interno_xyz', detalhe)

    def test_disco_cheio_numa_rota_tem_frase_propria(self):
        with patch('api.routes.os.listdir', side_effect=OSError(errno.ENOSPC, 'No space left on device')):
            resposta = self.client.get('/api/clips')
        self.assertEqual(resposta.status_code, 500)
        self.assertIn('Limpar cache', resposta.json()['detail'])

    def test_enquadramento_nao_salvo_diz_o_motivo(self):
        base = {'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}}
        with patch('api.routes.salvar_config_estudio', side_effect=PermissionError(errno.EACCES, 'Acesso negado')):
            resposta = self.client.post('/api/studio-config', json=base)
        self.assertEqual(resposta.status_code, 500)
        self.assertEqual(resposta.json()['detail'], 'O enquadramento não foi salvo: Acesso negado')

    def test_imagem_invalida_na_marca_pede_um_png(self):
        for conteudo in (b'nao e imagem', b'\x89PNG\r\n\x1a\n' + b'\x00' * 40):  # texto e PNG corrompido
            with self.subTest(conteudo=conteudo[:12]):
                resposta = self.client.put('/api/marca/imagem', content=conteudo)
                self.assertEqual(resposta.status_code, 422)
                self.assertEqual(resposta.json()['detail'], 'Envie um PNG de até 5 MB.')


if __name__ == '__main__':
    unittest.main()
