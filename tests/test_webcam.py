from unittest import TestCase

from core import webcam

# Quadro desenhado: webcam vertical no canto direito (fração da tela).
CAIXA = (.858, .315, .142, .361)
CONFIG = {'modo_estudio_ativo': True, 'layout_estudio': 'webcam',
          'crop_webcam': {'x': 85.8, 'y': 31.5, 'w': 14.2, 'h': 36.1}}
REACT = {**CONFIG, 'layout_estudio': 'react'}


def rosto(cx, y=.4, w=.056):
    return {'x': cx - w / 2, 'y': y, 'w': w, 'h': w * 1.35, 'cx': cx}


class LocalizarTests(TestCase):
    def test_rosto_dentro_mantem_o_quadro(self):
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.91)]] * 3)[0], 'dentro')

    def test_rosto_um_pouco_fora_e_perto(self):
        onde, achado = webcam.localizar(CAIXA, [[rosto(.83, .5)]] * 3)
        self.assertEqual(onde, 'perto')
        self.assertAlmostEqual(achado['cx'], .83)

    def test_outro_lado_so_com_rosto_parado_nas_tres_amostras(self):
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.07)]] * 3)[0], 'longe')
        # Personagem de jogo: muda de lugar entre as amostras.
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.3)], [rosto(.45)], [rosto(.6)]])[0], None)
        # Some em uma amostra: longe exige as três.
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.07)], [rosto(.07)], []])[0], None)

    def test_tamanho_incompativel_com_a_webcam_nao_conta(self):
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.07, w=.01)]] * 3)[0], None)  # minúsculo
        # Rosto grande na tela: câmera em tela cheia (close), não a webcam do canto.
        self.assertEqual(webcam.localizar(CAIXA, [[rosto(.5, w=.3)]] * 3)[0], 'tela_cheia')


class QuadrosPorCenaTests(TestCase):
    def test_move_so_as_cenas_em_que_a_webcam_saiu_e_mantem_o_tamanho(self):
        cenas = [(0, 10, [[rosto(.91)]] * 3), (10, 20, [[rosto(.07)]] * 3), (20, 30, [[]] * 3)]
        quadros = webcam.quadros_por_cena(CONFIG, cenas)
        self.assertEqual([(q[2], q[4]) for q in quadros], [('webcam', False), ('webcam', True), ('conteudo', False)])
        movido = quadros[1][3]
        self.assertAlmostEqual(movido['w'], 14.2)
        self.assertAlmostEqual(movido['h'], 36.1)
        # O rosto fica na mesma posição relativa que tinha no quadro desenhado.
        self.assertAlmostEqual(movido['x'] + (.91 - .858) * 100, 7, delta=.5)

    def test_cena_curta_nao_pisca(self):
        cenas = [(0, 10, [[rosto(.91)]] * 3), (10, 11, [[rosto(.07)]] * 3), (11, 20, [[rosto(.91)]] * 3)]
        self.assertEqual([(q[2], q[4]) for q in webcam.quadros_por_cena(CONFIG, cenas)], [('webcam', False)])

    def test_fora_do_layout_webcam_nao_analisa(self):
        self.assertIsNone(webcam.segmentos({**CONFIG, 'layout_estudio': 'podcast'}, 'x.mp4', 10, None))
        self.assertIsNone(webcam.segmentos({**CONFIG, 'modo_estudio_ativo': False}, 'x.mp4', 10, None))


