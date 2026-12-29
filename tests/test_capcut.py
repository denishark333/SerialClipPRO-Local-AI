"""Enviar um corte para o CapCut: a linha do tempo sai das contas do render e vira um projeto novo dele."""
from bisect import bisect_right
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from PIL import Image

from core import capcut, efeitos, linha_do_tempo, review
from core.composition import ALTURA_WEBCAM, medidas_do_template
from core.encoders import ganho_do_volume
from core.erros import ErroEsperado
from core.subtitles import FONTES
from core.textos import tr
from core.titulo import arquivo_da_fonte, medidas_da_fonte

OPCOES = {'fonte_legenda': 'anton', 'cor_legenda': 'lima', 'tamanho_legenda': 100, 'mostrar_legenda': True,
          'posicao_legenda': 'automatica', 'altura_legenda': 50.0, 'estilo_legenda': 'classico', 'mostrar_titulo': True,
          'fonte_titulo': 'igual', 'estilo_titulo': 'simples', 'cor_titulo': 'branco', 'tamanho_titulo': 62,
          'altura_titulo': 16.0}
VERTICAL = {'modo_estudio_ativo': False, 'foco_conteudo': 50}
WEBCAM = {'modo_estudio_ativo': True, 'layout_estudio': 'webcam', 'foco_conteudo': 50,
          'crop_webcam': {'w': 15.625, 'h': 37.037, 'x': 81.25, 'y': 27.7778}, 'crop_jogo': {'w': 100, 'h': 100, 'x': 0, 'y': 0}}


def frase(texto, inicio, fim):
    palavras = texto.split()
    passo = (fim - inicio) / len(palavras)
    return [{'word': p, 'start': inicio + n * passo, 'end': inicio + (n + 1) * passo} for n, p in enumerate(palavras)]


def corte(config=VERTICAL, **mais):
    return {'config': config, 'largura': 1920, 'altura': 1080, 'duracao': 40.0, 'titulo': 'Um título', 'marca': None, **mais}


PODCAST = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}
ROSTO = {'x': .45, 'y': .25, 'w': .1, 'h': .18, 'cx': .5}


def efeito(tipo, inicio, fim=None, **resto):
    return {'tipo': tipo, 'inicio': inicio, 'fim': inicio if fim is None else fim, **resto}


def montar(dados, opcoes=None, grupos=(), segmentos=None, lista=()):
    # O corte vai de 10 a 30 s de um vídeo com 25 quadros por segundo.
    partes = linha_do_tempo.alinhar(efeitos.pedacos(lista, 10.0, 30.0), [n / 25 for n in range(1000)], 25.0, 40.0)
    return linha_do_tempo.montar(dados, {**OPCOES, **(opcoes or {})}, list(grupos), partes, 25.0, segmentos, lista)


def por_nome(linha):
    return {f['nome']: f['clipes'] for f in linha['faixas']}


