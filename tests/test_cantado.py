"""Vídeo só cantado: o detector de fala joga a voz fora, e o app escuta de novo sem ele."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import httpx

from core import context_pipeline, execution, hybrid, transcription, whisper
from core.execution import Execucao
from tests.test_transcricao_nuvem import NuvemTests, frase, palavras


def verso(texto, confianca):
    return SimpleNamespace(start=1., end=3., text=texto, avg_logprob=confianca,
                           words=[SimpleNamespace(start=1., end=2., word=texto)])


class Cantor:
    """Um Whisper de mentira: com o detector não ouve nada; sem ele, ouve o verso e inventa "Música" no instrumental."""

    def __init__(self, com_detector=()):
        self.pedidos, self.com_detector = [], com_detector

    def transcribe(self, arquivo, vad_filter, **_):
        self.pedidos.append(vad_filter)
        return iter(self.com_detector if vad_filter else [verso('Verso', -.5), verso('Música', -1.31)]), None


class CantadoTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta, self.segundos, self.temporarias = Path(pasta.name), 58, 0
        for alvo, nome, valor in ((transcription, 'CACHE_DIR', self.pasta / 'cache'), (execution, 'executar_comando', self.extrair),
                                  (hybrid, 'medir_duracao', lambda *_: None),
                                  (hybrid, 'detectar_segmentos_narrativos', lambda *_, **__: {'picos': [20], 'duracao': self.segundos})):
            troca = patch.object(alvo, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def extrair(self, cmd, **_):
        blocos = '%05d' in cmd[-1]
        for i in range(-(-self.segundos // 600) if blocos else 1):
            with wave.open(cmd[-1] % i if blocos else cmd[-1], 'wb') as wav:
                wav.setparams((1, 2, 16000, 0, 'NONE', None))
                wav.writeframes(b'\0\0' * 16000 * (min(600, self.segundos - 600 * i) if blocos else 58))
        return SimpleNamespace(returncode=0, stderr=b'')

    def temporaria(self):
        self.temporarias += 1
        pasta = self.pasta / f'temp{self.temporarias}'
        pasta.mkdir()
        return pasta

    def amostras(self, cantor, modo='hibrido'):
        with patch.object(hybrid, 'carregar_modelo', return_value=cantor):
            return hybrid.transcrever_hibrido('cdn', self.temporaria(), Execucao(), '', 0, 40, lambda _: None, entrada='https://x/v', modo=modo)[0]

    def completo(self, cantor):
        with patch.object(transcription, 'carregar_modelo', return_value=cantor):
            return transcription.transcrever_completo('cdn', 'https://x/v', self.temporaria(), Execucao())[0]

    def test_video_cantado_ganha_legenda_nos_modos_com_amostras(self):
        for modo in ('hibrido', 'picos'):
            with self.subTest(modo), patch.object(transcription, 'CACHE_DIR', self.pasta / modo):
                cantor = Cantor()
                dados = self.amostras(cantor, modo)
                self.assertEqual(cantor.pedidos, [True, False])
                self.assertEqual([p['word'] for p in dados['palavras']], ['Verso'])   # o "Música" inventado fica de fora
                self.assertEqual([len(g) for g in dados['janelas_amostradas']], [1])

    def test_o_vazio_guardado_antes_do_conserto_nao_impede_a_nova_tentativa(self):
        self.amostras(Cantor())
        repetido = Cantor()
        self.assertEqual([p['word'] for p in self.amostras(repetido)['palavras']], ['Verso'])
        self.assertEqual(repetido.pedidos, [])   # as duas passadas já estavam guardadas

    def test_com_fala_nao_ha_segunda_passada(self):
        for transcrever in (self.amostras, self.completo):
            cantor = Cantor([verso('Fala', -.3)])
            self.assertEqual([p['word'] for p in transcrever(cantor)['palavras']], ['Fala'])
            self.assertEqual(cantor.pedidos, [True])

    def test_video_longo_sem_fala_nao_e_ouvido_duas_vezes(self):
        self.segundos = whisper.MAXIMO_CANTADO + 60
        for transcrever in (self.amostras, self.completo):
            cantor = Cantor()
            self.assertEqual(transcrever(cantor)['palavras'], [])
            self.assertNotIn(False, cantor.pedidos)

    def test_aprofundado_escuta_de_novo_e_refaz_o_vazio_guardado(self):
        self.segundos = 658   # dois blocos: os tempos do segundo contam desde o começo do vídeo
        cantor = Cantor()
        dados = self.completo(cantor)
        self.assertEqual(cantor.pedidos, [True, True, False, False])
        self.assertEqual([(p['word'], p['start']) for p in dados['palavras']], [('Verso', 1.), ('Verso', 601.)])
        self.assertEqual(dados['duracao'], 658)
        cache = transcription.CACHE_DIR / (transcription.chave_transcricao('https://x/v', '', 'pt') + '.json')
        antigo = {c: v for c, v in dados.items() if c != 'escutado_de_novo'} | {'segmentos': [], 'palavras': []}
        transcription.salvar_json(cache, antigo)
        self.assertEqual(len(self.completo(Cantor())['palavras']), 2)

    def test_aprofundado_sem_nada_mesmo_nao_repete_a_cada_geracao(self):
        class Mudo(Cantor):
            def transcribe(self, arquivo, vad_filter, **_):
                self.pedidos.append(vad_filter)
                return iter(()), None
        self.completo(Mudo())
        mudo = Mudo()
        self.assertEqual(self.completo(mudo)['segmentos'], [])
        self.assertEqual(mudo.pedidos, [])

    def test_trecho_marcado_a_mao_tambem(self):
        cantor = Cantor()
        with patch.object(whisper, 'carregar_modelo', return_value=cantor), patch('core.audio.medir_duracao', return_value=58.):
            dados, _ = context_pipeline.trechos_manuais([{'inicio': 10., 'fim': 40.}], 'a', 'v', self.temporaria(), Execucao(), '', 'pt', True)
        self.assertEqual(cantor.pedidos, [True, False])
        self.assertEqual([(p['word'], p['start']) for p in dados['palavras']], [('Verso', 11.)])


class CantadoNaNuvemTests(NuvemTests):
    def test_sem_o_detector_o_audio_inteiro_vai_e_a_invencao_sai(self):
        resposta = {'text': 'Verso Música',
                    'segments': [{**frase(0, 1, ' Verso'), 'avg_logprob': -.5}, {**frase(1, 2, ' Música'), 'avg_logprob': -1.31, 'no_speech_prob': .4}],
                    'words': palavras(('Verso', 0, .9), ('Música', 1, 1.9))}
        modelo = self.modelo(lambda _: httpx.Response(200, json=resposta))
        with patch.object(self.nuvem(), '_falas', return_value=[]) as detector:
            self.assertEqual(list(whisper.ouvir(modelo, self.wav(), 'pt')), [])
            frases = list(whisper.ouvir(modelo, self.wav(), 'pt', so_fala=False))
        detector.assert_called_once()
        self.assertEqual([(f.text, f.start) for f in frases], [('Verso', 0)])

    def test_audio_longo_vai_em_pedacos_que_cabem_num_pedido(self):
        import numpy as np
        nuvem = self.nuvem()
        pedacos = nuvem._inteiro(np.zeros(int(1500.5 * nuvem.TAXA), np.int16))
        self.assertEqual([(p['start'] / nuvem.TAXA, p['end'] / nuvem.TAXA) for p in pedacos], [(0, 600), (600, 1200), (1200, 1500.5)])
        self.assertEqual(len(nuvem._agrupar(pedacos)), 3)

    @staticmethod
    def nuvem():
        from core import transcricao_nuvem
        return transcricao_nuvem


if __name__ == '__main__':
    unittest.main()
