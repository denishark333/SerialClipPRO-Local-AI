"""Editor: Seta, Círculo, Título temporário e To Be Continued (desenhos no arquivo da legenda e o fim congelado)."""
import re
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from core import efeitos, sobreposicoes
from core.subtitles import _tempo, linha_titulo

OPCOES = dict(fonte_legenda='bangers', estilo_titulo='adesivo', cor_titulo='amarelo', tamanho_titulo=100, altura_titulo=22)


def desenhos(lista, inicio=10, fim=20):
    lista = efeitos.validar(lista, inicio, fim)
    return efeitos.desenhos_ass(lista, efeitos.pedacos(lista, inicio, fim), _tempo, OPCOES, linha_titulo, 'Schoolbell')


class SetaECirculoTests(TestCase):
    def test_ponto_e_tamanho_conferidos(self):
        self.assertEqual(efeitos.validar([{'tipo': 'seta', 'inicio': 11, 'fim': 13, 'x': 30, 'y': 70}], 10, 20),
                         [{'tipo': 'seta', 'inicio': 11.0, 'fim': 13.0, 'x': 30.0, 'y': 70.0}])
        self.assertEqual(efeitos.validar([{'tipo': 'circulo', 'inicio': 11, 'fim': 13}], 10, 20)[0]['tamanho'], 'medio')
        for errado in ({'x': 120}, {'y': -1}, {'x': 'meio'}):
            with self.assertRaises(ValueError):
                efeitos.validar([{'tipo': 'seta', 'inicio': 11, 'fim': 13, **errado}], 10, 20)
        with self.assertRaises(ValueError):
            efeitos.validar([{'tipo': 'circulo', 'inicio': 11, 'fim': 13, 'tamanho': 'enorme'}], 10, 20)

    def test_seta_em_fatias_no_tempo_do_corte_e_igual_a_cada_render(self):
        linhas = desenhos([{'tipo': 'seta', 'inicio': 12, 'fim': 13, 'x': 50, 'y': 50}])
        self.assertEqual(linhas, desenhos([{'tipo': 'seta', 'inicio': 12, 'fim': 13, 'x': 50, 'y': 50}]))
        eventos = linhas.splitlines()
        self.assertEqual(len(eventos), 30)
        self.assertTrue(eventos[0].startswith('Dialogue: 4,0:00:02.00,'))
        self.assertIn('0:00:03.00', eventos[-1])
        self.assertIn('\\1c&H1A1AFF&', eventos[0])
        self.assertIn('\\p1}m ', eventos[0])

    def test_seta_aponta_para_o_alvo(self):
        alvo = (300, 1400)
        pontos = sobreposicoes._forma_da_seta(alvo, sobreposicoes._direcao_da_seta(alvo), 40)
        ponta, cauda = pontos[0], ((pontos[3][0] + pontos[4][0]) / 2, (pontos[3][1] + pontos[4][1]) / 2)
        distancia = lambda p: ((p[0] - alvo[0]) ** 2 + (p[1] - alvo[1]) ** 2) ** .5  # noqa: E731
        self.assertAlmostEqual(distancia(ponta), 40, places=3)
        self.assertGreater(distancia(cauda), distancia(ponta))
        # Vem do lado do meio da tela: a cauda fica mais perto do centro que a ponta.
        centro = lambda p: ((p[0] - 540) ** 2 + (p[1] - 960) ** 2) ** .5  # noqa: E731
        self.assertLess(centro(cauda), centro(ponta))

    def test_circulo_desenhado_aos_poucos_e_depois_parado(self):
        eventos = desenhos([{'tipo': 'circulo', 'inicio': 12, 'fim': 14, 'x': 50, 'y': 50}]).splitlines()
        self.assertEqual(len(eventos), 16)
        tamanhos = [len(linha) for linha in eventos[:15]]
        self.assertEqual(tamanhos, sorted(tamanhos))
        self.assertIn('0:00:02.50,0:00:04.00', eventos[-1])

    def test_circulo_imperfeito_nao_fecha(self):
        caminho = sobreposicoes._caminho_do_circulo((540, 960), 300)
        (x0, y0), (x1, y1) = caminho[0], caminho[-1]
        self.assertGreater(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5, 15)