class LinhaDoTempoTests(TestCase):
    def test_vertical_usa_o_recorte_e_o_foco_do_render(self):
        for foco, x in ((0, 0), (50, 656.25), (100, 1312.5)):
            clipe = montar(corte({**VERTICAL, 'foco_conteudo': foco}))['faixas'][0]['clipes'][0]
            self.assertEqual(clipe['recorte'], (607.5, 1080, x, 0))
            self.assertEqual((clipe['caixa'], clipe['origem'], clipe['duracao']), ((1080, 1920, 0, 0), (10.0, 30.0), 20.0))

    def test_webcam_estreita_entra_inteira_sobre_o_fundo(self):
        faixas = {f['nome']: f['clipes'][0] for f in montar(corte(WEBCAM))['faixas']}
        self.assertEqual(list(faixas), ['video', 'fundo_webcam', 'webcam'])
        w, h, x, y = faixas['webcam']['caixa']
        self.assertAlmostEqual(h, ALTURA_WEBCAM)
        self.assertAlmostEqual(w / h, faixas['webcam']['recorte'][0] / faixas['webcam']['recorte'][1])
        self.assertAlmostEqual(x, (1080 - w) / 2)
        self.assertEqual(faixas['video']['caixa'], (1080, 1920 - ALTURA_WEBCAM, 0, ALTURA_WEBCAM))
        # Só uma faixa toca o som: a mesma fala duas vezes sairia dobrada.
        self.assertEqual([n for n, c in faixas.items() if c['som']], ['video'])

    def test_webcam_16_9_dispensa_o_fundo(self):
        config = {**WEBCAM, 'crop_webcam': {'w': 25, 'h': 25, 'x': 0, 'y': 0}}
        self.assertEqual([f['nome'] for f in montar(corte(config))['faixas']], ['video', 'webcam'])

    def test_video_inteiro_e_templates_sobre_o_fundo(self):
        inteiro = {**VERTICAL, 'enquadramento_vertical': 'inteiro'}
        faixas = por_nome(montar(corte(inteiro)))
        self.assertEqual(list(faixas), ['fundo', 'video'])
        self.assertEqual((faixas['fundo'][0]['fonte'], faixas['fundo'][0]['caixa']), ('fundo', (1080, 1920, 0, 0)))
        self.assertEqual(faixas['video'][0]['caixa'], (1080, 607.5, 0, 656.25))
        preto = por_nome(montar(corte({**inteiro, 'fundo_inteiro': 'preto'})))
        self.assertEqual(preto['fundo'][0]['cor'], '000000FF')
        template = {**VERTICAL, 'enquadramento_vertical': 'template', 'template_vertical': 'moldura_branca',
                    'recorte_ativo': True, 'crop_recorte': {'w': 25, 'h': 25, 'x': 2, 'y': 2}}
        faixas = por_nome(montar(corte(template)))
        self.assertEqual(list(faixas), ['fundo', 'video', 'recorte'])
        self.assertEqual(faixas['fundo'][0]['cor'], 'FFFFFFFF')
        medidas = medidas_do_template(template, 1920, 1080)
        self.assertEqual((faixas['video'][0]['caixa'], faixas['recorte'][0]['caixa']), (medidas['video'], medidas['recorte']))

    def test_podcast_troca_de_perfil_sem_buracos_na_primeira_faixa(self):
        planos = [(0, 8.0, 'dividido', {'esquerda': None, 'direita': None}), (8.0, 14.0, 'centralizado', {'rosto': ROSTO}),
                  (14.0, 19.9, 'dividido', {'esquerda': None, 'direita': None})]
        faixas = por_nome(montar(corte(PODCAST), segmentos=planos))
        self.assertEqual([(c['inicio'], c['duracao']) for c in faixas['pessoa_baixo']], [(0.0, 8.0), (14.0, 6.0)])
        livre = 0.0
        for clipe in faixas['video']:
            self.assertEqual((clipe['inicio'], clipe['som']), (livre, True))
            self.assertEqual(clipe['origem'], (10 + livre, 10 + livre + clipe['duracao']))
            livre += clipe['duracao']
        self.assertEqual(livre, 20.0)

    def test_direita_em_cima_e_perfil_fixo(self):
        config = {**PODCAST, 'perfil_podcast': 'dividido', 'podcast_direita_em_cima': True}
        self.assertGreaterEqual(por_nome(montar(corte(config)))['video'][0]['recorte'][2], 960)
        self.assertEqual(list(por_nome(montar(corte({**PODCAST, 'perfil_podcast': 'centralizado'})))), ['video'])

    def test_percurso_encosta_no_limite_no_instante_certo(self):
        # O centro vai de 0 a 960 px em 4 s; a janela de 480 px só sai da borda quando ele passa de 240.
        pontos = linha_do_tempo.percurso([(0, 0.0), (4, .5)], 480, 0, 1920, 1920)
        self.assertEqual(pontos, [(0, 0), (1.0, 0.0), (4, 720.0)])

    def test_janela_encostada_no_limite_fica_parada(self):
        planos = [(0, 20.0, 'dividido', {'esquerda': None, 'direita': ROSTO, 'caminho': {'direita': [(0, .4), (19.9, .45)]}})]
        clipe = por_nome(montar(corte(PODCAST), segmentos=planos))['pessoa_baixo'][0]
        self.assertNotIn('animacao', clipe)

    def test_acompanhar_o_rosto_mantem_ele_no_meio_da_tela(self):
        planos = [(0, 20.0, 'centralizado', {'rosto': ROSTO, 'caminho': [(0, .3), (10, .3), (12, .6), (19.9, .6)]})]
        clipe = por_nome(montar(corte(PODCAST), segmentos=planos))['video'][0]
        w, _, x, _ = clipe['recorte']
        largura = clipe['caixa'][0]
        for instante, centro, _, _ in clipe['animacao']:
            rosto = (.3 if instante <= 10 else .6) * 1920
            self.assertAlmostEqual(centro - largura / 2 + (rosto - x) * largura / w, 540)
            self.assertLessEqual(centro - largura / 2, 1e-6)       # sem borda vazia à esquerda
            self.assertGreaterEqual(centro + largura / 2, 1080 - 1e-6)

    def test_webcam_que_muda_leva_a_marca_e_a_legenda_junto(self):
        marca = {'largura_pct': 40, 'x_pct': 50, 'y_pct': 5, 'posicao': 'divisao', 'aspecto': 4.0}
        planos = [(0, 10.0, 'webcam', WEBCAM['crop_webcam']), (10.0, 20.0, 'close', {'rosto': ROSTO})]
        linha = montar(corte(WEBCAM, marca=marca), {'posicao_legenda': 'divisao'},
                       [frase('na divisão', 1, 2), frase('embaixo', 12, 13)], planos)
        faixas = por_nome(linha)
        self.assertEqual([(c['inicio'], c['caixa'][3]) for c in faixas['marca']], [(0.0, ALTURA_WEBCAM - 54), (10.0, 48)])
        self.assertEqual([c['duracao'] for c in faixas['webcam']], [10.0])
        bases = [t['base'] for t in linha['textos'][-1]['textos']]
        self.assertLess(bases[0], 700)
        self.assertGreater(bases[1], 1700)

    def test_numa_cena_do_modo_livre_a_legenda_vai_para_o_lugar_dela(self):
        cenas = [{'inicio': 12., 'fim': 15., 'legenda': .5}]
        frases = [frase('antes dela', 0, 1), frase('na cena', 2.5, 3.5), frase('depois', 6, 7)]
        bases = lambda **dados: [t['base'] for t in montar(corte(**dados), None, frases)['textos'][-1]['textos']]   # noqa: E731
        normal, com = bases(), bases(cenas=cenas)
        self.assertEqual((com[0], com[2]), (normal[0], normal[2]))
        self.assertAlmostEqual(com[1], 960, delta=60)
        # A altura que a pessoa escolheu para o corte vale também na cena.
        self.assertEqual(len(set(bases(cenas=cenas, altura_legenda=70))), 1)

    def test_react_centra_o_conteudo_no_rosto(self):
        planos = [(0, 20.0, 'webcam', {**WEBCAM['crop_webcam'], 'foco_conteudo': .4})]
        w, _, x, _ = por_nome(montar(corte(WEBCAM), segmentos=planos))['video'][0]['recorte']
        self.assertAlmostEqual(x + w / 2, .4 * 1920)

    def test_efeitos_de_tempo_viram_trechos_sem_buracos(self):
        lista = [efeito('remover', 12, 14), efeito('replay', 16, 18, fator=.5), efeito('velocidade', 20, 24, fator=2.0),
                 efeito('congelar', 26, segundos=1.0)]
        for config in (VERTICAL, WEBCAM):
            faixas = por_nome(montar(corte(config), lista=lista))
            resumo = [(c['origem'] or c['instante'], c['velocidade'], round(c['duracao'], 6)) for c in faixas['video']]
            self.assertEqual(resumo, [((10, 12), 1, 2), ((14, 16), 1, 2), ((16, 18), 1, 2), ((16, 18), .5, 4), ((18, 20), 1, 2),
                                      ((20, 24), 2, 2), ((24, 26), 1, 2), (26, 1, 1), ((26, 30), 1, 4)])
            for clipes in faixas.values():
                livre = 0.0
                for clipe in clipes:
                    self.assertAlmostEqual(clipe['inicio'], livre)
                    livre += clipe['duracao']
                self.assertAlmostEqual(livre, 21)
            parado = faixas['video'][7]
            self.assertEqual((parado['fonte'], parado['som']), ('quadro', False))

    def test_pedacos_comecam_nos_quadros_e_a_rampa_nao_deixa_migalhas(self):
        quadros = [n / 25 + .013 for n in range(1000)]
        lista = [efeito('remover', 12.01, 14.03), efeito('velocidade', 20, 20.3, fator=4.0, rampa=True)]
        partes = linha_do_tempo.alinhar(efeitos.pedacos(lista, 10.0, 30.0), quadros, 25.0, 40.0)
        for parte in (partes[0], partes[1]):   # os que vêm depois de um salto
            self.assertIn(parte.a, quadros)
        for parte in partes:
            inteiros = efeitos.duracao_parte(parte) * 25
            self.assertAlmostEqual(inteiros, round(inteiros), places=6)
            self.assertGreaterEqual(round(inteiros), 1)
        for antes, depois in zip(partes[1:], partes[2:], strict=False):
            self.assertLessEqual(abs(antes.b - depois.a), 1 / 25)
        nominal = efeitos.duracao_final(efeitos.pedacos(lista, 10.0, 30.0))
        self.assertLessEqual(abs(efeitos.duracao_final(partes) - nominal), 2 / 25)
        # Nada do pedaço removido aparece: o último quadro antes dele e o primeiro depois.
        self.assertLess(partes[0].b - 1 / 25, 12.01)
        self.assertGreaterEqual(partes[1].a, 14.03)

    def test_nenhuma_troca_de_camera_pisca_no_capcut(self):
        # Como o CapCut mostra: começo do trecho no quadro inteiro seguinte e, daí, o último quadro que já começou.
        for taxa, atraso in ((24, .041016), (25, 0), (25, .013), (30, .0333), (30000 / 1001, 0), (60000 / 1001, .0167), (60, 0)):
            quadros = [atraso + n / taxa for n in range(int(40 * taxa))]
            grade = capcut.taxa_do_projeto(taxa)
            partes = linha_do_tempo.alinhar(efeitos.pedacos([efeito('remover', 14.5, 16.02)], 10.01, 30.0), quadros, grade, 40.0)
            primeiro = next(n for n, q in enumerate(quadros) if q >= 10.01)
            trocas = [primeiro + n for n in (31, 71, 97)]
            planos, livre = [], 0.0
            for n in [*trocas, None]:
                fim = 18.48 if n is None else (n - primeiro) / taxa
                planos.append((livre, fim, 'centralizado', {'rosto': {**ROSTO, 'cx': .3 + .1 * len(planos)}}))
                livre = fim
            linha = linha_do_tempo.montar(corte(PODCAST), OPCOES, [], partes, grade, planos, (), quadros)
            vistos = []
            for clipe in por_nome(linha)['video']:
                self.assertAlmostEqual(clipe['origem'][0] * grade, round(clipe['origem'][0] * grade), places=6)
                tempos = [clipe['origem'][0] + n / grade for n in range(round(clipe['duracao'] * grade))]
                vistos.append([bisect_right(quadros, t + 1e-5) - 1 for t in tempos])
            for n, troca_de_camera in enumerate(trocas):
                self.assertLess(vistos[n][-1], troca_de_camera, (taxa, atraso))
                self.assertGreaterEqual(vistos[n + 1][0], troca_de_camera, (taxa, atraso))
            # E nada do trecho removido.
            mostrados = {q for clipe in vistos for q in clipe}
            self.assertFalse([q for q in mostrados if 14.5 <= quadros[q] < 16.02], (taxa, atraso))

    def test_troca_de_camera_a_um_quadro_da_emenda_vai_para_ela(self):
        planos = [(0, 2.04, 'centralizado', {'rosto': ROSTO}), (2.04, 18.0, 'dividido', {'esquerda': None, 'direita': None})]
        faixas = por_nome(montar(corte(PODCAST), segmentos=planos, lista=[efeito('remover', 12, 14)]))
        self.assertEqual([c['inicio'] for c in faixas['video']], [0.0, 2.0])

    def test_zoom_amplia_todas_as_imagens_em_volta_do_mesmo_ponto(self):
        lista = [efeito('zoom', 15, 17, intensidade='forte', x=80, y=20)]
        marca = {'largura_pct': 40, 'x_pct': 50, 'y_pct': 5, 'posicao': 'manual', 'aspecto': 4.0}
        faixas = por_nome(montar(corte(WEBCAM, marca=marca), lista=lista))
        for nome in ('video', 'fundo_webcam', 'webcam'):
            clipe = faixas[nome][0]
            w, h, x, y = clipe['caixa']
            pontos = {round(t, 3): (cx, cy, fator) for t, cx, cy, fator in clipe['animacao']}
            self.assertEqual((pontos[5.0][2], pontos[7.0][2]), (1.0, 1.0))
            cx, cy, fator = pontos[5.12]
            self.assertAlmostEqual(fator, 1.5)
            self.assertAlmostEqual(cx, 864 + (x + w / 2 - 864) * 1.5)
            self.assertAlmostEqual(cy, 384 + (y + h / 2 - 384) * 1.5)
        self.assertNotIn('animacao', faixas['marca'][0])   # a marca, o título e a legenda ficam firmes

    def test_zoom_no_trecho_inteiro_do_clipe_dispensa_quadros_chave(self):
        lista = [efeito('congelar', 15, segundos=1.0), efeito('zoom', 14, 16, intensidade='forte')]
        parado = por_nome(montar(corte(), lista=lista))['video'][1]
        self.assertNotIn('animacao', parado)
        self.assertEqual(parado['caixa'][:2], (1620, 2880))

    def test_tremor_nao_mostra_a_borda(self):
        clipe = por_nome(montar(corte(), lista=[efeito('tremor', 15, 16, intensidade='forte')]))['video'][0]
        w, h, _, _ = clipe['caixa']
        self.assertGreater(len(clipe['animacao']), 25)
        for _, cx, cy, fator in clipe['animacao']:
            self.assertLessEqual(cx - w * fator / 2, 1e-6)
            self.assertGreaterEqual(cx + w * fator / 2, 1080 - 1e-6)
            self.assertLessEqual(cy - h * fator / 2, 1e-6)
            self.assertGreaterEqual(cy + h * fator / 2, 1920 - 1e-6)

    def test_titulo_temporario_e_texto_com_comeco_e_fim(self):
        lista = [efeito('remover', 11, 12), efeito('texto', 15, 17, texto='Olha isso'), efeito('texto', 16, 18, texto='E isso')]
        linha = montar(corte(), {'estilo_titulo': 'tarja'}, lista=lista)
        temporarios = [f['textos'] for f in linha['textos'] if f['nome'] == 'texto_temporario']
        self.assertEqual([[(t['texto'], t['inicio'], t['duracao']) for t in f] for f in temporarios],
                         [[('Olha isso', 4.0, 2.0)], [('E isso', 5.0, 2.0)]])
        self.assertEqual([f['nome'] for f in linha['faixas']], ['video', 'tarja', 'tarja_temporaria', 'tarja_temporaria'])
        # O título do corte e a tarja dele saem enquanto os temporários estão no lugar dele (de 4 a 7 s).
        fixo = next(f['textos'] for f in linha['textos'] if f['nome'] == 'titulo')
        for partes in ([(t['inicio'], t['duracao']) for t in fixo], [(c['inicio'], c['duracao']) for c in por_nome(linha)['tarja']]):
            self.assertEqual(partes, [(0.0, 4.0), (7.0, linha['duracao'] - 7)])

    def test_o_que_fica_de_fora_e_informado(self):
        lista = [efeito('raiva', 12, 14), efeito('zoom', 12, 14, intensidade='leve'), efeito('flash', 15, 16), efeito('raiva', 18, 19),
                 efeito('texto', 20, 22, texto='Olha isso', entrada='digitando')]
        linha = montar(corte(), {'estilo_titulo': 'faixa', 'estilo_legenda': 'destaque'}, [frase('uma frase', 1, 2)], lista=lista)
        self.assertEqual(linha['fora'], ['efeito_flash', 'efeito_raiva', 'titulo_faixa', 'legenda_destaque', 'texto_entrada'])
        self.assertIn('legenda_forte', montar(corte(), {'estilo_legenda': 'forte'}, [frase('uma frase', 1, 2)])['fora'])
        self.assertIn('legenda_cena', montar(corte(), {'estilo_legenda': 'cena'}, [frase('uma frase', 1, 2)])['fora'])
        self.assertEqual(montar(corte())['fora'], [])

    def test_titulo_e_legenda_desligados_nao_criam_faixa(self):
        linha = montar(corte(), {'mostrar_titulo': False, 'mostrar_legenda': False}, [frase('uma frase', 1, 2)])
        self.assertEqual(linha['textos'], [])

    def test_frases_nunca_se_sobrepoem_e_a_longa_quebra_equilibrada(self):
        grupos = [frase('primeira frase aqui', 0, 2.5), frase('Something is behind the hill.', 2, 4)]
        textos = next(f for f in montar(corte(), None, grupos)['textos'] if f['nome'] == 'legendas')['textos']
        self.assertEqual(textos[1]['inicio'], 2.5)
        self.assertEqual(textos[1]['linhas'], ['Something is', 'behind the hill.'])

    def test_tarja_vira_uma_barra_de_lado_a_lado(self):
        linha = montar(corte(titulo='Uma palavra importantíssima'), {'estilo_titulo': 'tarja'})
        caixa = next(f for f in linha['faixas'] if f['nome'] == 'tarja')['clipes'][0]['caixa']
        self.assertEqual((caixa[0], caixa[2]), (1080, 0))
        self.assertAlmostEqual(caixa[3] + caixa[1] / 2, 1920 * .16)
        self.assertEqual(linha['textos'][0]['textos'][0]['destaque'], (2, 'FFFF00'))

    def test_ganho_do_volume_respeita_o_pico(self):
        self.assertAlmostEqual(ganho_do_volume({'measured_I': -20, 'measured_TP': -10}), 10 ** (6 / 20))
        self.assertAlmostEqual(ganho_do_volume({'measured_I': -20, 'measured_TP': -2.5}), 10 ** (1 / 20))
        self.assertEqual(ganho_do_volume(None), 1.0)


