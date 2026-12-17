"""Conta do ChatGPT: login no navegador, renovação, pedidos e a conta na tela, com a OpenAI imitada."""
import base64
import hashlib
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import environment
from api import ia as api_ia
from core import chatgpt, cofre, curation, diagnostico, ia
from core.provedores import ErroProvedor

VAZIO = json.dumps({'momentos': []})
CHAVE_RSA = rsa.generate_private_key(65537, 2048)


def b64(dados):
    return base64.urlsafe_b64encode(dados).rstrip(b'=').decode()


def fluxo(*eventos):
    return httpx.Response(200, text=''.join(f'data: {json.dumps(e)}\n\n' for e in eventos))


def completa(texto=VAZIO):
    return fluxo({'type': 'response.output_text.delta', 'delta': texto[:5]},
                 {'type': 'response.output_text.delta', 'delta': texto[5:]}, {'type': 'response.completed', 'response': {}})


def falha(codigo):
    return fluxo({'type': 'response.failed', 'response': {'error': {'code': codigo, 'message': 'x'}}})


class OpenAIFalsa:
    """Página de login, tokens, modelos e respostas. Cada token de renovação só vale uma vez."""

    def __init__(self):
        self.autorizacoes, self.trocas, self.pedidos, self.revogados = [], [], [], []
        self.respostas, self.renovacao, self.acesso = [], 0, 0
        self.recusar_codigos, self.volta, self.forjada = 0, {}, None
        self.identidade, self.escopo, self.assinar_outra_coisa = {}, chatgpt.ESCOPOS, False
        self.modelos = [{'slug': 'gpt-a', 'display_name': 'GPT A', 'visibility': 'list'},
                        {'slug': 'oculto', 'visibility': 'hide'}, {'slug': 'gpt-b', 'visibility': 'list'}]

    def navegador(self, url):
        """Faz o papel da pessoa: entra, autoriza e o navegador volta para o endereço local."""
        pedido = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        self.autorizacoes.append(pedido)
        volta = {'code': 'codigo', 'state': pedido['state'], 'client_id': 'oaiapp_teste', **self.volta}
        threading.Thread(target=self._voltar, daemon=True,
                         args=(pedido['redirect_uri'], {k: v for k, v in volta.items() if v})).start()
        return True

    def _voltar(self, endereco, volta):
        with httpx.Client(trust_env=False) as navegador:
            self.forjada = navegador.get(endereco, params={'code': 'roubado', 'state': 'outro'}).status_code
            navegador.get(endereco, params=volta)

    def _identidade(self, pedido):
        dados = {'iss': chatgpt.EMISSOR, 'aud': ['oaiapp_teste'], 'exp': time.time() + 60, 'nonce': pedido['nonce'],
                 'sub': 'id-da-conta', **self.identidade}
        base = f"{b64(json.dumps({'alg': 'RS256', 'kid': 'k'}).encode())}.{b64(json.dumps(dados).encode())}"
        assinado = base + ('x' if self.assinar_outra_coisa else '')
        return f'{base}.{b64(CHAVE_RSA.sign(assinado.encode(), padding.PKCS1v15(), hashes.SHA256()))}'

    def _tokens(self, dados):
        self.trocas.append(dados)
        if dados['grant_type'] == 'refresh_token':
            if dados['refresh_token'] != f'renova-{self.renovacao}':
                return httpx.Response(400, json={'error': 'invalid_grant'})
        elif len(self.autorizacoes) <= self.recusar_codigos:
            return httpx.Response(400, json={'error': 'invalid_grant'})
        elif b64(hashlib.sha256(dados['code_verifier'].encode()).digest()) != self.autorizacoes[-1]['code_challenge']:
            return httpx.Response(400, json={'error': 'invalid_request'})
        self.renovacao += 1
        self.acesso += 1
        return httpx.Response(200, json={
            'access_token': f'acesso-{self.acesso}', 'refresh_token': f'renova-{self.renovacao}', 'expires_in': 3600,
            'scope': self.escopo, 'id_token': self._identidade(self.autorizacoes[-1]) if self.autorizacoes else ''})

    def __call__(self, pedido):
        caminho = pedido.url.path
        if caminho.endswith('/token'):
            return self._tokens({k: v[0] for k, v in parse_qs(pedido.content.decode()).items()})
        if caminho.endswith('jwks.json'):
            publica = CHAVE_RSA.public_key().public_numbers()
            return httpx.Response(200, json={'keys': [{'kid': 'k', 'n': b64(publica.n.to_bytes(256, 'big')),
                                                       'e': b64(publica.e.to_bytes(3, 'big'))}]})
        if caminho.endswith('/revoke'):
            self.revogados.append(pedido.content.decode())
            return httpx.Response(200)
        if pedido.headers['authorization'] != f'Bearer acesso-{self.acesso}':
            return httpx.Response(401, json={'detail': 'expirado'})
        if caminho.endswith('/models'):
            return httpx.Response(200, json={'models': self.modelos})
        self.pedidos.append(json.loads(pedido.content))
        return self.respostas.pop(0) if self.respostas else completa()


