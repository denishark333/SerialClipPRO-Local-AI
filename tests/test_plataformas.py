"""A plataforma do vídeo sai do endereço do site, num lugar só, e nenhum link que funciona deixa de funcionar."""
import unittest

from core.plataformas import eh_link, limpar_entrada, plataforma


class PlataformaTests(unittest.TestCase):
    def test_links_que_ja_funcionavam(self):
        casos = {
            'https://www.youtube.com/watch?v=abc123': 'youtube',
            'https://youtube.com/watch?v=abc123&list=PL1': 'youtube',
            'https://m.youtube.com/watch?v=abc123': 'youtube',
            'https://music.youtube.com/watch?v=abc123': 'youtube',
            'https://youtu.be/abc123?si=xyz': 'youtube',
            'https://www.youtube.com/shorts/abc123': 'youtube',
            'https://www.youtube.com/live/abc123?si=xyz': 'youtube',
            'https://www.twitch.tv/videos/123456789': 'twitch',
            'https://m.twitch.tv/videos/123456789': 'twitch',
            'https://kick.com/canal/videos/00000000-0000-7000-8000-000000000001': 'kick',
            'https://www.kick.com/canal/videos/abc': 'kick',
            'HTTPS://WWW.YOUTUBE.COM/watch?v=abc123': 'youtube',
            'http://twitch.tv/videos/1': 'twitch',
        }
        for link, esperada in casos.items():
            with self.subTest(link=link):
                self.assertEqual(plataforma(link), esperada)

    def test_o_texto_no_meio_do_link_nao_decide(self):
        self.assertEqual(plataforma('https://www.twitch.tv/videos/1?ref=youtube.com'), 'twitch')
        self.assertEqual(plataforma('https://kick.com/canal/videos/abc?de=youtu.be'), 'kick')
        self.assertEqual(plataforma('https://youtube.com/watch?v=twitch.tv'), 'youtube')
        self.assertEqual(plataforma('https://twitch.tv.example/videos/123'), 'outro')
        self.assertEqual(plataforma('https://notyoutube.com/watch?v=1'), 'outro')
        self.assertEqual(plataforma('https://site.example/youtube.com/video'), 'outro')

    def test_arquivos_do_computador(self):
        for caminho in ('C:\\Videos\\live.mp4', 'C:/Videos/live.mp4', '"C:\\Videos\\youtube.com.mp4"',
                        '\\\\servidor\\pasta\\live.mkv', 'live.mp4', ''):
            with self.subTest(caminho=caminho):
                self.assertEqual(plataforma(caminho), 'arquivo')
                self.assertFalse(eh_link(caminho))

    def test_link_colado_sem_https(self):
        self.assertEqual(limpar_entrada('youtube.com/watch?v=abc'), 'https://youtube.com/watch?v=abc')
        self.assertEqual(limpar_entrada(' www.twitch.tv/videos/1 '), 'https://www.twitch.tv/videos/1')
        self.assertEqual(plataforma('kick.com/canal/videos/abc'), 'kick')
        # Só plataformas conhecidas: um site qualquer sem esquema continua sendo tratado como arquivo.
        self.assertEqual(limpar_entrada('site.example/video'), 'site.example/video')

    def test_espacos_e_aspas_nas_pontas(self):
        self.assertEqual(limpar_entrada('  "https://youtu.be/abc"  '), 'https://youtu.be/abc')
        self.assertEqual(limpar_entrada("'C:\\Videos\\a.mp4'"), 'C:\\Videos\\a.mp4')
        self.assertEqual(limpar_entrada(None), '')
        # O que já vinha limpo não muda: a chave do preview de quem já usa o app continua a mesma.
        link = 'https://www.twitch.tv/videos/2940759508'
        self.assertEqual(limpar_entrada(link), link)


class UsoDaPlataformaTests(unittest.TestCase):
    """Quem decide o caminho do vídeo usa a regra única."""

    def test_link_da_twitch_com_youtube_no_parametro_vai_pela_twitch(self):
        from unittest.mock import patch
        from core import pipeline
        link = 'https://www.twitch.tv/videos/123?ref=youtube.com'
        with patch.object(pipeline, 'obter_fontes_cdn', return_value=('a', 'v')) as cdn, \
                patch.object(pipeline, 'preparar_origem_youtube') as youtube:
            self.assertEqual(pipeline._preparar_fontes(link, 'hibrido', '.', None), ('a', 'v'))
        cdn.assert_called_once_with(link)
        youtube.assert_not_called()
        self.assertTrue(pipeline.obter_chave_unica(link).startswith('twitch_123_'))

    def test_link_sem_https_vale_igual_ao_completo(self):
        from api.models import PipelineRequest
        from core.pipeline import obter_chave_unica
        self.assertEqual(PipelineRequest(entrada=' youtube.com/watch?v=abc ').entrada, 'https://youtube.com/watch?v=abc')
        self.assertEqual(obter_chave_unica('youtube.com/watch?v=abc'), obter_chave_unica('https://youtube.com/watch?v=abc'))

    def test_youtube_limpa_so_links_do_youtube(self):
        from core.pipeline import limpar_url_youtube
        self.assertEqual(limpar_url_youtube('https://youtube.com/watch?v=abc&list=PL1'), 'https://www.youtube.com/watch?v=abc')
        outro = 'https://www.twitch.tv/videos/1?v=youtube.com'
        self.assertEqual(limpar_url_youtube(outro), outro)


if __name__ == '__main__':
    unittest.main()