class ProjetoTests(TestCase):
    def projeto(self, dados, opcoes=None, grupos=(), segmentos=None, lista=()):
        projeto, linha = capcut.Projeto('Teste', Path('C:/projetos'), 25.0), montar(dados, opcoes, grupos, segmentos, lista)
        for clipe in (c for faixa in linha['faixas'] for c in faixa['clipes']):
            projeto.midia(capcut.chave_da_midia(clipe), 'midia', 1920, 1080, 40.0 if clipe['fonte'] in ('video', 'fundo') else None)
        projeto.preencher(linha, .5)
        return projeto.conteudo

    def test_quadros_chave_contam_no_video_original(self):
        planos = [(0, 5.0, 'centralizado', {'rosto': ROSTO}),
                  (5.0, 20.0, 'centralizado', {'rosto': ROSTO, 'caminho': [(0, .3), (2, .3), (4, .6), (14.999, .6)]})]
        parado, andando = self.projeto(corte(PODCAST), segmentos=planos)['tracks'][0]['segments']
        self.assertEqual(parado['common_keyframes'], [])
        quadros, altura = andando['common_keyframes']
        self.assertEqual(quadros['property_type'], 'KFTypePositionX')
        self.assertEqual([q['time_offset'] - andando['source_timerange']['start'] for q in quadros['keyframe_list']],
                         [0, 2_000_000, 4_000_000, 15_000_000])
        self.assertAlmostEqual(quadros['keyframe_list'][0]['values'][0], andando['clip']['transform']['x'])
        # Só com o X, o CapCut troca a altura de dois clipes animados ao mesmo tempo.
        self.assertEqual(altura['property_type'], 'KFTypePositionY')
        self.assertEqual({q['values'][0] for q in altura['keyframe_list']}, {andando['clip']['transform']['y']})
        self.assertEqual(len(altura['keyframe_list']), len(quadros['keyframe_list']))

    def test_velocidade_e_quadros_chave_andam_juntos(self):
        lista = [efeito('velocidade', 15, 19, fator=2.0), efeito('zoom', 16, 18, intensidade='leve')]
        conteudo = self.projeto(corte(WEBCAM), lista=lista)
        for trilha in conteudo['tracks'][:3]:
            rapido = trilha['segments'][1]
            self.assertEqual((rapido['source_timerange']['duration'], rapido['target_timerange']['duration']), (4_000_000, 2_000_000))
            self.assertEqual(rapido['speed'], 2.0)
            velocidade = next(m for m in conteudo['materials']['speeds'] if m['id'] in rapido['extra_material_refs'])
            self.assertEqual(velocidade['speed'], 2.0)
            curvas = {k['property_type']: k['keyframe_list'] for k in rapido['common_keyframes']}
            self.assertEqual(list(curvas), ['KFTypePositionX', 'KFTypePositionY', 'KFTypeScaleX'])
            # O zoom começa meio segundo depois do trecho: 1 s do vídeo original.
            comeco = rapido['source_timerange']['start']
            self.assertIn(1_000_000, [q['time_offset'] - comeco for q in curvas['KFTypeScaleX']])

    def test_o_molde_publico_nao_tem_dado_de_ninguem(self):
        texto = capcut.MOLDE.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'[A-Za-z]:[\\/]|Users|AppData', texto))
        molde = json.loads(texto)
        for plataforma in ('platform', 'last_modified_platform'):
            for campo in ('device_id', 'hard_disk_id', 'mac_address', 'os_version'):
                self.assertFalse(molde['projeto'][plataforma].get(campo))
        for campo in ('draft_name', 'draft_fold_path', 'draft_root_path', 'draft_id'):
            self.assertFalse(molde['meta'][campo])

    def test_referencias_ids_e_tempos_fecham(self):
        grupos = [frase('uma frase', n + .123456, n + 1.1234567) for n in range(5)]
        conteudo = self.projeto(corte(WEBCAM), {'estilo_titulo': 'tarja'}, grupos)
        ids = [m['id'] for lista in conteudo['materials'].values() for m in lista]
        self.assertEqual(len(ids), len(set(ids)))
        for ordem, trilha in enumerate(conteudo['tracks']):
            livre = 0
            for segmento in trilha['segments']:
                self.assertTrue({segmento['material_id'], *segmento['extra_material_refs']} <= set(ids))
                self.assertEqual(segmento['track_render_index'], ordem)
                tempo = segmento['target_timerange']
                self.assertGreaterEqual(tempo['start'], livre)
                livre = tempo['start'] + tempo['duration']
                self.assertLessEqual(livre, conteudo['duration'])
        self.assertEqual((conteudo['duration'], conteudo['fps']), (20_000_000, 25.0))

    def test_posicao_e_escala_no_sistema_do_capcut(self):
        conteudo = self.projeto(corte(WEBCAM))
        clipe = conteudo['tracks'][0]['segments'][0]
        self.assertAlmostEqual(clipe['clip']['scale']['x'], 1.0)
        self.assertAlmostEqual(clipe['clip']['transform']['y'], 1 - (ALTURA_WEBCAM + 656) / 960)
        self.assertEqual(clipe['source_timerange'], {'start': 10_000_000, 'duration': 20_000_000})
        self.assertEqual([t['segments'][0]['volume'] for t in conteudo['tracks'][:3]], [.5, 0.0, 0.0])

    def test_texto_comum_com_a_altura_de_letra_do_render(self):
        for fonte in FONTES:
            texto = self.projeto(corte(), {'fonte_legenda': fonte, 'mostrar_titulo': False},
                                 [frase('oi', 1, 2)])['materials']['texts'][0]
            # Marcada como legenda automática, o CapCut cobraria o plano Pro na exportação.
            self.assertEqual((texto['type'], texto['add_type']), ('text', 0))
            medidas = medidas_da_fonte(arquivo_da_fonte(FONTES[fonte][1]))
            no_capcut = texto['font_size'] * capcut.PX_POR_PONTO / sum(medidas['typo'])
            self.assertAlmostEqual(no_capcut, 24 * 1920 / 288 / sum(medidas['win']))

    def test_caixa_liga_o_fundo_e_a_tarja_pinta_a_palavra(self):
        texto = self.projeto(corte(), {'estilo_titulo': 'caixa'})['materials']['texts'][0]
        self.assertEqual((texto['check_flag'], texto['background_color']), (capcut.TEXTO_COM_FUNDO, '#ffffff'))
        texto = self.projeto(corte(titulo='😀 olha isso', destaque_titulo=1), {'estilo_titulo': 'tarja'})['materials']['texts'][0]
        estilos = json.loads(texto['content'])['styles']
        self.assertEqual([e['range'] for e in estilos], [[0, 3], [3, 7], [7, 12]])
        self.assertEqual(estilos[1]['fill']['content']['solid']['color'], [1, 1, 0])


