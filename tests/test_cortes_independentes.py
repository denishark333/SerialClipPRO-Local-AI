"""Um corte que falha não derruba os outros: na extração (rede), na renderização e na entrega à Galeria."""
import contextlib
import errno
import io
import os
import tempfile
import threading
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import context_pipeline, pipeline, resultado as r, review
from core.config import estado_lock, estado_pipeline
from core.erros import ErroFFmpeg
from core.execution import Execucao, PipelineCancelado, SemAvanco, reservar_execucao, solicitar_cancelamento


class Idioma(unittest.TestCase):
    def setUp(self):
        idioma = patch('core.interface.idioma', return_value='pt-BR')
        idioma.start()
        self.addCleanup(idioma.stop)
        with estado_lock:
            estado_pipeline['cortes_com_falha'] = []


class ExtracaoTests(Idioma):
    """A preparação dos cortes, com os downloads simulados: ``falhas`` diz o que acontece em cada corte."""

    def rodar(self, falhas, total=3):
        selecionados = [{'inicio': 100. * n, 'fim': 100. * n + 30, 'avaliacao': 'revisar'} for n in range(1, total + 1)]
        self.tentados = []

        def executar(cmd, monitor=None, **kwargs):
            if 'ampliado_contexto' in cmd[cmd.index('-i') + 1]:
                return SimpleNamespace(returncode=0, stderr='')   # o corte local do trecho exato, sem rede
            numero = int(Path(cmd[-1]).stem.rsplit('_', 1)[1])
            self.tentados.append(numero)
            falha = falhas.get(numero)
            if isinstance(falha, BaseException):
                raise falha
            return SimpleNamespace(returncode=1 if falha else 0, stderr=falha or '')

        with tempfile.TemporaryDirectory() as pasta, contextlib.redirect_stdout(io.StringIO()), \
                patch.object(context_pipeline, 'REPORT_DIR', Path(pasta) / 'relatorios'), \
                patch.object(context_pipeline, 'transcrever_completo', return_value=({'duracao': 9000, 'palavras': []}, 'c.json')), \
                patch.object(context_pipeline, 'analisar_contexto', return_value={'selecionados': selecionados, 'janelas': []}), \
                patch.object(context_pipeline, 'ESPERA_NOVA_TENTATIVA', 0), \
                patch.object(context_pipeline, 'tem_trilha', return_value=True), \
                patch.object(context_pipeline, 'executar_comando', side_effect=executar):
            return context_pipeline.preparar_cortes_contextuais('entrada', 'cdn', 'cdn', pasta, total, Execucao(), 0, '')

    def inicios_com_falha(self):
        return [falha['inicio'] for falha in estado_pipeline['cortes_com_falha']]

    def test_um_download_que_falha_nao_perde_os_outros(self):
        cortes = self.rodar({2: 'Invalid data found when processing input'})
        self.assertEqual([c['inicio'] for c in cortes], [100, 300])
        self.assertEqual(self.tentados, [1, 2, 2, 2, 3])
        self.assertEqual(self.inicios_com_falha(), [200])
        self.assertIn('Falha ao extrair', estado_pipeline['cortes_com_falha'][0]['erro'])

    def test_com_a_rede_fora_nao_insiste_em_todos(self):
        # Cada corte sem rede custa três esperas de um minuto: dois seguidos bastam para saber.
        cortes = self.rodar({n: SemAvanco('sem avanço') for n in (2, 3, 4, 5)}, total=5)
        self.assertEqual([c['inicio'] for c in cortes], [100])
        self.assertEqual(set(self.tentados), {1, 2, 3})
        self.assertEqual(self.inicios_com_falha(), [200, 300, 400, 500])

    def test_rede_que_volta_segue_ate_o_fim(self):
        cortes = self.rodar({n: 'Connection reset' for n in (1, 3)}, total=4)
        self.assertEqual([c['inicio'] for c in cortes], [200, 400])

    def test_nenhum_corte_continua_sendo_a_falha_de_sempre(self):
        with self.assertRaises(ErroFFmpeg) as falha:
            self.rodar({n: SemAvanco('sem avanço') for n in (1, 2, 3)})
        self.assertEqual(r.motivo_da_falha(falha.exception), r.REDE)

    def test_disco_cheio_e_cancelamento_param_na_hora(self):
        with self.assertRaises(OSError):
            self.rodar({2: OSError(errno.ENOSPC, 'No space left on device')})
        self.assertEqual(self.tentados, [1, 2])
        with self.assertRaises(PipelineCancelado):
            self.rodar({2: PipelineCancelado()})
        self.assertEqual(self.tentados, [1, 2])