class TrocaDeMontagemTests(TestCase):
    def test_tela_cheia_vira_close_e_sem_rosto_vira_so_conteudo(self):
        grande = rosto(.45, y=.2, w=.15)
        cenas = [(0, 10, [[rosto(.91)]] * 3), (10, 20, [[grande, rosto(.8, w=.02)]] * 3), (20, 30, [[]] * 3)]
        quadros = webcam.quadros_por_cena(CONFIG, cenas)
        self.assertEqual([q[2] for q in quadros], ['webcam', 'close', 'conteudo'])
        self.assertAlmostEqual(quadros[1][3]['rosto']['cx'], .45, places=2)
        segmentos = [(0, 10, 'webcam', None), (10, 20, 'close', {'rosto': {'cx': .45}}), (20, 30, 'conteudo', None)]
        from core.composition import compor_video
        filtro, altura = compor_video(CONFIG, 1920, 1080, '', segmentos[:1] and [
            (a, b, p, CONFIG['crop_webcam'] if p == 'webcam' else d) for a, b, p, d in segmentos])
        self.assertIn('concat=n=3', filtro)
        self.assertIn('iw*0.4500', filtro)  # close centrado no rosto

    def test_so_webcam_no_lugar_nao_gera_segmentos(self):
        self.assertTrue(all(q[2] == 'webcam' and not q[4]
                            for q in webcam.quadros_por_cena(CONFIG, [(0, 10, [[rosto(.91)]] * 3)])))


class CorrecoesTests(TestCase):
    def test_dentro_basta_uma_amostra_mesmo_com_o_streamer_se_mexendo(self):
        # Sem rosto numa amostra e cabeça baixa noutra (o rosto desce 7% da tela): continua webcam.
        amostras = [[], [rosto(.895, y=.46)], [rosto(.897, y=.387)]]
        self.assertEqual(webcam.localizar(CAIXA, amostras)[0], 'dentro')

    def test_trocas_tambem_na_regiao_da_webcam(self):
        from unittest.mock import patch
        from core import planos
        chamadas = []

        def trocas(video, executar, regiao=None):
            chamadas.append(regiao)
            return [50.0] if regiao else [20.0]
        with patch.object(planos, 'trocas', side_effect=trocas), \
                patch.object(planos, 'quadro', return_value=None):
            cenas = planos.amostrar('v.mp4', 60, None, 1920, 1080, regiao=CAIXA)
        self.assertEqual([(a, b) for a, b, _ in cenas], [(0.0, 20.0), (20.0, 50.0), (50.0, 60)])
        self.assertEqual(chamadas, [None, CAIXA])


