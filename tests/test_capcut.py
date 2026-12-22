"""Enviar um corte para o CapCut: a linha do tempo sai das contas do render e vira um projeto novo dele."""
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

from core import capcut, linha_do_tempo, review
from core.composition import ALTURA_WEBCAM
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


def montar(dados, opcoes=None, grupos=()):
    return linha_do_tempo.montar(dados, {**OPCOES, **(opcoes or {})}, list(grupos), 10.0, 30.0)


class LinhaDoTempoTests(TestCase):
    def test_vertical_usa_o_recorte_e_o_foco_do_render(self):
        for foco, x in ((0, 0), (50, 656.25), (100, 1312.5)):
            clipe = montar(corte({**VERTICAL, 'foco_conteudo': foco}))['faixas'][0]['clipes'][0]
            self.assertEqual(clipe['recorte'], (607.5, 1080, x, 0))
            self.assertEqual((clipe['caixa'], clipe['origem'], clipe['duracao']), ((1080, 1920, 0, 0), (10.0, 30.0), 20.0))

    def test_webcam_estreita_entra_inteira_sobre_o_fundo(self):
        faixas = {f['nome']: f['clipes'][0] for f in montar(corte(WEBCAM))['faixas']}
        self.assertEqual(list(faixas), ['conteudo', 'fundo_webcam', 'webcam'])
        w, h, x, y = faixas['webcam']['caixa']
        self.assertAlmostEqual(h, ALTURA_WEBCAM)
        self.assertAlmostEqual(w / h, faixas['webcam']['recorte'][0] / faixas['webcam']['recorte'][1])
        self.assertAlmostEqual(x, (1080 - w) / 2)
        self.assertEqual(faixas['conteudo']['caixa'], (1080, 1920 - ALTURA_WEBCAM, 0, ALTURA_WEBCAM))
        # Só uma faixa toca o som: a mesma fala duas vezes sairia dobrada.
        self.assertEqual([n for n, c in faixas.items() if c['som']], ['conteudo'])

    def test_webcam_16_9_dispensa_o_fundo(self):
        config = {**WEBCAM, 'crop_webcam': {'w': 25, 'h': 25, 'x': 0, 'y': 0}}
        self.assertEqual([f['nome'] for f in montar(corte(config))['faixas']], ['conteudo', 'webcam'])

    def test_layouts_que_ainda_nao_vao_sao_recusados(self):
        for config in ({'modo_estudio_ativo': True, 'layout_estudio': 'podcast'},
                       {**VERTICAL, 'enquadramento_vertical': 'inteiro'}, {**VERTICAL, 'enquadramento_vertical': 'template'}):
            with self.assertRaises(linha_do_tempo.LayoutNaoSuportado):
                montar(corte(config))
        with self.assertRaises(linha_do_tempo.LayoutNaoSuportado):
            linha_do_tempo.montar(corte(WEBCAM), OPCOES, [], 10, 30, [(0, 20, 'webcam', {})])

    def test_o_que_fica_de_fora_e_informado(self):
        dados = corte(efeitos=[{'tipo': 'zoom'}, {'tipo': 'raiva'}, {'tipo': 'zoom'}])
        linha = montar(dados, {'estilo_titulo': 'faixa', 'estilo_legenda': 'destaque'}, [frase('uma frase', 1, 2)])
        self.assertEqual(linha['fora'], ['efeito_raiva', 'efeito_zoom', 'titulo_faixa', 'legenda_destaque'])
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
    def projeto(self, dados, opcoes=None, grupos=()):
        projeto = capcut.Projeto('Teste', Path('C:/projetos'), 60000 / 1001)
        projeto.midia('video', 'video.mp4', 1920, 1080, 40.0)
        projeto.midia('fundo', 'fundo.mp4', *capcut.TAMANHO_FUNDO, 40.0)
        projeto.midia('tarja', 'tarja.png', 1080, 200)
        projeto.preencher(montar(dados, opcoes, grupos), .5)
        return projeto.conteudo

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
        self.assertEqual((conteudo['duration'], conteudo['fps']), (20_000_000, 60.0))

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
class EnviarTests(ComPastaDoCapcut):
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

    def test_cria_o_projeto_completo_sem_copiar_o_video(self):
        resultado = capcut.enviar(self.id)
        pasta = self.projetos / resultado['nome']
        self.assertEqual({p.name for p in (pasta / 'midia').iterdir()}, {'video.mp4', 'fundo.mp4', 'marca.png', 'Anton-Regular.ttf'})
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

    def test_em_outro_disco_copia_o_video(self):
        with patch.object(capcut.os, 'link', side_effect=OSError(17, 'outro disco')):
            pasta = self.projetos / capcut.enviar(self.id)['nome']
        self.assertFalse(os.path.samefile(pasta / 'midia' / 'video.mp4', self.base / 'original.mp4'))
        self.assertEqual((pasta / 'midia' / 'video.mp4').read_bytes(), (self.base / 'original.mp4').read_bytes())

    def test_falha_no_meio_nao_deixa_sobra(self):
        with patch.object(capcut.Projeto, 'gravar', side_effect=OSError('sem espaço')), self.assertRaises(OSError):
            capcut.enviar(self.id)
        self.assertEqual([p.name for p in self.projetos.iterdir()], ['Projeto do usuario'])

    def test_sem_capcut_ou_com_layout_nao_suportado_explica(self):
        self.dados['config'] = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast'}
        self.salvar()
        with self.assertRaises(ErroEsperado) as erro:
            capcut.enviar(self.id)
        self.assertEqual(str(erro.exception), tr('capcut.layout'))
        shutil.rmtree(self.projetos)
        with self.assertRaises(ErroEsperado) as erro:
            capcut.enviar(self.id)
        self.assertEqual(str(erro.exception), tr('capcut.nao_encontrado'))