class ComPastaDoCapcut(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.capcut = Path(self.temp.name) / 'User Data'
        troca = patch.object(capcut, 'PASTA_CAPCUT', self.capcut)
        troca.start()
        self.addCleanup(troca.stop)


class PastaTests(ComPastaDoCapcut):
    def test_pasta_escolhida_no_capcut_ou_a_padrao(self):
        self.assertIsNone(capcut.pasta_projetos())
        padrao = self.capcut / 'Projects' / 'com.lveditor.draft'
        padrao.mkdir(parents=True)
        self.assertEqual(capcut.pasta_projetos(), padrao)
        escolhida = Path(self.temp.name) / 'Meus projetos'
        (self.capcut / 'Config').mkdir()
        config = self.capcut / 'Config' / 'globalSetting'
        config.write_text('[General]\ncurrentCustomDraftPath=' + str(escolhida).replace('\\', '\\\\') + '\noutro=1\n', encoding='utf-8')
        self.assertEqual(capcut.pasta_projetos(), padrao)   # a pasta escolhida não existe mais
        escolhida.mkdir()
        self.assertEqual(capcut.pasta_projetos(), escolhida)

    def test_nome_valido_e_nunca_repetido(self):
        raiz = Path(self.temp.name)
        self.assertEqual(capcut.nome_livre(raiz, 'O que? "isso" a/b...'), 'Serial ClipPRO - O que isso a b')
        (raiz / 'Serial ClipPRO - Oi').mkdir()
        (raiz / 'Serial ClipPRO - Oi (2)').mkdir()
        self.assertEqual(capcut.nome_livre(raiz, 'Oi'), 'Serial ClipPRO - Oi (3)')
        self.assertEqual(capcut.nome_livre(raiz, '...'), 'Serial ClipPRO')


@skipUnless(shutil.which('ffmpeg'), 'precisa do ffmpeg')
class ComCorte(ComPastaDoCapcut):
    """Um corte de verdade na base de Revisão e um CapCut com um projeto do usuário."""

    def setUp(self):
        super().setUp()
        raiz = Path(self.temp.name)
        self.projetos = self.capcut / 'Projects' / 'com.lveditor.draft'
        (self.projetos / 'Projeto do usuario').mkdir(parents=True)
        self.id = 'a' * 32
        self.base = raiz / 'cache_revisao' / self.id
        self.base.mkdir(parents=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=30:d=4', '-f', 'lavfi',
                        '-i', 'sine=d=4', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-shortest',
                        str(self.base / 'original.mp4')], check=True)
        Image.new('RGBA', (300, 100), (255, 0, 0, 128)).save(self.base / 'marca.png')
        self.dados = corte(WEBCAM, id=self.id, nome='corte_1.mp4', largura=640, altura=360, duracao=4.0, inicio_corte=1.0,
                           fim_corte=3.0, revisao=0, legendas=[{'start': 1.2, 'end': 2, 'palavras': frase('uma frase', 1.2, 2)}],
                           marca={'largura_pct': 40, 'x_pct': 50, 'y_pct': 5, 'posicao': 'manual', 'aspecto': 3.0})
        self.salvar()
        for alvo, nome, valor in ((review, 'ROOT', self.base.parent), (capcut, 'DATA_DIR', raiz),
                                  (capcut, 'config_legenda', lambda: dict(OPCOES)), (capcut, 'segmentos_do_corte', lambda *_: None)):
            troca = patch.object(alvo, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)

    def salvar(self):
        (self.base / 'dados.json').write_text(json.dumps(self.dados), encoding='utf-8')


