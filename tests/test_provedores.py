"""IA por API Key: erros do serviço, formato do pedido, cofre do Windows e a curadoria usando o serviço."""
import contextlib
import io
import json
import logging
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import ollama
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import environment
from api import ia as api_ia
from core import cofre, curation, diagnostico, ia, provedores, publicacao
from core.curation_status import tipo_falha, verificar_ollama
from core.erros import ErroEsperado
from core.execution import Execucao
from core.provedores import ClienteCompativel, ErroProvedor

CHAVE = 'chave-falsa-1234567890'
VAZIO = json.dumps({'momentos': []})


def resposta_ok(conteudo=VAZIO, **escolha):
    return httpx.Response(200, json={'choices': [{'message': {'content': conteudo}, 'finish_reason': 'stop', **escolha}]})


def cliente_com(responder):
    return ClienteCompativel('Gemini', 'https://ia.example/v1/', CHAVE, timeout=5, transporte=httpx.MockTransport(responder))


class ClienteTests(unittest.TestCase):
    def falha(self, *args, **kwargs):
        with cliente_com(lambda _: httpx.Response(*args, **kwargs)) as cliente, self.assertRaises(ErroProvedor) as erro:
            cliente.chat(model='m', messages=[])
        return erro.exception

    def test_pedido_leva_o_schema_e_as_opcoes_e_devolve_como_o_ollama(self):
        pedidos = []

        def responder(pedido):
            pedidos.append(pedido)
            return resposta_ok('{"ok": true}')
        with cliente_com(responder) as cliente:
            resposta = cliente.chat(model='m', messages=[{'role': 'user', 'content': 'oi'}], format={'type': 'object'},
                                    options={'temperature': 0.1, 'num_predict': 2048, 'num_ctx': 8192}, think=False)
        self.assertEqual(resposta['message']['content'], '{"ok": true}')
        self.assertEqual(str(pedidos[0].url), 'https://ia.example/v1/chat/completions')
        self.assertEqual(pedidos[0].headers['authorization'], f'Bearer {CHAVE}')
        self.assertEqual(json.loads(pedidos[0].content), {
            'model': 'm', 'messages': [{'role': 'user', 'content': 'oi'}], 'temperature': 0.1, 'max_tokens': 2048,
            'response_format': {'type': 'json_schema', 'json_schema': {'name': 'resposta', 'schema': {'type': 'object'}}}})

    def test_cada_resposta_de_erro_vira_o_tipo_certo(self):
        casos = [
            # O Google responde 400 a uma chave errada (conferido em 17/12/2026).
            ('chave', 400, 'Please pass a valid API key'), ('chave', 400, 'Missing or invalid Authorization header.'),
            # A NVIDIA responde assim a chave errada e a conta sem acesso (conferido em 17/12/2026).
            ('acesso', 403, '{"status":403,"title":"Forbidden","detail":"Authorization failed"}'),
            ('chave', 401, ''), ('chave', 403, 'API key is blocked'), ('recusou', 400, 'invalid schema'),
            ('recusou', 403, 'region not supported'), ('sem_saldo', 402, ''), ('sem_saldo', 429, 'insufficient_quota'),
            ('limite', 429, 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier'),
            ('limite_dia', 429, 'GenerateRequestsPerDayPerProjectPerModel-FreeTier'), ('modelo', 404, ''),
            ('lotado', 500, ''), ('lotado', 503, 'high demand'),
        ]
        for tipo, status, texto in casos:
            with self.subTest(status=status, texto=texto):
                erro = self.falha(status, text=texto)
                self.assertEqual((erro.tipo, erro.status_code), (tipo, status))
                self.assertIn('Gemini', str(erro))
                self.assertEqual(curation.falha_passageira(erro), tipo in ('limite', 'lotado'))
                self.assertEqual(tipo_falha(erro), 'falha_provedor')

    def test_espera_pedida_pelo_servico(self):
        self.assertEqual(self.falha(429, headers={'Retry-After': '12'}).esperar, 12)
        self.assertEqual(self.falha(429, text='{"retryDelay": "37.5s"}').esperar, 37.5)
        self.assertIsNone(self.falha(429, headers={'Retry-After': 'Wed, 21 Oct 2026 07:28:00 GMT'}).esperar)

    def test_queda_da_rede_e_passageira(self):
        def cair(pedido):
            raise httpx.ConnectError('sem rede', request=pedido)
        with cliente_com(cair) as cliente, self.assertRaises(ErroProvedor) as erro:
            cliente.chat(model='m', messages=[])
        self.assertEqual(erro.exception.tipo, 'conexao')
        self.assertTrue(curation.falha_passageira(erro.exception))

    def test_demora_do_servico_nao_vira_falta_de_internet(self):
        def demorar(pedido):
            raise httpx.ReadTimeout('demorou', request=pedido)
        with cliente_com(demorar) as cliente, self.assertRaises(ErroProvedor) as erro:
            cliente.chat(model='m', messages=[])
        self.assertEqual(erro.exception.tipo, 'demora')
        self.assertTrue(curation.falha_passageira(erro.exception))

    def test_espaca_os_pedidos_so_no_servico_com_limite_por_minuto(self):
        relogio = [100.0]
        esperas = []

        def dormir(segundos):
            esperas.append(round(segundos, 3))
            relogio[0] += segundos
        with patch('core.provedores.time') as tempo:
            tempo.monotonic.side_effect = lambda: relogio[0]
            tempo.sleep.side_effect = dormir
            for limite, esperado in ((30, [2.0, 1.5]), (None, [])):
                esperas.clear()
                with ClienteCompativel('X', 'https://ia.example/v1', CHAVE, transporte=httpx.MockTransport(lambda _: resposta_ok()),
                                       por_minuto=limite) as cliente:
                    cliente.chat(model='m', messages=[])
                    cliente.chat(model='m', messages=[])
                    relogio[0] += 0.5
                    cliente.chat(model='m', messages=[])
                    relogio[0] += 10
                    cliente.chat(model='m', messages=[])
                self.assertEqual(esperas, esperado)

    def test_resposta_sem_texto_nao_e_tentada_de_novo(self):
        for resposta in (resposta_ok(None, finish_reason='content_filter'), httpx.Response(200, json={'choices': []}),
                         httpx.Response(200, text='<html>')):
            with cliente_com(lambda _, r=resposta: r) as cliente, self.assertRaises(ErroProvedor) as erro:
                cliente.chat(model='m', messages=[])
            self.assertEqual(erro.exception.tipo, 'sem_resposta')
            self.assertFalse(curation.falha_passageira(erro.exception))
            self.assertEqual(tipo_falha(erro.exception), 'resposta_invalida')

    def test_redirecionamento_nao_leva_a_chave_para_outro_endereco(self):
        visitados = []

        def responder(pedido):
            visitados.append(pedido.url.host)
            return httpx.Response(307, headers={'Location': 'https://outro.example/'})
        with cliente_com(responder) as cliente, self.assertRaises(ErroProvedor):
            cliente.chat(model='m', messages=[])
        self.assertEqual(visitados, ['ia.example'])

    def test_a_chave_nao_aparece_no_erro_nem_no_log(self):
        linhas = []

        class Coletor(logging.Handler):
            def emit(self, registro):
                linhas.append(registro.getMessage())
        registro, coletor = logging.getLogger('clippro.ia'), Coletor()
        nivel = registro.level
        registro.addHandler(coletor)
        registro.setLevel(logging.DEBUG)
        self.addCleanup(registro.setLevel, nivel)
        self.addCleanup(registro.removeHandler, coletor)
        erro = self.falha(400, text=f'recusado: {CHAVE}')
        self.assertTrue(linhas)
        self.assertNotIn(CHAVE, ' '.join([str(erro), erro.detalhe, repr(erro), *linhas]))


class EnderecoProprioTests(unittest.TestCase):
    """Opção avançada: o endereço que a pessoa informa (9Router, LM Studio...)."""

    def test_aceita_https_e_http_so_neste_pc_ou_na_rede_da_casa(self):
        for texto, esperado in ((' http://localhost:20128/v1/ ', 'http://localhost:20128/v1'),
                                ('http://127.0.0.1:1234/v1/chat/completions', 'http://127.0.0.1:1234/v1'),
                                ('http://192.168.0.10:20128/v1', 'http://192.168.0.10:20128/v1'),
                                ('http://[::1]:8080/v1', 'http://[::1]:8080/v1'),
                                ('https://meu-roteador.example.com/v1', 'https://meu-roteador.example.com/v1')):
            with self.subTest(texto=texto):
                self.assertEqual(provedores.normalizar_endereco(texto), esperado)

    def test_recusa_o_que_nao_serve_ou_levaria_a_chave_aberta(self):
        for texto in ('', 'localhost:20128', 'ftp://localhost/v1', 'http://usuario:senha@localhost/v1',
                      'http://localhost:99999/v1', 'https://x.example/v1?chave=1', 'http://exemplo.com/v1',
                      'http://8.8.8.8/v1', 'https://com espaço.example/v1'):
            with self.subTest(texto=texto), self.assertRaises(ErroEsperado):
                provedores.normalizar_endereco(texto)

    def test_sem_chave_o_pedido_vai_sem_autorizacao_e_lista_os_modelos(self):
        pedidos = []

        def responder(pedido):
            pedidos.append(pedido)
            if pedido.url.path.endswith('/models'):
                return httpx.Response(200, json={'data': [{'id': 'b-modelo'}, {'id': 'A-modelo'}, {'id': ''}, {'x': 1}]})
            return resposta_ok()
        with ClienteCompativel('localhost:20128', 'http://localhost:20128/v1', None, timeout=5,
                               transporte=httpx.MockTransport(responder), proprio=True) as cliente:
            self.assertEqual(cliente.chat('cc/claude', [{'role': 'user', 'content': 'oi'}])['message']['content'], VAZIO)
            self.assertEqual(cliente.modelos(), ['A-modelo', 'b-modelo'])
        self.assertTrue(all('authorization' not in p.headers for p in pedidos))
        self.assertEqual(str(pedidos[0].url), 'http://localhost:20128/v1/chat/completions')

    def proprio_com(self, responder):
        return ClienteCompativel('localhost:11434', 'http://localhost:11434/v1', None, timeout=5,
                                 transporte=httpx.MockTransport(responder), proprio=True)

    def test_desliga_o_raciocinio_e_desiste_se_o_programa_recusar(self):
        corpos = []

        def responder(pedido):
            corpos.append(json.loads(pedido.content))
            if len(corpos) == 1:
                return httpx.Response(400, text='{"error": "Unrecognized request argument: reasoning_effort"}')
            return resposta_ok()
        with self.proprio_com(responder) as cliente:
            cliente.chat('m', [], think=False)
            cliente.chat('m', [], think=False)
        self.assertEqual([c.get('reasoning_effort') for c in corpos], ['none', None, None])
        with cliente_com(lambda p: corpos.append(json.loads(p.content)) or resposta_ok()) as cliente:
            cliente.chat('m', [], think=False)
        self.assertNotIn('reasoning_effort', corpos[-1], 'os serviços conhecidos não recebem o campo')

    def test_modelo_que_so_pensou_tem_frase_propria(self):
        resposta = resposta_ok('', message={'content': '', 'reasoning': 'Vamos ver...'}, finish_reason='length')
        with self.proprio_com(lambda _: resposta) as cliente, self.assertRaises(ErroProvedor) as erro:
            cliente.chat('gemma4:12b', [], think=False)
        self.assertEqual(erro.exception.tipo, 'pensando')
        self.assertIn('gemma4:12b', str(erro.exception))

    def test_programa_fechado_tem_frase_propria_e_passageira(self):
        def cair(pedido):
            raise httpx.ConnectError('recusada', request=pedido)
        with ClienteCompativel('localhost:20128', 'http://localhost:20128/v1', None, timeout=5,
                               transporte=httpx.MockTransport(cair), proprio=True) as cliente, \
                self.assertRaises(ErroProvedor) as erro:
            cliente.chat('m', [])
        self.assertEqual(erro.exception.tipo, 'conexao_endereco')
        self.assertTrue(erro.exception.passageira)
        self.assertIn('localhost:20128', str(erro.exception))


class CofreTests(unittest.TestCase):
    def test_chave_fora_do_formato_e_recusada_sem_tocar_no_windows(self):
        with patch.object(cofre, '_api', side_effect=AssertionError('não chega ao Windows')):
            for chave in ('', '   ', 'curta', 'com espaço no meio', 'linha1\nlinha2-comprida', 'x' * 1001, None):
                with self.subTest(chave=chave), self.assertRaises(ValueError):
                    cofre.guardar('gemini', chave)
        self.assertEqual(cofre.limpar(f'  {CHAVE}\r\n'), CHAVE)

    def test_a_pasta_de_teste_nao_usa_a_credencial_do_app_instalado(self):
        with patch.object(cofre, 'DATA_DIR', cofre.PASTA_APP_INSTALADO.resolve()):
            instalado = cofre._alvo('gemini')
        with patch.object(cofre, 'DATA_DIR', Path('C:/outra')):
            self.assertNotEqual(cofre._alvo('gemini'), instalado)
        self.assertEqual(instalado, 'Serial ClipPRO/gemini')

    @unittest.skipUnless(os.name == 'nt', 'cofre do Windows')
    def test_guardar_ler_trocar_e_apagar_no_windows(self):
        nome = 'teste-' + uuid.uuid4().hex
        self.addCleanup(cofre.apagar, nome)
        self.assertIsNone(cofre.ler(nome))
        cofre.guardar(nome, CHAVE)
        self.assertEqual(cofre.ler(nome), CHAVE)
        cofre.guardar(nome, 'k' * 1000)
        self.assertEqual(cofre.ler(nome), 'k' * 1000)
        cofre.apagar(nome)
        self.assertIsNone(cofre.ler(nome))
        cofre.apagar(nome)


class EscolhaTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / 'config_ia.json'
        for alvo, valor in ((ia, {'CONFIG_PATH': self.arquivo}),
                            (curation.transcription, {'CACHE_DIR': Path(pasta.name) / 'cache'})):
            troca = patch.multiple(alvo, **valor)
            troca.start()
            self.addCleanup(troca.stop)

    def analisar(self):
        segmentos = [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'fala {i}'} for i in range(4)]
        with contextlib.redirect_stdout(io.StringIO()):
            return curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)

    def usar_gemini(self, responder):
        ia.salvar(ia.ConfigIA(modelo='gemma4:12b', provedor='gemini'))
        for alvo in (patch.object(ia.cofre, 'ler', return_value=CHAVE),
                     patch.object(ia.provedores, 'ClienteCompativel', lambda *_, **__: cliente_com(responder))):
            alvo.start()
            self.addCleanup(alvo.stop)

    def test_config_antiga_continua_na_ia_local(self):
        self.arquivo.write_text('{"modelo": "gemma4:12b"}', encoding='utf-8')
        self.assertEqual((ia.carregar().provedor, ia.modelo(), ia.identificador()), ('ollama', 'gemma4:12b', 'gemma4:12b'))
        with patch.object(ia.ollama, 'Client') as ollama:
            self.assertIs(ia.cliente(timeout=180), ollama.return_value)
        ollama.assert_called_once_with(timeout=180)

    def test_limite_do_bloco_e_maior_so_na_ia_do_pc(self):
        casos = (({'modelo': 'gemma4:12b'}, 540), ({'modelo': 'nemotron-3-ultra:cloud'}, 180),
                 ({'modelo': 'gemma4:12b', 'provedor': 'gemini'}, 180), ({'modelo': 'gemma4:12b', 'provedor': 'chatgpt'}, 180))
        for config, esperado in casos:
            with self.subTest(**config):
                ia.salvar(ia.ConfigIA(**config))
                with patch.object(curation.ia, 'cliente', side_effect=RuntimeError('parar')) as cliente:
                    with self.assertRaisesRegex(RuntimeError, 'parar'):
                        self.analisar()
                cliente.assert_called_once_with(timeout=esperado)

    def test_bloco_que_esgota_o_limite_nao_e_repetido(self):
        import httpx
        self.assertFalse(curation.falha_passageira(httpx.ReadTimeout('lento')))
        self.assertTrue(curation.falha_passageira(httpx.ConnectTimeout('fora do ar')))

    def test_provedor_desconhecido_volta_para_a_ia_local_sem_perder_o_modelo(self):
        self.arquivo.write_text('{"modelo": "gemma4:12b", "provedor": "do-futuro"}', encoding='utf-8')
        self.assertEqual((ia.carregar().provedor, ia.modelo()), ('ollama', 'gemma4:12b'))

    def test_modelo_do_servico_nao_apaga_o_modelo_local(self):
        ia.salvar(ia.ConfigIA(modelo='gemma4:12b', provedor='gemini'))
        self.assertEqual(ia.modelo(), 'gemini-3.1-flash-lite')
        ia.salvar(ia.carregar().model_copy(update={'modelos': {'gemini': 'gemini-3.5-flash-lite'}}))
        self.assertEqual((ia.modelo(), ia.identificador()), ('gemini-3.5-flash-lite', 'gemini:gemini-3.5-flash-lite'))
        self.assertEqual(ia.carregar().modelo, 'gemma4:12b')

    def test_sem_chave_guardada_avisa_o_que_falta(self):
        ia.salvar(ia.ConfigIA(provedor='gemini'))
        with patch.object(ia.cofre, 'ler', return_value=None), self.assertRaises(ErroProvedor) as erro:
            ia.cliente(timeout=5)
        self.assertEqual(erro.exception.tipo, 'sem_chave')

    def test_curadoria_usa_o_servico_e_guarda_num_cache_so_dele(self):
        pedidos = []

        def responder(pedido):
            pedidos.append(json.loads(pedido.content))
            return resposta_ok()
        self.usar_gemini(responder)
        relatorio = self.analisar()
        self.assertEqual(relatorio['modelo'], 'gemini-3.1-flash-lite')
        self.assertEqual(relatorio['resumo_curadoria']['situacao'], 'completa')
        enviados = len(pedidos)
        self.assertGreater(enviados, 0)
        self.assertEqual(pedidos[0]['response_format']['json_schema']['schema'], curation.Resposta.model_json_schema())
        self.analisar()
        self.assertEqual(len(pedidos), enviados, 'a segunda análise vem do cache')
        # Um modelo local com o mesmo nome não reaproveita a avaliação do serviço.
        ia.salvar(ia.ConfigIA(modelo='gemini-3.1-flash-lite'))
        with patch.object(curation.ollama, 'Client') as local:
            local.return_value.chat.return_value = {'message': {'content': VAZIO}}
            self.analisar()
            local.return_value.chat.assert_called()

    def test_servico_lotado_e_tentado_de_novo(self):
        respostas = iter([httpx.Response(503)])
        self.usar_gemini(lambda _: next(respostas, None) or resposta_ok())
        with patch.object(curation, 'ESPERAS_SERVICO', (0, 0)):
            self.assertEqual(self.analisar()['resumo_curadoria']['falhas_tentadas'], 0)

    def test_espera_aparece_contando_e_respeita_o_tempo_pedido(self):
        pausa = httpx.Response(429, headers={'retry-after': '2'}, text='per minute')
        respostas = iter([pausa])
        self.usar_gemini(lambda _: next(respostas, None) or resposta_ok())
        avisos, execucao = [], Execucao()
        # A contagem passa sem esperar de verdade.
        execucao.cancelamento = MagicMock(**{'wait.return_value': False, 'is_set.return_value': False})
        with patch.object(curation, 'atualizar_estado', lambda frase, *_: avisos.append(frase)), \
                patch(f'{__name__}.Execucao', return_value=execucao):
            self.assertEqual(self.analisar()['resumo_curadoria']['falhas_analise'], 0)
        contagem = [a for a in avisos if 'pausa' in a]
        self.assertEqual([('3 s' in a, '2 s' in a, '1 s' in a) for a in contagem],
                         [(True, False, False), (False, True, False), (False, False, True)])
        self.assertIn('bloco 1 de', contagem[0])

    def test_espera_longa_demais_nao_prende_a_pessoa(self):
        erro = ErroProvedor('limite', 'Gemini', esperar=curation.ESPERA_MAXIMA_SERVICO + 1)
        self.assertIsNone(curation._proxima_espera(erro, 1))
        self.assertEqual(curation._proxima_espera(ErroProvedor('lotado', 'Gemini'), 1), curation.ESPERAS_SERVICO[0])
        self.assertIsNone(curation._proxima_espera(ErroProvedor('lotado', 'Gemini'), len(curation.ESPERAS_SERVICO) + 1))

    def test_limite_do_dia_para_na_hora_e_a_proxima_geracao_continua(self):
        fim = httpx.Response(429, text='GenerateRequestsPerDayPerProjectPerModel-FreeTier')
        segmentos = [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'fala {i}'} for i in range(60)]
        pedidos = []

        def analisar(responder):
            def contado(pedido):
                pedidos.append(pedido)
                return responder(pedido)
            with patch.object(ia.provedores, 'ClienteCompativel', lambda *_, **__: cliente_com(contado)), \
                    contextlib.redirect_stdout(io.StringIO()):
                return curation.analisar_contexto({'duracao': 600, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)
        self.usar_gemini(lambda _: resposta_ok())
        with self.assertRaises(ErroEsperado) as erro:
            analisar(lambda _: resposta_ok() if len(pedidos) <= 2 else fim)
        self.assertEqual(len(pedidos), 3, 'nenhum bloco depois do limite')
        self.assertIn('limite de uso de hoje', str(erro.exception))
        self.assertIn('guardados: 2.', str(erro.exception))
        pedidos.clear()
        relatorio = analisar(lambda _: resposta_ok())
        self.assertEqual(len(pedidos), len(relatorio['janelas']) - 2, 'os dois prontos vêm do cache')

    def test_servico_fora_do_ar_para_depois_de_tres_blocos(self):
        segmentos = [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'fala {i}'} for i in range(90)]
        pedidos = []

        def responder(pedido):
            pedidos.append(pedido)
            return httpx.Response(503)
        self.usar_gemini(responder)
        with patch.object(curation, 'ESPERAS_SERVICO', ()), self.assertRaises(ErroProvedor):
            curation.analisar_contexto({'duracao': 900, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)
        self.assertEqual(len(pedidos), 3)

    def test_um_bloco_recusado_nao_para_a_geracao(self):
        respostas = iter([httpx.Response(400, text='blocked content')])
        self.usar_gemini(lambda _: next(respostas, None) or resposta_ok())
        self.analisar()

    def test_texto_para_publicar_mostra_a_frase_do_servico(self):
        self.usar_gemini(lambda _: httpx.Response(401))
        with patch.object(publicacao, 'fala_do_corte', return_value=('uma fala com mais de quatro palavras', '')), \
                patch.dict('core.publicacao.estado_pipeline', {'executando': False}), \
                self.assertRaises(ErroEsperado) as erro:
            publicacao.sugerir('corte_1.mp4')
        self.assertIn('Gemini', str(erro.exception))

    def test_a_chave_nunca_vai_para_o_arquivo_de_configuracao(self):
        ia.salvar(ia.ConfigIA(provedor='gemini'))
        self.assertEqual(set(json.loads(self.arquivo.read_text(encoding='utf-8'))), {'modelo', 'provedor', 'modelos', 'servico_chave', 'endereco', 'abrir_ollama'})


class NuvemDoOllamaTests(unittest.TestCase):
    MODELO = 'nemotron-3-ultra:cloud'

    def falha(self, texto, status):
        from core.provedores import ClienteNuvemOllama
        with patch.object(ollama.Client, 'chat', side_effect=ollama.ResponseError(texto, status)), \
                self.assertRaises(Exception) as erro:
            ClienteNuvemOllama().chat(model=self.MODELO, messages=[])
        return erro.exception

    def test_reconhece_o_modelo_que_roda_fora_do_pc(self):
        self.assertTrue(ia.em_nuvem(self.MODELO) and ia.em_nuvem('gemma4:31b-cloud'))
        self.assertFalse(ia.em_nuvem('gemma4:12b') or ia.em_nuvem('cloud-mix:7b'))
        with patch.object(ia, 'carregar', return_value=ia.ConfigIA(modelo=self.MODELO)):
            self.assertIsInstance(ia.cliente(timeout=5), ia.provedores.ClienteNuvemOllama)
        resposta = httpx.Response(200, request=httpx.Request('GET', 'http://x'), json={'models': [
            {'name': 'apelido', 'remote_host': 'https://ollama.com'}, {'name': 'gemma4:12b', 'size': 8e9}]})
        with patch.object(ia.httpx, 'get', return_value=resposta):
            self.assertEqual([m['nuvem'] for m in ia.modelos_instalados()], [True, False])

    def test_conta_saldo_e_limite_tem_cada_um_a_sua_frase(self):
        # O 402 é a resposta real do Ollama Cloud a uma conta grátis (17/12/2026).
        for texto, status, tipo in (('Add usage credits or subscribe and save up to 66%', 402, 'sem_saldo'),
                                    ('this model requires a subscription', 403, 'sem_saldo'), ('unauthorized', 401, 'conta'),
                                    ('too many requests', 429, 'limite'), ('bad gateway', 502, 'lotado')):
            with self.subTest(status=status):
                self.assertEqual(self.falha(texto, status).tipo, tipo)
        self.assertIsInstance(self.falha('model not found', 404), ollama.ResponseError)

    def test_conferencia_avisa_antes_de_baixar_o_video(self):
        with patch('core.curation_status.ollama.Client'), \
                patch('core.curation.ClienteNuvemOllama') as nuvem:
            nuvem.return_value.chat.side_effect = ErroProvedor('sem_saldo', 'Ollama Cloud', self.MODELO, 402)
            with self.assertRaises(ErroProvedor):
                verificar_ollama(Execucao(), self.MODELO)
            nuvem.return_value.chat.reset_mock()
            verificar_ollama(Execucao(), 'gemma4:12b')
            nuvem.return_value.chat.assert_not_called()


class ServicoNaApiTests(unittest.TestCase):
    """Testar, guardar, trocar e remover a chave pela tela, com o serviço e o cofre falsos."""

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.guardadas, self.respostas, self.pedidos = {}, [], []

        def responder(pedido):
            self.pedidos.append(pedido)
            return self.respostas.pop(0) if self.respostas else resposta_ok()

        def cliente(nome, endereco, chave, timeout, **opcoes):
            return ClienteCompativel(nome, endereco, chave, timeout, httpx.MockTransport(responder), **opcoes)
        for alvo in (patch.object(ia, 'CONFIG_PATH', Path(pasta.name) / 'config_ia.json'),
                     patch.object(ia.chatgpt, 'ARQUIVO', Path(pasta.name) / 'conta.bin'),
                     patch.object(ia, 'memoria_gpu_gb', return_value=8.0),
                     patch.object(ia, 'modelos_instalados', return_value=[{'nome': 'gemma4:12b', 'tamanho_gb': 8.0,
                                                                          'parametros': '12B', 'quantizacao': 'Q4_K_M'}]),
                     patch.object(ia.provedores, 'ClienteCompativel', cliente),
                     patch.object(cofre, 'ler', self.guardadas.get),
                     patch.object(cofre, 'guardar', self.guardadas.__setitem__),
                     patch.object(cofre, 'apagar', lambda nome: self.guardadas.pop(nome, None)),
                     patch.object(api_ia, 'ESPERA_NOVO_TESTE', 0)):
            alvo.start()
            self.addCleanup(alvo.stop)
        ia.salvar(ia.ConfigIA(modelo='gemma4:12b'))
        app = FastAPI()
        app.include_router(api_ia.router, prefix='/api')
        app.include_router(environment.router, prefix='/api')
        self.client = TestClient(app)

    def usar(self, modelo='gemini-3.1-flash-lite', provedor='gemini', **extra):
        return self.client.put('/api/ia/servico', json={'provedor': provedor, 'modelo': modelo, **extra})

    def test_chave_que_funciona_e_guardada_e_passa_a_valer(self):
        resposta = self.usar(chave=f' {CHAVE} ')
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertNotIn(CHAVE, resposta.text)
        self.assertEqual(resposta.json()['provedor'], 'gemini')
        self.assertEqual(resposta.json()['servicos'][0]['chave_final'], CHAVE[-4:])
        self.assertEqual(self.guardadas, {'gemini': CHAVE})
        self.assertEqual(self.client.get('/api/ia/estado').json(),
                         {'servico': 'Gemini', 'modelo': 'gemini-3.1-flash-lite', 'conta': False, 'pronto': True})

    def test_chave_recusada_nao_troca_nada(self):
        self.guardadas['gemini'] = 'chave-antiga-que-funciona'
        self.respostas = [httpx.Response(400, text='Please pass a valid API key')]
        resposta = self.usar(chave=CHAVE)
        self.assertEqual(resposta.status_code, 422)
        self.assertNotIn(CHAVE, resposta.text)
        self.assertEqual(self.guardadas, {'gemini': 'chave-antiga-que-funciona'})
        self.assertEqual(ia.carregar().provedor, ia.LOCAL)

    def test_modelo_que_nao_respeita_o_formato_e_recusado(self):
        self.respostas = [resposta_ok('Claro! Aqui estão os momentos:')]
        self.assertEqual(self.usar(chave=CHAVE).status_code, 422)
        self.assertEqual(self.guardadas, {})

    def test_servico_lotado_ganha_uma_segunda_tentativa(self):
        self.respostas = [httpx.Response(503)]
        self.assertEqual(self.usar(chave=CHAVE).status_code, 200)
        self.respostas = [httpx.Response(503), httpx.Response(503)]
        self.assertEqual(self.usar().status_code, 503)

    def test_trocar_so_o_modelo_usa_a_chave_guardada(self):
        self.assertEqual(self.usar().status_code, 422, 'sem chave nenhuma')
        self.guardadas['gemini'] = CHAVE
        self.assertEqual(self.usar('gemini-3.5-flash-lite').status_code, 200)
        self.assertEqual(self.pedidos[-1].headers['authorization'], f'Bearer {CHAVE}')
        self.assertEqual(ia.modelo(), 'gemini-3.5-flash-lite')

    def test_pedido_invalido_nao_chega_ao_servico_nem_devolve_a_chave(self):
        for extra in ({'modelo': 'outro'}, {'provedor': 'do-futuro'}, {'chave': 'com espaço no meio dela'}, {'chave': [CHAVE]}):
            with self.subTest(extra=extra):
                resposta = self.usar(**{'chave': CHAVE, **extra})
                self.assertEqual(resposta.status_code, 422)
        self.assertEqual((self.pedidos, self.guardadas), ([], {}))

    def alternar(self, provedor):
        return self.client.put('/api/ia/provedor', json={'provedor': provedor})

    def test_alternar_mantem_o_modelo_de_cada_ia_e_nao_chama_o_servico(self):
        self.assertEqual(self.alternar('gemini').status_code, 422, 'sem chave guardada')
        self.assertEqual(ia.carregar().provedor, ia.LOCAL)
        self.usar('gemini-3.5-flash-lite', chave=CHAVE)
        self.pedidos.clear()
        self.assertEqual(self.alternar('ollama').json()['provedor'], 'ollama')
        self.assertEqual(ia.modelo(), 'gemma4:12b')
        self.assertEqual(self.alternar('gemini').json()['provedor'], 'gemini')
        self.assertEqual(ia.modelo(), 'gemini-3.5-flash-lite')
        self.assertEqual(self.alternar('do-futuro').status_code, 422)
        self.assertEqual(self.pedidos, [])

    def test_nemotron_vai_para_a_nvidia_sem_raciocinio_e_com_a_propria_chave(self):
        nemotron = 'nvidia/nemotron-3-ultra-550b-a55b'
        self.usar(chave=CHAVE)
        self.assertNotIn('chat_template_kwargs', json.loads(self.pedidos[-1].content))
        self.assertEqual(self.usar(nemotron, 'nvidia').status_code, 422, 'a chave do Gemini não vale para a NVIDIA')
        self.assertEqual(len(self.pedidos), 1)
        resposta = self.usar(nemotron, 'nvidia', chave='nvapi-falsa-0987654321')
        self.assertEqual((resposta.status_code, resposta.json()['provedor'], resposta.json()['servico_chave']), (200, 'nvidia', 'nvidia'))
        self.assertEqual(self.guardadas, {'gemini': CHAVE, 'nvidia': 'nvapi-falsa-0987654321'})
        pedido = self.pedidos[-1]
        self.assertEqual((pedido.url.host, pedido.headers['authorization']), ('integrate.api.nvidia.com', 'Bearer nvapi-falsa-0987654321'))
        self.assertEqual(json.loads(pedido.content)['chat_template_kwargs'], {'enable_thinking': False})
        self.assertEqual(ia.identificador(), f'nvidia:{nemotron}')

    def test_lembra_o_ultimo_servico_por_chave_ao_passar_pela_ia_local(self):
        self.usar('nvidia/nemotron-3-ultra-550b-a55b', 'nvidia', chave='nvapi-falsa-0987654321')
        self.assertEqual(self.alternar('ollama').json()['servico_chave'], 'nvidia')
        self.usar(chave=CHAVE)
        self.assertEqual(self.alternar('ollama').json()['servico_chave'], 'gemini')

    def test_volta_para_a_ia_local_mesmo_com_o_ollama_fechado(self):
        self.usar(chave=CHAVE)
        with patch.object(ia, 'modelos_instalados', side_effect=httpx.ConnectError('fechado')):
            self.assertEqual(self.alternar('ollama').status_code, 200)
        self.assertEqual(ia.carregar().provedor, ia.LOCAL)

    def test_a_ia_nao_muda_no_meio_de_uma_geracao(self):
        self.usar(chave=CHAVE)
        with patch.dict('core.config.estado_pipeline', {'executando': True}):
            respostas = [self.alternar('ollama'), self.usar(), self.client.put('/api/ia', json={'modelo': 'gemma4:12b'}),
                         self.client.delete('/api/ia/servico/gemini')]
        self.assertEqual([r.status_code for r in respostas], [409] * 4)
        self.assertEqual((ia.carregar().provedor, self.guardadas), ('gemini', {'gemini': CHAVE}))

    def test_remover_a_chave_volta_para_a_ia_local(self):
        self.usar(chave=CHAVE)
        resposta = self.client.delete('/api/ia/servico/gemini')
        self.assertEqual((resposta.status_code, resposta.json()['provedor'], self.guardadas), (200, 'ollama', {}))
        self.assertEqual(ia.modelo(), 'gemma4:12b')
        self.assertEqual(self.client.delete('/api/ia/servico/do-futuro').status_code, 422)

    def test_escolher_um_modelo_local_mantem_a_chave(self):
        self.usar(chave=CHAVE)
        self.assertEqual(self.client.put('/api/ia', json={'modelo': 'gemma4:12b'}).json()['provedor'], 'ollama')
        self.assertEqual(self.guardadas, {'gemini': CHAVE})

    def test_dependencias_e_diagnostico_dizem_se_ha_chave_sem_mostrar_nada_dela(self):
        self.usar(chave=CHAVE)
        ambiente = self.client.get('/api/ambiente').json()['dependencias']
        self.assertIn('Gemini', ' '.join(ambiente))
        texto = diagnostico.gerar()
        self.assertIn('Gemini API key, saved', texto)
        for trecho in (CHAVE, CHAVE[-4:]):
            self.assertNotIn(trecho, texto + json.dumps(ambiente))

    def proprio(self, modelo='cc/claude-sonnet', endereco='http://localhost:20128/v1', **extra):
        return self.usar(modelo, 'personalizado', endereco=endereco, **extra)

    def test_endereco_proprio_sem_chave_funciona_e_aparece_pelo_servidor(self):
        resposta = self.proprio(endereco=' http://localhost:20128/v1/chat/completions ')
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual((resposta.json()['provedor'], self.guardadas), ('personalizado', {}))
        servico = next(s for s in resposta.json()['servicos'] if s['id'] == 'personalizado')
        self.assertEqual((servico['nome'], servico['endereco'], servico['modelo'], servico['chave_final']),
                         ('localhost:20128', 'http://localhost:20128/v1', 'cc/claude-sonnet', None))
        self.assertEqual(str(self.pedidos[-1].url), 'http://localhost:20128/v1/chat/completions')
        self.assertEqual(json.loads(self.pedidos[-1].content)['model'], 'cc/claude-sonnet')
        self.assertEqual(self.client.get('/api/ia/estado').json(),
                         {'servico': 'localhost:20128', 'modelo': 'cc/claude-sonnet', 'conta': False, 'pronto': True})
        self.assertEqual(ia.identificador(), 'personalizado:cc/claude-sonnet')
        self.assertIn('custom endpoint, saved', diagnostico.gerar())
        self.assertNotIn('20128', diagnostico.modelo_de_ia())

    def test_endereco_proprio_com_chave_guarda_no_cofre(self):
        self.assertEqual(self.proprio(chave=CHAVE).status_code, 200)
        self.assertEqual(self.pedidos[-1].headers['authorization'], f'Bearer {CHAVE}')
        self.assertEqual(self.guardadas, {'personalizado': CHAVE})
        self.assertNotIn(CHAVE, ia.CONFIG_PATH.read_text(encoding='utf-8'))
        self.assertEqual(self.proprio('outro-modelo').status_code, 200, 'trocar o modelo usa a chave guardada')
        self.assertEqual(self.pedidos[-1].headers['authorization'], f'Bearer {CHAVE}')

    def test_a_chave_guardada_nunca_vai_para_um_endereco_novo(self):
        self.proprio(chave=CHAVE)
        self.assertEqual(self.proprio(endereco='http://127.0.0.1:1234/v1').status_code, 200)
        self.assertNotIn('authorization', self.pedidos[-1].headers)
        self.assertEqual(self.guardadas, {}, 'a chave do endereço antigo sai junto com ele')

    def test_endereco_proprio_invalido_nao_chama_nada(self):
        for extra in ({'endereco': 'http://exemplo.com/v1'}, {'endereco': 'localhost'}, {'endereco': None},
                      {'modelo': 'com espaço'}, {'modelo': ''}):
            with self.subTest(extra=extra):
                self.assertEqual(self.proprio(**extra).status_code, 422)
        self.assertEqual((self.pedidos, ia.carregar().provedor), ([], ia.LOCAL))

    def test_endereco_que_nao_responde_nao_troca_nada(self):
        def cair(pedido):
            raise httpx.ConnectError('recusada', request=pedido)
        with patch.object(ia.provedores, 'ClienteCompativel',
                lambda nome, endereco, chave, timeout, **o: ClienteCompativel(nome, endereco, chave, timeout, httpx.MockTransport(cair), **o)):
            resposta = self.proprio()
        self.assertEqual(resposta.status_code, 503)
        self.assertIn('localhost:20128', resposta.json()['detail'])
        self.assertEqual((ia.carregar().provedor, ia.carregar().endereco), (ia.LOCAL, ''))
        self.assertEqual(self.alternar('personalizado').status_code, 422)

    def test_lista_os_modelos_do_endereco_sem_mudar_nada(self):
        self.respostas = [httpx.Response(200, json={'data': [{'id': 'kr/minimax'}, {'id': 'cc/claude'}]})]
        resposta = self.client.post('/api/ia/personalizado/modelos', json={'endereco': 'http://localhost:20128/v1'})
        self.assertEqual(resposta.json(), {'modelos': ['cc/claude', 'kr/minimax']})
        self.assertEqual(str(self.pedidos[-1].url), 'http://localhost:20128/v1/models')
        self.assertEqual(ia.carregar().provedor, ia.LOCAL)
        self.assertEqual(self.client.post('/api/ia/personalizado/modelos', json={'endereco': 'http://exemplo.com'}).status_code, 422)

    def test_remover_o_endereco_proprio_esquece_tudo(self):
        self.proprio(chave=CHAVE)
        resposta = self.client.delete('/api/ia/servico/personalizado')
        self.assertEqual((resposta.status_code, resposta.json()['provedor'], self.guardadas), (200, 'ollama', {}))
        config = ia.carregar()
        self.assertEqual((config.endereco, config.modelos.get('personalizado')), ('', None))
        self.assertEqual(self.alternar('personalizado').status_code, 422)

    def test_conferencia_antes_de_gerar_para_so_no_que_nao_passa_sozinho(self):
        self.usar(chave=CHAVE)
        self.respostas = [httpx.Response(503)]
        curation.conferir_servico(Execucao())
        self.respostas = [httpx.Response(401)]
        with self.assertRaises(ErroProvedor) as erro:
            curation.conferir_servico(Execucao())
        self.assertEqual(erro.exception.tipo, 'chave')


if __name__ == '__main__':
    unittest.main()
