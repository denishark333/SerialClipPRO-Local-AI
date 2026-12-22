"""Checkpoints: uma nova execução da mesma VOD retoma o trabalho já feito."""
import contextlib
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import curation, execution, hybrid, transcription
from core.execution import Execucao


def segmentos(n):
    return [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'fala {i}'} for i in range(1, n + 1)]


RESPOSTA = json.dumps({'momentos': [{
    'inicio_id': 's000001', 'fim_id': 's000002', 'categoria': 'chat_humor', 'avaliacao': 'recomendado',
    'interesse': 4, 'clareza': 4, 'desfecho': 4, 'motivo': 'Pedido do chat e resposta.', 'titulo': 'O chat pediu', 'fala_chave': 'fala 1'}]})


class CuradoriaCheckpointTests(unittest.TestCase):
    def analisar(self, cache_dir, chat, usar_cache=True):
        transcricao = {'duracao': 40, 'segmentos': segmentos(4)}
        with patch.object(transcription, 'CACHE_DIR', cache_dir), \
                patch.object(curation.ollama, 'Client') as cliente, \
                contextlib.redirect_stdout(io.StringIO()):
            cliente.return_value.chat.side_effect = chat
            relatorio = curation.analisar_contexto(transcricao, 1, Execucao(), usar_cache=usar_cache)
        return relatorio, cliente.return_value.chat

    def test_segunda_execucao_reaproveita_blocos_sem_chamar_ollama(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache = Path(pasta)
            primeiro, chat1 = self.analisar(cache, lambda **k: {'message': {'content': RESPOSTA}})
            self.assertEqual(chat1.call_count, len(primeiro['janelas']))

            def ollama_fora(**k):
                raise ConnectionError('Ollama caiu')
            segundo, chat2 = self.analisar(cache, ollama_fora)
            chat2.assert_not_called()
            self.assertTrue(all(j['estado'] == 'analisado' and j.get('do_cache') for j in segundo['janelas']))
            self.assertEqual([c['inicio'] for c in segundo['selecionados']],
                             [c['inicio'] for c in primeiro['selecionados']])

    def test_resposta_invalida_nao_vira_checkpoint(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache = Path(pasta)
            self.analisar(cache, lambda **k: {'message': {'content': '{"momentos": "quebrado"}'}})
            self.assertEqual(list((cache / 'curadoria').glob('*.json')) if (cache / 'curadoria').exists() else [], [])
            _, chat = self.analisar(cache, lambda **k: {'message': {'content': RESPOSTA}})
            chat.assert_called()

    def test_termos_diferentes_geram_nova_avaliacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache = Path(pasta)
            self.analisar(cache, lambda **k: {'message': {'content': RESPOSTA}})
            transcricao = {'duracao': 40, 'segmentos': segmentos(4)}
            with patch.object(transcription, 'CACHE_DIR', cache), \
                    patch.object(curation.ollama, 'Client') as cliente, \
                    contextlib.redirect_stdout(io.StringIO()):
                cliente.return_value.chat.return_value = {'message': {'content': RESPOSTA}}
                curation.analisar_contexto(transcricao, 1, Execucao(), termos='stun', usar_cache=True)
            cliente.return_value.chat.assert_called()

    def test_sem_usar_cache_nada_e_gravado(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache = Path(pasta)
            self.analisar(cache, lambda **k: {'message': {'content': RESPOSTA}}, usar_cache=False)
            self.assertFalse((cache / 'curadoria').exists())


class AmostraCheckpointTests(unittest.TestCase):
    def transcrever(self, cache_dir, pasta_temp):
        extracoes = []

        def extrair(cmd, **kwargs):
            extracoes.append(cmd)
            with wave.open(cmd[-1], 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b'\0\0' * 16000 * 90)
            return SimpleNamespace(returncode=0, stderr=b'')

        segmento = SimpleNamespace(start=1.0, end=3.0, text='Tomei stun',
                                   words=[SimpleNamespace(start=1.0, end=1.5, word='Tomei'),
                                          SimpleNamespace(start=1.6, end=2.5, word='stun')])
        with patch.object(transcription, 'CACHE_DIR', cache_dir), \
                patch.object(execution, 'executar_comando', side_effect=extrair), \
                patch.object(hybrid, 'detectar_segmentos_narrativos', return_value={'picos': [100], 'duracao': 300}), \
                patch.object(hybrid, 'carregar_modelo') as modelo, \
                contextlib.redirect_stdout(io.StringIO()):
            modelo.return_value.transcribe.side_effect = lambda *a, **k: (iter([segmento]), None)
            dados, tempos = hybrid.transcrever_hibrido('cdn', pasta_temp, Execucao(), '', 0, 10, lambda d: None,
                                                       entrada='https://twitch.tv/videos/1')
        return dados, tempos, extracoes, modelo

    def test_segunda_execucao_nao_transcreve_amostras_de_novo(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache, temp = Path(pasta) / 'cache', Path(pasta) / 'temp'
            temp.mkdir()
            primeiro, _, extracoes1, modelo1 = self.transcrever(cache, temp)
            self.assertTrue(extracoes1)
            modelo1.assert_called_once()

            segundo, tempos, extracoes2, modelo2 = self.transcrever(cache, temp)
            self.assertEqual(extracoes2, [])
            modelo2.assert_not_called()
            self.assertEqual(tempos['amostras_do_cache'], len(primeiro['janelas_amostradas']))
            self.assertEqual(segundo, primeiro)
            self.assertEqual(list(temp.iterdir()), [])


class MapaCheckpointTests(unittest.TestCase):
    def mapear(self, cache_dir, duracao, entrada='https://twitch.tv/videos/1'):
        with patch.object(transcription, 'CACHE_DIR', cache_dir),                 patch.object(hybrid, 'medir_duracao', return_value=duracao),                 patch.object(hybrid, 'detectar_segmentos_narrativos',
                             return_value={'picos': [100, 200], 'duracao': 300}) as varredura,                 contextlib.redirect_stdout(io.StringIO()):
            mapa = hybrid.mapear_audio('cdn', entrada, 0, Execucao())
        return mapa, varredura

    def test_segunda_execucao_nao_varre_o_audio_de_novo(self):
        with tempfile.TemporaryDirectory() as pasta:
            primeiro, varredura1 = self.mapear(Path(pasta), 300.2)
            varredura1.assert_called_once()
            segundo, varredura2 = self.mapear(Path(pasta), 300.4)
            varredura2.assert_not_called()
            self.assertTrue(segundo['do_cache'])
            self.assertEqual(segundo['picos'], primeiro['picos'])

    def test_vod_que_cresceu_e_varrido_de_novo(self):
        # VOD de uma live em andamento: o mapa antigo deixaria o final de fora.
        with tempfile.TemporaryDirectory() as pasta:
            self.mapear(Path(pasta), 300)
            _, varredura = self.mapear(Path(pasta), 900)
            varredura.assert_called_once()

    def test_sem_duracao_conhecida_nao_usa_cache(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.mapear(Path(pasta), None)
            _, varredura = self.mapear(Path(pasta), None)
            varredura.assert_called_once()
            self.assertFalse((Path(pasta) / 'mapas').exists())


class GravacaoTests(unittest.TestCase):
    def test_conteudo_chega_ao_disco_antes_da_troca(self):
        ordem = []
        fsync, trocar = transcription.os.fsync, transcription.substituir
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(transcription.os, 'fsync', lambda n: (ordem.append('disco'), fsync(n))), \
                patch.object(transcription, 'substituir', lambda a, b: (ordem.append('troca'), trocar(a, b))):
            transcription.salvar_json(Path(pasta) / 'a.json', {'estado': 'ok'})
        self.assertEqual(ordem, ['disco', 'troca'])

    def test_arquivo_preso_por_instantes_nao_derruba_a_execucao(self):
        # No Windows, antivírus ou download do relatório seguram o arquivo por instantes.
        real = transcription.os.replace
        falhas = []
        def replace(origem, destino):
            if len(falhas) < 2:
                falhas.append(1)
                raise PermissionError(5, 'Acesso negado')
            real(origem, destino)
        with tempfile.TemporaryDirectory() as pasta,                 patch.object(transcription.os, 'replace', side_effect=replace),                 patch.object(transcription.time, 'sleep') as dormir:
            destino = Path(pasta) / 'relatorio.json'
            transcription.salvar_json(destino, {'estado': 'ok'})
            self.assertEqual(json.loads(destino.read_text(encoding='utf-8')), {'estado': 'ok'})
            self.assertEqual(dormir.call_count, 2)
            self.assertEqual(list(Path(pasta).glob('*.tmp')), [])

    def test_arquivo_preso_de_vez_ainda_avisa_e_limpa_o_temporario(self):
        with tempfile.TemporaryDirectory() as pasta,                 patch.object(transcription.os, 'replace', side_effect=PermissionError(5, 'Acesso negado')),                 patch.object(transcription.time, 'sleep'):
            with self.assertRaises(PermissionError):
                transcription.salvar_json(Path(pasta) / 'relatorio.json', {})
            self.assertEqual(list(Path(pasta).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
