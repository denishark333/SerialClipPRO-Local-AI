"""Idioma da interface."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.interface import router
from core import interface


class IdiomaInterfaceTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        for alvo in (patch.object(interface, 'CONFIG_PATH', Path(pasta.name) / 'config_interface.json'),
                     patch.object(interface, 'idioma_do_sistema', return_value='en')):
            alvo.start()
            self.addCleanup(alvo.stop)
        app = FastAPI()
        app.include_router(router, prefix='/api')
        self.client = TestClient(app)

    def test_sem_escolha_usa_o_idioma_do_sistema(self):
        dados = self.client.get('/api/interface').json()
        self.assertEqual((dados['idioma'], dados['escolhido']), ('en', False))
        self.assertEqual(dados['disponiveis'], ['pt-BR', 'en'])

    def test_escolha_fica_salva(self):
        dados = self.client.put('/api/interface', json={'idioma': 'pt-BR'}).json()
        self.assertEqual((dados['idioma'], dados['escolhido']), ('pt-BR', True))
        self.assertEqual(interface.idioma(), 'pt-BR')

    def test_rejeita_idioma_sem_traducao(self):
        self.assertEqual(self.client.put('/api/interface', json={'idioma': 'es'}).status_code, 422)
        self.assertIsNone(interface.salvo())

    def test_arquivo_corrompido_volta_ao_sistema(self):
        interface.CONFIG_PATH.write_text('{', encoding='utf-8')
        self.assertEqual(interface.idioma(), 'en')


class IdiomaDoSistemaTests(unittest.TestCase):
    def test_portugues_de_qualquer_pais_abre_em_portugues(self):
        with patch('os.name', 'posix'):
            for codigo, esperado in (('pt_BR.UTF-8', 'pt-BR'), ('pt_PT.UTF-8', 'pt-BR'),
                                     ('en_US.UTF-8', 'en'), ('es_ES.UTF-8', 'en')):
                with patch.dict('os.environ', {'LC_ALL': codigo}, clear=False):
                    os.environ.pop('CLIPPRO_IDIOMA', None)  # a variável dos testes substituiria a detecção
                    self.assertEqual(interface.idioma_do_sistema(), esperado, codigo)
