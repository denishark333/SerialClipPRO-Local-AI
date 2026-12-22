"""Transcrição na nuvem: o que vai, o que volta, as esperas, a chave e a volta para o PC."""
import io
import json
import logging
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import transcricao as api_transcricao
from core import cofre, config, diagnostico, estimativa, fila, provedores, resultado, transcription, transcricao_nuvem as nuvem, whisper
from core.execution import Execucao, PipelineCancelado
from core.transcricao_nuvem import ErroTranscricao, ModeloNuvem

CHAVE = 'gsk_chave-falsa-1234567890'
TURBO, COMPLETO = 'whisper-large-v3-turbo', 'whisper-large-v3'


def frase(inicio, fim, texto, **extra):
    return {'start': inicio, 'end': fim, 'text': texto, 'avg_logprob': -0.2, 'no_speech_prob': 0.01, **extra}


def palavras(*itens):
    return [{'word': p, 'start': a, 'end': b} for p, a, b in itens]


RESPOSTA = {'text': ' Bom dia. Vai, time!', 'segments': [frase(0, 1, ' Bom dia.'), frase(1, 2, ' Vai, time!')],
            'words': palavras(('Bom', 0, .4), ('dia', .4, .9), ('Vai', 1, 1.4), ('time', 1.4, 1.9))}