class TituloTemporarioTests(TestCase):
    def texto(self, entrada, texto='QUE ISSO'):
        return desenhos([{'tipo': 'texto', 'inicio': 12, 'fim': 15, 'texto': texto, 'entrada': entrada}])

    def test_texto_conferido_e_limpo(self):
        item = efeitos.validar([{'tipo': 'texto', 'inicio': 11, 'fim': 13, 'texto': '  Oi {\\b1}  '}], 10, 20)[0]
        self.assertEqual(item['entrada'], 'instantanea')
        self.assertNotIn('{', item['texto'])
        for errado in ({'texto': '   '}, {'texto': 'oi', 'entrada': 'voando'}, {}):
            with self.assertRaises(ValueError):
                efeitos.validar([{'tipo': 'texto', 'inicio': 11, 'fim': 13, **errado}], 10, 20)

    def test_instantanea_usa_o_estilo_do_titulo_so_no_trecho(self):
        eventos = self.texto('instantanea').splitlines()
        self.assertEqual(len(eventos), 2)
        for linha in eventos:
            self.assertIn('0:00:02.00,0:00:05.00', linha)
        self.assertIn('\\fnBangers', eventos[-1])
        self.assertTrue(eventos[-1].endswith('QUE ISSO'))

    def test_descendo_move_de_cima_com_fade(self):
        for linha in self.texto('descendo').splitlines():
            self.assertIn('\\move(', linha)
            self.assertIn('\\fad(350,150)', linha)
            self.assertNotIn('\\pos(', linha)

    def test_digitando_mostra_letra_por_letra(self):
        base, texto = self.texto('digitando').splitlines()
        self.assertEqual(texto.count('\\t('), len('QUE ISSO'))
        # Oito letras em 1,2 s: uma a cada 150 ms, a última em 1050 ms.
        self.assertIn('\\t(1050,1051,', texto)
        self.assertIn('\\t(1050,1051,\\1a&H00&\\3a&H00&\\4a&H70&)', base)  # a sombra do adesivo volta como era

    def test_digitando_segue_de_uma_linha_para_a_outra(self):
        eventos = desenhos([{'tipo': 'texto', 'inicio': 12, 'fim': 15, 'entrada': 'digitando',
                             'texto': 'O chefe caiu de novo no mesmo buraco da ponte velha'}]).splitlines()
        import re
        primeiros = [int(re.search(r'\\t\((\d+),', linha).group(1)) for linha in eventos if '\\t(' in linha]
        # Cada linha (as duas camadas do adesivo juntas) começa depois da anterior, nunca todas no zero.
        self.assertEqual(sorted(set(primeiros)), sorted(set(primeiros), key=primeiros.index))
        self.assertEqual(len(set(primeiros)), 3)
        self.assertEqual(primeiros[0], 0)

    def test_glitch_tem_fatias_com_copias_coloridas_e_depois_fica_parado(self):
        eventos = self.texto('glitch').splitlines()
        # As cópias saem da cor delas: a cor do título (e as trocas no meio da frase) não passam por cima.
        copias = [linha for linha in eventos if '&H3030FF&' in linha or '&HFFFF30&' in linha]
        self.assertTrue(copias)
        for linha in copias:
            texto = linha.split(',,0,0,0,,', 1)[1]
            self.assertEqual(len(re.findall(r'\\1c', texto)), 1)
        # O título se parte em três faixas recortadas que escorregam para lados diferentes.
        self.assertTrue(any('\\clip(0,' in linha for linha in eventos))
        primeiras = [linha for linha in eventos if linha.split(',')[1] == '0:00:02.00' and '\\clip' in linha]
        self.assertGreater(len({re.search(r'\\pos\(([\d.]+)', linha).group(1) for linha in primeiras}), 1)
        # Depois da entrada, o título fica parado até o fim do bloco.
        self.assertTrue(eventos[-1].split(',')[1] == '0:00:02.75' and '0:00:05.00' in eventos[-1])


