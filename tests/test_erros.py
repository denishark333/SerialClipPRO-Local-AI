"""Erros legíveis: lives recusadas cedo e falhas do FFmpeg resumidas."""
import unittest
from unittest.mock import MagicMock, patch

import yt_dlp

from core import downloader
from core.erros import ErroFFmpeg, resumir_ffmpeg

# Saída típica do FFmpeg quando o link de um canal da Kick ao vivo é usado no lugar de um VOD.
STDERR_KICK = (
    "--enable-vaapi --enable-openal --enable-libgme --enable-libopus --enable-librubberband\r\n"
    "  libavutil      61.  1.102 / 61.  1.102\r\n"
    "  libavcodec     63.  1.102 / 63.  1.102\r\n"
    "[https @ 0000020d90c48480] HTTP error 404 Not Found\r\n"
    "[in#0 @ 0000020d90c43640] Error opening input: Server returned 404 Not Found\r\n"
    "Error opening input file https://exemplo.playlist.live-video.net/v1/playlist/"
    + "Crg" * 200 + ".m3u8.\r\n"
    "Error opening input files: Server returned 404 Not Found\r\n"
)


class FFmpegTests(unittest.TestCase):
    def test_link_expirado_vira_frase_curta(self):
        erro = ErroFFmpeg("Falha ao extrair amostra de áudio", STDERR_KICK.encode())
        self.assertIn("expirou", str(erro))
        self.assertIn("404", str(erro))
        self.assertLess(len(str(erro)), 250)
        self.assertNotIn("libavutil", str(erro))
        # O texto técnico continua disponível para o relatório.
        self.assertIn("live-video.net", erro.detalhe)

    def test_acesso_negado_e_rede(self):
        self.assertIn("recusou o acesso", resumir_ffmpeg("Server returned 403 Forbidden (access denied)"))
        self.assertIn("conexão", resumir_ffmpeg("tcp://x: Connection timed out"))

    def test_erro_desconhecido_sem_cabecalho_nem_urls(self):
        texto = ("ffmpeg version 7.1 Copyright (c) 2000-2024\n  configuration: --enable-gpl\n"
                 "  libavutil      61.  1.102\nInput https://cdn.example/" + "a" * 100 + "\n"
                 "Invalid data found when processing input\n")
        resumo = resumir_ffmpeg(texto)
        self.assertEqual(resumo, "Input <link do vídeo> Invalid data found when processing input")


class LiveTests(unittest.TestCase):
    def extrair(self, info=None, erro=None):
        ydl = MagicMock()
        if erro:
            ydl.__enter__.return_value.extract_info.side_effect = erro
        else:
            ydl.__enter__.return_value.extract_info.return_value = info
        with patch.object(downloader.yt_dlp, 'YoutubeDL', return_value=ydl):
            return downloader.obter_fontes_cdn('https://kick.com/canal')

    def test_live_e_recusada_antes_de_qualquer_varredura(self):
        for info in ({'is_live': True, 'url': 'https://x/live.m3u8'},
                     {'live_status': 'is_live', 'url': 'https://x/live.m3u8'}):
            with self.assertRaises(ValueError) as contexto:
                self.extrair(info)
            self.assertIn('kick.com/canal/videos/', str(contexto.exception))

    def test_vod_continua_aceito(self):
        audio, video = self.extrair({'live_status': 'was_live', 'url': 'https://x/vod.m3u8', 'formats': []})
        self.assertEqual((audio, video), ('https://x/vod.m3u8', 'https://x/vod.m3u8'))

    def test_canal_offline_tem_mensagem_propria(self):
        erro = yt_dlp.utils.DownloadError('\x1b[0;31mERROR:\x1b[0m [kick:live] canal: Channel is offline')
        with self.assertRaises(ValueError) as contexto:
            self.extrair(erro=erro)
        self.assertIn('offline', str(contexto.exception))
        self.assertNotIn('\x1b', str(contexto.exception))

    def test_video_inexistente_ou_privado_tem_frase_clara(self):
        casos = [('[twitch:vod] 999999999999: Video 999999999999 does not exist', 'não existe mais ou foi removido'),
                 ('[youtube] abc: Video unavailable. This video has been removed by the uploader', 'não existe mais ou foi removido'),
                 ('[youtube] abc: Private video. Sign in if you\'ve been granted access', 'privado ou restrito'),
                 ('[twitch:vod] 123: This video is only available to subscribers', 'privado ou restrito')]
        for texto, esperado in casos:
            with self.subTest(texto=texto), self.assertRaises(ValueError) as contexto:
                self.extrair(erro=yt_dlp.utils.DownloadError('\x1b[0;31mERROR:\x1b[0m ' + texto))
            self.assertIn(esperado, str(contexto.exception))
            self.assertNotIn('does not exist', str(contexto.exception))

    def test_verificacao_de_robo_do_youtube_e_bloqueio_da_rede_e_nao_video_privado(self):
        from core.downloader import BloqueioYoutube
        # O log real de 05/12 trazia o apóstrofo tipográfico; o yt-dlp também usa o reto.
        for apostrofo in ("'", "’"):
            erro = yt_dlp.utils.DownloadError(f"\x1b[0;31mERROR:\x1b[0m [youtube] abc: Sign in to confirm you{apostrofo}re "
                                              "not a bot. This helps protect our community.")
            with self.subTest(apostrofo=apostrofo), self.assertRaises(BloqueioYoutube) as contexto:
                self.extrair(erro=erro)
            self.assertIn('bloqueou temporariamente esta rede', str(contexto.exception))
            self.assertNotIn('privado', str(contexto.exception))

    def test_link_quebrado_sem_codigos_de_cor(self):
        erro = yt_dlp.utils.DownloadError('\x1b[0;31mERROR:\x1b[0m Unsupported URL: https://exemplo.com')
        with self.assertRaises(ValueError) as contexto:
            self.extrair(erro=erro)
        self.assertEqual(str(contexto.exception), 'Não foi possível abrir o link: Unsupported URL: https://exemplo.com')


if __name__ == '__main__':
    unittest.main()