class ComOpenAIFalsa(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / 'conta.bin'
        self.openai = OpenAIFalsa()
        transporte, cliente = httpx.MockTransport(self.openai), chatgpt.Cliente
        for alvo in (patch.object(chatgpt, 'ARQUIVO', self.arquivo), patch.object(chatgpt, 'PORTA', 0),
                     patch.object(chatgpt, '_http', lambda timeout=0: httpx.Client(transport=transporte)),
                     patch.object(chatgpt, 'Cliente', lambda timeout=5: cliente(timeout, transporte)),
                     patch.object(chatgpt.webbrowser, 'open', self.openai.navegador),
                     patch.dict(chatgpt._acesso, {'token': '', 'vence': 0.0}),
                     patch.object(chatgpt, '_sem_modo_rigido', set())):
            alvo.start()
            self.addCleanup(alvo.stop)

    def entrar(self):
        entrada = chatgpt.Entrada().iniciar()
        self.addCleanup(entrada.cancelar)
        entrada._tarefa.join(20)
        return entrada

    def conectar(self, **extra):
        """Conta já conectada, sem passar pelo login."""
        self.openai.renovacao = 1
        chatgpt._guardar({'maquina': 'urn:uuid:1', 'cliente_id': 'oaiapp_teste', 'renovacao': 'renova-1',
                          'modelos': [{'id': 'gpt-a', 'nome': 'GPT A'}, {'id': 'gpt-b', 'nome': 'gpt-b'}], **extra})


class LoginTests(ComOpenAIFalsa):
    def test_login_guarda_a_conta_cifrada_e_os_modelos_visiveis(self):
        entrada = self.entrar()
        self.assertEqual((entrada.situacao, entrada.mensagem), ('pronto', ''))
        pedido = self.openai.autorizacoes[0]
        self.assertEqual((pedido['client_id'], pedido['agent_name_hint'], pedido['code_challenge_method']),
                         ('dynamic_agent_client', 'Serial ClipPRO', 'S256'))
        self.assertTrue(pedido['redirect_uri'].startswith('http://127.0.0.1:'))
        self.assertEqual(self.openai.forjada, 404, 'a volta sem o state deste login não vale')
        self.assertTrue(chatgpt.conectado())
        self.assertEqual(chatgpt.modelos(), [{'id': 'gpt-a', 'nome': 'GPT A'}, {'id': 'gpt-b', 'nome': 'gpt-b'}])
        self.assertNotIn(b'renova-1', self.arquivo.read_bytes())
        self.assertNotIn('acesso-1', json.dumps(chatgpt._ler()), 'o acesso fica só na memória')

    def test_o_segundo_login_reaproveita_o_registro_do_app(self):
        self.entrar()
        chatgpt.sair()
        self.assertFalse(chatgpt.conectado())
        self.assertEqual(self.entrar().situacao, 'pronto')
        primeiro, segundo = self.openai.autorizacoes
        self.assertEqual((segundo['client_id'], segundo['ext_agent_host_id']), ('oaiapp_teste', primeiro['ext_agent_host_id']))
        self.assertNotIn('agent_name_hint', segundo)

    def test_codigo_recusado_abre_a_pagina_so_mais_uma_vez(self):
        self.openai.recusar_codigos = 1
        self.assertEqual(self.entrar().situacao, 'pronto')
        self.assertEqual(len(self.openai.autorizacoes), 2)
        self.openai.recusar_codigos = 99
        self.assertEqual(self.entrar().situacao, 'erro')
        self.assertEqual(len(self.openai.autorizacoes), 4)

    def test_identidade_que_nao_confere_nao_conecta(self):
        for campo, valor in (('assinar_outra_coisa', True), ('identidade', {'iss': 'https://outro'}),
                             ('identidade', {'aud': 'outro'}), ('identidade', {'nonce': 'outro'}), ('identidade', {'exp': 1})):
            with self.subTest(campo=campo, valor=valor), patch.object(self.openai, campo, valor):
                self.assertEqual(self.entrar().situacao, 'erro')
                self.assertFalse(chatgpt.conectado())

    def test_conta_sem_direito_de_usar_o_plano_tem_frase_propria(self):
        self.openai.volta = {'code': '', 'error': 'access_denied'}
        self.assertIn('não foi autorizado', self.entrar().mensagem)
        self.openai.volta = {}
        with patch.object(self.openai, 'escopo', 'openid'):
            self.assertIn('não liberou', self.entrar().mensagem)
        with patch.object(self.openai, 'modelos', []):
            self.assertIn('não liberou', self.entrar().mensagem)
        self.assertFalse(chatgpt.conectado())

    def test_cancelar_fecha_a_espera_sem_erro(self):
        with patch.object(chatgpt.webbrowser, 'open', return_value=True):
            entrada = chatgpt.Entrada().iniciar()
            entrada.cancelar()
            entrada._tarefa.join(5)
            self.assertFalse(entrada._tarefa.is_alive())
            self.assertEqual(entrada.situacao, 'esperando')
            with patch.object(chatgpt, 'ESPERA_LOGIN', 0):
                self.assertEqual(self.entrar().situacao, 'erro')


class AcessoTests(ComOpenAIFalsa):
    def test_renova_uma_vez_e_guarda_o_token_novo(self):
        self.conectar()
        resultados = []
        tarefas = [threading.Thread(target=lambda: resultados.append(chatgpt.acesso())) for _ in range(5)]
        for tarefa in tarefas:
            tarefa.start()
        for tarefa in tarefas:
            tarefa.join(10)
        self.assertEqual((resultados, len(self.openai.trocas)), (['acesso-1'] * 5, 1))
        self.assertEqual(chatgpt._ler()['renovacao'], 'renova-2')
        self.assertNotIn('scope', self.openai.trocas[0])

    def test_login_vencido_pede_para_entrar_de_novo(self):
        self.conectar(renovacao='antiga')
        with self.assertRaises(ErroProvedor) as erro:
            chatgpt.acesso()
        self.assertEqual((erro.exception.tipo, erro.exception.passageira, chatgpt.conectado()), ('login', False, False))
        self.assertEqual(chatgpt._ler()['cliente_id'], 'oaiapp_teste')

    def test_openai_fora_do_ar_nao_desconecta(self):
        self.conectar()
        fora = httpx.MockTransport(lambda _: httpx.Response(503))
        with patch.object(chatgpt, '_http', lambda timeout=0: httpx.Client(transport=fora)), \
                self.assertRaises(ErroProvedor) as erro:
            chatgpt.acesso()
        self.assertEqual((erro.exception.tipo, chatgpt.conectado()), ('lotado', True))

    def test_sair_revoga_e_apaga_mesmo_sem_internet(self):
        self.conectar()
        chatgpt.sair()
        self.assertIn('renova-1', self.openai.revogados[0])
        self.conectar()

        def sem_rede(_):
            raise httpx.ConnectError('sem rede')
        with patch.object(chatgpt, '_http', lambda timeout=0: httpx.Client(transport=httpx.MockTransport(sem_rede))):
            chatgpt.sair()
        self.assertFalse(chatgpt.conectado())

    def test_arquivo_estragado_vale_como_desconectado(self):
        self.arquivo.write_bytes(b'lixo')
        self.assertFalse(chatgpt.conectado())
        grande = b'x' * 9000
        self.assertEqual(cofre.decifrar(cofre.cifrar(grande)), grande)


class PedidoTests(ComOpenAIFalsa):
    FORMATO = curation.Resposta.model_json_schema()

    def setUp(self):
        super().setUp()
        self.conectar()

    def pedir(self, *respostas):
        self.openai.respostas = list(respostas)
        with chatgpt.Cliente() as cliente:
            return cliente.chat(model='gpt-a', format=self.FORMATO, options={'temperature': 0.1}, think=False,
                                messages=[{'role': 'system', 'content': 'Regras'}, {'role': 'user', 'content': 'Falas'}])

    def test_pedido_leva_so_o_que_este_caminho_aceita(self):
        self.assertEqual(self.pedir(), {'message': {'content': VAZIO}})
        corpo = self.openai.pedidos[0]
        self.assertEqual(set(corpo), {'model', 'store', 'stream', 'input', 'instructions', 'text'})
        self.assertEqual((corpo['store'], corpo['stream'], corpo['instructions']), (False, True, 'Regras'))
        self.assertEqual(corpo['input'], [{'role': 'user', 'content': 'Falas'}])
        formato = corpo['text']['format']
        self.assertEqual((formato['strict'], formato['schema']['additionalProperties']), (True, False))

    def test_schema_recusado_no_modo_rigido_segue_no_flexivel_e_nao_tenta_de_novo(self):
        self.pedir(httpx.Response(400, json={'error': {'code': 'invalid_json_schema', 'message': 'strict'}}))
        self.pedir()
        self.assertEqual([p['text']['format']['strict'] for p in self.openai.pedidos], [True, False, False])
        with self.assertRaises(ErroProvedor) as erro:
            self.pedir(httpx.Response(400, json={'detail': 'outro motivo'}))
        self.assertEqual(erro.exception.tipo, 'recusou')

    def test_acesso_recusado_renova_uma_vez(self):
        chatgpt.acesso()
        self.openai.acesso += 1
        self.assertEqual(self.pedir()['message']['content'], VAZIO)
        with self.assertRaises(ErroProvedor) as erro:
            self.pedir(httpx.Response(401), httpx.Response(401))
        self.assertEqual(erro.exception.tipo, 'login')

    def test_cada_falha_tem_o_seu_tipo_e_so_a_passageira_espera(self):
        limite = 'subscription_sharing_usage_limit_exceeded'
        casos = ((httpx.Response(429, json={'error': {'code': limite}}), 'limite_plano', False),
                 (falha(limite), 'limite_plano', False),
                 (httpx.Response(403, json={'error': {'code': 'subscription_sharing_user_not_eligible'}}), 'sem_plano', False),
                 (httpx.Response(429, headers={'retry-after': '7'}), 'limite', True),
                 (httpx.Response(503, json={'detail': 'x'}), 'lotado', True), (falha('server_error'), 'lotado', True),
                 (httpx.Response(404), 'modelo', False),
                 (fluxo({'type': 'response.output_text.delta', 'delta': VAZIO}), 'conexao', True),
                 (completa(''), 'sem_resposta', None),
                 (fluxo({'type': 'response.incomplete', 'response': {}}), 'sem_resposta', None))
        for resposta, tipo, passageira in casos:
            with self.subTest(tipo=tipo, status=resposta.status_code):
                with self.assertRaises(ErroProvedor) as erro:
                    self.pedir(resposta)
                self.assertEqual(erro.exception.tipo, tipo)
                self.assertNotIn('provedor.', str(erro.exception))
                if passageira is not None:
                    self.assertEqual(erro.exception.passageira, passageira)
                if tipo == 'limite':
                    self.assertEqual(erro.exception.esperar, 7)


class ContaNaApiTests(ComOpenAIFalsa):
    def setUp(self):
        super().setUp()
        for alvo in (patch.object(ia, 'CONFIG_PATH', self.arquivo.with_name('config_ia.json')),
                     patch.object(ia, 'memoria_gpu_gb', return_value=8.0),
                     patch.object(ia, 'modelos_instalados', return_value=[]),
                     patch.object(cofre, 'ler', return_value=None), patch.object(api_ia, 'ESPERA_NOVO_TESTE', 0),
                     patch.dict(api_ia._login, {'entrada': None})):
            alvo.start()
            self.addCleanup(alvo.stop)
        app = FastAPI()
        app.include_router(api_ia.router, prefix='/api')
        app.include_router(environment.router, prefix='/api')
        self.client = TestClient(app)

    def usar(self, modelo='gpt-a'):
        return self.client.put('/api/ia/chatgpt', json={'modelo': modelo})

    def test_do_login_ate_a_curadoria(self):
        self.assertEqual(self.client.get('/api/ia').json()['chatgpt'],
                         {'id': 'chatgpt', 'nome': 'ChatGPT', 'conectado': False, 'modelos': [], 'modelo': '', 'entrando': False})
        self.assertEqual(self.usar().status_code, 422, 'sem login')
        self.client.post('/api/ia/chatgpt/login')
        api_ia._login['entrada']._tarefa.join(20)
        self.assertEqual(self.client.get('/api/ia/chatgpt/login').json(), {'situacao': 'pronto', 'mensagem': ''})
        resposta = self.usar('gpt-b')
        self.assertEqual((resposta.status_code, resposta.json()['provedor'], resposta.json()['chatgpt']['modelo']),
                         (200, 'chatgpt', 'gpt-b'))
        self.assertEqual(self.client.get('/api/ia/estado').json(),
                         {'servico': 'ChatGPT', 'modelo': 'gpt-b', 'conta': True, 'pronto': True})
        with ia.cliente(timeout=5) as cliente:
            self.assertEqual(cliente.chat(model=ia.modelo(), messages=[])['message']['content'], VAZIO)
        textos = resposta.text + diagnostico.gerar() + json.dumps(self.client.get('/api/ambiente').json())
        self.assertIn('ChatGPT account, connected', textos)
        for segredo in ('renova-', 'acesso-', 'oaiapp_teste', 'id-da-conta'):
            self.assertNotIn(segredo, textos)

    def test_modelo_que_falha_no_teste_nao_passa_a_valer(self):
        self.conectar()
        self.assertEqual(self.usar('gpt-que-saiu').status_code, 422)
        self.openai.respostas = [completa('Claro! Aqui vão:')]
        self.assertEqual(self.usar().status_code, 422)
        self.openai.respostas = [httpx.Response(503), httpx.Response(503)]
        self.assertEqual(self.usar().status_code, 503)
        self.assertEqual(ia.carregar().provedor, ia.LOCAL)

    def test_sair_volta_para_a_ia_local(self):
        self.conectar()
        self.usar()
        for provedor in ('ollama', 'chatgpt'):
            self.assertEqual(self.client.put('/api/ia/provedor', json={'provedor': provedor}).json()['provedor'], provedor)
        resposta = self.client.delete('/api/ia/chatgpt').json()
        self.assertEqual((resposta['provedor'], resposta['chatgpt']['conectado']), ('ollama', False))
        self.assertEqual(self.client.put('/api/ia/provedor', json={'provedor': 'chatgpt'}).status_code, 422)

    def test_a_conta_nao_muda_no_meio_de_uma_geracao(self):
        self.conectar()
        with patch.dict('core.config.estado_pipeline', {'executando': True}):
            codigos = [self.client.post('/api/ia/chatgpt/login').status_code, self.usar().status_code,
                       self.client.delete('/api/ia/chatgpt').status_code]
        self.assertEqual((codigos, chatgpt.conectado()), ([409] * 3, True))
        self.assertEqual(self.client.delete('/api/ia/servico/chatgpt').status_code, 422, 'a conta não é uma API Key')


if __name__ == '__main__':
    unittest.main()
