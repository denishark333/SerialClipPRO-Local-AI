from itertools import pairwise
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from core import subtitles
from core.config import BASE_DIR


def frase(texto, inicio=0.0, passo=0.5):
    return [dict(start=inicio + i * passo, end=inicio + i * passo + 0.4, word=w) for i, w in enumerate(texto.split())]


def dialogos(eventos):
    return [(round(a, 2), round(b, 2), t) for a, b, t in eventos]


class EstiloTests(TestCase):
    def test_destaque_aumenta_a_palavra_falada_sem_buracos_na_frase(self):
        eventos = subtitles.eventos(frase('Mano eu vou morrer'), 'destaque')
        self.assertEqual([t for _, _, t in eventos], [
            r'{\fscx122\fscy122}Mano{\fscx100\fscy100} eu vou morrer',
            r'Mano {\fscx122\fscy122}eu{\fscx100\fscy100} vou morrer',
            r'Mano eu {\fscx122\fscy122}vou{\fscx100\fscy100} morrer',
            r'Mano eu vou {\fscx122\fscy122}morrer{\fscx100\fscy100}'])
        # A frase fica na tela do começo ao fim, cada palavra até a próxima começar.
        self.assertEqual([(a, b) for a, b, _ in dialogos(eventos)], [(0, .5), (.5, 1), (1, 1.5), (1.5, 1.9)])

    def test_classico_mostra_a_frase_inteira_de_uma_vez(self):
        self.assertEqual(dialogos(subtitles.eventos(frase('Mano eu vou morrer'), 'classico')),
                         [(0, 1.9, 'Mano eu vou morrer')])

    def test_fala_com_chaves_nao_vira_comando(self):
        texto = subtitles.eventos(frase(r'olha {isso} aqui\N'), 'classico')[0][2]
        self.assertEqual(texto, 'olha (isso) aqui/N')

    def test_estilo_desconhecido_usa_o_padrao(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'x.ass'
            subtitles.escrever_ass(arquivo, [frase('a b')], 'inexistente')
            self.assertIn('fscx122', arquivo.read_text(encoding='utf-8'))


class PalavraPartidaTests(TestCase):
    def juntas(self, *pedacos, pausa=0.0):
        soltas = [{'word': p, 'start': n * (.3 + pausa), 'end': n * (.3 + pausa) + .3} for n, p in enumerate(pedacos)]
        return subtitles.juntar_partidas(soltas)

    def test_a_palavra_com_hifen_e_o_numero_voltam_inteiros(self):
        for pedacos, certo in ((('Bem', '-vindos', 'ao', 'canal'), ['Bem-vindos', 'ao', 'canal']), (('sexta', '-feira.'), ['sexta-feira.']), (('pay', '-and', '-spray.'), ['pay-and-spray.']),
                               (('são', '6', '.000,'), ['são', '6.000,']), (('11', ',30'), ['11,30']), (('caiu', '40', '%'), ['caiu', '40%']), (('y', "'all."), ["y'all."])):
            self.assertEqual([p['word'] for p in self.juntas(*pedacos)], certo)
        inteira, = self.juntas('Bem', '-vindos')
        self.assertEqual((inteira['start'], inteira['end']), (0.0, .6))

    def test_o_que_nao_e_um_pedaco_fica_separado(self):
        for pedacos in (('Tudo', 'bem?', '-Tudo.'), ('gente...', '...dos'), ('go', "'cause"), ('a', '-', 'b'), ('casa', '.5')):
            self.assertEqual([p['word'] for p in self.juntas(*pedacos)], list(pedacos))
        self.assertEqual(len(self.juntas('Bem', '-vindos', pausa=.5)), 2)


class RevisaoTests(TestCase):
    def test_frase_igual_mantem_os_tempos_reais(self):
        grupo = subtitles.grupos_para_revisao(frase('Mano eu vou morrer.'))[0]
        enviado = {k: grupo[k] for k in ('start', 'end', 'text')}
        self.assertEqual(subtitles.palavras_da_frase(enviado, [grupo]), grupo['palavras'])

    def test_frase_editada_tem_tempos_estimados_pelo_tamanho(self):
        grupo = subtitles.grupos_para_revisao(frase('Mano eu vou morrer.'))[0]
        editado = {'start': 0.0, 'end': 2.0, 'text': 'Mano, eu vou morrer!'}
        palavras = subtitles.palavras_da_frase(editado, [grupo])
        self.assertEqual([p['word'] for p in palavras], ['Mano,', 'eu', 'vou', 'morrer!'])
        self.assertEqual((palavras[0]['start'], palavras[-1]['end']), (0.0, 2.0))
        # Palavras maiores ocupam mais tempo; não há sobreposição.
        self.assertGreater(palavras[3]['end'] - palavras[3]['start'], palavras[1]['end'] - palavras[1]['start'])
        self.assertTrue(all(a['end'] <= b['start'] + 1e-9 for a, b in pairwise(palavras)))

    def test_base_antiga_sem_palavras_e_estimada(self):
        antigo = {'start': 1.0, 'end': 2.0, 'text': 'Ué.'}
        self.assertEqual(subtitles.palavras_da_frase(dict(antigo), [antigo]),
                         [{'start': 1.0, 'end': 2.0, 'word': 'Ué.'}])


class FonteTests(TestCase):
    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_paleta_completa_renderiza_a_cor_escolhida(self):
        import numpy as np
        from core.branding import MarcaConfig
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'cor.ass'
            subtitles.escrever_legenda(arquivo, [dict(start=0, end=1, word='COR')], 'classico')
            for nome, rgb in subtitles.CORES.items():
                with self.subTest(cor=nome):
                    opcoes = MarcaConfig(cor_legenda=nome).model_dump()
                    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                        'color=size=384x288:duration=1:rate=1:color=black',
                        '-vf', subtitles.filtro_legenda(arquivo, opcoes).lstrip(','),
                        '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                        capture_output=True, timeout=30)
                    self.assertEqual(resultado.returncode, 0, resultado.stderr)
                    pixels = np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(-1, 3).astype(int)
                    esperado = np.array([int(rgb[i:i+2], 16) for i in (0, 2, 4)])
                    self.assertTrue(np.any(np.max(np.abs(pixels - esperado), axis=1) < 15), nome)

    def test_divisao_webcam_acompanha_cenas_e_preserva_podcast(self):
        from core.composition import posicao_da_legenda
        config = dict(modo_estudio_ativo=True, crop_webcam=dict(w=30))
        segmentos = [(0, 1, 'webcam', {}), (1, 2, 'close', {}), (2, 3, 'conteudo', {})]
        posicao = posicao_da_legenda(config, segmentos, 'divisao')
        self.assertAlmostEqual(posicao(.5), 608 / 1920)
        self.assertIs(posicao(1.5), False)
        self.assertIs(posicao(2.5), False)
        self.assertIs(posicao_da_legenda(config), False)
        self.assertIs(posicao_da_legenda({}, posicao='divisao'), False)
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'divisao.ass'
            subtitles.escrever_ass(arquivo, [[dict(start=t, end=t+.4, word='AÇÃO')] for t in (0, 1, 2)],
                                   centro=posicao)
            eventos = [l for l in arquivo.read_text(encoding='utf-8').splitlines() if l.startswith('Dialogue:')]
        self.assertIn('\\pos(192,91.200)', eventos[0])
        self.assertNotIn('\\pos', eventos[1])
        self.assertNotIn('\\pos', eventos[2])
        podcast = dict(modo_estudio_ativo=True, layout_estudio='podcast')
        self.assertTrue(posicao_da_legenda(podcast, [(0, 1, 'dividido')], 'divisao'))
        self.assertFalse(posicao_da_legenda(podcast, [(0, 1, 'centralizado')], 'divisao'))
        self.assertFalse(posicao_da_legenda(podcast, [(0, 1, 'dividido')], 'embaixo'))
        for layout in ({}, config, podcast):
            self.assertEqual(posicao_da_legenda(layout, posicao='topo'), 'topo')

    def test_margem_lateral_acompanha_o_tamanho_so_abaixo_de_100(self):
        self.assertEqual(subtitles.margem_lateral(1.0), 10)
        self.assertEqual(subtitles.margem_lateral(1.3), 10)
        self.assertEqual(subtitles.margem_lateral(.5), 101)
        self.assertIn('MarginL=101,MarginR=101', subtitles.filtro_legenda('x.ass', dict(tamanho_legenda=50)))
        self.assertNotIn('MarginL', subtitles.filtro_legenda('x.ass', dict(tamanho_legenda=100)))

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_legenda_menor_encolhe_por_inteiro_e_continua_centralizada(self):
        import numpy as np
        frase = [dict(start=0, end=1, word=w) for w in 'Mano eu vou morrer de rir com essa jogada absurda'.split()]

        def caixa(tamanho, centro):
            with tempfile.TemporaryDirectory() as pasta:
                legenda = Path(pasta) / 'legenda.ass'
                subtitles.escrever_ass(legenda, [frase], 'classico', centro=centro)
                filtro = subtitles.filtro_legenda(legenda, dict(tamanho_legenda=tamanho)).lstrip(',')
                resultado = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    'color=size=1080x1920:duration=1:rate=1:color=black', '-vf', filtro,
                    '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=60)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
            imagem = np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(1920, 1080, 3).astype(int)
            ys, xs = np.nonzero((imagem[..., 0] > 200) & (imagem[..., 1] > 200) & (imagem[..., 2] < 80))
            return xs.min(), xs.max(), ys.max() - ys.min()

        # Embaixo (estilo) e na altura arrastada (\pos): a 50%, metade da largura e da altura.
        for centro in (False, .6):
            with self.subTest(centro=centro):
                x0, x1, altura = caixa(100, centro)
                y0, y1, altura_menor = caixa(50, centro)
                self.assertAlmostEqual((y1 - y0) / (x1 - x0), .5, delta=.04)
                self.assertAlmostEqual(altura_menor / altura, .5, delta=.06)
                self.assertLess(abs((y0 + y1) / 2 - 540), 12)  # continua no meio

    def test_titulo_so_sai_ligado_e_com_texto_numa_linha_sem_comandos(self):
        ligado = dict(mostrar_titulo=True, cor_titulo='amarelo', tamanho_titulo=110, altura_titulo=25)
        self.assertEqual(subtitles.linha_titulo('Oi', 10, {**ligado, 'mostrar_titulo': False}), '')
        self.assertEqual(subtitles.linha_titulo('   ', 10, ligado), '')
        self.assertEqual(subtitles.linha_titulo(None, 10, ligado), '')
        linha = subtitles.linha_titulo('O {boss}\\caiu', 12.5, ligado)
        self.assertEqual(linha, 'Dialogue: 1,0:00:00.00,0:00:12.50,Default,,0,0,0,,'
                                '{\\an5\\pos(192,72.000)\\fs26.4\\1c&H00FFFF&}O (boss)/caiu\n')
        # Longo demais: corta na última palavra inteira; sem espaços, corta no limite.
        longo = subtitles.texto_titulo('palavra ' * 20)
        self.assertLessEqual(len(longo), subtitles.LIMITE_TITULO)
        self.assertEqual(longo, ' '.join(['palavra'] * 8))
        self.assertEqual(len(subtitles.texto_titulo('x' * 100)), subtitles.LIMITE_TITULO)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_titulo_aparece_na_altura_escolhida_mesmo_sem_legenda(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as pasta:
            legenda = Path(pasta) / 'legenda.ass'
            opcoes = dict(mostrar_titulo=True, cor_titulo='branco', altura_titulo=20)
            subtitles.escrever_ass(legenda, [], titulo=subtitles.linha_titulo('Título do corte', 1, opcoes))
            filtro = subtitles.filtro_legenda(legenda, opcoes).lstrip(',')
            resultado = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                'color=size=1080x1920:duration=1:rate=1:color=black', '-vf', filtro,
                '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=60)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
        imagem = np.frombuffer(resultado.stdout, dtype=np.uint8).reshape(1920, 1080, 3).astype(int)
        ys, xs = np.nonzero(imagem.min(axis=2) > 200)
        self.assertGreater(len(ys), 500)
        self.assertLess(abs((ys.min() + ys.max()) / 2 - 384), 20)  # Centro a 20% de 1920.
        self.assertLess(abs((xs.min() + xs.max()) / 2 - 540), 20)

    def test_altura_arrastada_vale_em_qualquer_montagem(self):
        from core.composition import posicao_da_legenda
        webcam = dict(modo_estudio_ativo=True, crop_webcam=dict(w=30))
        podcast = dict(modo_estudio_ativo=True, layout_estudio='podcast')
        segmentos = [(0, 1, 'dividido', {}), (1, 2, 'centralizado', {})]
        for layout, planos in (({}, None), (webcam, None), (podcast, segmentos)):
            with self.subTest(layout=layout):
                self.assertAlmostEqual(posicao_da_legenda(layout, planos, 'manual', 70), .7)
        # Fora da faixa segura do quadro (valor antigo ou editado à mão): fica no limite.
        self.assertAlmostEqual(posicao_da_legenda({}, posicao='manual', altura=2), .05)
        self.assertAlmostEqual(posicao_da_legenda({}, posicao='manual', altura=99), .95)
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'manual.ass'
            subtitles.escrever_ass(arquivo, [[dict(start=0, end=.4, word='AÇÃO')]],
                                   centro=posicao_da_legenda({}, posicao='manual', altura=62.5))
            eventos = [l for l in arquivo.read_text(encoding='utf-8').splitlines() if l.startswith('Dialogue:')]
        self.assertIn(',{\\an5\\pos(192,180.000)}', eventos[0])

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_fontes_e_estilos_renderizam_com_acentos_sem_fallback(self):
        for fonte, postscript in [('bangers', 'Bangers-Regular'), ('anton', 'Anton-Regular'), ('oswald', 'Oswald-SemiBold'),
                                 ('spacegrotesk', 'SpaceGrotesk-Bold'), ('orbitron', 'Orbitron-SemiBold'),
                                 ('audiowide', 'Audiowide-Regular'), ('freckleface', 'FreckleFace-Regular'),
                                 ('permanentmarker', 'PermanentMarker-Regular'), ('schoolbell', 'Schoolbell-Regular'),
                                 ('sora', 'Sora-Bold'), ('eduqldhand', 'EduQLDHand-Bold')]:
            for estilo in subtitles.ESTILOS:
                with self.subTest(fonte=fonte, estilo=estilo), tempfile.TemporaryDirectory() as pasta:
                    arquivo = Path(pasta) / 'nova.ass'
                    subtitles.escrever_legenda(arquivo, [dict(start=0, end=1, word='AÇÃO, você!')], estilo)
                    filtro = subtitles.filtro_legenda(arquivo, dict(fonte_legenda=fonte, cor_legenda='rosa', tamanho_legenda=120))
                    resultado = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'lavfi', '-i',
                        'color=size=1080x1920:duration=1:rate=1', '-vf', filtro.lstrip(','),
                        '-frames:v', '1', '-f', 'null', '-'], capture_output=True, text=True, errors='replace', timeout=30)
                    self.assertEqual(resultado.returncode, 0, resultado.stderr)
                    self.assertIn('-> ' + postscript, resultado.stderr)
                    self.assertNotIn('failed to find any fallback', resultado.stderr.lower())
                    self.assertIn('PrimaryColour=&HB469FF&', filtro)
                    self.assertIn('FontSize=28.8', filtro)

    def test_grupos_equilibrados_preservam_palavras_e_pausas(self):
        palavras = [dict(start=i*.3, end=i*.3+.2, word=str(i)) for i in range(6)]
        palavras.append(dict(start=5, end=5.2, word='fim.'))
        grupos = subtitles.agrupar_palavras(palavras)
        self.assertEqual([len(g) for g in grupos], [3, 3, 1])
        self.assertEqual([p for g in grupos for p in g], palavras)
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'teste.ass'
            subtitles.escrever_legenda(arquivo, palavras, 'classico')
            texto = arquivo.read_text(encoding='utf-8')
            self.assertIn('Dialogue: 0,0:00:00.90,0:00:01.70,Default,,0,0,0,,3 4 5', texto)
            self.assertIn('Dialogue: 0,0:00:05.00,0:00:05.20,Default,,0,0,0,,fim.', texto)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_bangers_carregada_com_acentos_e_caminho_com_apostrofo(self):
        with tempfile.TemporaryDirectory(prefix="clippro fonte d'agua ") as pasta:
            root = Path(pasta)
            shutil.copytree(BASE_DIR / 'assets/fonts', root / 'assets/fonts')
            legenda = root / "legenda d'agua.srt"
            legenda.write_text('1\n00:00:00,000 --> 00:00:01,000\nAÇÃO, você!\n', encoding='utf-8')
            with patch.object(subtitles, 'BASE_DIR', root):
                filtro = subtitles.filtro_legenda(legenda).lstrip(',')
            resultado = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'lavfi', '-i',
                'color=size=1080x1920:duration=1:rate=1', '-vf', filtro,
                '-frames:v', '1', '-f', 'null', '-'], capture_output=True, text=True,
                errors='replace', timeout=30)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertIn('Bangers-Regular', resultado.stderr)
            self.assertNotIn('failed to find any fallback', resultado.stderr.lower())

    def test_titulo_com_fonte_propria_ou_a_da_legenda(self):
        opcoes = {'mostrar_titulo': True, 'fonte_legenda': 'bangers'}
        self.assertNotIn('\\fn', subtitles.linha_titulo('Que jogada', 5, opcoes), 'igual: a fonte da legenda')
        self.assertIn('\\fnAnton\\fs', subtitles.linha_titulo('Que jogada', 5, {**opcoes, 'fonte_titulo': 'anton'}))
        self.assertIn('\\fnOswald SemiBold\\fs', subtitles.linha_titulo('Que jogada', 5, {**opcoes, 'fonte_titulo': 'oswald'}))
        self.assertNotIn('\\fn', subtitles.linha_titulo('Que jogada', 5, {**opcoes, 'fonte_titulo': 'outra'}))

    def test_fonte_do_titulo_ausente_avisa_antes_do_render(self):
        with tempfile.TemporaryDirectory() as pasta:
            root = Path(pasta)
            (root / 'assets/fonts/Bangers').mkdir(parents=True)
            shutil.copy(BASE_DIR / 'assets/fonts/Bangers/Bangers-Regular.ttf', root / 'assets/fonts/Bangers')
            with patch.object(subtitles, 'BASE_DIR', root), patch.object(subtitles, 'PASTA_FONTES', root / 'fontes'):
                self.assertIn('fontsdir', subtitles.filtro_legenda(root / 'x.ass', {'fonte_titulo': 'anton'}),
                              'com o título desligado, a fonte dele não é exigida')
                with self.assertRaises(FileNotFoundError):
                    subtitles.filtro_legenda(root / 'x.ass', {'mostrar_titulo': True, 'fonte_titulo': 'anton'})

    def test_copia_da_fonte_estragada_numa_queda_de_energia_e_refeita(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(subtitles, 'PASTA_FONTES', Path(pasta) / 'fontes'):
            copia = subtitles.pasta_fontes() / 'Anton-Regular.ttf'
            certo = copia.read_bytes()
            copia.write_bytes(bytes(len(certo)))   # o tamanho certo, só com zeros
            subtitles.pasta_fontes()
            self.assertEqual(copia.read_bytes(), certo)
            antes = copia.stat().st_mtime_ns
            subtitles.pasta_fontes()
            self.assertEqual(copia.stat().st_mtime_ns, antes, 'inteira, não é copiada de novo')

    def test_copia_refeita_no_mesmo_instante_da_estragada_nao_e_copiada_outra_vez(self):
        # As duas com o mesmo tamanho e a mesma hora: só o conteúdo diz que a segunda está inteira.
        with tempfile.TemporaryDirectory() as pasta, patch.object(subtitles, 'PASTA_FONTES', Path(pasta) / 'fontes'):
            copia = subtitles.pasta_fontes() / 'Anton-Regular.ttf'
            hora = copia.stat().st_mtime_ns
            copia.write_bytes(bytes(copia.stat().st_size))
            os.utime(copia, ns=(hora, hora))
            subtitles.pasta_fontes()
            os.utime(copia, ns=(hora, hora))
            subtitles.pasta_fontes()
            self.assertEqual(copia.stat().st_mtime_ns, hora)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_legenda_e_titulo_saem_cada_um_na_sua_fonte(self):
        with tempfile.TemporaryDirectory() as pasta:
            root = Path(pasta)
            opcoes = {'fonte_legenda': 'bangers', 'mostrar_titulo': True, 'fonte_titulo': 'anton'}
            arquivo = root / 'teste.ass'
            subtitles.escrever_legenda(arquivo, [{'word': 'oi', 'start': 0, 'end': 0.8}], 'classico',
                                       titulo=subtitles.linha_titulo('Título', 1, opcoes))
            with patch.object(subtitles, 'PASTA_FONTES', root / 'fontes'):
                filtro = subtitles.filtro_legenda(arquivo, opcoes).lstrip(',')
            resultado = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'verbose', '-f', 'lavfi', '-i',
                'color=size=1080x1920:duration=1:rate=1', '-vf', filtro,
                '-frames:v', '1', '-f', 'null', '-'], capture_output=True, text=True,
                errors='replace', timeout=30)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            for fonte in ('Bangers-Regular', 'Anton-Regular'):
                self.assertIn(fonte, resultado.stderr)
            self.assertEqual(sorted(p.name for p in (root / 'fontes').iterdir()),
                             sorted(Path(arquivo).name for _, arquivo in subtitles.FONTES.values()))

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_legenda_no_centro_fica_na_emenda_do_podcast(self):
        def linhas_amarelas(centro):
            with tempfile.TemporaryDirectory() as pasta:
                legenda = Path(pasta) / 'legenda.ass'
                subtitles.escrever_legenda(legenda, [dict(start=0, end=1, word='CENTRO')], 'classico', centro=centro)
                filtro = subtitles.filtro_legenda(legenda).lstrip(',')
                resultado = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    'color=size=1080x1920:duration=1:rate=1:color=black', '-vf', filtro,
                    '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                    capture_output=True, timeout=30)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
            dados = resultado.stdout
            linhas = [y for y in range(0, 1920, 4) if any(
                dados[(y*1080+x)*3] > 200 and dados[(y*1080+x)*3+1] > 200 and dados[(y*1080+x)*3+2] < 80
                for x in range(0, 1080, 3))]
            self.assertTrue(linhas)
            return min(linhas), max(linhas)

        topo, base = linhas_amarelas(True)
        self.assertLess(topo, 960)
        self.assertGreater(base, 960)
        self.assertGreater(linhas_amarelas(False)[0], 1600)  # Padrão continua embaixo.
        topo, base = linhas_amarelas(608 / 1920)
        self.assertLess(topo, 608)
        self.assertGreater(base, 608)
        topo, base = linhas_amarelas('topo')
        self.assertGreater(topo, 0)
        self.assertLess(base, 300)
