import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from api import routes
from core import review


class ClipOrderTests(TestCase):
    def test_galeria_e_revisao_mesma_ordem_apos_edicao_e_exclusao(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exportados = root/'exportados'
            exportados.mkdir()
            sessao = 'corte_20261008_065719_e844d03b_'
            antigo = 'corte_20261007_065719_123abcde_1.mp4'
            nomes = [sessao+str(n)+'.mp4' for n in (9, 31, 1, 10, 2)] + [antigo]
            for nome in nomes:
                (root/nome).write_bytes(b'video')
            (exportados/(sessao+'3.mp4')).write_bytes(b'exportado')
            with patch.object(routes, 'PASTA_DESTINO', str(root)), patch.object(review, 'PASTA_DESTINO', str(root)), \
                 patch.object(review, 'PASTA_EXPORTADOS', str(exportados)), patch.object(review, 'ROOT', root/'bases'):
                def listas():
                    galeria = [c['nome'] for c in routes.listar_clips()['clips']]
                    revisao = [c['nome'] for c in review.listar() if 'salvo' in c['origens']]
                    self.assertEqual(galeria, revisao)
                    return galeria
                esperado = [sessao+str(n)+'.mp4' for n in (1, 2, 9, 10, 31)] + [antigo]
                self.assertEqual(listas(), esperado)
                (root/(sessao+'9.mp4')).write_bytes(b'video corrigido')
                self.assertEqual(listas(), esperado)
                (root/(sessao+'2.mp4')).unlink()
                self.assertEqual(listas(), [n for n in esperado if n != sessao+'2.mp4'])

    def test_galeria_diz_de_que_video_veio_cada_corte(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(routes, 'PASTA_DESTINO', tmp):
            fichas = {'corte_1.mp4': {'titulo': 'A', 'video_origem': 'C:/a.mp4'}, 'corte_2.mp4': {'video_origem': 'C:/b.mp4'},
                      'corte_3.mp4': {'titulo': 'Antigo'}, 'corte_4.mp4': None}
            for nome, ficha in fichas.items():
                (Path(tmp)/nome).write_bytes(b'video')
                if ficha:
                    (Path(tmp)/(nome+'.json')).write_text(json.dumps(ficha), encoding='utf-8')
            clips = {c['nome']: (c['origem'], c['curadoria']) for c in routes.listar_clips()['clips']}
        self.assertEqual(clips, {'corte_1.mp4': ('C:/a.mp4', {'titulo': 'A'}), 'corte_2.mp4': ('C:/b.mp4', None),
                                 'corte_3.mp4': (None, {'titulo': 'Antigo'}), 'corte_4.mp4': (None, None)})
