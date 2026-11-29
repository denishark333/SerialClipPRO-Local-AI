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
        self.assertTrue(all(a['end'] <= b['start'] + 1e-9 for a, b in zip(palavras, palavras[1:])))

    def test_base_antiga_sem_palavras_e_estimada(self):
        antigo = {'start': 1.0, 'end': 2.0, 'text': 'Ué.'}
        self.assertEqual(subtitles.palavras_da_frase(dict(antigo), [antigo]),
                         [{'start': 1.0, 'end': 2.0, 'word': 'Ué.'}])


class FonteTests(TestCase):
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