class RenderizacaoTests(Idioma):
    """O pipeline com a preparação e a renderização simuladas: ``falhas`` diz o que acontece em cada corte."""

    def rodar(self, falhas, total=3, antes=()):
        def preparar(*args, **kwargs):
            if antes:
                with estado_lock:
                    estado_pipeline['cortes_com_falha'] = [dict(f) for f in antes]
            return [{'inicio': 750. * n, 'duracao': 30.} for n in range(1, total + 1)]

        def renderizar(idx, corte, **_):
            falha = falhas.get(idx + 1)
            if isinstance(falha, PipelineCancelado):
                solicitar_cancelamento()
            if falha:
                raise falha
            return f'/videos/corte_{idx + 1}.mp4'

        with ExitStack() as pilha, tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            origem = raiz / 'video.mp4'
            origem.write_bytes(b'x')
            for nome, valor in (('PASTA_TEMP', str(raiz)), ('PASTA_DESTINO', str(raiz)), ('REPORT_DIR', raiz / 'relatorios')):
                pilha.enter_context(patch.object(pipeline, nome, valor))
            pilha.enter_context(patch.object(review, 'ROOT', raiz / 'cache_revisao'))
            pilha.enter_context(patch.object(pipeline, 'verificar_ollama'))
            pilha.enter_context(patch.object(pipeline, 'tem_audio', return_value=True))
            pilha.enter_context(patch.object(pipeline, 'obter_dimensoes_video', return_value=(1920, 1080)))
            pilha.enter_context(patch.object(pipeline, 'carregar_config_estudio', return_value={}))
            pilha.enter_context(patch.object(pipeline, 'preparar_cortes_contextuais', side_effect=preparar))
            pilha.enter_context(patch.object(pipeline, '_renderizar_corte', side_effect=renderizar))
            pilha.enter_context(contextlib.redirect_stdout(io.StringIO()))
            return pipeline.executar_pipeline_background(str(origem), 3)

    def test_um_render_que_falha_nao_perde_os_seguintes(self):
        fim = self.rodar({2: ErroFFmpeg('render', 'Invalid argument')})
        self.assertEqual((fim.situacao, fim.cortes, fim.motivo), (r.FALHOU, ['corte_1.mp4', 'corte_3.mp4'], r.PARCIAL))
        self.assertEqual((estado_pipeline['etapa'], estado_pipeline['progresso_pct']), (3, 100))
        # Diz quantos saíram e em que minuto do vídeo estava o que faltou.
        self.assertIn('2 de 3', fim.mensagem)
        self.assertIn('25:00', fim.mensagem)
        self.assertIn(fim.mensagem, estado_pipeline['status'])

    def test_erro_inesperado_num_corte_tambem_nao_para_os_outros(self):
        fim = self.rodar({1: KeyError('bug')})
        self.assertEqual((fim.motivo, fim.cortes), (r.PARCIAL, ['corte_2.mp4', 'corte_3.mp4']))

    def test_soma_os_que_ja_tinham_falhado_no_download(self):
        fim = self.rodar({}, total=2, antes=[{'inicio': 4500., 'momento': '01:15:00', 'erro': 'sem rede'}])
        self.assertEqual((fim.motivo, len(fim.cortes)), (r.PARCIAL, 2))
        self.assertIn('2 de 3', fim.mensagem)
        self.assertIn('01:15:00', fim.mensagem)

    def test_muitas_falhas_nao_viram_uma_frase_sem_fim(self):
        fim = self.rodar({n: ErroFFmpeg('render', 'x') for n in range(2, 10)}, total=9)
        self.assertIn('1 de 9', fim.mensagem)
        self.assertIn('(+3)', fim.mensagem)
        self.assertEqual(len(estado_pipeline['cortes_com_falha']), 8)

    def test_todos_falhando_continua_sendo_erro(self):
        fim = self.rodar({n: ErroFFmpeg('render', f'erro {n}') for n in (1, 2, 3)})
        self.assertEqual((fim.situacao, fim.cortes, fim.motivo), (r.FALHOU, [], r.OUTRO))
        self.assertIn('erro 1', fim.mensagem)
        self.assertEqual(estado_pipeline['etapa'], -1)

    def test_disco_cheio_para_e_guarda_os_prontos(self):
        fim = self.rodar({2: OSError(errno.ENOSPC, 'No space left on device')})
        self.assertEqual((fim.situacao, fim.cortes, fim.motivo), (r.FALHOU, ['corte_1.mp4'], r.DISCO))

    def test_cancelar_no_meio_continua_cancelando(self):
        fim = self.rodar({2: PipelineCancelado()})
        self.assertEqual((fim.situacao, fim.cortes), (r.CANCELADO, ['corte_1.mp4']))

    def test_a_execucao_seguinte_comeca_sem_as_falhas_da_anterior(self):
        self.rodar({2: ErroFFmpeg('render', 'x')})
        self.assertEqual(len(estado_pipeline['cortes_com_falha']), 1)
        fim = self.rodar({})
        self.assertEqual((fim.motivo, estado_pipeline['cortes_com_falha']), (None, []))