class TituloDoCorteComTemporarioTests(TestCase):
    """Os dois ficam na mesma altura: enquanto o temporário aparece, o título do corte sai."""

    def trechos(self, *temporarios, inicio=10, fim=20, extras=()):
        lista = efeitos.validar([*extras, *({'tipo': 'texto', 'inicio': a, 'fim': b, 'texto': 'oi'} for a, b in temporarios)], inicio, fim)
        partes = efeitos.pedacos(lista, inicio, fim)
        return [tuple(round(t, 3) for t in trecho) for trecho in efeitos.trechos_do_titulo(lista, partes, efeitos.duracao_final(partes))]

    def test_sai_so_enquanto_o_temporario_aparece(self):
        self.assertEqual(self.trechos(), [(0, 10)])
        self.assertEqual(self.trechos((12, 15)), [(0, 2), (5, 10)])
        self.assertEqual(self.trechos((12, 15), (14, 17)), [(0, 2), (7, 10)])
        self.assertEqual(self.trechos((10, 20)), [])

    def test_nao_pisca_entre_dois_temporarios_quase_colados(self):
        self.assertEqual(self.trechos((10.1, 12), (12.2, 15)), [(5, 10)])

    def test_segue_o_tempo_do_corte_final(self):
        # Com 1 s removido antes, tudo o que vem depois anda para trás.
        self.assertEqual(self.trechos((14, 16), extras=[{'tipo': 'remover', 'inicio': 11, 'fim': 12}]), [(0, 3), (5, 9)])

    def test_as_linhas_do_titulo_so_mudam_de_tempo(self):
        for estilo in ('simples', 'adesivo', 'caixa', 'faixa', 'tarja'):
            with self.subTest(estilo=estilo):
                linhas = linha_titulo('O chefe caiu', 10, {**OPCOES, 'estilo_titulo': estilo, 'mostrar_titulo': True})
                self.assertEqual(sobreposicoes.titulo_nos_trechos(linhas, [(0, 10)], _tempo), linhas)
                partido = sobreposicoes.titulo_nos_trechos(linhas, [(0, 2), (5, 10)], _tempo).splitlines()
                self.assertEqual(len(partido), 2 * len(linhas.splitlines()))
                self.assertEqual({tuple(linha.split(',')[1:3]) for linha in partido},
                                 {('0:00:00.00', '0:00:02.00'), ('0:00:05.00', '0:00:10.00')})


