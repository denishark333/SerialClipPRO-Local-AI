"""Marca do Canal com o arquivo danificado: vale o padrão, como nas outras configurações, em vez de travar o app."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from core import branding, registro


def png(cor='red', tamanho=(40, 20)):
    saida = io.BytesIO()
    Image.new('RGBA', tamanho, cor).save(saida, format='PNG')
    return saida.getvalue()


class MarcaDanificadaTests(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.raiz = Path(temporaria.name)
        self.marca = self.raiz / 'marca'
        self.saida = self.raiz / 'execucao'
        self.saida.mkdir()
        for alvo in (patch.object(branding, 'BRAND_DIR', self.marca), patch.object(branding, '_avisados', set(), create=True)):
            alvo.start()
            self.addCleanup(alvo.stop)
        aviso = patch.object(registro, 'aviso')
        self.aviso = aviso.start()
        self.addCleanup(aviso.stop)
        branding.upload(png())
        branding.salvar(branding.MarcaConfig(ativo=True, fonte_legenda='anton'))
        self.padrao = branding.MarcaConfig().model_dump()

    #: Arquivo zerado (queda de energia), cortado no meio, valor desconhecido, outro formato e bytes que não são texto.
    DANOS = (b'\0' * 80, b'{"ativo": tr', b'{"ativo": true, "fonte_legenda": "nao_existe"}', b'[]', b'', b'\xff\xfe\xff')

    def test_config_que_nao_serve_vira_o_padrao_e_nada_trava(self):
        for dano in self.DANOS:
            with self.subTest(dano=dano):
                (self.marca / 'config.json').write_bytes(dano)
                self.assertEqual(branding.carregar(), {**self.padrao, 'tem_imagem': True, 'tem_perfil': False})
                self.assertEqual(branding.config_legenda()['fonte_legenda'], 'bangers')
                self.assertIsNone(branding.snapshot(self.saida))
                # O arquivo com problema fica onde está, até a pessoa salvar de novo.
                self.assertEqual((self.marca / 'config.json').read_bytes(), dano)

    def test_a_copia_da_fila_tambem_nao_trava(self):
        (self.marca / 'config.json').write_bytes(b'\0' * 80)
        branding.copiar(self.raiz / 'fila')
        self.assertIsNone(branding.snapshot(self.saida, self.raiz / 'fila'))
        self.assertEqual(branding.config_legenda(self.raiz / 'fila')['estilo_legenda'], 'destaque')

    def test_da_para_consertar_pela_tela(self):
        for conserto in (lambda: branding.salvar(branding.MarcaConfig(cor_legenda='ciano')), lambda: branding.upload(png('blue')),
                         branding.remover):
            (self.marca / 'config.json').write_bytes(b'\0' * 80)
            conserto()
            branding.MarcaConfig.model_validate_json((self.marca / 'config.json').read_text(encoding='utf-8'))

    def test_avisa_no_log_uma_vez_por_arquivo(self):
        (self.marca / 'config.json').write_bytes(b'\0' * 80)
        for _ in range(5):
            branding.carregar()
        self.assertEqual(self.aviso.call_count, 1)

    def test_imagem_que_nao_abre_vale_como_sem_imagem(self):
        # A última é a mais traiçoeira: o cabeçalho está inteiro, e só os pontos da imagem foram cortados.
        for dano in (b'\0' * 200, png()[:40], b'', png()[:-30]):
            with self.subTest(dano=dano[:8]):
                (self.marca / 'logo.png').write_bytes(dano)
                self.assertIsNone(branding.snapshot(self.saida))
                self.assertFalse((self.saida / 'marca.png').exists())
        self.assertTrue(self.aviso.called)

    def test_marca_boa_continua_igual(self):
        marca = branding.snapshot(self.saida)
        self.assertEqual((marca['fonte_legenda'], marca['aspecto']), ('anton', 2))
        self.assertTrue(Path(marca['arquivo']).is_file())
        self.aviso.assert_not_called()


if __name__ == '__main__':
    unittest.main()
