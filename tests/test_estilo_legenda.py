"""Estilo da legenda salvo junto com a marca do canal."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pydantic import ValidationError

from core import branding


class EstiloLegendaTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        patcher = patch.object(branding, 'BRAND_DIR', Path(pasta.name) / 'marca')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_padrao_e_destaque_e_valor_invalido_e_recusado(self):
        self.assertEqual(branding.estilo_legenda(), 'destaque')
        with self.assertRaises(ValidationError):
            branding.MarcaConfig(estilo_legenda='neon')

    def test_escolha_sobrevive_a_troca_e_remocao_da_logo(self):
        branding.salvar(branding.MarcaConfig(estilo_legenda='classico'))
        png = io.BytesIO()
        Image.new('RGBA', (10, 10), (0, 255, 0, 255)).save(png, format='PNG')
        branding.upload(png.getvalue())
        self.assertEqual(branding.estilo_legenda(), 'classico')
        branding.remover()
        self.assertEqual(branding.estilo_legenda(), 'classico')

    def test_config_antiga_sem_o_campo_usa_o_padrao(self):
        branding.BRAND_DIR.mkdir(parents=True)
        (branding.BRAND_DIR / 'config.json').write_text('{"ativo": false}', encoding='utf-8')
        self.assertEqual(branding.estilo_legenda(), 'destaque')


if __name__ == '__main__':
    unittest.main()
