"""Limites, reserva e sincronização na revisão de cortes."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from core import review, review_margin
from core.execution import Execucao


class LimitesTests(TestCase):
    def test_legado_usa_todo_o_material_e_limites_sao_validados(self):
        self.assertEqual(review.limites({'duracao': 12}), (0, 12))
        self.assertEqual(review.limites({'duracao': 42, 'inicio_corte': 15, 'fim_corte': 27}), (15, 27))
        for inicio, fim in [(-1, 4), (3, 3), (5, 4), (0, 13), (float('nan'), 5), (0, float('inf'))]:
            with self.subTest(inicio=inicio, fim=fim), self.assertRaises(ValueError):
                review.limites({'duracao': 12}, inicio, fim)

    def test_tempos_iguais_na_tela_nao_sao_sobreposicao(self):
        # A tela mostra 15,72 nos dois; guardado, um deles é 15.719999999999999.
        certas = review.conferir_tempos([dict(start=14.26, end=15.72, text='a'), dict(start=15.719999999999999, end=18, text='b')], 20)
        self.assertEqual([(g['start'], g['end'], g['text']) for g in certas], [(14.26, 15.72, 'a'), (15.72, 18, 'b')])

    def test_o_erro_de_tempo_diz_qual_legenda(self):
        casos = {'Legenda 2 começa em 1,50 s, antes de a Legenda 1 terminar (2,00 s)': [(0, 2), (1.5, 3)],
                 'Legenda 1 começa em 2,00 s e termina em 1,00 s': [(2, 1)],
                 'Legenda 2 termina em 21,00 s, depois do fim do vídeo (20,00 s)': [(0, 2), (2, 21)]}
        for esperado, tempos in casos.items():
            with self.subTest(esperado), patch.object(review.interface, 'idioma', return_value='pt-BR'), self.assertRaises(ValueError) as erro:
                review.conferir_tempos([dict(start=a, end=b, text='x') for a, b in tempos], 20)
            self.assertIn(esperado, str(erro.exception))

    def test_palavras_sao_filtradas_e_rebaseadas_sem_mudar_a_base(self):
        grupos = [{'palavras': [{'start': 1, 'end': 2, 'word': 'fora'},
                                {'start': 4, 'end': 6, 'word': 'inicio'},
                                {'start': 8, 'end': 9, 'word': 'fim'}]}]
        antes = json.dumps(grupos)
        self.assertEqual(review.palavras_no_intervalo(grupos, 5, 8.5), [[
            {'start': 0, 'end': 1, 'word': 'inicio'}, {'start': 3, 'end': 3.5, 'word': 'fim'}]])
        self.assertEqual(json.dumps(grupos), antes)

    def test_transcreve_apenas_lacunas_da_margem(self):
        self.assertEqual(review_margin.lacunas(5, 55, [(20, 40)]), [(5, 20), (40, 55)])
        self.assertEqual(review_margin.lacunas(0, 30, [(0, 20), (15, 30)]), [])
        self.assertEqual(review_margin.lacunas(0, 20, [(40, 50)]), [(0, 20)])

    def test_margens_fora_da_amostragem_recebem_palavras_em_tempo_da_base(self):
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(review_margin, 'executar_comando', return_value=subprocess.CompletedProcess([], 0, '50')), \
                patch('core.whisper.carregar_modelo', return_value='modelo'), \
                patch('core.hybrid._transcrever_amostra') as transcrever:
            ampliado = Path(pasta)/'ampliado.mp4'
            ampliado.write_bytes(b'video com margem')
            origem = dict(inicio=20., fim=40., a=5., b=55., ampliado=str(ampliado), duracao=100., termos='',
                          idioma='pt', transcricao={'amostragem': [{'inicio': 20, 'fim': 40}],
                                                    'palavras': [dict(start=21, end=22, word='Centro.')]})
            transcrever.return_value = {'segmentos': [{'palavras': [dict(start=0, end=1, word='Margem.')]}]}
            dados = review_margin.preparar(origem, Path(pasta)/'reserva.mp4', Execucao())
            # Sem rede: o arquivo baixado na extração é só movido para a base.
            self.assertEqual((Path(pasta)/'reserva.mp4').read_bytes(), b'video com margem')
            self.assertFalse(ampliado.exists())
            self.assertEqual([c.args[2] for c in transcrever.call_args_list],
                             [{'inicio': 0, 'fim': 15}, {'inicio': 35, 'fim': 50}])
            self.assertEqual((dados['inicio_corte'], dados['fim_corte']), (15, 35))
            palavras = [p for g in dados['legendas'] for p in g['palavras']]
            self.assertEqual([p['start'] for p in palavras], [0, 16, 35])

    def test_limites_da_base_sao_arredondados(self):
        # 25.3 - 14.85 dá 10.450000000000001: o campo do início mostrava o resíduo cru.
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(review_margin, 'executar_comando', return_value=subprocess.CompletedProcess([], 0, '50')), \
                patch('core.whisper.carregar_modelo', return_value='modelo'), \
                patch('core.hybrid._transcrever_amostra', return_value={'segmentos': []}):
            ampliado = Path(pasta)/'ampliado.mp4'
            ampliado.write_bytes(b'video')
            origem = dict(inicio=25.3, fim=44.7, a=14.85, b=59.7, ampliado=str(ampliado), duracao=100., termos='',
                          idioma='pt', transcricao={'amostragem': [{'inicio': 0, 'fim': 100}], 'palavras': []})
            dados = review_margin.preparar(origem, Path(pasta)/'reserva.mp4', Execucao())
        self.assertNotEqual(25.3 - 14.85, 10.45)
        self.assertEqual((dados['inicio_corte'], dados['fim_corte']), (10.45, 29.85))
        self.assertEqual((dados['inicio_inicial'], dados['fim_inicial']), (10.45, 29.85))

    def test_api_rejeita_limites_invalidos_antes_de_agendar_render(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.review import router
        app = FastAPI()
        app.include_router(router)
        with TestClient(app) as client, patch('api.review.dados', return_value={'duracao': 10}), \
                patch('api.review.executar') as executar:
            resposta = client.post('/revisao/clips/id', json={'revisao': 0, 'legendas': [], 'inicio': 8, 'fim': 12})
            self.assertEqual(resposta.status_code, 422)
            executar.assert_not_called()


class FalhaNaMargemTests(TestCase):
    """A margem é opcional: a falha dela não pode custar o corte já renderizado."""

    def _guardar(self, raiz, falha):
        trecho = raiz/'trecho.mp4'
        trecho.write_bytes(b'corte renderizado')
        origem = dict(inicio=10., fim=20., a=0., b=35., ampliado=str(raiz/'ampliado.mp4'), duracao=40.,
                      transcricao={'palavras': []}, termos='', idioma='pt')
        corte = dict(trecho_path=str(trecho), duracao=10., palavras=[], reserva_origem=origem)

        def preparar(_origem, destino, _execucao, *_):
            destino.write_bytes(b'parcial')
            destino.with_suffix('.progress.txt').write_text('out_time_us=1')
            raise falha

        with patch('core.review_margin.preparar', side_effect=preparar):
            return review.guardar(corte, 'corte.mp4', {}, None, 320, 180, 'sessao', execucao=Execucao())

    def test_falha_da_margem_guarda_o_corte_sem_ela(self):
        from core.erros import ErroFFmpeg
        from core.execution import ConexaoTravada
        for falha in (ErroFFmpeg('link recusado', 'HTTP error 403'), ConexaoTravada('travou'), ValueError('curto')):
            with self.subTest(falha=type(falha).__name__), tempfile.TemporaryDirectory() as pasta, \
                    patch.object(review, 'ROOT', Path(pasta)/'bases'), \
                    self.assertLogs('clippro', level='WARNING') as avisos:
                raiz = Path(pasta)
                identificador = self._guardar(raiz, falha)
                base = review.pasta(identificador)
                self.assertEqual((base/'original.mp4').read_bytes(), b'corte renderizado')
                self.assertEqual(sorted(f.name for f in base.iterdir()), ['dados.json', 'original.mp4'])
                dados = review.carregar(identificador)
                self.assertNotIn('inicio_corte', dados)
                self.assertEqual(review.limites(dados), (0, 10))
                self.assertIn('sem a margem', avisos.output[0])

    def test_cancelamento_durante_a_margem_continua_interrompendo(self):
        from core.execution import PipelineCancelado
        with tempfile.TemporaryDirectory() as pasta, patch.object(review, 'ROOT', Path(pasta)/'bases'):
            raiz = Path(pasta)
            with self.assertRaises(PipelineCancelado):
                self._guardar(raiz, PipelineCancelado())
            self.assertEqual([f.name for f in (raiz/'bases').iterdir()], [])

@skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class RevisaoComMargemRealTests(TestCase):
    def test_reserva_e_duas_edicoes_reais_preservam_midia_e_palavras(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            fonte = raiz/'fonte.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=blue:s=320x180:r=5:d=40',
                            '-f', 'lavfi', '-i', 'sine=frequency=440:duration=40', '-c:v', 'libx264', '-preset', 'ultrafast',
                            '-c:a', 'aac', '-shortest', str(fonte)], check=True, capture_output=True, timeout=30)
            palavras = [dict(start=8, end=9, word='Antes.'), dict(start=10, end=11, word='Centro.'),
                        dict(start=21, end=22, word='Depois.')]
            # O arquivo com a margem, como a extração o deixa: de 0 a 35 s da fonte (corte de 10 a 20 s).
            ampliado = raiz/'ampliado.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(fonte), '-t', '35', '-c', 'copy', str(ampliado)],
                           check=True, capture_output=True, timeout=30)
            origem = dict(inicio=10., fim=20., a=0., b=35., ampliado=str(ampliado), duracao=40.,
                          transcricao={'palavras': palavras}, termos='', idioma='pt')
            corte = dict(trecho_path=str(fonte), duracao=10., palavras=[], reserva_origem=origem)
            finais = raiz/'finais'
            finais.mkdir()
            with patch.object(review, 'ROOT', raiz/'bases'), patch.object(review, 'PASTA_DESTINO', str(finais)), \
                    patch.object(review, 'config_legenda', return_value=dict(estilo_legenda='classico', posicao_legenda='embaixo')):
                identificador = review.guardar(corte, 'corte.mp4', {}, None, 320, 180, 'sessao', execucao=Execucao())
                dados = review.carregar(identificador)
                self.assertEqual((dados['inicio_corte'], dados['fim_corte']), (10, 20))
                self.assertAlmostEqual(dados['duracao'], 35, delta=.1)
                base = review.pasta(identificador)/'original.mp4'
                original = base.read_bytes()
                legendas = [{k: g[k] for k in ('start','end','text')} for g in dados['legendas']]
                for revisao, inicio, fim in [(0, 9, 12), (1, 8, 13)]:
                    review.aplicar(identificador, legendas, revisao, inicio=inicio, fim=fim)
                    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                            '-of', 'default=noprint_wrappers=1:nokey=1', str(finais/'corte.mp4')],
                                           capture_output=True, text=True, check=True, timeout=20)
                    self.assertAlmostEqual(float(probe.stdout), fim-inicio, delta=.15)
                    salvo = review.carregar(identificador)
                    self.assertEqual((salvo['inicio_corte'], salvo['fim_corte']), (inicio, fim))
                    self.assertEqual(salvo['inicio_inicial'], 10)
                    self.assertEqual(len(salvo['legendas']), len(legendas))
                    self.assertEqual(base.read_bytes(), original)
