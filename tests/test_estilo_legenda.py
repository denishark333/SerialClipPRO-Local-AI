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

    def test_personalizacao_sobrevive_a_upload_e_remocao_sem_ativar_marca(self):
        escolhas = dict(estilo_legenda='classico', brilho_legenda=True, zoom_legenda=False, fonte_legenda='oswald', cor_legenda='rosa',
                        posicao_legenda='manual', altura_legenda=62.5, tamanho_legenda=120,
                        mostrar_legenda=False, mostrar_titulo=True, fonte_titulo='anton', estilo_titulo='faixa',
                        maiusculas_titulo=True, cor_titulo='ciano', tamanho_titulo=90,
                        altura_titulo=30.0)
        branding.salvar(branding.MarcaConfig(**escolhas))
        self.assertFalse(branding.carregar()['ativo'])
        self.assertEqual(branding.config_legenda(), escolhas)
        png = io.BytesIO()
        Image.new('RGBA', (10, 10)).save(png, format='PNG')
        branding.upload(png.getvalue())
        branding.remover()
        self.assertEqual(branding.config_legenda(), escolhas)

    def test_config_antiga_preserva_visual_e_opcoes_invalidas_sao_recusadas(self):
        self.assertEqual(branding.config_legenda(), dict(estilo_legenda='destaque', brilho_legenda=False, zoom_legenda=True, fonte_legenda='bangers',
            cor_legenda='amarelo', posicao_legenda='automatica', altura_legenda=50, tamanho_legenda=100,
            mostrar_legenda=True, mostrar_titulo=False, fonte_titulo='igual', estilo_titulo='simples', maiusculas_titulo=False,
            cor_titulo='branco', tamanho_titulo=100, altura_titulo=22))
        for campo, valor in [('fonte_legenda', 'Arial,FontSize=200'), ('cor_legenda', '#FFFFFF'),
                             ('posicao_legenda', 'fora'), ('tamanho_legenda', 49), ('tamanho_legenda', 131),
                             ('altura_legenda', 4.9), ('altura_legenda', 95.1), ('altura_legenda', float('nan')),
                             ('fonte_titulo', 'Arial,FontSize=200'), ('estilo_titulo', 'neon'), ('cor_titulo', 'FF0000'), ('tamanho_titulo', 131), ('altura_titulo', 4.9)]:
            with self.subTest(campo=campo, valor=valor), self.assertRaises(ValidationError):
                branding.MarcaConfig(**{campo: valor})


if __name__ == '__main__':
    unittest.main()
