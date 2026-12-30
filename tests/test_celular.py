"""Acesso pelo celular: quem entra, o que alcança e o que continua só no PC."""
import asyncio
import itertools
import json
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import porta_celular
from api.porta_celular import PortaDoCelular, permitido, usa_arquivo_do_pc
from core import rede
from core import celular as modulo
from core.celular import Celular, CodigoRecusado, nome_do_aparelho
from core.painel import Painel
from core.servidor_celular import ServidorCelular
from main import app

HOST = '192.168.0.10:8770'
ORIGEM = {'origin': f'http://{HOST}'}


class ComPasta(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / 'config_celular.json'
        self.celular = Celular(self.arquivo)


class PareamentoTests(ComPasta):
    def test_codigo_vale_uma_vez(self):
        codigo = self.celular.novo_codigo()
        chave = self.celular.conectar(codigo, '192.168.0.20', 'Mozilla/5.0 (iPhone) Version/17 Safari/604')
        self.assertIsNotNone(self.celular.aparelho_da_chave(chave))
        self.assertEqual(self.celular.aparelhos()[0]['nome'], 'iPhone · Safari')
        self.assertTrue(self.celular.aparelhos()[0]['agora'])
        self.assertEqual(self.celular.segundos_do_codigo(), 0)
        with self.assertRaises(CodigoRecusado):
            self.celular.conectar(codigo)

    def test_saiu_do_app_deixa_de_contar_como_em_uso(self):
        chave = self.celular.conectar(self.celular.novo_codigo())
        identificador = self.celular.aparelhos()[0]['id']
        self.celular._vistos[identificador] -= modulo.RECENTE + 1
        self.assertFalse(self.celular.aparelhos()[0]['agora'])
        # Tela bloqueada: a chave continua valendo, mas o pedido não conta como uso.
        self.assertEqual(self.celular.aparelho_da_chave(chave, em_uso=False), identificador)
        self.assertFalse(self.celular.aparelhos()[0]['agora'])
        self.celular.aparelho_da_chave(chave)
        self.assertTrue(self.celular.aparelhos()[0]['agora'])

    def test_ler_o_qr_de_novo_nao_repete_o_aparelho(self):
        chave = self.celular.conectar(self.celular.novo_codigo())
        self.assertEqual(self.celular.conectar(self.celular.novo_codigo(), chave_atual=chave), chave)
        self.assertEqual(len(self.celular.aparelhos()), 1)
        self.assertEqual(self.celular.segundos_do_codigo(), 0)
        with self.assertRaises(CodigoRecusado):
            self.celular.conectar('errado', chave_atual=chave)
        self.celular.desconectar(self.celular.aparelhos()[0]['id'])
        self.assertNotEqual(self.celular.conectar(self.celular.novo_codigo(), chave_atual=chave), chave)

    def test_sem_a_chave_o_celular_lembrado_troca_de_chave_e_nao_se_repete(self):
        antiga = self.celular.conectar(self.celular.novo_codigo())
        outro = self.celular.conectar(self.celular.novo_codigo())
        identificador = self.celular.aparelho_da_chave(antiga)
        nova = self.celular.conectar(self.celular.novo_codigo(), conhecido=identificador)
        self.assertEqual(self.celular.aparelho_da_chave(nova), identificador)
        self.assertIsNone(self.celular.aparelho_da_chave(antiga))
        self.assertIsNotNone(self.celular.aparelho_da_chave(outro))
        self.assertEqual(len(self.celular.aparelhos()), 2)
        # Lembrar o identificador não substitui o código, e um já removido entra como novo.
        with self.assertRaises(CodigoRecusado):
            self.celular.conectar('errado', conhecido=identificador)
        self.celular.desconectar(identificador)
        for estranho in (identificador, 5, ['x'], None):
            self.assertNotEqual(self.celular.aparelho_da_chave(self.celular.conectar(self.celular.novo_codigo(), conhecido=estranho)), identificador)

    def test_codigo_vencido_trocado_ou_vazio_e_recusado(self):
        antigo = self.celular.novo_codigo()
        self.celular.novo_codigo()
        for codigo in (antigo, '', None, 'x' * 5000, 'ação'):
            with self.subTest(codigo=str(codigo)[:10]), self.assertRaises(CodigoRecusado):
                self.celular.conectar(codigo, str(codigo)[:5])
        codigo = self.celular.novo_codigo()
        with patch.object(modulo.time, 'monotonic', return_value=time.monotonic() + modulo.VALIDADE_CODIGO + 1), \
                self.assertRaises(CodigoRecusado):
            self.celular.conectar(codigo)
        with self.assertRaises(CodigoRecusado):  # Sem código nenhum, nem o hash vazio entra.
            Celular(self.arquivo).conectar('')

    def test_limite_de_tentativas_por_endereco(self):
        codigo = self.celular.novo_codigo()
        for _ in range(modulo.MAXIMO_TENTATIVAS):
            with self.assertRaises(CodigoRecusado) as erro:
                self.celular.conectar('errado', '192.168.0.66')
            self.assertEqual(erro.exception.motivo, 'codigo')
        with self.assertRaises(CodigoRecusado) as erro:
            self.celular.conectar(codigo, '192.168.0.66')
        self.assertEqual(erro.exception.motivo, 'tentativas')
        # Outro aparelho da casa continua podendo conectar.
        self.assertTrue(self.celular.conectar(codigo, '192.168.0.20'))

    def test_o_arquivo_guarda_so_o_hash_e_vale_depois_de_reabrir(self):
        chave = self.celular.conectar(self.celular.novo_codigo())
        self.assertNotIn(chave, self.arquivo.read_text(encoding='utf-8'))
        reaberto = Celular(self.arquivo)
        identificador = reaberto.aparelho_da_chave(chave)
        self.assertIsNotNone(identificador)
        self.assertEqual(reaberto.cookie, self.celular.cookie)
        self.assertTrue(reaberto.desconectar(identificador))
        self.assertFalse(reaberto.desconectar(identificador))
        self.assertIsNone(reaberto.aparelho_da_chave(chave))
        self.assertIsNone(Celular(self.arquivo).aparelho_da_chave(chave))

    def test_arquivo_estragado_volta_desligado(self):
        for conteudo in ('', '[]', '{"ligado": 1, "aparelhos": [{"id": 3}], "porta": "x", "id": "../"}'):
            with self.subTest(conteudo=conteudo):
                self.arquivo.write_text(conteudo, encoding='utf-8')
                lido = Celular(self.arquivo)
                self.assertFalse(lido.ligado)
                self.assertEqual(lido.aparelhos(), [])
                self.assertIsNone(lido.porta)
                self.assertRegex(lido.cookie, r'^clippro_[0-9a-f]{8}$')

    def test_maximo_de_aparelhos_tira_o_parado_ha_mais_tempo(self):
        chaves = [self.celular.conectar(self.celular.novo_codigo()) for _ in range(modulo.MAXIMO_APARELHOS)]
        self.celular._vistos = {a['id']: indice for indice, a in enumerate(self.celular._dados['aparelhos'])}
        self.celular.conectar(self.celular.novo_codigo())
        self.assertEqual(len(self.celular.aparelhos()), modulo.MAXIMO_APARELHOS)
        self.assertIsNone(self.celular.aparelho_da_chave(chaves[0]))
        self.assertIsNotNone(self.celular.aparelho_da_chave(chaves[1]))

    def test_conexoes_no_mesmo_instante_ficam_na_ordem_de_chegada(self):
        # O relógio do Windows anda em passos: dois aparelhos podem receber a mesma hora.
        passos = itertools.count()
        for nome, relogio in (('parado', lambda: 1000.0), ('em passos', lambda: 1000.0 + next(passos) // 3)):
            with self.subTest(relogio=nome), patch.object(modulo, 'time', SimpleNamespace(time=relogio, monotonic=time.monotonic)):
                celular = Celular(self.arquivo.with_name(f'{nome}.json'))
                chaves = [celular.conectar(celular.novo_codigo()) for _ in range(modulo.MAXIMO_APARELHOS + 1)]
                donos = [celular.aparelho_da_chave(chave, em_uso=False) for chave in chaves]
                self.assertIsNone(donos[0])
                self.assertEqual([a['id'] for a in celular.aparelhos()], donos[1:])

    def test_nome_do_aparelho(self):
        self.assertEqual(nome_do_aparelho('Mozilla/5.0 (Linux; Android 10; K) Chrome/143.0 Mobile Safari/537'), 'Android · Chrome')
        self.assertEqual(nome_do_aparelho(None), '')


class RedeTests(unittest.TestCase):
    def test_so_placas_de_verdade_e_a_em_uso_primeiro(self):
        placas = [('192.168.56.1', 6, False, 5),    # máquina virtual: sem gateway
                  ('100.90.1.2', 53, True, 1),      # VPN
                  ('10.8.0.2', 53, True, 1),        # VPN com endereço de rede local
                  ('200.10.20.30', 6, True, 1),     # endereço público: nunca
                  ('192.168.137.1', 71, False, 1),  # o PC cria a rede (ponto de acesso do Windows)
                  ('192.168.0.11', 71, True, 50), ('192.168.0.10', 6, True, 25)]
        with patch.object(rede, '_adaptadores', return_value=placas), patch.object(rede, '_da_rota_em_uso', return_value=placas):
            self.assertEqual(rede.enderecos(), [{'ip': '192.168.0.10', 'tipo': 'cabo'}, {'ip': '192.168.0.11', 'tipo': 'wifi'},
                                                {'ip': '192.168.137.1', 'tipo': 'ponto'}])

    def test_a_consulta_de_verdade_responde(self):
        for item in rede.enderecos():
            self.assertTrue(rede.eh_local(item['ip']))
        self.assertFalse(rede.eh_local('não é ip'))


class PortaTests(ComPasta):
    def setUp(self):
        super().setUp()
        self.porta = PortaDoCelular(app, self.celular, HOST)
        self.cliente = TestClient(self.porta, base_url=f'http://{HOST}')

    def conectar(self):
        resposta = self.cliente.post('/conectar', json={'codigo': self.celular.novo_codigo()}, headers=ORIGEM)
        self.assertEqual(resposta.status_code, 200)
        return resposta

    def test_sem_chave_nada_responde(self):
        rotas = [('GET', r) for r in ('/', '/api/status', '/api/clips', '/videos/corte.mp4', '/api/celular', '/openapi.json')]
        for metodo, rota in [*rotas, ('POST', '/api/iniciar-pipeline'), ('DELETE', '/api/fila/itens/1')]:
            with self.subTest(rota=rota):
                self.assertEqual(self.cliente.request(metodo, rota, headers=ORIGEM).status_code, 401)
        self.cliente.cookies.set(self.celular.cookie, 'inventada')
        self.assertEqual(self.cliente.get('/api/status').status_code, 401)
        self.assertIn('QR Code', self.cliente.get('/').text)

    def test_conectar_guarda_a_chave_num_cookie_que_a_pagina_nao_le(self):
        cookie = self.conectar().headers['set-cookie'].lower()
        for parte in ('httponly', 'samesite=strict', 'path=/', 'max-age='):
            self.assertIn(parte, cookie)
        self.assertEqual(self.cliente.get('/api/status').status_code, 200)

    def test_tela_bloqueada_e_qr_lido_de_novo_pela_porta(self):
        self.conectar()
        aparelho = self.celular.aparelhos()[0]['id']
        self.celular._vistos[aparelho] = 0
        self.assertEqual(self.cliente.get('/api/status', headers={'X-Fora-Da-Tela': '1'}).status_code, 200)
        self.assertFalse(self.celular.aparelhos()[0]['agora'])
        self.conectar()
        self.assertEqual([(a['id'], a['agora']) for a in self.celular.aparelhos()], [(aparelho, True)])
        self.cliente.cookies.clear()
        corpo = {'codigo': self.celular.novo_codigo(), 'aparelho': aparelho}
        self.assertEqual(self.cliente.post('/conectar', json=corpo, headers=ORIGEM).json(), {'aparelho': aparelho})
        self.assertEqual(len(self.celular.aparelhos()), 1)
        self.assertEqual(self.cliente.get('/api/status').status_code, 200)

    def test_codigo_errado_diz_o_que_fazer(self):
        for corpo in ({'codigo': 'errado'}, {}, []):
            resposta = self.cliente.post('/conectar', json=corpo, headers=ORIGEM)
            self.assertEqual(resposta.status_code, 403)
            self.assertIn('QR Code', resposta.json()['detail'])
            self.assertNotIn('set-cookie', resposta.headers)

    def test_so_o_endereco_certo_e_a_propria_pagina(self):
        self.conectar()
        self.assertEqual(self.cliente.get('/api/status', headers={'host': 'site.example'}).status_code, 421)
        for origem in ({}, {'origin': 'http://site.example'}, {'origin': 'http://127.0.0.1:5173'}):
            with self.subTest(origem=origem):
                self.assertEqual(self.cliente.post('/api/stop-pipeline', headers=origem).status_code, 403)
        self.assertEqual(self.cliente.post('/api/stop-pipeline', headers=ORIGEM).status_code, 200)

    def test_o_que_e_do_pc_continua_no_pc(self):
        self.conectar()
        negadas = [('GET', '/api/celular'), ('PUT', '/api/celular'), ('POST', '/api/celular/codigo'), ('PUT', '/api/ia/servico'),
                   ('DELETE', '/api/ia/servico/gemini'), ('PUT', '/api/transcricao/servico'), ('POST', '/api/ia/chatgpt/login'),
                   ('POST', '/api/deletar-selecionados'), ('DELETE', '/api/revisao/cache'), ('POST', '/api/selecionar-video'),
                   ('POST', '/api/abrir-pasta-exportados'), ('POST', '/api/atualizacao/baixar'), ('POST', '/api/atualizacao/instalar'),
                   ('GET', '/api/diagnostico'), ('GET', '/api/ambiente'), ('PUT', '/api/social'), ('POST', '/api/capcut/enviar'),
                   ('PUT', '/api/interface'), ('GET', '/docs'), ('GET', '/openapi.json'), ('PATCH', '/api/status'),
                   ('GET', '/videos/..%2Fconfig_ia.json'), ('GET', '/videos/pasta/corte.mp4'), ('GET', '//api/ambiente')]
        for metodo, rota in negadas:
            with self.subTest(metodo=metodo, rota=rota):
                resposta = self.cliente.request(metodo, f'http://{HOST}{rota}', headers=ORIGEM)
                self.assertEqual(resposta.status_code, 403, resposta.text[:200])

    def test_rota_nova_do_app_nao_aparece_sozinha_no_celular(self):
        """As rotas liberadas são estas. Uma rota que mude de situação precisa ser decidida, não descoberta."""
        mudancas = {(m, r.path) for r in _rotas(app) for m in r.methods - {'GET', 'HEAD', 'OPTIONS'}
                    if permitido(m, r.path.replace('{identificador}', 'a' * 32).replace('{numero}', '0'))}
        self.assertEqual(mudancas, {
            ('POST', '/api/iniciar-pipeline'), ('POST', '/api/stop-pipeline'), ('POST', '/api/gerar-preview'), ('POST', '/api/estimativa'),
            ('POST', '/api/studio-config'), ('POST', '/api/studio/planos-preview'), ('POST', '/api/publicacao/sugerir'),
            ('POST', '/api/publicacao/salvar'), ('POST', '/api/exportar-selecionados'), ('POST', '/api/interface/erro'), ('POST', '/api/painel'),
            ('POST', '/api/fila/itens'), ('POST', '/api/fila/limpar'), ('POST', '/api/fila/iniciar'), ('POST', '/api/fila/pausar'),
            ('POST', '/api/fila/parar'), ('POST', '/api/fila/itens/{identificador}/mover'), ('POST', '/api/fila/itens/{identificador}/repetir'),
            ('PUT', '/api/fila/itens/{identificador}'), ('DELETE', '/api/fila/itens/{identificador}'),
            ('POST', '/api/revisao/clips/{identificador}'), ('POST', '/api/revisao/clips/{identificador}/pessoa'),
            ('POST', '/api/revisao/clips/{identificador}/fala'), ('POST', '/api/revisao/audios'),
            ('PUT', '/api/marca'), ('PUT', '/api/marca/imagem'), ('PUT', '/api/marca/perfil'), ('DELETE', '/api/marca/perfil'),
            ('POST', '/api/livre/takes'), ('DELETE', '/api/livre/takes'), ('DELETE', '/api/livre/takes/{identificador}'), ('PUT', '/api/livre/ordem'),
            ('POST', '/api/livre/montar'), ('POST', '/api/livre/cancelar'), ('POST', '/api/livre/voltar'), ('POST', '/api/livre/fotos'),
            ('POST', '/api/livre/cenas/{numero}'), ('POST', '/api/livre/cenas/{numero}/amostra')})

    def test_arquivo_escolhido_no_pc_pode_ser_usado_pelo_celular(self):
        self.conectar()
        arquivo, outro = r'C:\videos\live.mp4', r'C:\videos\outro.mp4'

        def publicar(mudancas):
            return self.cliente.post('/api/painel', json={'mudancas': mudancas}, headers=ORIGEM).status_code
        with patch('api.porta_celular.painel', Painel()) as painel, patch('api.painel.painel', painel), \
                patch('api.routes.executar_pipeline_background') as geracao:
            # O celular não põe um arquivo nos controles, de jeito nenhum.
            for mudancas in ({'entrada': arquivo}, {'trechos': {'entrada': '', 'lista': [], 'videos': [arquivo]}},
                             {'fila': {'campos': [{'entrada': arquivo}]}}, {'foco': {'fonte': arquivo}}):
                self.assertEqual(publicar(mudancas), 403, mudancas)
            self.assertEqual(publicar({'entrada': [arquivo]}), 200)
            self.assertEqual(painel.videos(), set())
            painel.mudar({'entrada': arquivo})
            self.assertEqual(publicar({'trechos': {'entrada': arquivo, 'lista': [], 'videos': []}}), 200)
            iniciar = [self.cliente.post('/api/iniciar-pipeline', json={'entrada': e}, headers=ORIGEM).status_code for e in (outro, arquivo)]
            self.assertEqual(iniciar, [403, 200])
            self.assertEqual(geracao.call_args.args[0], arquivo)
            from core.execution import finalizar_execucao
            finalizar_execucao(geracao.call_args.args[2])
        with patch('api.porta_celular.fila') as fila:
            fila.status.return_value = {'itens': [{'entrada': arquivo, 'opcoes': {'trechos': None}}]}
            self.assertFalse(usa_arquivo_do_pc({'entrada': arquivo}))
            self.assertTrue(usa_arquivo_do_pc({'entrada': outro}))

    def test_pelo_celular_so_links(self):
        self.conectar()
        with patch('api.routes.executar_pipeline_background') as geracao:
            for entrada in (r'C:\Users\alguem\video.mp4', '//servidor/pasta/video.mp4', 'file:///C:/video.mp4', '"D:/video.mp4"'):
                with self.subTest(entrada=entrada):
                    resposta = self.cliente.post('/api/iniciar-pipeline', json={'entrada': entrada}, headers=ORIGEM)
                    self.assertEqual(resposta.status_code, 403)
                    self.assertIn('link', resposta.json()['detail'])
            geracao.assert_not_called()
            resposta = self.cliente.post('/api/iniciar-pipeline', json={'entrada': 'https://www.twitch.tv/videos/1'}, headers=ORIGEM)
            self.assertEqual(resposta.status_code, 200)
            from core.execution import finalizar_execucao
            finalizar_execucao(geracao.call_args.args[2])
        self.assertTrue(usa_arquivo_do_pc({'trechos': [{'fonte': 'C:/a.mp4'}]}))
        self.assertFalse(usa_arquivo_do_pc({'entrada': ' youtube.com/watch?v=1 ', 'trechos': [{'fonte': None}]}))
        self.assertEqual(self.cliente.post('/api/estimativa', content=b'{', headers=ORIGEM).status_code, 400)

    def test_a_entrada_do_titulo_temporario_nao_e_um_video(self):
        self.conectar()
        titulo = {'tipo': 'texto', 'inicio': 1, 'fim': 3, 'texto': 'Olha isso', 'entrada': 'descendo'}
        corpo = {'revisao': 0, 'legendas': [], 'inicio': 0, 'fim': 9, 'efeitos': [titulo]}
        # 404: o pedido chegou ao app, que não tem este corte.
        self.assertEqual(self.cliente.post(f"/api/revisao/clips/{'a' * 32}", json=corpo, headers=ORIGEM).status_code, 404)
        self.assertEqual(self.cliente.post('/api/iniciar-pipeline', json={'entrada': 'descendo'}, headers=ORIGEM).status_code, 403)

    def test_o_modo_livre_inteiro_funciona_pelo_celular(self):
        from core.livre import Livre
        livre = Livre(self.arquivo.parent / 'livre')
        self.conectar()
        medidas = {'duracao': 10., 'largura': 1080, 'altura': 1920, 'fps': 30.}
        pedir = lambda metodo, rota, **mais: self.cliente.request(metodo, f'/api/livre{rota}', headers=ORIGEM, **mais)  # noqa: E731
        with patch('api.livre.livre', livre), patch('core.livre._medir', return_value=medidas), \
                patch('core.livre._fotografar', lambda caminho, duracao, destino, **_: Path(destino).write_bytes(b'jpg')):
            self.assertEqual(pedir('GET', '/cabe', params={'nome': 'IMG_1.MOV', 'tamanho': 5, 'envio': 'a' * 32}).json(), {'recebido': False})
            for letra in 'ab':   # um vídeo passa do que vale para os outros envios
                with patch.object(porta_celular, 'MAXIMO_ENVIO', 10):
                    resposta = pedir('POST', '/takes', params={'nome': 'IMG_1.MOV', 'envio': letra * 32}, content=b'video' * 1000)
                self.assertEqual(resposta.status_code, 200, resposta.text)
            self.assertEqual(pedir('PUT', '/ordem', json={'ids': ['b' * 32, 'a' * 32]}).json()['takes'][0]['id'], 'b' * 32)
            self.assertEqual(pedir('GET', f"/takes/{'a' * 32}/miniatura").content, b'jpg')
            # 404 e 409: chegaram ao app, que ainda não tem um vídeo pronto.
            self.assertEqual([pedir('GET', '/cenas/0/miniatura').status_code, pedir('POST', '/cenas/0', json={'forma': 'nenhuma'}).status_code,
                              pedir('POST', '/cenas/0/amostra', json={'forma': 'foto'}).status_code, pedir('POST', '/fotos', content=b'x').status_code],
                             [404, 409, 409, 409])
            self.assertEqual(len(pedir('DELETE', f"/takes/{'b' * 32}").json()['takes']), 1)
            self.assertEqual(pedir('DELETE', '/takes').json()['takes'], [])
            self.assertEqual(pedir('POST', '/montar', json={'idioma': 'pt'}).status_code, 409)
            with patch.object(porta_celular, 'TAMANHO_TAKE', 10):
                self.assertEqual(pedir('POST', '/takes', params={'nome': 'a.mov'}, content=b'x' * 11).status_code, 413)

    def _enviar_um_take(self, chegadas, **mais):
        """Um envio pela porta, com o que ``chegadas`` devolve a cada vez que o app pede mais. Devolve o que o app recebeu."""
        recebidos = []

        async def aplicativo(scope, receive, send):
            while True:
                mensagem = await receive()
                recebidos.append(mensagem.get('body', mensagem['type']))
                if not mensagem.get('more_body'):
                    return
        chave = self.celular.conectar(self.celular.novo_codigo())
        scope = {'type': 'http', 'method': 'POST', 'path': '/api/livre/takes', 'query_string': b'', 'client': ('192.168.0.20', 1),
                 'headers': [(b'host', HOST.encode()), (b'origin', f'http://{HOST}'.encode()), (b'content-length', b'99'),
                             (b'cookie', f'{self.celular.cookie}={chave}'.encode())]}
        porta = PortaDoCelular(aplicativo, self.celular, HOST)
        asyncio.run(porta(scope, lambda: chegadas(porta), None))
        return recebidos

    def test_desconectar_ou_desligar_para_o_envio_no_meio(self):
        def tirar(porta):
            self.celular.desconectar(self.celular.aparelhos()[0]['id'])

        def fechar(porta):
            porta.aberta = False
        for acao in (tirar, fechar):
            with self.subTest(acao=acao.__name__):
                vezes = itertools.count()

                async def chegar(porta, acao=acao, vezes=vezes):
                    if next(vezes) == 1:
                        acao(porta)
                    return {'type': 'http.request', 'body': b'1', 'more_body': True}
                self.assertEqual(self._enviar_um_take(chegar), [b'1', 'http.disconnect'])

    def test_celular_que_sumiu_no_meio_do_envio_nao_prende_o_app(self):
        async def nunca(porta):
            await asyncio.sleep(3600)
        with patch.object(porta_celular, 'ENVIO_PARADO', 1):
            self.assertEqual(self._enviar_um_take(nunca), ['http.disconnect'])

    def test_envios_grandes_sao_recusados(self):
        self.conectar()
        with patch.object(porta_celular, 'MAXIMO_ENVIO', 10), patch.object(porta_celular, 'MAXIMO_JSON', 10):
            self.assertEqual(self.cliente.put('/api/marca/imagem', content=b'x' * 11, headers=ORIGEM).status_code, 413)
            self.assertEqual(self.cliente.put('/api/marca/imagem', content=iter([b'x']), headers=ORIGEM).status_code, 413)
            self.assertEqual(self.cliente.post('/api/estimativa', content=b' ' * 11, headers=ORIGEM).status_code, 413)

    def test_desconectar_vale_na_hora(self):
        self.conectar()
        self.assertEqual(self.cliente.get('/api/status').status_code, 200)
        self.celular.desconectar(self.celular.aparelhos()[0]['id'])
        self.assertEqual(self.cliente.get('/api/status').status_code, 401)

    def test_desconectar_corta_o_video_que_esta_passando(self):
        enviados = []

        async def video(scope, receive, send):
            await send({'type': 'http.response.start', 'status': 200, 'headers': []})
            await send({'type': 'http.response.body', 'body': b'1', 'more_body': True})
            self.celular.desconectar(self.celular.aparelhos()[0]['id'])
            await send({'type': 'http.response.body', 'body': b'2', 'more_body': True})

        async def send(mensagem):
            enviados.append(mensagem.get('body'))
        chave = self.celular.conectar(self.celular.novo_codigo())
        scope = {'type': 'http', 'method': 'GET', 'path': '/videos/a.mp4', 'query_string': b'', 'client': ('192.168.0.20', 1),
                 'headers': [(b'host', HOST.encode()), (b'cookie', f'{self.celular.cookie}={chave}'.encode())]}
        with self.assertRaises(porta_celular.AparelhoDesconectado):
            asyncio.run(PortaDoCelular(video, self.celular, HOST)(scope, None, send))
        self.assertEqual(enviados, [None, b'1'])

    def test_cabecalhos_de_protecao(self):
        self.conectar()
        for rota in ('/api/status', '/conectar'):
            resposta = self.cliente.get(rota)
            self.assertEqual(resposta.headers['x-frame-options'], 'DENY')
            self.assertEqual(resposta.headers['referrer-policy'], 'no-referrer')
        self.assertIn("default-src 'none'", self.cliente.get('/conectar').headers['content-security-policy'])


def _rotas(aplicativo):
    """Rotas do app com o caminho completo, inclusive as dos roteadores incluídos."""
    from fastapi.routing import iter_route_contexts
    return [r for r in iter_route_contexts(aplicativo.routes) if getattr(r, 'methods', None)]


class ServidorTests(ComPasta):
    """O servidor de verdade, em 127.0.0.22: é do próprio PC e não aciona o firewall."""

    def setUp(self):
        super().setUp()
        self.enderecos = [{'ip': '127.0.0.22', 'tipo': 'cabo'}]
        self.servidor = ServidorCelular(self.celular, lambda: self.enderecos)

    def pedir(self, ip, porta, rota='/api/status'):
        try:
            with urllib.request.urlopen(f'http://{ip}:{porta}{rota}', timeout=5) as resposta:
                return resposta.status
        except urllib.error.HTTPError as erro:
            return erro.code

    def test_liga_troca_de_endereco_e_fecha_a_porta(self):
        async def roteiro():
            await self.servidor.iniciar(app)
            self.assertFalse(self.servidor.no_ar)  # Desligado por padrão.
            await self.servidor.ligar(True)
            ip, porta = self.servidor.endereco
            self.assertEqual(ip, '127.0.0.22')
            self.assertEqual(await asyncio.to_thread(self.pedir, ip, porta), 401)
            self.assertEqual(self.celular.porta, porta)
            # O endereço do PC mudou: a porta acompanha, sem ninguém mexer.
            self.enderecos = [{'ip': '127.0.0.33', 'tipo': 'wifi'}]
            await self.servidor.ajustar()
            self.assertEqual(self.servidor.endereco, ('127.0.0.33', porta))
            self.assertEqual(await asyncio.to_thread(self.pedir, '127.0.0.33', porta), 401)
            with self.assertRaises(OSError):
                await asyncio.to_thread(self.pedir, '127.0.0.22', porta)
            self.enderecos = []
            await self.servidor.ajustar()
            self.assertEqual((self.servidor.no_ar, self.servidor.erro), (False, 'sem_rede'))
            self.enderecos = [{'ip': '127.0.0.22', 'tipo': 'cabo'}]
            await self.servidor.ajustar()
            self.assertTrue(self.servidor.no_ar)
            await self.servidor.ligar(False)
            self.assertFalse(self.celular.ligado)
            with self.assertRaises(OSError):
                await asyncio.to_thread(self.pedir, '127.0.0.22', porta)
            await self.servidor.encerrar()
        asyncio.run(roteiro())

    def test_volta_ligado_e_usa_outra_porta_se_a_dele_estiver_ocupada(self):
        self.celular.ligar(True)
        self.celular.lembrar_porta(8770)

        async def roteiro():
            with socket.socket() as ocupada:
                ocupada.bind(('127.0.0.22', 8770))
                ocupada.listen()
                await self.servidor.iniciar(app)
                self.assertTrue(self.servidor.no_ar)
                self.assertNotEqual(self.servidor.endereco[1], 8770)
            await self.servidor.encerrar()
            self.assertFalse(self.servidor.no_ar)
            self.assertTrue(self.celular.ligado)  # Fechar o app não desliga a escolha.
        asyncio.run(roteiro())

    def test_desligar_nao_para_a_geracao_iniciada_pelo_celular(self):
        comecou, liberar, terminou = threading.Event(), threading.Event(), threading.Event()

        def geracao(*args, **kwargs):
            comecou.set()
            liberar.wait(10)
            terminou.set()

        def iniciar(ip, porta, chave):
            pedido = urllib.request.Request(f'http://{ip}:{porta}/api/iniciar-pipeline', method='POST',
                                            data=json.dumps({'entrada': 'https://www.twitch.tv/videos/1'}).encode(),
                                            headers={'Content-Type': 'application/json', 'Origin': f'http://{ip}:{porta}',
                                                     'Cookie': f'{self.celular.cookie}={chave}', 'Connection': 'close'})
            with urllib.request.urlopen(pedido, timeout=5) as resposta:
                return resposta.status

        async def roteiro():
            await self.servidor.iniciar(app)
            await self.servidor.ligar(True)
            chave = self.celular.conectar(self.celular.novo_codigo())
            self.assertEqual(await asyncio.to_thread(iniciar, *self.servidor.endereco, chave), 200)
            await asyncio.to_thread(comecou.wait, 5)
            await asyncio.wait_for(self.servidor.ligar(False), 3)  # Desligar não espera a geração...
            self.assertFalse(terminou.is_set())
            liberar.set()
            await asyncio.wait_for(self.servidor.encerrar(), 5)    # ...mas fechar o app, sim.
            self.assertTrue(terminou.is_set())
        with patch('api.routes.executar_pipeline_background', side_effect=geracao) as executada:
            asyncio.run(roteiro())
            from core.execution import finalizar_execucao
            finalizar_execucao(executada.call_args.args[2])


class PaginaDoPcTests(ComPasta):
    def setUp(self):
        super().setUp()
        self.servidor = ServidorCelular(self.celular, lambda: [{'ip': '127.0.0.22', 'tipo': 'cabo'}])
        for alvo, valor in (('api.celular.celular', self.celular), ('api.celular.servidor', self.servidor), ('main.servidor_celular', self.servidor)):
            troca = patch(alvo, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def test_ligar_gerar_o_qr_e_desligar(self):
        with TestClient(app, base_url='http://127.0.0.1') as pc:
            inicio = pc.get('/api/celular').json()
            self.assertEqual((inicio['ligado'], inicio['no_ar'], inicio['aparelhos']), (False, False, []))
            self.assertEqual(pc.post('/api/celular/codigo').status_code, 409)
            ligado = pc.put('/api/celular', json={'ligado': True}).json()
            self.assertEqual((ligado['no_ar'], ligado['endereco'], ligado['erro']), (True, '127.0.0.22', None))
            self.assertRegex(ligado['link'], r'^http://127\.0\.0\.22:877\d$')
            codigo = pc.post('/api/celular/codigo').json()
            self.assertTrue(codigo['qr'].startswith('data:image/svg+xml'))
            self.assertGreater(pc.get('/api/celular').json()['codigo_segundos'], 100)
            self.assertEqual(pc.put('/api/celular/endereco', json={'ip': '8.8.8.8'}).status_code, 422)
            self.assertEqual(pc.put('/api/celular/endereco', json={'ip': '127.0.0.22'}).json()['endereco'], '127.0.0.22')
            self.celular.conectar(self.celular.novo_codigo(), agente='iPhone Safari')
            aparelho = pc.get('/api/celular').json()['aparelhos'][0]
            self.assertNotIn('hash', aparelho)
            self.assertEqual(pc.delete(f"/api/celular/aparelhos/{aparelho['id']}").json()['aparelhos'], [])
            self.assertEqual(pc.delete(f"/api/celular/aparelhos/{aparelho['id']}").status_code, 404)
            desligado = pc.put('/api/celular', json={'ligado': False}).json()
            self.assertEqual((desligado['ligado'], desligado['no_ar'], desligado['codigo_segundos']), (False, False, 0))

    def test_so_o_proprio_pc_controla_o_acesso(self):
        with TestClient(app, base_url='http://127.0.0.1', client=('192.168.0.20', 5000)) as de_fora:
            self.assertEqual(de_fora.get('/api/celular').status_code, 403)
            self.assertEqual(de_fora.put('/api/celular', json={'ligado': True}).status_code, 403)


if __name__ == '__main__':
    unittest.main()
