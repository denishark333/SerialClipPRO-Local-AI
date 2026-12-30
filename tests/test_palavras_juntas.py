"""A legenda não separa um número do que ele conta, nem as partes de um nome."""
import unittest

from core.palavras_juntas import presas
from core.subtitles import agrupar_palavras


def fala(texto, inicio=0.0, passo=.3):
    """Uma palavra a cada ``passo`` segundos."""
    return [dict(start=round(inicio + i * passo, 3), end=round(inicio + i * passo + passo - .05, 3), word=p) for i, p in enumerate(texto.split())]


def frases(texto, estilo='destaque', **resto):
    return [' '.join(p['word'] for p in g) for g in agrupar_palavras(fala(texto, **resto), estilo)]


def juntas(texto):
    """O texto com "_" no lugar do espaço que não pode virar troca de legenda."""
    palavras = texto.split()
    depois = [*('_' if presa else ' ' for presa in presas(palavras)), '']
    return ''.join(p + depois[i] for i, p in enumerate(palavras))


class PresasTests(unittest.TestCase):
    def test_o_numero_anda_com_o_que_ele_conta(self):
        for esperado in ('ele tem 1_metro_e_80 de altura', 'custa só R$_50 na loja', 'custa 2_mil_e_500_reais hoje', 'caiu 30_por_cento agora',
                         'mais de 2_milhões_de_inscritos no canal', 'durou 2_horas_e_15_minutos', 'deu 400_e_poucos hoje', 'são cento_e_cinquenta_reais aqui',
                         'it was twenty_five_dollars', 'about two_and_a_half_hours of gameplay', 'he is 5_foot_11 tall', 'a_million_people watched'):
            with self.subTest(esperado):
                self.assertEqual(juntas(esperado.replace('_', ' ')), esperado)

    def test_a_data_e_o_nome_tambem(self):
        for esperado in ('no dia 15_de_março eu volto', 'see you on March_15 guys', 'quem ganhou foi o Neymar_Jr na final', 'jogando GTA_VI hoje',
                         'jogando GTA_6 hoje', 'eu moro em Angra_dos_Reis desde pequeno', 'vou jogar Call_of_Duty agora'):
            with self.subTest(esperado):
                self.assertEqual(juntas(esperado.replace('_', ' ')), esperado)

    def test_o_resto_fica_solto(self):
        for texto in ('em 2026 eu fui lá', 'um dois três testando', 'tem 3, reais são poucos', 'ele disse que sim', 'oi', ''):
            with self.subTest(texto):
                self.assertEqual(juntas(texto), texto)


class LegendaTests(unittest.TestCase):
    def test_nenhum_estilo_separa(self):
        for texto, inteiro in (('ele tem 1 metro e 80 de altura', '1 metro e 80'), ('esse monitor custa hoje só uns 350 reais na loja', '350 reais'),
                               ('a promoção desse jogo caiu 30 por cento agora', '30 por cento'), ('quem ganhou ontem foi o Neymar Jr na final', 'Neymar Jr')):
            for estilo in ('classico', 'destaque', 'forte', 'cena'):
                with self.subTest(texto=texto, estilo=estilo):
                    achadas = frases(texto, estilo)
                    self.assertEqual(' '.join(achadas), texto)
                    self.assertTrue(any(inteiro in frase for frase in achadas), achadas)

    def test_seis_palavras_so_quando_sao_curtas(self):
        self.assertEqual(frases('ele tem 1 metro e 80 de altura'), ['ele tem', '1 metro e 80 de altura'])
        for frase in frases('aproximadamente trabalhadores gastaram 2 mil e 500 reais naquele supermercado'):
            self.assertTrue(len(frase.split()) <= 5 or len(frase) <= 28, frase)

    def test_quem_nao_tem_numero_nem_nome_fica_como_era(self):
        self.assertEqual(frases('hoje eu vou mostrar como que faz isso'), ['hoje eu vou mostrar', 'como que faz isso'])
        self.assertEqual(frases('eu vou mostrar como faz isso'), ['eu vou mostrar', 'como faz isso'])

    def test_o_tempo_acaba_no_meio_do_numero_e_ele_vai_inteiro_para_a_seguinte(self):
        # Oito palavras lentas passam de 3,5 s bem no meio do número.
        achadas = frases('então hoje isso custa quase 50 reais ali', passo=.6)
        self.assertEqual(' '.join(achadas), 'então hoje isso custa quase 50 reais ali')
        self.assertTrue(any('50 reais' in frase for frase in achadas), achadas)

    def test_a_pausa_ainda_separa(self):
        palavras = [*fala('custa 50'), *fala('reais mesmo', 3)]
        self.assertEqual([[p['word'] for p in g] for g in agrupar_palavras(palavras)], [['custa', '50'], ['reais', 'mesmo']])


if __name__ == '__main__':
    unittest.main()
