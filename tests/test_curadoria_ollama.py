"""Chamada ao Ollama na curadoria: novas tentativas nas falhas passageiras e cancelamento na hora."""
import json
import logging
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

import httpx
import ollama

from core import curation
from core.execution import Execucao, PipelineCancelado


class Coletor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.linhas = []

    def emit(self, registro):
        self.linhas.append(registro.getMessage())


class ConversarTests(unittest.TestCase):
    def setUp(self):
        self.avisos = Coletor()
        logging.getLogger('clippro.ia').addHandler(self.avisos)
        self.addCleanup(logging.getLogger('clippro.ia').removeHandler, self.avisos)
        esperas = patch.object(curation, 'ESPERAS_NOVA_TENTATIVA', (0, 0))
        esperas.start()
        self.addCleanup(esperas.stop)
        self.resposta = {'message': {'content': json.dumps({'momentos': []})}}

    def conversar(self, cliente, execucao=None):
        return curation.conversar(cliente, execucao or Execucao(), 'Curadoria: bloco 1/1', model='m', messages=[])

    def test_falha_passageira_tenta_de_novo_e_segue(self):
        cliente = MagicMock()
        cliente.chat.side_effect = [ollama.ResponseError('llama-server process has terminated', 500), self.resposta]
        self.assertIs(self.conversar(cliente), self.resposta)
        self.assertEqual(cliente.chat.call_count, 2)
        self.assertEqual(len(self.avisos.linhas), 1)
        self.assertIn('Curadoria: bloco 1/1 falhou', self.avisos.linhas[0])
        self.assertIn('(1/2)', self.avisos.linhas[0])

    def test_desiste_depois_das_novas_tentativas(self):
        cliente = MagicMock()
        cliente.chat.side_effect = ConnectionError('Ollama fora do ar')
        with self.assertRaises(ConnectionError):
            self.conversar(cliente)
        self.assertEqual(cliente.chat.call_count, len(curation.ESPERAS_NOVA_TENTATIVA) + 1)

    def test_erro_que_nao_passa_sozinho_nao_tenta_de_novo(self):
        for erro in (ollama.ResponseError('model "x" not found', 404), ValueError('JSON inválido')):
            cliente = MagicMock()
            cliente.chat.side_effect = erro
            with self.assertRaises(type(erro)):
                self.conversar(cliente)
            self.assertEqual(cliente.chat.call_count, 1)
        self.assertEqual(self.avisos.linhas, [])

    def test_quais_falhas_sao_passageiras(self):
        pedido = httpx.Request('POST', 'http://127.0.0.1:11434/api/chat')
        passageiras = [ollama.ResponseError('x', 500), ollama.ResponseError('x', 503), ConnectionError('recusou'),
                       httpx.ConnectTimeout('fora do ar', request=pedido),
                       httpx.RemoteProtocolError('Server disconnected', request=pedido)]
        definitivas = [ollama.ResponseError('x', 404), ollama.ResponseError('x', 400), ValueError('json'),
                       KeyError('message')]
        self.assertTrue(all(curation.falha_passageira(e) for e in passageiras))
        self.assertFalse(any(curation.falha_passageira(e) for e in definitivas))
        # Esgotou o limite do bloco: repetir no mesmo PC levaria o mesmo tempo.
        self.assertFalse(curation.falha_passageira(httpx.ReadTimeout('demorou', request=pedido)))

    def test_cancelar_durante_a_resposta_vale_na_hora(self):
        execucao = Execucao()
        liberar = threading.Event()
        cliente = MagicMock()
        cliente.chat.side_effect = lambda **_: liberar.wait(30) and self.resposta
        threading.Timer(.3, execucao.cancelamento.set).start()
        inicio = time.monotonic()
        try:
            with self.assertRaises(PipelineCancelado):
                self.conversar(cliente, execucao)
            # O Ollama ainda "responderia" por 30 s; o cancelamento não espera por ele.
            self.assertLess(time.monotonic() - inicio, 2)
        finally:
            liberar.set()

    def test_cancelar_durante_a_espera_da_nova_tentativa_vale_na_hora(self):
        execucao = Execucao()
        cliente = MagicMock()
        cliente.chat.side_effect = ConnectionError('fora do ar')
        threading.Timer(.3, execucao.cancelamento.set).start()
        inicio = time.monotonic()
        with patch.object(curation, 'ESPERAS_NOVA_TENTATIVA', (30, 30)), self.assertRaises(PipelineCancelado):
            self.conversar(cliente, execucao)
        self.assertLess(time.monotonic() - inicio, 2)
        self.assertEqual(cliente.chat.call_count, 1)


class CuradoriaComFalhaPassageiraTests(unittest.TestCase):
    def test_bloco_que_falhou_uma_vez_e_avaliado_normalmente(self):
        segmentos = [dict(id=f's{i}', start=i * 100., end=i * 100. + 20, text='Uma conversa com o chat.') for i in range(8)]
        resposta = {'message': {'content': json.dumps({'momentos': []})}}
        with patch.object(curation.ollama, 'Client') as cliente, \
                patch.object(curation, 'ESPERAS_NOVA_TENTATIVA', (0, 0)):
            # Cada bloco: primeiro o modelo ainda carregando (503), depois a resposta.
            cliente.return_value.chat.side_effect = lambda **_: (
                resposta if cliente.return_value.chat.call_count % 2 == 0 else
                (_ for _ in ()).throw(ollama.ResponseError('loading model', 503)))
            relatorio = curation.analisar_contexto({'duracao': 800, 'segmentos': segmentos}, 2, Execucao())
        resumo = relatorio['resumo_curadoria']
        self.assertEqual(resumo['analisadas'], resumo['janelas'])
        self.assertEqual(resumo['falhas_tentadas'], 0)


if __name__ == '__main__':
    unittest.main()
