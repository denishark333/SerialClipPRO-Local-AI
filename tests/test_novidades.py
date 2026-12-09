import io
import json
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.novidades import router
from core import novidades

# Novidades: o CHANGELOG da última versão publicada, com a cópia do pacote quando não há rede.

CHANGELOG = """# Histórico de versões

Notas das versões.

## Serial ClipPRO 3.4.0

- **Novo:** algo novo.

## Serial ClipPRO 3.3.0

- Versão instalada.

## 3.2.5

- Mais antiga.
"""


class Resposta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *erro):
        self.close()


def github(tag='v3.4.0', texto=CHANGELOG):
    """_abrir falso: a API da Release e o arquivo bruto na tag."""
    pedidos = []

    def abrir(url, timeout=None):
        pedidos.append(url)
        if 'api.github.com' in url:
            return Resposta(json.dumps({'tag_name': tag}).encode())
        return Resposta(texto.encode('utf-8'))
    return abrir, pedidos


class Novidades(unittest.TestCase):
    def setUp(self):
        novidades.limpar_cache()
        self.addCleanup(novidades.limpar_cache)
        versao = patch.object(novidades, 'APP_VERSION', '3.3.0')
        versao.start()
        self.addCleanup(versao.stop)

    def test_separa_as_versoes_na_ordem_do_arquivo(self):
        versoes = novidades.separar_versoes(CHANGELOG)
        self.assertEqual([v for v, _ in versoes], ['3.4.0', '3.3.0', '3.2.5'])
        self.assertEqual(versoes[0][1], '- **Novo:** algo novo.')

    def test_aceita_o_titulo_antigo_das_tags_ja_publicadas(self):
        # A tag v3.3.0 tem títulos só com o número; o CHANGELOG de teste mistura os dois formatos.
        self.assertEqual([v for v, _ in novidades.separar_versoes(CHANGELOG)], ['3.4.0', '3.3.0', '3.2.5'])
        self.assertEqual(novidades.separar_versoes('## 3.3.0\n- a'), [('3.3.0', '- a')])

    def test_copia_do_pacote_usa_o_titulo_novo_em_todas_as_versoes(self):
        for arquivo in novidades.ARQUIVOS.values():
            texto = novidades._texto_local(arquivo)
            titulos = [linha for linha in texto.splitlines() if linha.startswith('## ')]
            self.assertTrue(all(linha.startswith('## Serial ClipPRO ') for linha in titulos), arquivo)
            self.assertEqual(len(novidades.separar_versoes(texto)), len(titulos), arquivo)

    def test_le_do_github_na_tag_da_ultima_release_e_marca_as_novas(self):
        abrir, pedidos = github()
        with patch.object(novidades.atualizacao, '_abrir', abrir):
            resposta = novidades.novidades('pt-BR')
        self.assertTrue(pedidos[1].endswith('/v3.4.0/CHANGELOG.pt-BR.md'))
        self.assertEqual(resposta['fonte'], 'github')
        self.assertEqual(resposta['ultima'], '3.4.0')
        self.assertEqual(resposta['atual'], '3.3.0')
        self.assertEqual([v['nova'] for v in resposta['versoes']], [True, False, False])

    def test_ingles_le_o_changelog_em_ingles(self):
        abrir, pedidos = github()
        with patch.object(novidades.atualizacao, '_abrir', abrir):
            novidades.novidades('en')
        self.assertTrue(pedidos[1].endswith('/CHANGELOG.md'))

    def test_sem_rede_usa_a_copia_do_pacote(self):
        def sem_rede(url, timeout=None):
            raise OSError('sem rede')
        with patch.object(novidades.atualizacao, '_abrir', sem_rede), \
                patch.object(novidades, '_texto_local', return_value=CHANGELOG):
            resposta = novidades.novidades('pt-BR')
        self.assertEqual(resposta['fonte'], 'local')
        self.assertEqual(resposta['ultima'], '3.4.0')
        self.assertEqual(len(resposta['versoes']), 3)

    def test_consulta_guardada_nao_volta_ao_github(self):
        abrir, pedidos = github()
        with patch.object(novidades.atualizacao, '_abrir', abrir):
            novidades.novidades('pt-BR')
            novidades.novidades('pt-BR')
        self.assertEqual(len(pedidos), 2)

    def test_copia_do_pacote_existe_nos_dois_idiomas(self):
        for arquivo in novidades.ARQUIVOS.values():
            versoes = novidades.separar_versoes(novidades._texto_local(arquivo))
            self.assertTrue(versoes, arquivo)

    def test_rota(self):
        app = FastAPI()
        app.include_router(router, prefix='/api')
        abrir, _ = github()
        with patch.object(novidades.atualizacao, '_abrir', abrir):
            resposta = TestClient(app).get('/api/novidades', params={'idioma': 'en'})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()['versoes'][0]['versao'], '3.4.0')


if __name__ == '__main__':
    unittest.main()
