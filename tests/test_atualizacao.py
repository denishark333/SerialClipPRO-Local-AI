import base64
import hashlib
import io
import json
import ssl
import tempfile
import threading
import time
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import atualizacao
from api.atualizacao import router

def publica(chave):
    return base64.b64encode(chave.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


# As chaves de verdade, lidas antes de qualquer teste trocá-las pelas de teste.
CHAVES_DO_APP = atualizacao.CHAVES_PUBLICAS
CHAVE = Ed25519PrivateKey.generate()
RESERVA = Ed25519PrivateKey.generate()
CHAVES = (publica(CHAVE), publica(RESERVA))
CONTEUDO = b'MZ' + b'instalador falso ' * 50000


def assinar(versao, nome, conteudo, chave=CHAVE):
    sha = hashlib.sha256(conteudo).hexdigest()
    return base64.b64encode(chave.sign(atualizacao.mensagem_assinada(versao, nome, sha))).decode()


class Resposta(io.BytesIO):
    def __init__(self, dados, headers=None):
        super().__init__(dados)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def release(versao='3.1.0', com_sig=True):
    nome = atualizacao.nome_instalador(versao)
    anexos = [dict(name=nome, size=len(CONTEUDO), browser_download_url='https://x/exe'),
              dict(name=nome + '.sha256', size=66, browser_download_url='https://x/sha')]
    if com_sig:
        anexos.append(dict(name=nome + '.sig', size=89, browser_download_url='https://x/sig'))
    return dict(tag_name=f'v{versao}', body='Notas da versão', html_url='https://x/release', assets=anexos)


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp()) / 'atualizacao'
        for nome, valor in [('PASTA', self.pasta), ('CHAVES_PUBLICAS', CHAVES), ('APP_VERSION', '3.0.0')]:
            patcher = patch.object(atualizacao, nome, valor)
            patcher.start()
            self.addCleanup(patcher.stop)
        atualizacao._definir(fase='ocioso')
        atualizacao._cancelar.clear()

    def servir(self, rel, assinatura=None, conteudo=CONTEUDO):
        versao = rel['tag_name'].lstrip('v')
        assinatura = assinatura or assinar(versao, atualizacao.nome_instalador(versao), conteudo)

        def abrir(url):
            if url == atualizacao.URL_ULTIMA:
                return Resposta(json.dumps(rel).encode())
            if url.endswith('/sig'):
                return Resposta(assinatura.encode())
            return Resposta(conteudo, {'Content-Length': str(len(conteudo))})
        return patch.object(atualizacao, '_abrir', side_effect=abrir)

    def esperar_fim_download(self):
        limite = time.monotonic() + 10
        while atualizacao.estado()['fase'] == 'baixando' and time.monotonic() < limite:
            time.sleep(.02)
        return atualizacao.estado()


class VersaoEAssinaturaTests(Base):
    def test_versao_tupla(self):
        self.assertEqual(atualizacao.versao_tupla('v3.10.2'), (3, 10, 2))
        self.assertGreater(atualizacao.versao_tupla('3.10.0'), atualizacao.versao_tupla('3.9.9'))
        self.assertIsNone(atualizacao.versao_tupla('3.1'))
        self.assertIsNone(atualizacao.versao_tupla('v3.1.0-beta'))

    def test_assinatura_cobre_versao_nome_e_conteudo(self):
        nome = atualizacao.nome_instalador('3.1.0')
        sha = hashlib.sha256(CONTEUDO).hexdigest()
        assinatura = assinar('3.1.0', nome, CONTEUDO)
        self.assertTrue(atualizacao.assinatura_valida('3.1.0', nome, sha, assinatura))
        # Instalador antigo assinado servido como novo, nome trocado ou conteúdo alterado: recusado.
        self.assertFalse(atualizacao.assinatura_valida('3.2.0', nome, sha, assinatura))
        self.assertFalse(atualizacao.assinatura_valida('3.1.0', 'outro.exe', sha, assinatura))
        self.assertFalse(atualizacao.assinatura_valida('3.1.0', nome, hashlib.sha256(b'x').hexdigest(), assinatura))
        outra = Ed25519PrivateKey.generate()
        self.assertFalse(atualizacao.assinatura_valida('3.1.0', nome, sha, assinar('3.1.0', nome, CONTEUDO, outra)))
        self.assertFalse(atualizacao.assinatura_valida('3.1.0', nome, sha, 'não é base64'))

    def test_reserva_tambem_vale_e_chave_fora_da_lista_nao(self):
        nome = atualizacao.nome_instalador('3.1.0')
        sha = hashlib.sha256(CONTEUDO).hexdigest()
        pela_reserva = assinar('3.1.0', nome, CONTEUDO, RESERVA)
        self.assertTrue(atualizacao.assinatura_valida('3.1.0', nome, sha, pela_reserva))
        # Depois de uma troca, a chave que saiu da lista deixa de valer.
        with patch.object(atualizacao, 'CHAVES_PUBLICAS', (publica(RESERVA),)):
            self.assertFalse(atualizacao.assinatura_valida('3.1.0', nome, sha, assinar('3.1.0', nome, CONTEUDO)))
            self.assertTrue(atualizacao.assinatura_valida('3.1.0', nome, sha, pela_reserva))

    def test_download_assinado_pela_reserva_fica_pronto(self):
        rel = release('3.1.0')
        assinatura = assinar('3.1.0', atualizacao.nome_instalador('3.1.0'), CONTEUDO, RESERVA)
        with self.servir(rel, assinatura):
            atualizacao.baixar()
            self.assertEqual(self.esperar_fim_download()['fase'], 'pronto')

    def test_chaves_do_app_sao_validas_e_diferentes(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        chaves = CHAVES_DO_APP
        self.assertEqual(len(chaves), 2, 'o app precisa da chave principal e da reserva')
        self.assertEqual(len(set(chaves)), 2)
        for chave in chaves:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(chave))


