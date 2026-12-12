"""Momentos curtos marcados pela IA são ampliados em vez de descartados."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from core import curation
from core.execution import Execucao


def falas(*duracoes_e_pausas, inicio=0.0, prefixo='s', amostra=None):
    """Segmentos a partir de pares (duração, pausa antes)."""
    lista, t = [], inicio
    for n, (duracao, pausa) in enumerate(duracoes_e_pausas, 1):
        t += pausa
        item = {'id': f'{prefixo}{n:06d}', 'start': t, 'end': t + duracao, 'text': f'fala {n}'}
        if amostra is not None:
            item['amostra'] = amostra
        lista.append(item)
        t += duracao
    return lista


class ExpandirMomentoTests(unittest.TestCase):
    def test_amplia_pelo_lado_com_fala_mais_continua(self):
        # Antes do momento há uma pausa de 3 s; depois, falas coladas.
        lista = falas((3, 0), (3, 3), (3, 0.1), (3, 0.1), (3, 0.1), (3, 0.1), (3, 0.1))
        i, j = curation.expandir_momento(lista, 1, 2)
        self.assertEqual(i, 1)
        self.assertGreaterEqual(lista[j]['end'] - lista[i]['start'], 15)

    def test_nao_atravessa_pausa_longa(self):
        lista = falas((3, 0), (3, 0.2), (3, 20), (3, 0.2))
        i, j = curation.expandir_momento(lista, 0, 1)
        self.assertEqual((i, j), (0, 1))

    def test_nao_passa_da_duracao_maxima(self):
        lista = falas((3, 0), (80, 0.2), (3, 0.2), (80, 0.2))
        i, j = curation.expandir_momento(lista, 2, 2)
        self.assertLessEqual(lista[j]['end'] - lista[i]['start'], 90)


def resposta(*momentos):
    return {'message': {'content': json.dumps({'momentos': [
        {'inicio_id': a, 'fim_id': b, 'categoria': 'reacao', 'avaliacao': 'revisar', 'interesse': 4,
         'clareza': 5, 'desfecho': 4, 'motivo': 'Admite ter roubado a carteira do outro jogador.', 'titulo': 'A carteira sumiu', 'fala_chave': 'fala 9'}
        for a, b in momentos]})}}


class AnaliseComAmpliacaoTests(unittest.TestCase):
    def analisar(self, transcricao, *momentos):
        with patch.object(curation.ollama, 'Client') as cliente, contextlib.redirect_stdout(io.StringIO()):
            cliente.return_value.chat.return_value = resposta(*momentos)
            return curation.analisar_contexto(transcricao, 5, Execucao())

    def test_momento_curto_vira_candidato_ampliado(self):
        segmentos = falas(*[(3, 0.3)] * 20)
        relatorio = self.analisar({'duracao': 100, 'segmentos': segmentos}, ('s000008', 's000009'))
        decisao = relatorio['janelas'][0]['decisoes'][0]
        self.assertEqual(decisao['validacao'], 'valido')
        self.assertAlmostEqual(decisao['ampliado_de_segundos'], 6.3)
        self.assertGreaterEqual(decisao['duracao_segundos'], 15)
        candidato = relatorio['selecionados'][0]
        self.assertGreaterEqual(candidato['fim'] - candidato['inicio'], 15)
        self.assertIn('inicio_id_ampliado', candidato)
        self.assertEqual(relatorio['resumo_curadoria']['descartes']['abaixo_minimo'], 0)

    def test_hibrido_nao_amplia_para_outra_amostra(self):
        # Cada amostra só tem 9 s de fala: nem ampliando chega a 15 s.
        a = falas((3, 0.1), (3, 0.1), (3, 0.1), prefixo='a', amostra=0)
        b = falas((3, 0.1), (3, 0.1), (3, 0.1), inicio=9.4, prefixo='b', amostra=1)
        transcricao = {'duracao': 100, 'segmentos': a + b, 'janelas_amostradas': [a, b]}
        relatorio = self.analisar(transcricao, ('a000002', 'a000003'))
        decisao = relatorio['janelas'][0]['decisoes'][0]
        self.assertEqual(decisao['motivo_descarte'], 'abaixo_minimo')
        self.assertNotIn('ampliado_de_segundos', decisao)


class FundirVizinhosTests(unittest.TestCase):
    def candidato(self, inicio, fim, nota=12, amostra=0, avaliacao='revisar'):
        return {'inicio': inicio, 'fim': fim, 'nota': nota, 'amostra': amostra, 'avaliacao': avaliacao,
                'inicio_id': f'i{inicio}', 'fim_id': f'f{fim}', 'motivo': f'nota {nota}'}

    def test_pedacos_colados_viram_um_corte_com_a_melhor_nota(self):
        pedacos = [self.candidato(0, 16, 12), self.candidato(15, 31, 20), self.candidato(32, 48, 9)]
        [unico] = curation.fundir_vizinhos(pedacos)
        self.assertEqual((unico['inicio'], unico['fim'], unico['nota']), (0, 48, 20))
        self.assertEqual(len(unico['fundidos']), 3)

    def test_nao_junta_amostras_diferentes_nem_trechos_distantes(self):
        pedacos = [self.candidato(0, 16, amostra=0), self.candidato(16, 32, amostra=1), self.candidato(40, 56, amostra=0)]
        self.assertEqual(len(curation.fundir_vizinhos(pedacos)), 3)

    def test_respeita_duracao_maxima(self):
        pedacos = [self.candidato(0, 50), self.candidato(49, 99)]
        self.assertEqual(len(curation.fundir_vizinhos(pedacos)), 2)


if __name__ == '__main__':
    unittest.main()