class RostoDoConteudoTests(TestCase):
    """Layout React: o recorte do conteúdo vai para o rosto das pessoas do vídeo."""

    def test_webcam_mais_conteudo_ignora_o_rosto_do_conteudo(self):
        # Mesmo com um rosto parado no conteúdo (num jogo, um retrato fixo da interface), a Webcam +
        # Conteúdo fica na posição escolhida: só o React segue rostos no conteúdo.
        cenas = [(0, 10, [[rosto(.91), rosto(.28, w=.15)]] * 3), (10, 20, [[rosto(.35, w=.07)], [rosto(.35, w=.07)], []])]
        quadros = webcam.quadros_por_cena(CONFIG, cenas)
        self.assertNotIn('foco_conteudo', quadros[0][3])
        self.assertEqual((quadros[1][2], quadros[1][3]), ('conteudo', None))
        from unittest.mock import patch
        from core import planos
        with patch.object(planos, 'amostrar', return_value=cenas[:1]):
            self.assertIsNone(webcam.segmentos(CONFIG, 'v.mp4', 10, None))

    def test_react_centraliza_o_conteudo_no_convidado(self):
        # Streamer na webcam (dentro do quadro) e um convidado parado à esquerda do conteúdo.
        cenas = [(0, 10, [[rosto(.91), rosto(.28, w=.15)]] * 3)]
        (inicio, fim, perfil, dados, movida), = webcam.quadros_por_cena(REACT, cenas)
        self.assertEqual((perfil, movida), ('webcam', False))
        self.assertAlmostEqual(dados['foco_conteudo'], .28)
        from core.composition import compor_video
        filtro, _ = compor_video(CONFIG, 1920, 1080, '', [(inicio, fim, perfil, dados)])
        self.assertIn('iw*0.2800-ow/2', filtro)
        # O mesmo vídeo sem esse rosto segue na posição escolhida.
        sem, = webcam.quadros_por_cena(REACT, [(0, 10, [[rosto(.91)]] * 3)])
        self.assertNotIn('foco_conteudo', sem[3])

    def test_personagem_que_se_move_ou_rosto_minusculo_nao_contam(self):
        andando = [(0, 10, [[rosto(.91), rosto(.2, w=.06)], [rosto(.91), rosto(.4, w=.06)], [rosto(.91), rosto(.6, w=.06)]])]
        self.assertNotIn('foco_conteudo', webcam.quadros_por_cena(REACT, andando)[0][3])
        minusculo = [(0, 10, [[rosto(.91), rosto(.3, w=.02)]] * 3)]
        self.assertNotIn('foco_conteudo', webcam.quadros_por_cena(REACT, minusculo)[0][3])

    def test_basta_aparecer_parado_em_duas_amostras_e_vale_o_maior(self):
        cenas = [(0, 10, [[rosto(.91), rosto(.3, w=.05), rosto(.6, w=.09)],
                          [rosto(.91), rosto(.3, w=.05), rosto(.61, w=.09)], [rosto(.91)]])]
        self.assertAlmostEqual(webcam.quadros_por_cena(REACT, cenas)[0][3]['foco_conteudo'], .6)

    def test_so_conteudo_tambem_vai_para_o_rosto(self):
        # Sem a webcam na cena (streamer de lado), o corte vertical inteiro vai para o rosto do conteúdo.
        # Em duas das três amostras: não basta para ser a webcam que mudou de lugar (exige as três).
        cenas = [(0, 10, [[rosto(.35, w=.07)], [rosto(.35, w=.07)], []])]
        (_, _, perfil, dados, _), = webcam.quadros_por_cena(REACT, cenas)
        self.assertEqual(perfil, 'conteudo')
        self.assertAlmostEqual(dados['rosto']['cx'], .36)  # passo de 2% da tela
        from core.composition import compor_video
        filtro, _ = compor_video(CONFIG, 1920, 1080, '', [(0, 10, perfil, dados)])
        self.assertIn('iw*0.3600', filtro)

    def test_rosto_no_conteudo_basta_para_gerar_segmentos(self):
        from unittest.mock import patch
        from core import planos
        with patch.object(planos, 'amostrar', return_value=[(0, 10, [[rosto(.91), rosto(.28, w=.15)]] * 3)]):
            segmentos = webcam.segmentos(REACT, 'v.mp4', 10, None)
        self.assertEqual(segmentos[0][2], 'webcam')
        self.assertAlmostEqual(segmentos[0][3]['foco_conteudo'], .28)


class SugestaoDoQuadroTests(TestCase):
    """A webcam da live é um overlay fixo: o streamer que se inclina não arrasta o quadro para a borda."""

    def test_rosto_perto_desliza_o_minimo_sem_recentralizar(self):
        # Quadro no canto superior direito; o rosto sai um pouco pela esquerda dele.
        config = {'modo_estudio_ativo': True, 'crop_webcam': {'x': 75.0, 'y': 1.0, 'w': 20.0, 'h': 30.0}}
        caixa = (.75, .01, .20, .30)
        dentro = rosto(.85, y=.08, w=.06)
        fora = rosto(.74, y=.08, w=.06)
        cenas = [(0, 10, [[dentro]] * 3), (10, 20, [[fora]] * 3)]
        movida = next(q[3] for q in webcam.quadros_por_cena(config, cenas) if q[4])
        # Desliza só até conter o rosto (borda esquerda logo antes dele), sem colar na borda da tela.
        self.assertAlmostEqual(movida['x'], (fora['x'] - webcam.FOLGA_ROSTO * caixa[2]) * 100, places=3)
        self.assertAlmostEqual(movida['y'], 1.0, places=3)
        self.assertLess(movida['x'] + movida['w'], 100)

    def test_webcam_que_mudou_de_lugar_continua_recentralizando(self):
        cenas = [(0, 10, [[rosto(.91)]] * 3), (10, 20, [[rosto(.07)]] * 3)]
        movida = next(q[3] for q in webcam.quadros_por_cena(CONFIG, cenas) if q[4])
        self.assertAlmostEqual(movida['x'] + (.91 - .858) * 100, 7, delta=.5)