class VerificarTests(Base):
    def test_versao_nova_assinada(self):
        with self.servir(release('3.1.0')):
            info = atualizacao.verificar()
        self.assertTrue(info['disponivel'])
        self.assertTrue(info['assinada'])
        self.assertEqual((info['atual'], info['ultima']), ('3.0.0', '3.1.0'))
        self.assertEqual(info['notas'], 'Notas da versão')

    def test_mesma_versao_nao_e_atualizacao(self):
        with self.servir(release('3.0.0')):
            self.assertFalse(atualizacao.verificar()['disponivel'])

    def test_release_sem_sig_fica_manual(self):
        with self.servir(release('3.1.0', com_sig=False)):
            info = atualizacao.verificar()
            self.assertTrue(info['disponivel'])
            self.assertFalse(info['assinada'])
            with self.assertRaises(ValueError):
                atualizacao.baixar()

    def test_tag_invalida_e_sem_conexao(self):
        with self.servir(dict(release(), tag_name='nightly')):
            with self.assertRaises(RuntimeError):
                atualizacao.verificar()
        with patch.object(atualizacao, '_abrir', side_effect=OSError('sem rede')):
            with self.assertRaises(RuntimeError):
                atualizacao.verificar()


class DownloadTests(Base):
    def test_download_valido_deixa_so_o_instalador(self):
        (self.pasta).mkdir(parents=True)
        (self.pasta / 'Serial-ClipPRO-3.0.5-Setup-x64.exe').write_bytes(b'antigo')
        with self.servir(release('3.1.0')):
            atualizacao.baixar()
            estado = self.esperar_fim_download()
        self.assertEqual(estado, {'fase': 'pronto', 'versao': '3.1.0'})
        self.assertEqual([p.name for p in self.pasta.iterdir()], ['Serial-ClipPRO-3.1.0-Setup-x64.exe'])
        self.assertEqual((self.pasta / 'Serial-ClipPRO-3.1.0-Setup-x64.exe').read_bytes(), CONTEUDO)

    def test_assinatura_errada_apaga_tudo(self):
        falsa = assinar('3.1.0', atualizacao.nome_instalador('3.1.0'), CONTEUDO, Ed25519PrivateKey.generate())
        with self.servir(release('3.1.0'), assinatura=falsa):
            atualizacao.baixar()
            estado = self.esperar_fim_download()
        self.assertEqual(estado['fase'], 'erro')
        self.assertFalse(self.pasta.exists())

    def test_cancelar_apaga_o_parcial(self):
        liberar = threading.Event()

        class Lenta(Resposta):
            def read(self, n=-1):
                liberar.wait(5)
                return super().read(n)

        def abrir(url):
            if url == atualizacao.URL_ULTIMA:
                return Resposta(json.dumps(release('3.1.0')).encode())
            if url.endswith('/sig'):
                return Resposta(b'x')
            return Lenta(CONTEUDO, {'Content-Length': str(len(CONTEUDO))})

        with patch.object(atualizacao, '_abrir', side_effect=abrir):
            atualizacao.baixar()
            atualizacao.cancelar()
            liberar.set()
            estado = self.esperar_fim_download()
        self.assertEqual(estado['fase'], 'ocioso')
        self.assertFalse(self.pasta.exists())


