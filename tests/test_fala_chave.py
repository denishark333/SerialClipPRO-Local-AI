"""A frase-chave citada pela IA tem de estar dentro do corte, não só em algum lugar do bloco."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from core import curation
from core.execution import Execucao

FALAS = ['bom dia a todos', 'vamos para a dungeon', 'cuidado com o chefe', 'eu avisei que ia dar ruim',
         'puxa o grupo', 'ele caiu de novo', 'quem pegou o loot', 'agora foi', 'que absurdo isso',
         'voltando para a cidade', 'alguem viu meu cavalo', 'chat ta rindo muito', 'proxima tentativa',
         'boss com pouca vida', 'segura o tank', 'deu certo finalmente', 'gg pessoal', 'vamos de novo',
         'mais uma rodada', 'encerrando a live']


def segmentos():
    return [{'id': f's{n:06d}', 'start': n * 5.0, 'end': n * 5.0 + 4.8, 'text': texto}
            for n, texto in enumerate(FALAS)]


class FalaChaveNoCorteTests(unittest.TestCase):
    def analisar(self, inicio_id, fim_id, fala):
        momento = {'fala_chave': fala, 'motivo': 'O grupo cai no chefe e alguém já tinha avisado.', 'titulo': 'Eu avisei',
                   'categoria': 'combate', 'inicio_id': inicio_id, 'fim_id': fim_id, 'interesse': 4, 'clareza': 4,
                   'desfecho': 4, 'avaliacao': 'revisar'}
        with patch.object(curation.ollama, 'Client') as cliente, contextlib.redirect_stdout(io.StringIO()):
            cliente.return_value.chat.return_value = {'message': {'content': json.dumps({'momentos': [momento]})}}
            relatorio = curation.analisar_contexto({'duracao': 100, 'segmentos': segmentos()}, 5, Execucao())
        return relatorio['candidatos'][0]

    def test_fala_dentro_do_corte_nao_muda_nada(self):
        corte = self.analisar('s000002', 's000007', 'eu avisei que ia dar ruim')
        self.assertTrue(corte['fala_chave_no_corte'])
        self.assertNotIn('estendido_ate_a_fala', corte)
        self.assertEqual((corte['inicio'], corte['fim']), (10.0, 39.8))

    def test_fala_logo_antes_do_corte_estende_o_inicio_ate_ela(self):
        corte = self.analisar('s000005', 's000010', 'eu avisei que ia dar ruim')
        self.assertTrue(corte['fala_chave_no_corte'])
        self.assertTrue(corte['estendido_ate_a_fala'])
        self.assertEqual((corte['inicio'], corte['fim']), (15.0, 54.8))

    def test_fala_que_atravessa_dois_segmentos_tambem_conta(self):
        corte = self.analisar('s000004', 's000008', 'agora foi que absurdo')
        self.assertTrue(corte['fala_chave_no_corte'])
        self.assertEqual((corte['inicio'], corte['fim']), (20.0, 44.8))

    def test_fala_longe_demais_fica_marcada_fora_do_corte(self):
        # Incluir a fala levaria o corte além da duração-alvo: o corte fica como a IA marcou.
        with patch.object(curation, 'DURACAO_MAXIMA', 40.0):
            corte = self.analisar('s000010', 's000014', 'eu avisei que ia dar ruim')
        self.assertTrue(corte['fala_chave_confere'])
        self.assertFalse(corte['fala_chave_no_corte'])
        self.assertEqual((corte['inicio'], corte['fim']), (50.0, 74.8))


if __name__ == '__main__':
    unittest.main()
