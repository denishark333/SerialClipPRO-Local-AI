"""A foto de perfil do canal: qualquer imagem vira uma bolinha que se lê, e um arquivo ruim nunca trava as cenas."""
import io
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from core import branding, perfil, registro
from core.painel import painel


def arquivo(imagem, formato='PNG', **resto):
    saida = io.BytesIO()
    imagem.save(saida, format=formato, **resto)
    return saida.getvalue()


class PerfilTests(TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.marca = Path(temporaria.name) / 'marca'
        for alvo in (patch.object(branding, 'BRAND_DIR', self.marca), patch.object(branding, '_avisados', set()), patch.object(registro, 'aviso')):
            alvo.start()
            self.addCleanup(alvo.stop)

    def test_uma_foto_enche_o_circulo(self):
        config = perfil.enviar(arquivo(Image.new('RGB', (900, 600), (200, 30, 30)), 'JPEG'))
        self.assertEqual((config['tem_perfil'], config['zoom_perfil'], config['tem_imagem'], config['ativo']), (True, 100, False, False))
        bola = np.asarray(perfil.redonda(200))
        self.assertEqual(bola.shape, (200, 200, 4))
        self.assertEqual((bola[0, 0, 3], bola[100, 100, 3]), (0, 255))
        self.assertTrue((np.abs(bola[bola[:, :, 3] == 255][:, :3].astype(int) - (200, 30, 30)) < 6).all())

    def test_uma_logo_transparente_cabe_inteira(self):
        """As pontas de uma logo quadrada não são cortadas pelo círculo, e a cor de trás faz a logo aparecer."""
        for cor, fundo in (((255, 255, 255, 255), '#100e1a'), ((10, 10, 10, 255), '#ffffff')):
            logo = Image.new('RGBA', (800, 700), (0, 0, 0, 0))
            ImageDraw.Draw(logo).rectangle([250, 150, 549, 449], fill=cor)
            config = perfil.enviar(arquivo(logo))
            self.assertEqual(config['fundo_perfil'], fundo)
            bola = np.asarray(perfil.redonda(400)).astype(int)
            da_logo = (np.abs(bola[:, :, :3] - cor[:3]).max(2) < 12) & (bola[:, :, 3] == 255)
            y, x = np.nonzero(da_logo)
            # A logo é um quadrado de 300: no círculo ela continua inteira e quadrada.
            self.assertAlmostEqual(da_logo.sum() / ((np.ptp(x) + 1) * (np.ptp(y) + 1)), 1, delta=.02)
            self.assertGreater(np.ptp(x), 240)

    def test_o_tamanho_e_o_lugar_sao_os_da_tela(self):
        metade = Image.new('RGB', (400, 400), (255, 0, 0))
        metade.paste((0, 0, 255), (200, 0, 400, 400))
        perfil.enviar(arquivo(metade))
        for x, cor in ((0, 0), (100, 2)):
            branding.salvar(branding.MarcaConfig(**{**branding.carregar(), 'zoom_perfil': 200, 'x_perfil': x}))
            self.assertEqual(np.asarray(perfil.redonda(100))[50, 50, :3].argmax(), cor)
        branding.salvar(branding.MarcaConfig(**{**branding.carregar(), 'zoom_perfil': 50, 'x_perfil': 50, 'fundo_perfil': '#00ff00'}))
        self.assertEqual(tuple(np.asarray(perfil.redonda(100))[50, 10, :3]), (0, 255, 0))

    def test_o_que_nao_serve_e_recusado_e_nada_muda(self):
        perfil.enviar(arquivo(Image.new('RGB', (100, 100), 'blue')))
        antes = perfil.ler()
        for ruim in (b'', b'nada', arquivo(Image.new('RGB', (8, 8))), arquivo(Image.new('RGB', (2000, 100))), arquivo(Image.new('RGB', (100, 100)), 'BMP'),
                     arquivo(Image.new('RGB', (100, 100)))[:60]):
            with self.assertRaises(ValueError):
                perfil.enviar(ruim)
        self.assertEqual(perfil.ler(), antes)

    def test_a_foto_do_celular_entra_de_pe_e_sem_os_dados_dela(self):
        deitada = Image.new('RGB', (300, 200), 'white')
        deitada.paste((255, 0, 0), (0, 0, 60, 200))
        dados = Image.Exif()
        dados[274], dados[271] = 6, 'Aparelho'
        perfil.enviar(arquivo(deitada, 'JPEG', exif=dados, quality=95))
        with Image.open(io.BytesIO(perfil.ler())) as guardada:
            self.assertEqual(guardada.size, (200, 300))
            self.assertGreater(guardada.convert('RGB').getpixel((100, 10))[0], 200)
            self.assertLess(guardada.convert('RGB').getpixel((100, 10))[1], 60)
            self.assertFalse(dict(guardada.getexif()))

    def test_sem_foto_ou_com_ela_danificada_vale_o_rosto(self):
        self.assertIsNone(perfil.redonda())
        self.marca.mkdir()
        (self.marca / perfil.ARQUIVO).write_bytes(b'\0' * 50)
        self.assertIsNone(perfil.redonda())
        registro.aviso.assert_called_once()

    def test_a_api_e_as_outras_telas(self):
        from main import app
        self.addCleanup(painel._guardar, {'marca_salva': None})
        with patch('main.lifespan', create=True):
            cliente = TestClient(app, base_url='http://127.0.0.1')
            self.assertEqual(cliente.get('/api/marca/perfil').status_code, 404)
            self.assertTrue(cliente.put('/api/marca/perfil', content=arquivo(Image.new('RGB', (50, 50)))).json()['tem_perfil'])
            self.assertGreater(painel.estado()['valores']['marca_salva']['perfil'], 0)
            self.assertEqual(cliente.get('/api/marca/perfil').headers['content-type'], 'image/png')
            self.assertEqual(cliente.put('/api/marca/perfil', content=b'x').status_code, 422)
            with patch.object(perfil, 'MAXIMO', 10):
                self.assertEqual(cliente.put('/api/marca/perfil', content=b'x' * 11).status_code, 413)
            self.assertFalse(cliente.delete('/api/marca/perfil').json()['tem_perfil'])
            self.assertEqual(painel.estado()['valores']['marca_salva']['perfil'], 0)