class ToBeContinuedTests(TestCase):
    def continua(self, **extra):
        return {'tipo': 'continua', 'inicio': 15, 'fim': 15, 'segundos': 3, **extra}

    def test_o_corte_termina_na_imagem_congelada(self):
        lista = efeitos.validar([self.continua(), {'tipo': 'congelar', 'inicio': 12, 'fim': 12, 'segundos': 1}], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        self.assertEqual(partes[-1].papel, 'congelado')
        self.assertEqual(partes[-1].a, 15)
        self.assertAlmostEqual(efeitos.duracao_final(partes), 5 + 1 + 3)
        self.assertEqual(efeitos.janela_continua(lista, partes), (6.0, 9.0))

    def test_segundos_e_audio_conferidos(self):
        with self.assertRaises(ValueError):
            efeitos.validar([self.continua(segundos=1)], 10, 20)
        for errado in ({'audio': '../segredo.mp3'}, {'audio': 'abcdef0123456789.exe'}, {'audio': 'abcdef0123456789.mp3', 'apice': -1}):
            with self.assertRaises(ValueError):
                efeitos.validar([self.continua(**errado)], 10, 20)
        item = efeitos.validar([self.continua(audio='abcdef0123456789.mp3', nome_audio='  minha   musica.mp3', apice=12.5)], 10, 20)[0]
        self.assertEqual((item['audio'], item['nome_audio'], item['apice']), ('abcdef0123456789.mp3', 'minha musica.mp3', 12.5))

    def test_sepia_e_seta_no_congelamento(self):
        lista = efeitos.validar([self.continua()], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        clima = efeitos.filtro_clima(lista, partes)
        self.assertIn('colorchannelmixer=.393', clima)
        self.assertIn("between(t,5.000,9.000)", clima)
        self.assertLess(clima.index('format=yuv420p'), clima.index(',eq='))
        linhas = desenhos([self.continua()]).splitlines()
        self.assertEqual(len(linhas), 2)
        self.assertIn('\\move(', linhas[0])
        self.assertTrue(linhas[1].endswith('To Be Continued'))
        self.assertIn('\\fnSchoolbell', linhas[1])


class AudioDoContinuaTests(TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        patcher = patch.object(efeitos, 'pasta_audios', return_value=Path(self.pasta.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def sondar(self, duracao='12.5'):
        return lambda comando: subprocess.CompletedProcess(comando, 0, f'audio\n{duracao}\n', '')

    def test_guarda_com_nome_proprio_e_mostra_a_duracao(self):
        with patch.object(efeitos, 'virada_da_musica', return_value=9.851):
            resultado = efeitos.guardar_audio('Minha  música.MP3', b'abc', self.sondar())
        self.assertEqual(resultado['virada'], 9.85)
        self.assertRegex(resultado['id'], efeitos.AUDIO_VALIDO)
        self.assertEqual((resultado['nome'], resultado['duracao']), ('Minha música.MP3', 12.5))
        self.assertTrue((Path(self.pasta.name) / resultado['id']).is_file())
        self.assertEqual(efeitos.guardar_audio('outra.mp3', b'abc', self.sondar())['id'], resultado['id'])

    def test_recusa_tipo_tamanho_e_arquivo_sem_audio(self):
        with self.assertRaises(ValueError):
            efeitos.guardar_audio('video.exe', b'abc', self.sondar())
        with self.assertRaises(ValueError):
            efeitos.guardar_audio('vazio.mp3', b'', self.sondar())
        with self.assertRaises(ValueError):
            efeitos.guardar_audio('falso.mp3', b'xyz', lambda c: subprocess.CompletedProcess(c, 1, '', 'erro'))
        self.assertEqual(list(Path(self.pasta.name).iterdir()), [])

    def test_mistura_com_o_apice_no_congelamento(self):
        (Path(self.pasta.name) / 'abcdef0123456789.mp3').write_bytes(b'x')
        lista = efeitos.validar([{'tipo': 'continua', 'inicio': 15, 'fim': 15, 'segundos': 3,
                                  'audio': 'abcdef0123456789.mp3', 'apice': 8}], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        comandos = []

        def executar(comando, **_):
            comandos.append(comando)
            saida = 'audio\n20\n' if comando[0] == 'ffprobe' else ''
            return subprocess.CompletedProcess(comando, 0, saida, '')
        self.assertTrue(efeitos.misturar_musica('sel.mp4', 'saida.mp4', lista, partes, executar))
        filtro = comandos[-1][comandos[-1].index('-filter_complex') + 1]
        # Congela em 5 s do corte, a seta termina de entrar 0,14 s depois e o ápice está em 8 s da música: a
        # música começa 2,86 s antes do corte.
        self.assertIn('atrim=start=2.860', filtro)
        self.assertNotIn('adelay', filtro)
        self.assertIn('amix=inputs=2:duration=first', filtro)
        self.assertIn('-c:v', comandos[-1])

    def test_virada_e_o_ultimo_degrau_do_grave(self):
        # Introdução quieta, um dedilhado que sobe e cai, e a banda entrando em 6 s e ficando.
        volumes = [-60.0] * 40 + [-30.0] * 10 + [-50.0] * 70 + [-20.0] * 80
        self.assertAlmostEqual(efeitos.virada_da_musica(None, volumes), 6.0)
        # O último degrau vence o maior: a virada é quando a parte cheia começa.
        volumes = [-60.0] * 40 + [-30.0] * 60 + [-22.0] * 80
        self.assertAlmostEqual(efeitos.virada_da_musica(None, volumes), 5.0)
        self.assertIsNone(efeitos.virada_da_musica(None, [-20.0] * 200))
        self.assertIsNone(efeitos.virada_da_musica(None, [-20.0] * 10))

    def test_sem_apice_usa_a_virada(self):
        (Path(self.pasta.name) / 'abcdef0123456789.mp3').write_bytes(b'x')
        lista = efeitos.validar([{'tipo': 'continua', 'inicio': 15, 'fim': 15, 'segundos': 3, 'audio': 'abcdef0123456789.mp3'}], 10, 20)
        comandos = []

        def executar(comando, **_):
            comandos.append(comando)
            return subprocess.CompletedProcess(comando, 0, 'audio\n20\n' if comando[0] == 'ffprobe' else '', '')
        with patch.object(efeitos, 'virada_da_musica', return_value=9.85):
            efeitos.misturar_musica('sel.mp4', 'saida.mp4', lista, efeitos.pedacos(lista, 10, 20), executar)
        self.assertIn('atrim=start=4.710', comandos[-1][comandos[-1].index('-filter_complex') + 1])

    def test_sem_audio_nao_mistura(self):
        lista = efeitos.validar([{'tipo': 'continua', 'inicio': 15, 'fim': 15, 'segundos': 3}], 10, 20)
        self.assertFalse(efeitos.misturar_musica('a', 'b', lista, efeitos.pedacos(lista, 10, 20), lambda *a, **k: None))
