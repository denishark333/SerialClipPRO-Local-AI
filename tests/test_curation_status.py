import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ollama

from core import curation, pipeline
from core.config import estado_pipeline
from core.curation_status import verificar_ollama, mensagem_conclusao
from core.execution import Execucao, PipelineCancelado


class DiagnosticoTests(unittest.TestCase):
    def analisar(self, resposta=None, erro=None, duracao_segmento=20):
        segmentos = [dict(id=f's{i}', start=i*100., end=i*100.+duracao_segmento, text='Uma conversa com o chat.')
                     for i in range(8)]
        with patch.object(curation.ollama, 'Client') as cliente, contextlib.redirect_stdout(io.StringIO()), \
                patch.object(curation, 'ESPERAS_NOVA_TENTATIVA', (0, 0)):
            if erro:
                cliente.return_value.chat.side_effect = erro
            else:
                cliente.return_value.chat.return_value = {'message': {'content': json.dumps(resposta)}}
            rel = curation.analisar_contexto({'duracao': 800, 'segmentos': segmentos}, 2, Execucao())
            return rel, cliente.return_value.chat.call_count

    def test_offline_nao_vira_rejeicao_e_suspensos_nao_contam_como_tentativas(self):
        rel, chamadas = self.analisar(erro=ConnectionError('offline'))
        resumo = rel['resumo_curadoria']
        # Cada bloco tenta de novo nas falhas passageiras antes de contar a falha; depois de três
        # blocos perdidos seguidos, o resto é suspenso sem chamar o Ollama.
        self.assertEqual(chamadas, 3 * (len(curation.ESPERAS_NOVA_TENTATIVA) + 1))
        self.assertEqual(resumo['analisadas'], 0)
        self.assertEqual(resumo['situacao'], 'nao_avaliada')
        self.assertEqual(resumo['falhas_tentadas'], 3)
        self.assertEqual(resumo['suspensas'], resumo['janelas']-3)
        self.assertNotIn('Sem candidatos aprovados', rel['fallback'])
        self.assertIn('limitações', mensagem_conclusao(resumo, '01:00'))

    def test_vazio_valido_e_diferente_de_resposta_invalida(self):
        valido, _ = self.analisar(resposta={'momentos': []})
        invalido, _ = self.analisar(resposta={'campo_errado': []})
        self.assertEqual(valido['resumo_curadoria']['situacao'], 'completa')
        self.assertEqual(valido['resumo_curadoria']['falhas_analise'], 0)
        self.assertIn('sugestões', mensagem_conclusao(valido['resumo_curadoria'], '01:00'))
        self.assertEqual(invalido['resumo_curadoria']['respostas_invalidas'], 3)

    def test_decisao_descartada_e_informada_sem_tornar_a_curadoria_parcial(self):
        rel, _ = self.analisar(resposta={'momentos': [dict(
            inicio_id='inventado', fim_id='tambem', categoria='outro', avaliacao='recomendado',
            interesse=5, clareza=5, desfecho=5, motivo='Suposto acontecimento.', titulo='Título', fala_chave='nada disso') ]})
        # Todos os blocos foram avaliados; o descarte é a validação funcionando.
        self.assertEqual(rel['resumo_curadoria']['situacao'], 'completa')
        self.assertIn('foram descartados por duração ou IDs inválidos', rel['resumo_curadoria']['mensagem'])
        # Sem nada válido, os cortes são sugestões, e isso continua visível na conclusão.
        self.assertIn('sugestões', mensagem_conclusao(rel['resumo_curadoria'], '01:00'))
        self.assertGreater(rel['resumo_curadoria']['decisoes_invalidas'], 0)
        self.assertEqual(rel['resumo_curadoria']['descartes']['ids_inexistentes'],
                         rel['resumo_curadoria']['decisoes_invalidas'])
        self.assertNotIn('não foram avaliados', rel['resumo_curadoria']['mensagem'])

    def test_duracoes_tem_motivos_distintos(self):
        # Com segmentos de 25 s, s0 a s1 dura 125 s: acima da tolerância de 120 s.
        for inicio, fim, causa, segmento in [('s0', 's1', 'acima_maximo', 25), ('s0', 's0', 'abaixo_minimo', 10)]:
            rel, _ = self.analisar(resposta={'momentos': [dict(
                inicio_id=inicio, fim_id=fim, categoria='outro', avaliacao='revisar',
                interesse=2, clareza=2, desfecho=2, motivo='Trecho para revisão.', titulo='Título', fala_chave='trecho')]},
                duracao_segmento=segmento)
            self.assertGreater(rel['resumo_curadoria']['descartes'][causa], 0)

    def test_momento_um_pouco_acima_do_alvo_nao_e_descartado(self):
        # s0 a s1 dura 110 s: passa do alvo de 90 s, mas cabe na tolerância.
        rel, _ = self.analisar(resposta={'momentos': [dict(
            inicio_id='s0', fim_id='s1', categoria='outro', avaliacao='revisar',
            interesse=2, clareza=2, desfecho=2, motivo='Trecho para revisão.', titulo='Título', fala_chave='trecho')]}, duracao_segmento=10)
        self.assertEqual(rel['resumo_curadoria']['descartes'].get('acima_maximo', 0), 0)

    def test_um_descarte_com_cortes_aprovados_e_sucesso(self):
        resumo = {'situacao': 'completa', 'falhas_analise': 0, 'decisoes_invalidas': 1, 'sugestoes': 0}
        self.assertIn('Sucesso', mensagem_conclusao(resumo, '06:09'))

    def test_modelo_instalado_sem_iniciar_inferencia(self):
        with patch('core.curation_status.ollama.Client') as cliente:
            verificar_ollama(Execucao())
            sessao = cliente.return_value.__enter__.return_value
            sessao.show.assert_called_once_with('llama3.1')
            sessao.chat.assert_not_called()
            cliente.assert_called_once_with(timeout=5, trust_env=False)

    def test_modelo_ausente_e_offline_tem_mensagens_diferentes(self):
        for erro, esperado in [(ollama.ResponseError('not found', 404), 'não encontrado'),
                               (ConnectionError('offline'), 'não respondeu')]:
            with self.subTest(erro=erro), patch('core.curation_status.ollama.Client') as cliente:
                cliente.return_value.__enter__.return_value.show.side_effect = erro
                with self.assertRaisesRegex(RuntimeError, esperado):
                    verificar_ollama(Execucao())

    def test_cancelamento_durante_verificacao_preservado(self):
        execucao = Execucao()
        def cancelar(*args):
            execucao.cancelamento.set()
            raise ConnectionError('offline')
        with patch('core.curation_status.ollama.Client') as cliente:
            cliente.return_value.__enter__.return_value.show.side_effect = cancelar
            with self.assertRaises(PipelineCancelado):
                verificar_ollama(execucao)

    def test_preflight_interrompe_antes_de_acessar_vod_e_libera_execucao(self):
        with tempfile.TemporaryDirectory() as pasta, \
                patch.object(pipeline, 'PASTA_TEMP', pasta), \
                patch.object(pipeline, 'snapshot_marca', return_value=None), \
                patch.object(pipeline, 'verificar_ollama', side_effect=RuntimeError('Ollama não respondeu')), \
                patch.object(pipeline, 'obter_fontes_cdn') as fonte, \
                contextlib.redirect_stdout(io.StringIO()):
            pipeline.executar_pipeline_background('https://www.twitch.tv/videos/123', 1)
            fonte.assert_not_called()
            self.assertEqual(estado_pipeline['etapa'], -1)
            self.assertFalse(estado_pipeline['executando'])
            self.assertEqual(list(Path(pasta).iterdir()), [])
