"""Copiar diagnóstico: resumo para colar numa Issue, sem dados pessoais e sem falhar."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.environment import router
from core import diagnostico
from core.version import APP_VERSION


class SemDadosPessoaisTest(unittest.TestCase):
    def test_pasta_do_usuario_vira_userprofile_em_qualquer_forma(self):
        texto = (r'C:\Users\Fulano\Videos\a.mp4 | c:\users\fulano\x | C:/Users/Fulano/y | '
                 'C:\\\\Users\\\\Fulano\\\\z')
        limpo = diagnostico.sem_dados_pessoais(texto, pasta_usuario=r'C:\Users\Fulano')
        self.assertNotIn('Fulano', limpo)
        self.assertNotIn('fulano', limpo)
        self.assertEqual(limpo.count('%USERPROFILE%'), 4)

    def test_links_longos_saem_e_curtos_ficam(self):
        assinado = 'https://usher.ttvnw.net/vod/abc.m3u8?sig=' + 'f' * 80
        limpo = diagnostico.sem_dados_pessoais(f'falhou {assinado} em http://127.0.0.1:11434', pasta_usuario='')
        self.assertNotIn('sig=', limpo)
        self.assertIn('<link omitido>', limpo)
        self.assertIn('http://127.0.0.1:11434', limpo)


class UltimasLinhasTest(unittest.TestCase):
    def test_so_as_ultimas_e_cada_uma_limitada(self):
        with tempfile.TemporaryDirectory() as pasta:
            log = Path(pasta) / 'errors.log'
            log.write_text('\n'.join(f'linha {i}' for i in range(100)) + '\n' + 'x' * 2000 + '\n', encoding='utf-8')
            linhas = diagnostico.ultimas_linhas(log, 5)
        self.assertEqual(linhas[:4], ['linha 96', 'linha 97', 'linha 98', 'linha 99'])
        self.assertEqual(len(linhas[-1]), 500)

    def test_sem_arquivo_avisa_em_vez_de_falhar(self):
        self.assertEqual(diagnostico.ultimas_linhas(Path('nao-existe') / 'errors.log'), ['(no errors.log yet)'])


class ModeloDeIATest(unittest.TestCase):
    def test_ollama_fora_do_ar(self):
        with patch.object(diagnostico.ia, 'modelo', return_value='gemma4:12b'), \
             patch.object(diagnostico.ia, 'modelos_instalados', side_effect=httpx.ConnectError('recusado')):
            self.assertEqual(diagnostico.modelo_de_ia(), 'gemma4:12b (Ollama not responding)')

    def test_modelo_instalado_ou_ausente(self):
        with patch.object(diagnostico.ia, 'modelo', return_value='gemma4:12b'), \
             patch.object(diagnostico.ia, 'modelos_instalados', return_value=[{'nome': 'gemma4:12b'}, {'nome': 'llama3.1:8b'}]):
            self.assertIn('installed; 2 model(s)', diagnostico.modelo_de_ia())
        with patch.object(diagnostico.ia, 'modelo', return_value='gemma4:12b'), \
             patch.object(diagnostico.ia, 'modelos_instalados', return_value=[{'nome': 'llama3.1:8b'}]):
            self.assertIn('NOT installed', diagnostico.modelo_de_ia())


class GerarTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        logs = Path(self.pasta.name) / 'logs'
        logs.mkdir()
        (logs / 'errors.log').write_text(
            'ERRO | fonte | falhou em C:\\Users\\Fulano\\Videos\\vod.mp4 https://cdn.exemplo/x?token=' + 'a' * 80 + '\n',
            encoding='utf-8')
        patcher = patch.object(diagnostico, 'DATA_DIR', Path(self.pasta.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_cada_item_que_falha_vira_interrogacao_e_o_resto_continua(self):
        def quebra():
            raise RuntimeError('sem acesso')
        with patch.multiple(diagnostico, windows=quebra, processador=quebra, memoria_ram=quebra,
                            placas_de_video=quebra, modelo_de_ia=quebra, encoder=quebra), \
             patch.object(diagnostico.Path, 'home', return_value=Path(r'C:\Users\Fulano')):
            texto = diagnostico.gerar()
        self.assertTrue(texto.startswith('```text\n'))
        self.assertTrue(texto.endswith('```\n'))
        self.assertIn(f'Serial ClipPRO {APP_VERSION}', texto)
        for rotulo in ('Windows: ?', 'CPU: ?', 'RAM: ?', 'GPU: ?', 'Encoder: ?', 'AI model: ?'):
            self.assertIn(rotulo, texto)
        self.assertIn('ERRO | fonte | falhou em %USERPROFILE%\\Videos\\vod.mp4 <link omitido>', texto)
        self.assertNotIn('Fulano', texto)
        self.assertNotIn('token=', texto)

    def test_rota_devolve_o_texto(self):
        app = FastAPI()
        app.include_router(router, prefix='/api')
        with patch.object(diagnostico, 'modelo_de_ia', return_value='gemma4:12b (installed)'):
            resposta = TestClient(app).get('/api/diagnostico')
        self.assertEqual(resposta.status_code, 200)
        self.assertIn('AI model: gemma4:12b (installed)', resposta.json()['texto'])


if __name__ == '__main__':
    unittest.main()
