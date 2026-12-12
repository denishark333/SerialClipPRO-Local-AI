"""Leitura do enquadramento salvo: o pipeline nunca recebe uma config que o render não aceita."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import config, estudio


class LeituraConfigEstudioTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / 'config_layout.json'
        caminho = patch.object(config, 'CONFIG_LAYOUT_PATH', str(self.arquivo))
        caminho.start()
        self.addCleanup(caminho.stop)
        recusada = patch.object(config, '_config_recusada', None)
        recusada.start()
        self.addCleanup(recusada.stop)

    def gravar(self, conteudo):
        texto = conteudo if isinstance(conteudo, str) else json.dumps(conteudo)
        self.arquivo.write_text(texto, encoding='utf-8')

    def test_sem_arquivo_usa_o_padrao(self):
        self.assertEqual(config.carregar_config_estudio(), estudio.CONFIG_PADRAO)

    def test_padrao_devolvido_e_uma_copia(self):
        config.carregar_config_estudio()['crop_webcam']['w'] = 1
        self.assertEqual(config.carregar_config_estudio()['crop_webcam']['w'], 35)

    def test_config_valida_passa_com_os_campos_atuais(self):
        salvo = {'modo_estudio_ativo': True, 'enquadramento_feito': True, 'foco_conteudo': 30,
                 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}, 'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35},
                 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico',
                 'crop_esquerda': {'x': 0, 'y': 10, 'w': 50, 'h': 80}, 'crop_direita': {'x': 50, 'y': 10, 'w': 50, 'h': 80},
                 'campo_de_versao_antiga': 'sai'}
        self.gravar(salvo)
        lido = config.carregar_config_estudio()
        self.assertEqual(lido['layout_estudio'], 'podcast')
        self.assertEqual(lido['foco_conteudo'], 30)
        self.assertEqual(lido['crop_direita']['x'], 50)
        self.assertTrue(lido['enquadramento_feito'])
        self.assertNotIn('campo_de_versao_antiga', lido)

    def test_video_inteiro_e_o_fundo_ficam_salvos_e_config_antiga_continua_preenchendo(self):
        base = {'modo_estudio_ativo': False, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}}
        self.gravar(base)
        lido = config.carregar_config_estudio()
        self.assertEqual((lido['enquadramento_vertical'], lido['fundo_inteiro']), ('preencher', 'desfocado'))
        self.gravar({**base, 'enquadramento_vertical': 'inteiro', 'fundo_inteiro': 'preto'})
        lido = config.carregar_config_estudio()
        self.assertEqual((lido['enquadramento_vertical'], lido['fundo_inteiro']), ('inteiro', 'preto'))
        with self.assertRaises(ValueError):
            estudio.normalizar({**base, 'enquadramento_vertical': 'esticar'})

    def test_formato_antigo_em_pixels_vira_porcentagem(self):
        self.gravar({'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 1920, 'h': 1080},
                     'crop_webcam': {'x': 1440, 'y': 540, 'w': 480, 'h': 540}})
        lido = config.carregar_config_estudio()
        self.assertTrue(lido['modo_estudio_ativo'])
        self.assertEqual(lido['crop_jogo'], {'x': 0, 'y': 0, 'w': 100, 'h': 100})
        self.assertEqual(lido['crop_webcam'], {'x': 75, 'y': 50, 'w': 25, 'h': 50})

    def test_arquivo_que_nao_serve_usa_o_padrao_sem_apagar_e_avisa_uma_vez(self):
        casos = (
            '{"modo_estudio_ativo": true, "crop_jo',  # cortado no meio da gravação
            '[1, 2, 3]',  # JSON que não é objeto
            {'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
             'crop_webcam': {'x': 90, 'y': 0, 'w': 30, 'h': 30}},  # quadro saindo do vídeo
            {'modo_estudio_ativo': True, 'crop_jogo': 'tela toda', 'crop_webcam': None},  # tipos errados
            {'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
             'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}, 'foco_conteudo': float('nan')},
        )
        for conteudo in casos:
            with self.subTest(conteudo=conteudo), patch('core.registro.aviso') as aviso:
                self.gravar(conteudo)
                # Data de modificação nova a cada caso: cada arquivo novo merece o seu aviso.
                config._config_recusada = None
                self.assertEqual(config.carregar_config_estudio(), estudio.CONFIG_PADRAO)
                self.assertEqual(config.carregar_config_estudio(), estudio.CONFIG_PADRAO)
                self.assertEqual(aviso.call_count, 1)
                self.assertTrue(self.arquivo.exists())

    def test_temporario_fica_na_pasta_do_arquivo_e_nao_na_de_dados(self):
        # Na CI a pasta de dados fica em D: e a do arquivo em C:: os.replace não troca entre discos.
        import tempfile as modulo_tempfile
        real = modulo_tempfile.NamedTemporaryFile
        pastas = []

        def espiar(*args, **kwargs):
            pastas.append(kwargs.get('dir'))
            return real(*args, **kwargs)
        with patch('core.config.tempfile.NamedTemporaryFile', side_effect=espiar):
            config.salvar_config_estudio(estudio.padrao())
        self.assertEqual([Path(p).resolve() for p in pastas], [self.arquivo.parent.resolve()])
        self.assertEqual(sorted(p.name for p in self.arquivo.parent.iterdir()), ['config_layout.json'])

    def test_salvar_pela_interface_volta_a_valer(self):
        self.gravar('quebrado')
        self.assertFalse(config.carregar_config_estudio()['modo_estudio_ativo'])
        config.salvar_config_estudio({'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                                      'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}})
        self.assertTrue(config.carregar_config_estudio()['modo_estudio_ativo'])


if __name__ == '__main__':
    unittest.main()