class NuvemTests(unittest.TestCase):
    """Dados e cofre de mentira: nenhum teste chega ao serviço, ao Windows ou à pasta da pessoa."""

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta, self.chaves = Path(pasta.name), {}
        for alvo, nome, valor in ((nuvem, 'CONFIG_PATH', self.pasta / 'config.json'),
                                  (transcription, 'CACHE_DIR', self.pasta / 'cache'),
                                  (cofre, 'ler', self.chaves.get),
                                  (cofre, 'guardar', self.chaves.__setitem__),
                                  (cofre, 'apagar', lambda nome: self.chaves.pop(nome, None))):
            troca = patch.object(alvo, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def usar(self, modelo=TURBO):
        nuvem.guardar_chave('groq', CHAVE)
        nuvem.salvar(nuvem.ConfigTranscricao(provedor='groq', modelos={'groq': modelo}))

    def modelo(self, responder, execucao=None, modelo=TURBO):
        return ModeloNuvem('groq', modelo, CHAVE, execucao, httpx.MockTransport(responder))

    def wav(self, segundos=3, valor=1000):
        arquivo = self.pasta / 'amostra.wav'
        nuvem._gravar_wav(arquivo, np.full(int(segundos * 16000), valor, np.int16))
        return arquivo

    def transcrever(self, modelo, falas=((0, 3),), segundos=3, **opcoes):
        trechos = [{'start': int(a * 16000), 'end': int(b * 16000)} for a, b in falas]
        with patch.object(nuvem, '_falas', return_value=trechos):
            return list(modelo.transcribe(str(self.wav(segundos)), word_timestamps=True, beam_size=5, vad_filter=True, **opcoes)[0])


class RespostaTests(NuvemTests):
    def test_palavras_ganham_a_pontuacao_da_frase_e_a_interface_e_a_do_faster_whisper(self):
        frases = self.transcrever(self.modelo(lambda _: httpx.Response(200, json=RESPOSTA)))
        self.assertEqual([(f.start, f.end, f.text) for f in frases], [(0, .9, 'Bom dia.'), (1, 1.9, 'Vai, time!')])
        self.assertEqual([p.word for f in frases for p in f.words], ['Bom', 'dia.', 'Vai,', 'time!'])

    def test_o_pedido_leva_so_o_audio_e_o_que_foi_escolhido(self):
        pedidos = []

        def responder(pedido):
            pedidos.append((pedido, pedido.read()))
            return httpx.Response(200, json=RESPOSTA)
        self.transcrever(self.modelo(responder), language='pt', hotwords='stun, nerf')
        pedido, corpo = pedidos[0]
        self.assertEqual(str(pedido.url), 'https://api.groq.com/openai/v1/audio/transcriptions')
        self.assertEqual(pedido.headers['authorization'], f'Bearer {CHAVE}')
        for esperado in (TURBO, 'verbose_json', 'stun, nerf', '\r\n\r\npt\r\n', 'filename="audio.flac"'):
            self.assertIn(esperado.encode(), corpo)
        self.assertEqual(corpo.count(b'name="timestamp_granularities[]"'), 2)
        self.assertNotIn(b'amostra', corpo)   # o nome do arquivo do app não vai
        self.assertIn(b'fLaC', corpo)
        self.assertEqual([p.name for p in self.pasta.glob('*.fala.*')], [])

    def test_as_pausas_nao_vao_e_os_tempos_voltam_para_o_lugar(self):
        enviados = []

        def responder(pedido):
            corpo = pedido.read()
            enviados.append(len(corpo))
            return httpx.Response(200, json=RESPOSTA)
        # 1 s de fala, 20 s de pausa, 1 s de fala: a segunda frase começa no segundo 21.
        frases = self.transcrever(self.modelo(responder), falas=((0, 1), (21, 22)), segundos=30)
        self.assertEqual([(f.start, f.end) for f in frases], [(0, .9), (21, 21.9)])
        self.assertEqual(len(enviados), 1)

    def test_tempos_cruzados_do_servico_ficam_em_ordem(self):
        # Casos de uma resposta de verdade da Groq (só os tempos; as palavras são outras).
        casos = {
            'começo adiantado': (((0, .26), (.26, .7), (.22, .96), (.96, 1.6)), ((0, .26), (.26, .7), (.7, .96), (.96, 1.6))),
            'fim esticado': (((26.62, 26.8), (26.8, 27.88), (27.48, 27.66), (27.66, 27.74)),
                             ((26.62, 26.8), (26.8, 27.48), (27.48, 27.66), (27.66, 27.74))),
            'uma dentro da outra': (((13.8, 14.16), (13.78, 14.1)), ((13.8, 13.98), (13.98, 14.16))),
            'em ordem, com pausa': (((0, .5), (.5, .9), (2, 2.4)), ((0, .5), (.5, .9), (2, 2.4))),
        }
        for nome, (veio, espera) in casos.items():
            with self.subTest(nome):
                entrada = palavras(*(('oi', a, b) for a, b in veio))
                saida = nuvem._em_ordem(entrada)
                self.assertEqual([(round(p['start'], 3), round(p['end'], 3)) for p in saida], list(espera))
                self.assertEqual(entrada, palavras(*(('oi', a, b) for a, b in veio)))   # a resposta guardada não muda

    def test_audio_sem_fala_nao_e_enviado(self):
        def responder(_):
            raise AssertionError('nada para enviar')
        self.assertEqual(self.transcrever(self.modelo(responder), falas=()), [])

    def test_fala_longa_vai_em_pedidos_de_ate_dez_minutos(self):
        falas = [{'start': i * 240 * 16000, 'end': (i + 1) * 240 * 16000} for i in range(6)]
        grupos = nuvem._agrupar(falas)
        self.assertEqual([len(g) for g in grupos], [2, 2, 2])
        self.assertEqual([f for g in grupos for f in g], falas)
        # FLAC nunca passa do PCM: 10 min de 16 kHz/16 bits já cabem nos 25 MB do plano grátis.
        self.assertLess(nuvem.MAXIMO_POR_PEDIDO * nuvem.TAXA * 2, 25_000_000)

    def test_frase_inventada_no_silencio_sai_com_as_palavras_dela(self):
        dados = {'text': 'x', 'segments': [frase(0, 1, 'Bom dia.'), frase(10, 12, 'Legendas pela comunidade', no_speech_prob=.9, avg_logprob=-1.4)],
                 'words': palavras(('Bom', 0, .4), ('dia', .4, .9), ('Legendas', 10, 11), ('pela', 11, 11.4), ('comunidade', 11.4, 12))}
        limpa = nuvem._limpar(dados)
        self.assertEqual([[p['word'] for p in f['palavras']] for f in nuvem._casar(limpa['segmentos'], limpa['palavras'])], [['Bom', 'dia.']])

    def casar(self, textos, soltas):
        segmentos = [{'start': i * 10, 'end': i * 10 + 9, 'text': t} for i, t in enumerate(textos)]
        itens = [{'word': p, 'start': i, 'end': i + 1} for p, i in soltas]
        return [[p['word'] for p in f['palavras']] for f in nuvem._casar(segmentos, itens)]

    def test_casa_letra_por_letra(self):
        casos = (
            (['Deu 100%, né?'], ['Deu', '100', 'né'], [['Deu', '100%,', 'né?']]),
            (['¿Qué? "Vai" (agora)…'], ['Qué', 'Vai', 'agora'], [['¿Qué?', '"Vai"', '(agora)…']]),
            (['今日は。元気？'], ['今日', 'は', '元気'], [['今日', 'は。', '元気？']]),   # sem espaços entre as palavras
            (['Guarda-chuva, tá.'], ['Guardachuva', 'tá'], [['Guarda-chuva,', 'tá.']]),
            (['São 20 reais. A vida é boa.'], ['São', 'vinte', 'reais', 'A', 'vida', 'é', 'boa'],
             [['São', 'vinte', 'reais.', 'A', 'vida', 'é', 'boa.']]),   # uma palavra que não casa não desalinha as outras
        )
        for textos, soltas, esperado in casos:
            with self.subTest(textos[0]):
                self.assertEqual(self.casar(textos, [(p, i) for i, p in enumerate(soltas)]), esperado)

    def test_palavras_dentro_da_frase_tambem_servem_e_valores_invalidos_saem(self):
        limpa = nuvem._limpar({'segments': [{**frase(0, 1, 'Oi.'), 'words': palavras(('Oi', 0, 1), ('x', 'nan', 2), ('y', 3, 2))}, frase(None, 1, 'z')]})
        self.assertEqual(([s['text'] for s in limpa['segmentos']], [p['word'] for p in limpa['palavras']]), (['Oi.'], ['Oi']))

    def test_resposta_sem_o_tempo_das_palavras_e_recusada(self):
        for corpo in ({'text': 'Bom dia.', 'segments': [frase(0, 1, 'Bom dia.')]}, {'erro': 1}, []):
            with self.subTest(corpo), self.assertRaises(ErroTranscricao) as erro:
                self.transcrever(self.modelo(lambda _, corpo=corpo: httpx.Response(200, json=corpo)))
            self.assertEqual(erro.exception.tipo, 'sem_resposta')

    def test_vocabulario_no_limite_sem_partir_um_termo(self):
        termos = ', '.join(f'termo{i:03d}' for i in range(100))
        cortado = nuvem._vocabulario(termos)
        self.assertLessEqual(len(cortado), nuvem.MAXIMO_TERMOS)
        self.assertRegex(cortado, r'termo\d{3}$')
        self.assertEqual(nuvem._vocabulario(None), '')


class CacheTests(NuvemTests):
    def test_o_mesmo_audio_nunca_e_enviado_duas_vezes(self):
        pedidos = []

        def responder(pedido):
            pedidos.append(pedido)
            return httpx.Response(200, json=RESPOSTA)
        primeira = self.transcrever(self.modelo(responder))
        self.assertEqual(self.transcrever(self.modelo(responder)), primeira)
        self.assertEqual(len(pedidos), 1)
        # Outro modelo, idioma ou vocabulário é outra transcrição.
        self.transcrever(self.modelo(responder, modelo=COMPLETO))
        self.transcrever(self.modelo(responder), language='en')
        self.transcrever(self.modelo(responder), hotwords='stun')
        self.assertEqual(len(pedidos), 4)

    def test_mudar_o_tratamento_refaz_o_guardado_sem_enviar_de_novo(self):
        self.usar()
        antes = transcription.chave_transcricao('vod', '')
        self.assertEqual((whisper.identificador(), whisper.para_cache()), (f'groq:{TURBO}', f'groq:{TURBO}#{nuvem.TRATAMENTO}'))
        with patch.object(nuvem, 'TRATAMENTO', nuvem.TRATAMENTO + 1):
            self.assertNotEqual(transcription.chave_transcricao('vod', ''), antes)
        nuvem.salvar(nuvem.ConfigTranscricao())
        self.assertEqual(whisper.para_cache(), whisper.MODELO)

    def test_os_caches_do_pc_continuam_valendo_e_nao_se_misturam_com_os_da_nuvem(self):
        no_pc = transcription.chave_transcricao('https://twitch.tv/videos/1', 'stun')
        self.assertEqual(whisper.identificador(), 'small')
        self.assertEqual(no_pc, transcription.chave(1, 'https://twitch.tv/videos/1', 'small', 'cpu', 'int8', 'pt', 'stun'))
        self.usar()
        self.assertEqual(whisper.identificador(), f'groq:{TURBO}')
        self.assertNotEqual(transcription.chave_transcricao('https://twitch.tv/videos/1', 'stun'), no_pc)


class FalhaTests(NuvemTests):
    def falha(self, *args, **kwargs):
        with patch.object(nuvem, 'ESPERAS', ()), self.assertRaises(ErroTranscricao) as erro:
            self.transcrever(self.modelo(lambda _: httpx.Response(*args, **kwargs)))
        return erro.exception

    def test_cada_resposta_de_erro_vira_o_tipo_certo_e_diz_a_fila_o_que_fazer(self):
        def corpo(texto):
            return {'error': {'message': texto, 'type': 'x'}}
        casos = ((401, 'Invalid API Key', 'chave', 'transcricao'), (403, 'Forbidden', 'acesso', 'transcricao'),
                 (404, 'The model does not exist', 'modelo', 'transcricao'), (402, 'x', 'sem_saldo', 'transcricao'),
                 (429, 'Rate limit reached: seconds of audio per hour', 'limite', 'transcricao'),
                 (429, 'Rate limit reached: seconds of audio per day', 'limite_dia', 'transcricao'),
                 (503, 'over capacity', 'lotado', 'rede'), (413, 'too large', 'recusou', 'transcricao'))
        for status, texto, tipo, motivo in casos:
            with self.subTest(f'{status} {tipo}'):
                erro = self.falha(status, json=corpo(texto))
                self.assertEqual((erro.tipo, resultado.motivo_da_falha(erro)), (tipo, motivo))
                self.assertIn('Groq', str(erro))
                self.assertNotIn('transcricao_nuvem.', str(erro))   # toda falha tem a sua frase

    def test_sem_internet_a_fila_tenta_de_novo_mais_tarde(self):
        def cair(_):
            raise httpx.ConnectError('sem rede')
        with patch.object(nuvem, 'ESPERAS', ()), self.assertRaises(ErroTranscricao) as erro:
            self.transcrever(self.modelo(cair))
        self.assertEqual((erro.exception.tipo, resultado.motivo_da_falha(erro.exception)), ('conexao', 'rede'))

    def test_todas_as_frases_existem_nos_dois_idiomas(self):
        from core.textos import TEXTOS
        for tipo in ('sem_chave', 'chave', 'acesso', 'sem_saldo', 'limite', 'limite_dia', 'lotado', 'modelo', 'demora',
                     'conexao', 'sem_resposta', 'recusou', 'em_andamento'):
            self.assertEqual(len(TEXTOS[f'transcricao_nuvem.{tipo}']), 2, tipo)

    def test_espera_o_que_o_servico_pediu_mostra_a_contagem_e_continua(self):
        respostas = [httpx.Response(429, headers={'retry-after': '1.2'}, json={'error': {'message': 'per minute'}}), httpx.Response(200, json=RESPOSTA)]
        mostrados = []
        execucao = Execucao()
        execucao.cancelamento = SimpleNamespace(is_set=lambda: False, wait=lambda s: False)
        with patch.dict(config.estado_pipeline, {'status': 'Amostra 3/40', 'etapa': 2, 'progresso_pct': 27, 'cancelando': False}), \
                patch.object(nuvem, 'atualizar_estado', side_effect=lambda *a: mostrados.append(a)):
            frases = self.transcrever(self.modelo(lambda _: respostas.pop(0), execucao))
        self.assertEqual(len(frases), 2)
        self.assertEqual(len(mostrados), 4)   # 3 segundos de contagem e a volta do status
        self.assertIn('Groq', mostrados[0][0])
        self.assertEqual(mostrados[-1], ('Amostra 3/40', 2, 27))

    def test_quanto_esperar(self):
        def erro(tipo, esperar=None):
            return ErroTranscricao(tipo, 'Groq', TURBO, 429, '', esperar)
        self.assertEqual(nuvem._proxima_espera(erro('limite', 1500.5), 0), 1502)   # o limite por hora volta sozinho
        self.assertIsNone(nuvem._proxima_espera(erro('limite', 7000), 0))
        self.assertIsNone(nuvem._proxima_espera(erro('limite_dia', 60), 0))
        self.assertIsNone(nuvem._proxima_espera(erro('chave'), 0))
        self.assertEqual([nuvem._proxima_espera(erro('lotado'), i) for i in range(4)], [5, 20, 60, None])

    def test_cancelar_vale_no_meio_da_espera_e_do_envio(self):
        execucao = Execucao()

        def responder(_):
            execucao.cancelamento.set()
            return httpx.Response(429, headers={'retry-after': '3000'}, text='per hour')
        with self.assertRaises(PipelineCancelado):
            self.transcrever(self.modelo(responder, execucao))
        self.assertFalse(list((self.pasta / 'cache').rglob('*.json')))

    def test_a_chave_e_o_numero_da_conta_nao_vao_para_o_log(self):
        with self.assertLogs(level=logging.DEBUG) as registros:
            erro = self.falha(429, json={'error': {'message': f'Rate limit in organization `org_01abcDEF` key {CHAVE} per day'}})
        for texto in ('\n'.join(registros.output), erro.detalhe):
            self.assertNotIn(CHAVE, texto)
            self.assertNotIn('org_01abcDEF', texto)

    def test_conferir_nao_envia_audio(self):
        pedidos = []

        def responder(pedido):
            pedidos.append((pedido.method, pedido.url.path))
            return httpx.Response(200, json={'id': TURBO})
        self.modelo(responder).conferir()
        self.assertEqual(pedidos, [('GET', f'/openai/v1/models/{TURBO}')])

    def test_a_fila_para_e_devolve_o_video_quando_a_transcricao_nao_serve(self):
        teste = fila.Fila(self.pasta / 'fila')
        teste._rodada = {'feitos': 0, 'cortes': 0, 'falhas': 0}
        item = {'entrada': 'x', 'estado': 'processando', 'opcoes': {'modo_curadoria': 'manual', 'max_cortes': 1}, 'cortes': []}
        teste._registrar(item, resultado.Resultado(resultado.FALHOU, [], resultado.TRANSCRICAO, 'A Groq não aceitou a chave.'))
        self.assertEqual((item['estado'], teste._pausa), ('aguardando', {'motivo': 'transcricao', 'mensagem': 'A Groq não aceitou a chave.'}))


class EscolhaTests(NuvemTests):
    def test_o_padrao_e_o_pc_e_config_estranha_volta_para_ele(self):
        self.assertIsNone(nuvem.abrir())
        self.assertIsNone(nuvem.servico())
        for texto in ('{', '{"provedor": "outro"}', '{"provedor": "groq", "modelos": 3}'):
            nuvem.CONFIG_PATH.write_text(texto, encoding='utf-8')
            self.assertIsNone(nuvem.servico(), texto)

    def test_carregar_modelo_entrega_a_nuvem_so_quando_escolhida(self):
        with patch.object(whisper, 'carregar_local', return_value='pc') as local:
            self.assertEqual(whisper.carregar_modelo(), 'pc')
            self.usar(COMPLETO)
            modelo = whisper.carregar_modelo()
            local.assert_called_once()
        self.assertEqual((modelo.nome, modelo.modelo, whisper.dispositivo()), ('Groq', COMPLETO, 'Groq'))

    def test_sem_chave_no_cofre_avisa_em_vez_de_usar_o_pc_calado(self):
        self.usar()
        self.chaves.clear()
        with self.assertRaises(ErroTranscricao) as erro:
            whisper.carregar_modelo()
        self.assertEqual(erro.exception.tipo, 'sem_chave')

    def test_a_chave_nao_se_mistura_com_a_das_ias(self):
        self.usar()
        self.assertEqual(list(self.chaves), ['transcricao-groq'])
        self.assertNotIn('transcricao-groq', provedores.PROVEDORES)

    def test_diagnostico_diz_quem_transcreve_sem_a_chave(self):
        self.assertIn('small on this PC', diagnostico.transcricao())
        self.usar()
        texto = diagnostico.transcricao()
        self.assertEqual(texto, f'{TURBO} (Groq API key, saved)')
        self.assertNotIn(CHAVE[-4:], texto)

    def test_estimativa_usa_as_geracoes_com_a_mesma_transcricao(self):
        def geracao(analise, por):
            return {'modo': 'hibrido', 'arquivo': False, 'duracao': 3600, 'do_cache': False, 'por_segundo_de_corte': 1,
                    'analise': analise, 'segundos_de_corte': 100, 'cortes': 2, 'transcricao': por}
        execucoes = [geracao(6000, 'small'), geracao(60, f'groq:{TURBO}')]
        self.assertGreater(estimativa.estimar('hibrido', False, 2, duracao=3600, execucoes=execucoes)['minimo'], 5000)
        self.usar()
        self.assertLess(estimativa.estimar('hibrido', False, 2, duracao=3600, execucoes=execucoes)['maximo'], 200)


class ApiTests(NuvemTests):
    def setUp(self):
        super().setUp()
        app = FastAPI()
        app.include_router(api_transcricao.router, prefix='/api')
        self.api = TestClient(app, base_url='http://127.0.0.1')

    def servir(self, responder):
        troca = patch.object(nuvem.httpx, 'Client', side_effect=lambda real=httpx.Client, **o: real(**{**o, 'transport': httpx.MockTransport(responder)}))
        troca.start()
        self.addCleanup(troca.stop)

    def usar_pela_api(self, **corpo):
        return self.api.put('/api/transcricao/servico', json={'provedor': 'groq', 'modelo': TURBO, **corpo})

    def test_so_a_chave_que_funcionou_e_guardada_e_ligada(self):
        audios = []

        def responder(pedido):
            corpo = pedido.read()
            audios.append(corpo)
            return httpx.Response(200, json={'text': '', 'segments': [], 'words': []})
        self.servir(responder)
        self.assertEqual(self.api.get('/api/transcricao').json()['provedor'], 'local')
        dados = self.usar_pela_api(chave=f'  {CHAVE}\n').json()
        self.assertEqual((dados['provedor'], dados['servicos'][0]['chave_final'], dados['servicos'][0]['modelo']), ('groq', CHAVE[-4:], TURBO))
        self.assertNotIn(CHAVE, json.dumps(dados))
        self.assertEqual(self.api.get('/api/transcricao/estado').json(), {'servico': 'Groq', 'pronto': True})
        with wave.open(io.BytesIO(audios[0][audios[0].index(b'RIFF'):]), 'rb') as wav:
            self.assertEqual(set(wav.readframes(wav.getnframes())), {0})   # o teste é silêncio

    def test_chave_recusada_nao_muda_nada(self):
        self.servir(lambda _: httpx.Response(401, json={'error': {'message': 'Invalid API Key'}}))
        resposta = self.usar_pela_api(chave=CHAVE)
        self.assertEqual(resposta.status_code, 422)
        self.assertNotIn(CHAVE, resposta.text)
        self.assertEqual((self.chaves, nuvem.servico()), ({}, None))

    def test_pedidos_invalidos(self):
        self.assertEqual(self.usar_pela_api(chave='com espaço no meio').status_code, 422)
        self.assertEqual(self.usar_pela_api(modelo='outro', chave=CHAVE).status_code, 422)
        self.assertEqual(self.usar_pela_api().status_code, 422)   # sem chave digitada nem guardada
        self.assertEqual(self.api.put('/api/transcricao/provedor', json={'provedor': 'groq'}).status_code, 422)
        self.assertEqual(self.api.put('/api/transcricao/provedor', json={'provedor': 'x'}).status_code, 422)
        self.assertEqual(self.api.delete('/api/transcricao/servico/x').status_code, 422)

    def test_volta_para_o_pc_guardando_a_chave_e_remover_apaga(self):
        self.usar(COMPLETO)
        dados = self.api.put('/api/transcricao/provedor', json={'provedor': 'local'}).json()
        self.assertEqual((dados['provedor'], dados['servicos'][0]['chave_final'], dados['servicos'][0]['modelo']), ('local', CHAVE[-4:], COMPLETO))
        self.assertEqual(self.api.put('/api/transcricao/provedor', json={'provedor': 'groq'}).json()['provedor'], 'groq')
        dados = self.api.delete('/api/transcricao/servico/groq').json()
        self.assertEqual((dados['provedor'], dados['servicos'][0]['chave_final'], self.chaves), ('local', None, {}))

    def test_nao_troca_no_meio_de_uma_geracao(self):
        self.usar()
        with patch.dict(config.estado_pipeline, {'executando': True}):
            for resposta in (self.usar_pela_api(chave=CHAVE), self.api.put('/api/transcricao/provedor', json={'provedor': 'local'}),
                             self.api.delete('/api/transcricao/servico/groq')):
                self.assertEqual(resposta.status_code, 409)


if __name__ == '__main__':
    unittest.main()
