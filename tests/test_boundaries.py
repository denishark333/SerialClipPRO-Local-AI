import unittest

from core import boundaries
from core.curation import ajustar_limites


def fala(*frases, inicio=0.0, passo=0.5, pausa=1.0, amostra=None):
    """Palavras com 0,5 s cada; frases separadas por uma pausa de 1 s."""
    palavras, t = [], inicio
    for frase in frases:
        for palavra in frase.split():
            item = {'word': palavra, 'start': t, 'end': t + passo - 0.05}
            if amostra is not None:
                item['amostra'] = amostra
            palavras.append(item)
            t += passo
        t += pausa
    return palavras


# Frases de 10 palavras = 5 s cada, com 1 s de pausa entre elas.
FRASE = 'um dois tres quatro cinco seis sete oito nove fim.'


class RefinarTests(unittest.TestCase):
    def test_leva_bordas_ao_inicio_e_fim_das_frases(self):
        palavras = fala(*[FRASE] * 6)
        # Sugestão começa no meio da 2ª frase e termina no meio da 5ª.
        inicio, fim = boundaries.refinar(palavras, 8.5, 26.5, minimo=5, maximo=90)
        primeira = palavras[10]
        ultima = palavras[49]
        self.assertLess(inicio, primeira['start'])
        self.assertGreater(fim, ultima['end'])
        self.assertTrue(boundaries.termina_frase(palavras[9]))

    def test_bordas_caem_dentro_das_pausas(self):
        palavras = fala(*[FRASE] * 4)
        inicio, fim = boundaries.refinar(palavras, 6.2, 16.0, minimo=5, maximo=90)
        # A 2ª frase começa em 6,0 s após a pausa 4,95–6,0; a 3ª termina em 16,95.
        self.assertAlmostEqual(inicio, 6.0 - boundaries.ENTRADA_PAUSA)
        self.assertAlmostEqual(fim, 16.95 + boundaries.SAIDA_PAUSA)

    def test_respeita_duracao_maxima_parando_em_frase(self):
        palavras = fala(*[FRASE] * 20)
        inicio, fim = boundaries.refinar(palavras, 0.0, 115.0, minimo=15, maximo=30)
        self.assertLessEqual(fim - inicio, 30)
        self.assertGreaterEqual(fim - inicio, 15)

    # Frases terminam em 4,95, 10,95, 16,95, 22,95, 28,95, 34,95, 40,95 s...
    def test_passa_do_alvo_so_para_terminar_a_frase_em_andamento(self):
        palavras = fala(*[FRASE] * 10)
        _, fim = boundaries.refinar(palavras, 0.0, 33.0, minimo=15, maximo=30, tolerancia=40)
        # A frase em andamento aos 30 s termina em 34,95: o corte vai até ela, não para em 28,95.
        self.assertGreater(fim, 34.95)
        self.assertLess(fim, 36.0)

    def test_sem_tolerancia_continua_parando_antes_do_alvo(self):
        palavras = fala(*[FRASE] * 10)
        _, fim = boundaries.refinar(palavras, 0.0, 33.0, minimo=15, maximo=30)
        self.assertLessEqual(fim, 30.0)
        self.assertGreater(fim, 28.95)

    def test_tolerancia_nao_atravessa_outras_frases(self):
        palavras = fala(*[FRASE] * 10)
        # A sugestão vai até 45 s, mas só a frase em andamento no alvo (até 34,95) entra.
        _, fim = boundaries.refinar(palavras, 0.0, 45.0, minimo=15, maximo=30, tolerancia=40)
        self.assertGreater(fim, 34.95)
        self.assertLess(fim, 36.0)

    def test_frase_que_passa_da_tolerancia_volta_para_o_alvo(self):
        palavras = fala(*[FRASE] * 10)
        _, fim = boundaries.refinar(palavras, 0.0, 33.0, minimo=15, maximo=30, tolerancia=33)
        self.assertLessEqual(fim, 30.0)
        self.assertGreater(fim, 28.95)

    # Uma frase com ponto até 4,95 s e, depois de 1 s, só palavras soltas, uma a cada 0,5 s.
    @staticmethod
    def fala_quase_sem_pontos(palavras):
        return fala(FRASE, ' '.join(['solta'] * palavras))

    def test_sem_ponto_por_perto_fica_com_o_fim_pedido(self):
        # A fala segue além do alvo (30 s), e o único ponto ficou em 4,95 s: voltar até ele perderia o desfecho.
        palavras = self.fala_quase_sem_pontos(44)
        palavras += [{'word': 'longe', 'start': 34.0, 'end': 34.45}]
        _, fim = boundaries.refinar(palavras, 0.0, 27.0, minimo=3, maximo=30, tolerancia=40)
        self.assertGreater(fim, 26.9)
        self.assertLess(fim, 27.5)

    def test_sem_ponto_por_perto_o_fim_pedido_pode_passar_do_alvo_ate_a_tolerancia(self):
        _, fim = boundaries.refinar(self.fala_quase_sem_pontos(200), 0.0, 36.0, minimo=3, maximo=30, tolerancia=40)
        self.assertGreater(fim, 35.9)
        self.assertLess(fim, 36.5)

    def test_sem_ponto_por_perto_e_pedido_alem_da_tolerancia_para_no_alvo(self):
        _, fim = boundaries.refinar(self.fala_quase_sem_pontos(200), 0.0, 60.0, minimo=3, maximo=30, tolerancia=40)
        self.assertGreater(fim, 29.0)
        self.assertLess(fim, 30.5)

    def test_estende_ate_a_duracao_minima(self):
        palavras = fala(*[FRASE] * 6)
        inicio, fim = boundaries.refinar(palavras, 0.0, 4.0, minimo=15, maximo=90)
        self.assertGreaterEqual(fim - inicio, 15)

    def test_sem_palavras_no_intervalo_retorna_none(self):
        self.assertIsNone(boundaries.refinar([], 0, 10))
        self.assertIsNone(boundaries.refinar(fala(FRASE), 50, 60))

    def test_sem_pontuacao_usa_folga_fixa(self):
        palavras = [{'word': f'p{i}', 'start': i * 0.5, 'end': i * 0.5 + 0.45} for i in range(100)]
        inicio, fim = boundaries.refinar(palavras, 10.0, 30.0, minimo=5, maximo=90)
        self.assertAlmostEqual(inicio, 10.0 - boundaries.FOLGA_INICIO)


class AjustarLimitesTests(unittest.TestCase):
    def test_registra_original_e_ignora_outras_amostras(self):
        amostra_a = fala(*[FRASE] * 6, amostra=0)
        # Outra amostra colada no tempo: não pode influenciar o ajuste.
        amostra_b = fala(*[FRASE] * 6, inicio=36.0, amostra=1)
        candidato = {'inicio': 8.5, 'fim': 26.5, 'amostra': 0}
        ajustar_limites([candidato], amostra_a + amostra_b, 1000)
        self.assertEqual(candidato['limites'], 'ajustados')
        self.assertEqual((candidato['inicio_original'], candidato['fim_original']), (8.5, 26.5))
        self.assertLess(candidato['fim'], 36.0)

    def test_mantem_original_quando_nao_ha_como_ajustar(self):
        candidato = {'inicio': 10.0, 'fim': 30.0}
        ajustar_limites([candidato], [], 100)
        self.assertEqual(candidato['limites'], 'originais')
        self.assertEqual((candidato['inicio'], candidato['fim']), (10.0, 30.0))


if __name__ == '__main__':
    unittest.main()