class InstalarTests(Base):
    def test_comando_abre_o_instalador_direto(self):
        comando = atualizacao.comando_instalador(r"C:\Users\D'Ávila\atualizacao\setup.exe", r'C:\Dados do app\logs\a.log')
        self.assertEqual(comando, [r"C:\Users\D'Ávila\atualizacao\setup.exe", '/SILENT', '/NORESTART', '/ATUALIZACAO=1',
                                   r'/LOG=C:\Dados do app\logs\a.log'])

    def test_instalador_barrado_mantem_o_app_aberto(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / atualizacao.nome_instalador('3.1.0')).write_bytes(CONTEUDO)
        atualizacao._definir(fase='pronto', versao='3.1.0')
        fechou = threading.Event()
        with patch.object(atualizacao, 'pode_instalar', return_value=True), \
                patch.object(atualizacao, '_fechar_app', fechou.set), \
                patch.object(atualizacao.subprocess, 'Popen', side_effect=OSError('contém um vírus')), \
                patch('core.execution.operacao_em_andamento', return_value=False):
            with self.assertRaisesRegex(ValueError, 'contém um vírus'):
                atualizacao.instalar()
        self.assertFalse(fechou.wait(1.3))
        self.assertEqual(atualizacao.estado()['fase'], 'pronto')

    def test_rodando_pelo_codigo_nao_instala(self):
        atualizacao._definir(fase='pronto', versao='3.1.0')
        with self.assertRaises(ValueError):
            atualizacao.instalar()

    def test_instalado_abre_o_instalador_e_fecha(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / atualizacao.nome_instalador('3.1.0')).write_bytes(CONTEUDO)
        atualizacao._definir(fase='pronto', versao='3.1.0')
        fechou = threading.Event()
        with patch.object(atualizacao, 'pode_instalar', return_value=True), \
                patch.object(atualizacao, '_fechar_app', fechou.set), \
                patch.object(atualizacao.subprocess, 'Popen') as popen, \
                patch('core.execution.operacao_em_andamento', return_value=False):
            atualizacao.instalar()
            self.assertTrue(fechou.wait(5))
        self.assertEqual(popen.call_args.args[0][0], str(self.pasta / atualizacao.nome_instalador('3.1.0')))
        self.assertEqual(atualizacao.estado()['fase'], 'instalando')

    def test_nao_instala_com_operacao_em_andamento(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / atualizacao.nome_instalador('3.1.0')).write_bytes(CONTEUDO)
        atualizacao._definir(fase='pronto', versao='3.1.0')
        with patch.object(atualizacao, 'pode_instalar', return_value=True), \
                patch.object(atualizacao, '_fechar_app', lambda: None), \
                patch.object(atualizacao.subprocess, 'Popen') as popen, \
                patch('core.execution.operacao_em_andamento', return_value=True):
            with self.assertRaises(ValueError):
                atualizacao.instalar()
        popen.assert_not_called()

    def test_limpar_pasta_ao_abrir(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / 'setup.exe').write_bytes(b'x')
        atualizacao.limpar_pasta(tentativas=1, intervalo=0)
        limite = time.monotonic() + 5
        while self.pasta.exists() and time.monotonic() < limite:
            time.sleep(.02)
        self.assertFalse(self.pasta.exists())


class LancamentoEmEtapasTests(unittest.TestCase):
    def test_consulta_so_a_ultima_versao_oficial(self):
        # O GitHub não devolve pré-lançamentos nem rascunhos em /releases/latest. É isso que permite
        # publicar uma versão como "Pre-release" sem que o atualizador a ofereça a todos.
        self.assertTrue(atualizacao.URL_ULTIMA.endswith(f'/repos/{atualizacao.REPOSITORIO}/releases/latest'))


