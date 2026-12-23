import json
import unittest
from unittest.mock import patch

from core.hybrid import planejar_janelas, planejar_picos
from core.curation import analisar_contexto
from core.execution import Execucao
from core.pipeline import obter_stream_youtube
from api.models import PipelineRequest
from pydantic import ValidationError


class HybridTests(unittest.TestCase):
    def test_orcamento_e_cobertura_em_sete_horas(self):
        plano = planejar_janelas(list(range(600, 24000, 400)), 25200, 40, 600)
        self.assertLessEqual(len(plano), 40)
        self.assertLessEqual(sum(j['fim']-j['inicio'] for j in plano), 3600)
        self.assertTrue(all(600 <= j['inicio'] < j['fim'] <= 25200 for j in plano))
        self.assertGreater(max(j['inicio'] for j in plano), 23000)
        self.assertGreaterEqual(sum(j['origem'] == 'cobertura_temporal' for j in plano), 14)

    def test_cobertura_mesmo_sem_picos_e_video_curto(self):
        plano = planejar_janelas([], 25200, 40)
        self.assertEqual(len(plano), 40)
        curto = planejar_janelas([], 20, 40, 600)
        self.assertEqual(len(curto), 1)
        self.assertEqual(curto[0]['inicio'], 0)
        self.assertEqual(curto[0]['fim'], 20)

    def test_video_que_cabe_no_orcamento_e_transcrito_inteiro(self):
        # 22 min com 40 amostras de 90 s (60 min): uma transcrição contínua, sem emendas.
        plano = planejar_janelas([100, 500, 900], 1336, 40)
        self.assertEqual(plano, [{'inicio': 0, 'fim': 1336, 'origem': 'integral'}])
        # A abertura ignorada continua fora.
        self.assertEqual(planejar_janelas([], 1336, 40, 120), [{'inicio': 120, 'fim': 1336, 'origem': 'integral'}])
        # Exatamente no orçamento ainda é inteiro; um segundo além volta às amostras.
        self.assertEqual(len(planejar_janelas([], 3600, 40)), 1)
        acima = planejar_janelas([], 3601, 40)
        self.assertGreater(len(acima), 1)
        self.assertNotIn('integral', {j['origem'] for j in acima})
        # O limite de amostras escolhido pelo usuário muda a régua: 10 amostras = 15 min.
        self.assertGreater(len(planejar_janelas([], 1336, 10)), 1)

    def test_nao_junta_contextos_de_amostras_distantes(self):
        grupos = [[{'id': f'{i}-{j}', 'start': i*1000+j*10, 'end': i*1000+j*10+9,
                    'text': 'Conversa com chat', 'amostra': i} for j in range(3)] for i in range(2)]
        transcricao = {'duracao': 1100, 'segmentos': sum(grupos, []), 'janelas_amostradas': grupos}
        with patch('core.curation.ollama.Client') as cliente:
            cliente.return_value.chat.return_value = {'message': {'content': '{"momentos": []}'}}
            rel = analisar_contexto(transcricao, 2, Execucao())
            for call in cliente.return_value.chat.call_args_list:
                enviados = json.loads(call.kwargs['messages'][1]['content'])['segmentos']
                self.assertEqual(len({s['amostra'] for s in enviados}), 1)
        self.assertEqual({s['amostra'] for s in rel['selecionados']}, {0, 1})

    def test_link_do_video_do_youtube_sem_download(self):
        with patch('core.pipeline.yt_dlp.YoutubeDL') as ydl:
            sessao = ydl.return_value.__enter__.return_value
            sessao.extract_info.return_value = {'formats': [
                {'url': 'audio', 'vcodec': 'none', 'acodec': 'aac'},
                {'url': 'video', 'vcodec': 'h264', 'acodec': 'none'},
            ]}
            self.assertEqual(obter_stream_youtube('url'), 'video')
            sessao.download.assert_not_called()
            ydl.assert_called_once_with({'quiet': True, 'no_warnings': True, 'skip_download': True})

    def test_picos_uma_amostra_por_pico_da_vod_inteira(self):
        picos = [700, 9000, 30000, 54000]
        plano = planejar_picos(picos, 55000, ignorar_inicio=600)
        self.assertEqual([j['inicio'] for j in plano], [670, 8970, 29970, 53970])
        self.assertTrue(all(j['fim'] - j['inicio'] == 90 and j['origem'] == 'pico_audio' for j in plano))

    def test_picos_ignora_abertura_e_sobreposicao(self):
        plano = planejar_picos([100, 700, 720, 54990], 55000, ignorar_inicio=600)
        # 100 está na abertura; 720 sobrepõe 700; 54990 é ajustado ao fim da VOD.
        self.assertEqual([(j['inicio'], j['fim']) for j in plano], [(670, 760), (54910, 55000)])

    def test_picos_em_video_curto(self):
        self.assertEqual(planejar_picos([5], 20, ignorar_inicio=600), [{'inicio': 0, 'fim': 20, 'origem': 'pico_audio'}])

    def test_limites_validos(self):
        self.assertEqual(PipelineRequest(entrada='vod').modo_curadoria, 'hibrido')
        for valor in (0, 81):
            with self.assertRaises(ValidationError):
                PipelineRequest(entrada='vod', limite_amostras=valor)