class EnviarTests(ComCorte):
    def test_cria_o_projeto_completo_sem_copiar_o_video(self):
        resultado = capcut.enviar(self.id)
        pasta = self.projetos / resultado['nome']
        self.assertEqual({p.name for p in (pasta / 'midia').iterdir()}, {'video.mp4', 'fundo_2.mp4', 'marca.png', 'Anton-Regular.ttf'})
        self.assertTrue(os.path.samefile(pasta / 'midia' / 'video.mp4', self.base / 'original.mp4'))
        conteudo = json.loads((pasta / capcut.CONTEUDO).read_text(encoding='utf-8'))
        for material in conteudo['materials']['videos']:
            self.assertTrue(Path(material['path']).is_file())
        self.assertEqual(len(conteudo['tracks']), 6)
        self.assertEqual(json.loads((pasta / capcut.META).read_text(encoding='utf-8'))['draft_name'], resultado['nome'])
        # Apagar o corte aqui não estraga o projeto lá; nada além da pasta nova apareceu.
        shutil.rmtree(self.base)
        self.assertGreater((pasta / 'midia' / 'video.mp4').stat().st_size, 0)
        self.assertEqual({p.name for p in self.projetos.iterdir()}, {'Projeto do usuario', resultado['nome']})

    def test_cada_plano_comeca_dentro_do_quadro_que_o_render_mostra(self):
        # A seleção cai entre dois quadros (30 por segundo): o render começa no seguinte, o de número 76. O
        # quadro-chave anterior está longe, no zero.
        self.dados.update(inicio_corte=2.51, fim_corte=4.0)
        self.salvar()
        webcam = WEBCAM['crop_webcam']
        with patch.object(capcut, 'segmentos_do_corte', lambda *_: [(0, .6, 'webcam', webcam), (.6, 1.49, 'conteudo', None)]):
            pasta = self.projetos / capcut.enviar(self.id)['nome']
        planos = json.loads((pasta / capcut.CONTEUDO).read_text(encoding='utf-8'))['tracks'][0]['segments']
        self.assertEqual([round(s['source_timerange']['start'] / 1e6 * 30, 3) for s in planos], [76, 94])

    def test_selecao_ate_o_fim_nao_passa_do_video(self):
        self.dados['fim_corte'] = 4.0
        self.salvar()
        pasta = self.projetos / capcut.enviar(self.id)['nome']
        plano = json.loads((pasta / capcut.CONTEUDO).read_text(encoding='utf-8'))['tracks'][0]['segments'][-1]['source_timerange']
        self.assertLessEqual(plano['start'] + plano['duration'], 4_000_000)

    def test_com_efeitos_grava_o_quadro_congelado_e_conta_o_que_fica(self):
        self.dados['efeitos'] = [efeito('congelar', 2.0, segundos=.5), efeito('velocidade', 2.2, 2.8, fator=.5), efeito('flash', 1.2, 1.6)]
        self.salvar()
        resultado = capcut.enviar(self.id)
        self.assertEqual(resultado['fora'], ['efeito_flash'])
        pasta = self.projetos / resultado['nome']
        congelados = sorted(p.name for p in (pasta / 'midia').glob('congelado_*.png'))
        self.assertEqual(len(congelados), 2)   # um do vídeo (conteúdo e webcam dividem) e um do fundo desfocado
        conteudo = json.loads((pasta / capcut.CONTEUDO).read_text(encoding='utf-8'))
        self.assertEqual(conteudo['duration'], 3_100_000)

    def test_em_outro_disco_copia_o_video(self):
        with patch.object(capcut.os, 'link', side_effect=OSError(17, 'outro disco')):
            pasta = self.projetos / capcut.enviar(self.id)['nome']
        self.assertFalse(os.path.samefile(pasta / 'midia' / 'video.mp4', self.base / 'original.mp4'))
        self.assertEqual((pasta / 'midia' / 'video.mp4').read_bytes(), (self.base / 'original.mp4').read_bytes())

    def test_falha_no_meio_nao_deixa_sobra(self):
        with patch.object(capcut.Projeto, 'gravar', side_effect=OSError('sem espaço')), self.assertRaises(OSError):
            capcut.enviar(self.id)
        self.assertEqual([p.name for p in self.projetos.iterdir()], ['Projeto do usuario'])

    def test_sem_capcut_explica(self):
        shutil.rmtree(self.projetos)
        with self.assertRaises(ErroEsperado) as erro:
            capcut.enviar(self.id)
        self.assertEqual(str(erro.exception), tr('capcut.nao_encontrado'))