class ConexaoTests(unittest.TestCase):
    """O GitHub é validado pelo Windows (truststore); sem ele, ou se recusar, vale a validação padrão."""

    def test_usa_a_validacao_do_windows(self):
        with patch('urllib.request.urlopen', return_value='ok') as abrir:
            self.assertEqual(atualizacao._abrir(atualizacao.URL_ULTIMA), 'ok')
        contexto = abrir.call_args.kwargs['context']
        self.assertEqual(type(contexto).__module__.split('.')[0], 'truststore')
        self.assertEqual(contexto.verify_mode, ssl.CERT_REQUIRED)

    def test_sem_truststore_segue_o_padrao(self):
        with patch.object(atualizacao, '_contexto_sistema', return_value=None),                 patch('urllib.request.urlopen', return_value='ok') as abrir:
            atualizacao._abrir(atualizacao.URL_ULTIMA)
        self.assertNotIn('context', abrir.call_args.kwargs)

    def test_certificado_recusado_tenta_o_padrao(self):
        erro = urllib.error.URLError(ssl.SSLCertVerificationError('unable to get issuer certificate'))
        with patch('urllib.request.urlopen', side_effect=[erro, 'ok']) as abrir:
            self.assertEqual(atualizacao._abrir(atualizacao.URL_ULTIMA), 'ok')
        self.assertIn('context', abrir.call_args_list[0].kwargs)
        self.assertNotIn('context', abrir.call_args_list[1].kwargs)

    def test_sem_rede_nao_repete(self):
        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError(OSError('sem rede'))) as abrir:
            with self.assertRaises(urllib.error.URLError):
                atualizacao._abrir(atualizacao.URL_ULTIMA)
        self.assertEqual(abrir.call_count, 1)


class ApiTests(Base):
    def setUp(self):
        super().setUp()
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def test_verificar_nao_expoe_urls_internas(self):
        with self.servir(release('3.1.0')):
            dados = self.client.get('/atualizacao/verificar').json()
        self.assertNotIn('_urls', dados)
        self.assertTrue(dados['disponivel'])

    def test_erros_viram_status_http(self):
        with patch.object(atualizacao, '_abrir', side_effect=OSError('sem rede')):
            self.assertEqual(self.client.get('/atualizacao/verificar').status_code, 502)
        with self.servir(release('3.0.0')):
            self.assertEqual(self.client.post('/atualizacao/baixar').status_code, 409)
        self.assertEqual(self.client.post('/atualizacao/instalar').status_code, 409)


if __name__ == '__main__':
    unittest.main()


class ScriptDeAssinaturaTests(unittest.TestCase):
    """scripts/chave_atualizacao.py assina com qualquer chave do app e recusa as outras."""

    def setUp(self):
        import importlib.util
        caminho = Path(__file__).resolve().parent.parent / 'scripts' / 'chave_atualizacao.py'
        spec = importlib.util.spec_from_file_location('chave_atualizacao', caminho)
        self.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.script)
        self.pasta = Path(tempfile.mkdtemp())
        self.instalador = self.pasta / atualizacao.nome_instalador('3.1.0')
        self.instalador.write_bytes(CONTEUDO)
        patcher = patch.object(atualizacao, 'CHAVES_PUBLICAS', CHAVES)
        patcher.start()
        self.addCleanup(patcher.stop)

    def usar(self, chave):
        pem = self.pasta / 'chave.pem'
        pem.write_bytes(chave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                            serialization.NoEncryption()))
        return patch.dict('os.environ', {'CLIPPRO_CHAVE_ATUALIZACAO': str(pem)})

    def test_assina_com_a_principal_e_com_a_reserva(self):
        sha = hashlib.sha256(CONTEUDO).hexdigest()
        for chave in (CHAVE, RESERVA):
            with self.usar(chave), patch('builtins.print'):
                self.script.assinar(self.instalador, '3.1.0')
            assinatura = (self.pasta / (self.instalador.name + '.sig')).read_text(encoding='ascii')
            self.assertTrue(atualizacao.assinatura_valida('3.1.0', self.instalador.name, sha, assinatura))

    def test_recusa_chave_que_o_app_nao_conhece(self):
        with self.usar(Ed25519PrivateKey.generate()), self.assertRaises(SystemExit):
            self.script.assinar(self.instalador, '3.1.0')
        self.assertFalse((self.pasta / (self.instalador.name + '.sig')).exists())

    def test_gerar_nao_sobrescreve(self):
        destino = self.pasta / 'reserva.pem'
        with patch('builtins.print'):
            self.script.gerar(destino, 'reserva')
        primeira = destino.read_bytes()
        with self.assertRaises(SystemExit):
            self.script.gerar(destino, 'reserva')
        self.assertEqual(destino.read_bytes(), primeira)
