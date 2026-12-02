"""Limpar cache também limpa o cache dos sites da aba Social (só no app desktop), sem tocar nos logins."""
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import review, social


class CacheDosSitesTests(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp()) / 'Cache'
        (self.pasta / 'Cache_Data').mkdir(parents=True)
        for nome, tamanho in (('data_0', 300), ('f_000001', 700)):
            (self.pasta / 'Cache_Data' / nome).write_bytes(b'x' * tamanho)
        alteracao = patch.object(social, 'pasta_cache_navegador', return_value=self.pasta)
        alteracao.start()
        self.addCleanup(alteracao.stop)

    def test_fora_do_app_desktop_nao_ha_o_que_limpar(self):
        with patch.dict(sys.modules, {'webview': SimpleNamespace(windows=[])}):
            self.assertEqual(social.tamanho_cache_navegador(), 0)
            self.assertEqual(social.limpar_cache_navegador(), 0)
        self.assertTrue((self.pasta / 'Cache_Data' / 'f_000001').exists())

    def test_no_app_desktop_mede_a_pasta_de_cache(self):
        with patch.dict(sys.modules, {'webview': SimpleNamespace(windows=[MagicMock()])}):
            self.assertEqual(social.tamanho_cache_navegador(), 1000)

    def test_falha_do_webview_nao_derruba_o_limpar_cache(self):
        avisos = []
        coletor = logging.Handler()
        coletor.emit = avisos.append
        logging.getLogger('clippro.app').addHandler(coletor)
        self.addCleanup(logging.getLogger('clippro.app').removeHandler, coletor)
        with patch.dict(sys.modules, {'webview': SimpleNamespace(windows=[MagicMock()])}), \
                patch.object(social, '_na_interface', side_effect=RuntimeError('WebView2 indisponível')):
            self.assertEqual(social.limpar_cache_navegador(), 0)
        self.assertIn('cache dos sites não foi limpo', avisos[0].getMessage())


class RotasDoLimparCacheTests(unittest.TestCase):
    def setUp(self):
        from api.review import router
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        for nome, valor in (('estatisticas', lambda *a: {'bases': 0, 'mantidas': 0, 'bytes_bases': 0,
                                                       'bytes_temporarios': 0, 'bytes_registros': 0}),
                            ('limpar', lambda *a: 500)):
            alteracao = patch.object(review, nome, side_effect=valor)
            alteracao.start()
            self.addCleanup(alteracao.stop)

    def test_medicao_e_limpeza_incluem_o_cache_dos_sites(self):
        with patch.object(social, 'tamanho_cache_navegador', return_value=327_000_000), \
                patch.object(social, 'limpar_cache_navegador', return_value=320_000_000) as limpar:
            self.assertEqual(self.client.get('/revisao/cache').json()['bytes_navegador'], 327_000_000)
            self.assertEqual(self.client.delete('/revisao/cache').json()['bytes'], 320_000_500)
        limpar.assert_called_once()


if __name__ == '__main__':
    unittest.main()