if __name__ == '__main__':
    unittest.main()


class EstenderBordasTests(unittest.TestCase):
    """Cortes que encostam na borda da amostra ganham a fala de depois dela."""

    @staticmethod
    def frase(texto, inicio, amostra=0):
        palavras, t = [], inicio
        for palavra in texto.split():
            palavras.append({'start': t, 'end': t + .45, 'word': palavra, 'amostra': amostra})
            t += .5
        return palavras, t

    def estender(self, candidato, palavras, extensao, plano=None, duracao=2000):
        from core import hybrid
        transcricao = {'duracao': duracao, 'palavras': palavras,
                       'amostragem': plano or [{'inicio': 370.0, 'fim': 460.0, 'origem': 'cobertura_temporal'}]}
        pedidos = []

        def transcrever(modelo, fonte, janela, arquivo, execucao, termos, tempos, idioma='pt'):
            pedidos.append((round(janela['inicio'], 2), round(janela['fim'], 2)))
            # A extensão repete a fala do fim da amostra, agora sem o ponto falso, e continua.
            return {'segmentos': [{'palavras': [{'start': p['start'] - janela['inicio'], 'end': p['end'] - janela['inicio'],
                                                 'word': p['word']} for p in extensao]}]}
        with patch.object(hybrid, 'carregar_modelo'), patch.object(hybrid, '_transcrever_amostra', side_effect=transcrever), \
                patch.object(hybrid, 'atualizar_estado'):
            total = hybrid.estender_bordas([candidato], transcricao, 'fonte', '.', Execucao(), '', 'pt', 0)
        return total, pedidos, transcricao

    def test_corte_na_borda_termina_a_frase_que_continuava(self):
        inicio_fala, t = self.frase('Isso aqui foi uma conversa longa e boa.', 380.0)
        # Na amostra, o Whisper fecha com ponto a frase cortada na borda (460 s).
        cortada, _ = self.frase('E eu queria entender a questão dos comediantes.', 456.0)
        meio, _ = self.frase('palavra ' * 100, 384.5)
        palavras = inicio_fala + [p for p in meio if p['start'] < 455.5] + cortada
        # A fala real continua depois da borda e só termina em 466 s.
        extensao, _ = self.frase('E eu queria entender a questão dos comediantes da escola e do que eles fazem.', 456.0)
        candidato = {'inicio': 380.0, 'fim': 459.95, 'amostra': 0}
        total, pedidos, transcricao = self.estender(candidato, palavras, extensao)
        self.assertEqual(total, 1)
        self.assertEqual(pedidos, [(455.0, 490.0)])
        self.assertGreater(candidato['fim'], 463.0)
        self.assertEqual(candidato['limites'], 'estendidos')
        # As palavras com o ponto falso foram trocadas pelas da extensão (a legenda usa as novas).
        self.assertNotIn('comediantes.', [p['word'] for p in transcricao['palavras']])
        self.assertIn('fazem.', [p['word'] for p in transcricao['palavras']])

    def test_fala_quase_sem_pontos_nao_perde_o_desfecho(self):
        # O caso de verdade: 61 s escolhidos pela IA, com o último ponto aos 17 s. A extensão passa dos
        # 90 s sem pontuação nenhuma, e o corte voltava até aquele ponto.
        comeco, _ = self.frase('palavra ' * 33 + 'fim.', 398.0)
        resto, _ = self.frase('palavra ' * 78, 419.0)
        extensao, _ = self.frase('palavra ' * 14, 455.5)
        extensao += [{'start': t, 'end': t + .45, 'word': 'longe', 'amostra': 0} for t in (470.0, 480.0, 489.0)]
        candidato = {'inicio': 398.0, 'fim': 458.0, 'amostra': 0}
        self.estender(candidato, comeco + resto, extensao)
        self.assertGreaterEqual(candidato['fim'], 458.0)
        self.assertLess(candidato['fim'], 490.0)

    def test_corte_longe_da_borda_nao_transcreve_nada(self):
        palavras, _ = self.frase('Uma frase completa no meio da amostra.', 400.0)
        candidato = {'inicio': 400.0, 'fim': 420.0, 'amostra': 0}
        total, pedidos, _ = self.estender(candidato, palavras, [])
        self.assertEqual((total, pedidos), (0, []))
        self.assertEqual(candidato['fim'], 420.0)

    def test_sem_amostras_ou_no_fim_do_video_nada_muda(self):
        palavras, _ = self.frase('Uma frase completa.', 440.0)
        integral = [{'inicio': 0.0, 'fim': 460.0, 'origem': 'integral'}]
        candidato = {'inicio': 430.0, 'fim': 459.5, 'amostra': 0}
        self.assertEqual(self.estender(dict(candidato), palavras, [], plano=integral)[:2], (0, []))
        # A amostra termina junto com o vídeo: não há fala depois para buscar.
        self.assertEqual(self.estender(dict(candidato), palavras, [], duracao=460.0)[:2], (0, []))
