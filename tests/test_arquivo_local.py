import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import pipeline


class ArquivoLocalTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        # Um vídeo com o mesmo nome em Downloads, como acontece com nomes comuns (video.mp4).
        self.casa = self.raiz / 'casa'
        (self.casa / 'Downloads').mkdir(parents=True)
        (self.casa / 'Downloads' / 'video.mp4').write_bytes(b'outro video')
        patcher = patch.object(os.path, 'expanduser', side_effect=lambda c: c.replace('~', str(self.casa)))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.movido = str(self.raiz / 'Lives' / 'video.mp4')

    def test_caminho_existente_vira_absoluto(self):
        escolhido = self.raiz / 'escolhido.mp4'
        escolhido.write_bytes(b'video')
        self.assertEqual(pipeline.arquivo_local(str(escolhido)), os.path.abspath(escolhido))

    def test_video_movido_nao_abre_outro_de_mesmo_nome(self):
        with self.assertRaises(FileNotFoundError) as erro:
            pipeline.arquivo_local(self.movido)
        self.assertIn(self.movido, str(erro.exception))

    def test_pasta_nao_e_video(self):
        with self.assertRaises(FileNotFoundError):
            pipeline.arquivo_local(str(self.raiz))

    def test_preview_de_video_movido_avisa_em_vez_de_usar_downloads(self):
        motivos = []
        with patch.object(pipeline, 'PASTA_TEMP', str(self.raiz)), \
                patch.object(pipeline, 'executar_comando') as comando:
            self.assertFalse(pipeline.gerar_preview_estudio(self.movido, 'preview.mp4', ao_falhar=motivos.append))
        comando.assert_not_called()
        self.assertEqual(len(motivos), 1)
        self.assertIn(self.movido, motivos[0])