@unittest.skipUnless(os.name == 'nt', 'O Windows não move um arquivo aberto por outro programa')
class ArquivoPresoTests(Idioma):
    """O antivírus segura o arquivo por instantes: aqui, um arquivo aberto de verdade faz o papel dele."""

    def rodar(self, prender):
        with ExitStack() as pilha, tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            temp, destino = raiz / 'temp', raiz / 'videos'
            temp.mkdir()
            destino.mkdir()
            origem = raiz / 'video.mp4'
            origem.write_bytes(b'x')

            def preparar(entrada, audio, video, pasta_temp, *args, **kwargs):
                trecho = Path(pasta_temp) / 'trecho.mp4'
                trecho.write_bytes(b'trecho')
                return [{'inicio': 10., 'duracao': 5., 'trecho_path': str(trecho), 'palavras': []}]

            def renderizar(montar, executar, rotulo, ao_tentar=None):
                Path(montar(['-c:v', 'libx264'])[-1]).write_bytes(b'pronto')
                return 'CPU libx264', SimpleNamespace(returncode=0, stderr='')

            def guardar(corte, nome, *args, **kwargs):
                pasta_temp = Path(corte['trecho_path']).parent
                prender(pasta_temp / nome, Path(corte['trecho_path']))

            for nome, valor in (('PASTA_TEMP', str(temp)), ('PASTA_DESTINO', str(destino)), ('REPORT_DIR', raiz / 'relatorios'),
                                ('verificar_ollama', lambda *a, **k: None), ('tem_audio', lambda *a, **k: True),
                                ('obter_dimensoes_video', lambda *a, **k: (1920, 1080)),
                                ('carregar_config_estudio', lambda: {}), ('preparar_cortes_contextuais', preparar),
                                ('segmentos_do_corte', lambda *a, **k: None), ('medir_volume', lambda *a, **k: None),
                                ('renderizar', renderizar), ('validar_video', lambda *a, **k: None),
                                ('guardar_base_revisao', guardar)):
                pilha.enter_context(patch.object(pipeline, nome, valor))
            pilha.enter_context(contextlib.redirect_stdout(io.StringIO()))
            fim = pipeline.executar_pipeline_background(str(origem), 1)
            for aberto in self.abertos:
                aberto.close()
            return fim, [p.name for p in destino.glob('*.mp4')]

    def setUp(self):
        super().setUp()
        self.abertos = []

    def prender(self, caminho):
        aberto = open(caminho, 'rb')   # noqa: SIM115 - fica aberto de propósito
        self.abertos.append(aberto)
        return aberto

    def test_corte_pronto_espera_o_arquivo_ser_liberado(self):
        def antivirus(video, trecho):
            threading.Timer(.4, self.prender(video).close).start()

        fim, publicados = self.rodar(antivirus)
        self.assertEqual((fim.situacao, fim.cortes), (r.CONCLUIDO, publicados))
        self.assertEqual(len(publicados), 1)

    def test_temporario_preso_nao_vira_falha_do_video(self):
        # Ao fim, a pasta temporária é apagada; um arquivo dela ainda aberto não pode anular o que já saiu.
        fim, publicados = self.rodar(lambda video, trecho: self.prender(trecho))
        self.assertEqual((fim.situacao, fim.cortes), (r.CONCLUIDO, publicados))
        self.assertEqual(len(publicados), 1)
        # A execução terminou de verdade: a próxima consegue começar.
        execucao = reservar_execucao()
        self.assertIsNotNone(execucao)
        from core.execution import finalizar_execucao
        finalizar_execucao(execucao)


if __name__ == '__main__':
    unittest.main()