class TelaTests(ComCorte):
    """As rotas da janela Enviar para o CapCut."""

    def setUp(self):
        super().setUp()
        from fastapi.testclient import TestClient
        from api import capcut as rotas
        from main import app
        self.rotas, self.cliente = rotas, TestClient(app, base_url='http://127.0.0.1')
        prontos = Path(self.temp.name) / 'prontos'
        prontos.mkdir()
        (prontos / 'corte_1.mp4').write_bytes(b'video')
        (prontos / 'antigo.mp4').write_bytes(b'video')
        for nome, valor in (('PASTA_DESTINO', prontos), ('PASTA_EXPORTADOS', prontos)):
            troca = patch.object(review, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)
        rotas.estado.update(rotas.VAZIO)
        self.addCleanup(lambda: rotas.estado.update(rotas.VAZIO))

    def resumo(self, nome='corte_1.mp4', **mais):
        return self.cliente.post('/api/capcut/resumo', json={'nome': nome, **mais}).json()

    def test_resumo_diz_o_que_vai_e_o_que_fica(self):
        self.dados['efeitos'] = [efeito('zoom', 1.2, 1.6, intensidade='leve'), efeito('flash', 2.0, 2.5)]
        self.salvar()
        self.assertEqual(self.resumo(), {'capcut': True, 'base': True, 'versao_testada': True, 'bytes': 0, 'projeto': None,
                                         'fora': ['efeito_flash'],
                                         'vai': ['video', 'webcam', 'marca', 'titulo', 'legendas', 'efeito_zoom']})
        self.assertEqual([p.name for p in self.projetos.iterdir()], ['Projeto do usuario'])

    def test_resumo_da_edicao_aberta_usa_os_efeitos_da_tela(self):
        na_tela = [efeito('tremor', 1.2, 1.8, intensidade='leve')]
        self.assertIn('efeito_tremor', self.resumo(efeitos=na_tela)['vai'])
        self.assertNotIn('efeito_tremor', self.resumo()['vai'])
        cruzados = [efeito('remover', 1.2, 1.8), efeito('remover', 1.5, 2.0)]
        resposta = self.cliente.post('/api/capcut/resumo', json={'nome': 'corte_1.mp4', 'efeitos': cruzados})
        self.assertEqual(resposta.status_code, 422)

    def test_envio_espera_a_edicao_terminar(self):
        ocupada = {'executando': True, 'erro': None, 'id': self.id}
        vezes = [ocupada, ocupada, {**ocupada, 'executando': False}]
        with patch.object(self.rotas.revisao, 'status', side_effect=vezes), patch.object(self.rotas.time, 'sleep') as espera:
            self.assertEqual(self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'}).status_code, 200)
        espera.assert_called()
        self.assertIsNotNone(self.cliente.get('/api/capcut/status').json()['projeto'])
        # A edição que falha não vira projeto, e a trava fica livre.
        antes = len(list(self.projetos.iterdir()))
        vezes = [ocupada, {**ocupada, 'executando': False, 'erro': 'x'}]
        with patch.object(self.rotas.revisao, 'status', side_effect=vezes), patch.object(self.rotas.registro, 'aviso'):
            self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'})
        self.assertEqual(self.cliente.get('/api/capcut/status').json()['erro'], tr('capcut.edicao_falhou', erro='x'))
        self.assertEqual(len(list(self.projetos.iterdir())), antes)
        self.assertTrue(self.rotas.reservar_manutencao())
        self.rotas.liberar_manutencao()

    def test_resumo_sem_base_sem_capcut_e_em_versao_nova(self):
        self.assertFalse(self.resumo('antigo.mp4')['base'])
        (self.capcut.parent / 'Apps' / '9.9.0.1').mkdir(parents=True)
        self.assertTrue(self.resumo()['versao_testada'])
        (self.capcut.parent / 'Apps' / '11.0.0.1').mkdir()
        self.assertFalse(self.resumo()['versao_testada'])
        with patch.object(capcut, 'pasta_projetos', return_value=None):
            self.assertFalse(self.resumo()['capcut'])
            self.assertEqual(self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'}).status_code, 422)
        self.assertEqual(self.cliente.post('/api/capcut/enviar', json={'nome': 'antigo.mp4'}).status_code, 404)

    def test_envia_e_conta_como_foi(self):
        self.assertEqual(self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'}).status_code, 200)
        estado = self.cliente.get('/api/capcut/status').json()
        self.assertEqual((estado['executando'], estado['erro'], estado['nome']), (False, None, 'corte_1.mp4'))
        self.assertTrue((self.projetos / estado['projeto'] / capcut.CONTEUDO).is_file())
        # Outro envio vai à parte, e a janela já diz o nome.
        self.assertEqual(self.resumo()['projeto'], f"{estado['projeto']} (2)")

    def test_falha_tem_frase_clara_e_solta_a_trava(self):
        for falha, chave in ((RuntimeError('x'), 'capcut.falhou'), (OSError(28, 'No space left on device'), 'capcut.sem_espaco')):
            with patch.object(capcut, 'enviar', side_effect=falha), patch.object(self.rotas.registro, 'erro'):
                self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'})
            self.assertEqual(self.cliente.get('/api/capcut/status').json()['erro'], tr(chave))
        self.assertTrue(self.rotas.reservar_manutencao())
        self.addCleanup(self.rotas.liberar_manutencao)
        ocupado = self.cliente.post('/api/capcut/enviar', json={'nome': 'corte_1.mp4'})
        self.assertEqual((ocupado.status_code, ocupado.json()['detail']), (409, tr('capcut.aguarde')))
