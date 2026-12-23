"""VODs da Kick com identificador novo, que a API do yt-dlp não encontra."""
import unittest
from unittest.mock import MagicMock, patch

import yt_dlp

from core import downloader, kick

VOD = 'https://kick.com/canal/videos/00000000-0000-7000-8000-000000000001'
MASTER = 'https://stream.kick.com/abc/media/hls/master.m3u8'
PAGINA = f'<head><meta property="og:title" content="VOD"/><meta property="og:video" content="{MASTER}"/></head>'
# Trecho real da playlist de um VOD da Kick (sem variante só de áudio).
PLAYLIST = """#EXTM3U
#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=9059870,CODECS="avc1.64002A,mp4a.40.2",RESOLUTION=1920x1080
1080p60/playlist.m3u8
#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=3483983,CODECS="avc1.4D401F,mp4a.40.2",RESOLUTION=1280x720
720p60/playlist.m3u8
#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=230000,CODECS="avc1.4D401F,mp4a.40.2",RESOLUTION=284x160
160p30/playlist.m3u8
"""


def buscar(url):
    return {VOD: PAGINA, MASTER: PLAYLIST}[url]


class PaginaTests(unittest.TestCase):
    def test_reconhece_so_links_de_vod(self):
        self.assertTrue(kick.eh_vod_kick(VOD))
        self.assertFalse(kick.eh_vod_kick('https://kick.com/canal'))
        self.assertFalse(kick.eh_vod_kick('https://www.twitch.tv/videos/123'))

    def test_analise_na_menor_qualidade_e_cortes_na_maior(self):
        audio, video = kick.fontes_pela_pagina(VOD, buscar)
        self.assertEqual(audio, 'https://stream.kick.com/abc/media/hls/160p30/playlist.m3u8')
        self.assertEqual(video, 'https://stream.kick.com/abc/media/hls/1080p60/playlist.m3u8')

    def test_pagina_sem_video_explica(self):
        with self.assertRaises(ValueError) as contexto:
            kick.fontes_pela_pagina(VOD, lambda url: '<html>sem video</html>')
        self.assertIn('inscritos', str(contexto.exception))


class FallbackTests(unittest.TestCase):
    def ydl(self, erro):
        objeto = MagicMock()
        objeto.__enter__.return_value.extract_info.side_effect = yt_dlp.utils.DownloadError(erro)
        return patch.object(downloader.yt_dlp, 'YoutubeDL', return_value=objeto)

    def test_api_sem_o_vod_usa_a_pagina(self):
        erro = 'ERROR: [kick:vod] 01a1: Unable to download JSON metadata: HTTP Error 404: Not Found'
        with self.ydl(erro), patch.object(kick, '_buscar', side_effect=buscar):
            audio, video = downloader.obter_fontes_cdn(VOD)
            self.assertTrue(audio.endswith('160p30/playlist.m3u8'))
            self.assertTrue(downloader.obter_url_direta_cdn(VOD).endswith('1080p60/playlist.m3u8'))

    def test_vod_apagada_e_dita_em_frase_clara(self):
        # A API e a página respondem 404: antes aparecia só "HTTP Error 404".
        for status, frase in ((404, 'não existe mais ou foi removido'), (410, 'não existe mais ou foi removido'),
                              (403, 'inscritos')):
            curl = MagicMock()
            curl.requests.get.return_value.status_code = status
            with self.subTest(status=status), self.ydl('ERROR: [kick:vod] 01a1: NOT_FOUND: Requested resource not found'), \
                    patch.dict('sys.modules', {'curl_cffi': curl}):
                for abrir in (downloader.obter_fontes_cdn, downloader.obter_url_direta_cdn):
                    with self.assertRaises(ValueError) as contexto:
                        abrir(VOD)
                    self.assertIn(frase, str(contexto.exception))
                    self.assertEqual(contexto.exception.motivo, 'video')

    def test_outros_links_mantem_o_erro_original(self):
        with self.ydl('ERROR: Unsupported URL: https://exemplo.com'), patch.object(kick, '_buscar') as busca:
            with self.assertRaises(ValueError) as contexto:
                downloader.obter_fontes_cdn('https://exemplo.com/video')
            busca.assert_not_called()
        self.assertIn('Unsupported URL', str(contexto.exception))

    def test_sem_curl_cffi_avisa_o_que_falta(self):
        with patch.dict('sys.modules', {'curl_cffi': None}):
            with self.assertRaises(ValueError) as contexto:
                kick._buscar(VOD)
        self.assertIn('curl_cffi', str(contexto.exception))


class AutotesteTests(unittest.TestCase):
    def test_autoteste_do_app_reprova_pacote_sem_curl_cffi(self):
        import desktop
        self.assertTrue(desktop.kick_disponivel())
        with patch.dict('sys.modules', {'curl_cffi': None, 'yt_dlp.networking._curlcffi': None}):
            self.assertFalse(desktop.kick_disponivel())

    def test_self_test_confere_o_par_do_youtube(self):
        """O yt-dlp só aceita a versão do yt-dlp-ejs que ele traz anotada: os dois sobem juntos no lock."""
        import desktop
        import yt_dlp_ejs
        self.assertTrue(desktop.complemento_youtube())
        with patch.object(yt_dlp_ejs, 'version', '0.1.0'):
            self.assertFalse(desktop.complemento_youtube())


if __name__ == '__main__':
    unittest.main()
