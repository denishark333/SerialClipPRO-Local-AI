"""Vídeo que não dá para medir: o app mede de novo no trecho já baixado, em vez de supor 1920x1080."""
import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from core import montagem, pipeline, resultado as r, review
from core.erros import ErroEsperado


def ffprobe(largura, altura):
    return subprocess.CompletedProcess([], 0, json.dumps({'streams': [{'width': largura, 'height': altura}]}), '')


FALHAS = {'erro': subprocess.CompletedProcess([], 1, '', 'Invalid data'), 'sem vídeo': subprocess.CompletedProcess([], 0, '{"streams": []}', ''),
          'lento': subprocess.TimeoutExpired('ffprobe', 8), 'zerado': ffprobe(0, 0)}


class MedidaTests(unittest.TestCase):
    def test_nao_supoe_um_tamanho(self):
        for nome, falha in FALHAS.items():
            with self.subTest(nome), patch.object(pipeline, 'executar_comando', side_effect=[falha]), \
                    self.assertRaises(ErroEsperado):
                pipeline.obter_dimensoes_video('https://cdn/video.m3u8')

    def test_arquivo_do_pc_tem_mais_tempo_que_um_link(self):
        # HD externo acordando ou antivírus lendo o arquivo: 8 s podiam não bastar.
        with tempfile.NamedTemporaryFile(suffix='.mp4', delete=False) as arquivo:
            self.addCleanup(Path(arquivo.name).unlink)
        limites = {}
        for fonte in (arquivo.name, 'https://cdn/video.m3u8'):
            with patch.object(pipeline, 'executar_comando', return_value=ffprobe(1080, 1920)) as comando:
                self.assertEqual(pipeline.obter_dimensoes_video(fonte), (1080, 1920))
                limites[fonte] = comando.call_args.kwargs['timeout']
        self.assertGreater(limites[arquivo.name], limites['https://cdn/video.m3u8'])

    def test_juntar_trechos_para_com_uma_frase_clara(self):
        with patch.object(pipeline, 'arquivo_local', side_effect=lambda c: c), patch.object(montagem, 'conferir_fins'), \
                patch.object(pipeline, 'executar_comando', side_effect=[FALHAS['erro']]), self.assertRaises(ErroEsperado) as erro:
            montagem.montar([{'inicio': 0., 'fim': 5.}], 'a.mp4', 'fim.mp4', None)
        self.assertIn('largura', str(erro.exception))


class PipelineTests(unittest.TestCase):
    def rodar(self, medidas, cortes=1):
        """``medidas``: a resposta do ffprobe para o link e, depois, para cada trecho baixado."""
        usadas, medidos = [], []

        def executar(cmd, **kwargs):
            medidos.append(Path(cmd[-1]).name)
            resposta = medidas[len(medidos) - 1]
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        def renderizar(idx, corte, *, orig_w, orig_h, **_):
            usadas.append((orig_w, orig_h))
            return f'/videos/corte_{idx + 1}.mp4'

        with ExitStack() as pilha, tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            for nome, valor in (('PASTA_TEMP', str(raiz)), ('PASTA_DESTINO', str(raiz)), ('REPORT_DIR', raiz / 'relatorios')):
                pilha.enter_context(patch.object(pipeline, nome, valor))
            pilha.enter_context(patch.object(review, 'ROOT', raiz / 'cache_revisao'))
            pilha.enter_context(patch.object(pipeline, 'verificar_ollama'))
            pilha.enter_context(patch.object(pipeline, 'obter_fontes_cdn', return_value=('cdn-audio', 'cdn-video')))
            pilha.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={}))
            pilha.enter_context(patch.object(pipeline, 'executar_comando', side_effect=executar))
            pilha.enter_context(patch.object(pipeline, 'preparar_cortes_contextuais', return_value=[
                {'inicio': 60. * n, 'duracao': 30., 'trecho_path': str(raiz / f'trecho_{n}.mp4')} for n in range(1, cortes + 1)]))
            pilha.enter_context(patch.object(pipeline, '_renderizar_corte', side_effect=renderizar))
            pilha.enter_context(contextlib.redirect_stdout(io.StringIO()))
            fim = pipeline.executar_pipeline_background('https://www.twitch.tv/videos/123456', 3)
        return fim, usadas, medidos

    def test_link_lento_e_vertical_sai_com_o_enquadramento_certo(self):
        fim, usadas, medidos = self.rodar([FALHAS['lento'], ffprobe(1080, 1920)], cortes=2)
        self.assertEqual((fim.situacao, usadas), (r.CONCLUIDO, [(1080, 1920)] * 2))
        # O trecho já está no PC: uma medida serve para todos os cortes do vídeo.
        self.assertEqual(medidos, ['cdn-video', 'trecho_1.mp4'])

    def test_link_medido_nao_mede_de_novo(self):
        _, usadas, medidos = self.rodar([ffprobe(1280, 720)], cortes=2)
        self.assertEqual((usadas, medidos), ([(1280, 720)] * 2, ['cdn-video']))

    def test_trecho_que_tambem_nao_mede_perde_so_aquele_corte(self):
        fim, usadas, _ = self.rodar([FALHAS['lento'], FALHAS['erro'], ffprobe(1080, 1920)], cortes=2)
        self.assertEqual((fim.motivo, fim.cortes, usadas), (r.PARCIAL, ['corte_2.mp4'], [(1080, 1920)]))


if __name__ == '__main__':
    unittest.main()
