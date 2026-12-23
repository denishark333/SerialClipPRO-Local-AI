import tempfile
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from core.downloader import obter_url_direta_cdn, obter_fontes_cdn, _url_video
from core import downloader, interface
from core.pipeline import preparar_origem_youtube


class NodeDoYoutubeTests(unittest.TestCase):
    """O programa que roda o JavaScript do player: a cópia do app primeiro, o do PC se ela faltar, e só no YouTube."""

    def test_copia_do_app_tem_prioridade(self):
        with tempfile.TemporaryDirectory() as pasta:
            node = Path(pasta) / 'node.exe'
            node.write_bytes(b'')
            with patch.object(downloader, 'NODE_DO_APP', node):
                self.assertEqual(downloader.com_node({'quiet': True}, 'https://youtu.be/abc'),
                                 {'quiet': True, 'js_runtimes': {'node': {'path': str(node)}}})

    def test_sem_a_copia_vale_o_que_houver_no_pc(self):
        with patch.object(downloader, 'NODE_DO_APP', Path('nao-existe/node.exe')):
            self.assertEqual(downloader.com_node({}, 'https://youtu.be/abc')['js_runtimes'], {'deno': {}, 'node': {}})

    def test_twitch_e_kick_nao_passam_por_ele(self):
        for url in ('https://www.twitch.tv/videos/123', 'https://kick.com/canal/videos/123'):
            opcoes = {'quiet': True}
            self.assertIs(downloader.com_node(opcoes, url), opcoes)

    def test_o_yt_dlp_aceita_as_opcoes_e_a_abertura_as_usa(self):
        with patch.object(downloader.yt_dlp.YoutubeDL, 'extract_info', autospec=True, side_effect=lambda ydl, *a, **k: ydl.params):
            params = downloader.extrair_info({'quiet': True}, 'https://youtu.be/abc')
        self.assertIn('node', params['js_runtimes'])


class DownloaderTests(unittest.TestCase):
    def test_link_sem_formato_utilizavel_tem_mensagem_no_idioma_da_interface(self):
        casos = [{}, {'formats': None}, {'formats': []}, {'formats': [{}]},
                 {'requested_formats': [{}], 'formats': []},
                 {'formats': [{'url': 'https://cdn.example/audio', 'vcodec': 'none'}]}]
        for idioma, mensagem in [('pt-BR', 'A plataforma não disponibilizou'),
                                  ('en', 'The platform did not provide')]:
            for info in casos:
                for obter in (obter_url_direta_cdn, obter_fontes_cdn):
                    with self.subTest(idioma=idioma, info=info, obter=obter.__name__), \
                            patch.object(interface, 'idioma', return_value=idioma), \
                            patch('core.downloader._extrair', return_value=info):
                        with self.assertRaisesRegex(ValueError, mensagem):
                            obter('https://www.twitch.tv/videos/123')

    def test_selecao_preserva_prioridade_e_ignora_formatos_sem_video(self):
        direto = 'https://cdn.example/direto'
        selecionado = 'https://cdn.example/selecionado'
        melhor = 'https://cdn.example/melhor'
        formatos = [{'url': 'https://cdn.example/menor'}, {'url': melhor}, {},
                    {'url': 'https://cdn.example/audio', 'vcodec': 'none'}]
        self.assertEqual(_url_video({'url': direto, 'requested_formats': [{'url': selecionado}],
                                    'formats': formatos}), direto)
        self.assertEqual(_url_video({'requested_formats': [{}, {'url': selecionado}],
                                    'formats': formatos}), selecionado)
        self.assertEqual(_url_video({'requested_formats': [{}], 'formats': formatos}), melhor)

    def test_twitch_mantem_formato_e_extracao_sem_download(self):
        with patch('core.downloader.yt_dlp.YoutubeDL') as ydl:
            sessao = ydl.return_value.__enter__.return_value
            sessao.extract_info.return_value = {'url': 'https://cdn.example/vod.m3u8'}
            url = 'https://www.twitch.tv/videos/123'
            self.assertEqual(obter_url_direta_cdn(url), 'https://cdn.example/vod.m3u8')
            ydl.assert_called_once_with({'noplaylist': True, 'skip_download': True, 'format': 'best'})
            sessao.extract_info.assert_called_once_with(url, download=False)

    def test_twitch_usa_variante_so_de_audio_na_analise(self):
        with patch('core.downloader.yt_dlp.YoutubeDL') as ydl:
            ydl.return_value.__enter__.return_value.extract_info.return_value = {
                'url': 'https://cdn.example/1080p60.m3u8',
                'formats': [
                    {'format_id': 'sb0', 'url': 'https://cdn.example/storyboard', 'vcodec': 'none', 'acodec': 'none'},
                    {'format_id': 'audio_only', 'url': 'https://cdn.example/audio.m3u8',
                     'vcodec': 'none', 'acodec': 'mp4a.40.2', 'tbr': 160},
                    {'format_id': '1080p60', 'url': 'https://cdn.example/1080p60.m3u8',
                     'vcodec': 'avc1', 'acodec': 'mp4a.40.2', 'tbr': 6000},
                ],
            }
            audio, video = obter_fontes_cdn('https://www.twitch.tv/videos/123')
            self.assertEqual(audio, 'https://cdn.example/audio.m3u8')
            self.assertEqual(video, 'https://cdn.example/1080p60.m3u8')
            ydl.return_value.__enter__.return_value.extract_info.assert_called_once()

    def test_sem_variante_de_audio_usa_o_video(self):
        with patch('core.downloader.yt_dlp.YoutubeDL') as ydl:
            ydl.return_value.__enter__.return_value.extract_info.return_value = {
                'url': 'https://cdn.example/kick.m3u8',
                'formats': [{'url': 'https://cdn.example/kick.m3u8', 'vcodec': 'avc1', 'acodec': 'mp4a.40.2'}],
            }
            self.assertEqual(obter_fontes_cdn('https://kick.com/video/abc'),
                             ('https://cdn.example/kick.m3u8', 'https://cdn.example/kick.m3u8'))

    def test_youtube_preserva_opcoes_e_isola_audio(self):
        with tempfile.TemporaryDirectory() as pasta:
            audio = MagicMock()
            video = MagicMock()
            def baixar(_):
                (Path(pasta) / 'origem.webm').write_bytes(b'audio')
            audio.__enter__.return_value.download.side_effect = baixar
            video.__enter__.return_value.extract_info.return_value = {
                'formats': [{'url': 'https://cdn.example/video', 'vcodec': 'h264', 'acodec': 'none'}]
            }
            with patch('core.pipeline.yt_dlp.YoutubeDL', side_effect=[video, audio]) as ydl:
                local, remoto = preparar_origem_youtube('https://youtube.com/watch?v=123&list=abc', pasta)
                self.assertEqual(local, str(Path(pasta) / 'origem.webm'))
                self.assertEqual(remoto, 'https://cdn.example/video')
                # O link vem antes do download, para recusar lives sem baixar nada.
                opcoes = ydl.call_args_list[1].args[0]
                self.assertEqual(opcoes['outtmpl'], str(Path(pasta) / 'origem.%(ext)s'))
                # Sem formato só de áudio (conexão restrita), aceita o completo em vez de falhar.
                self.assertEqual(opcoes['format'], 'bestaudio/best')
                self.assertEqual((opcoes['retries'], opcoes['fragment_retries']), (5, 5))
                # A barra do yt-dlp não vai para o desktop.log; o progresso da tela vem do hook.
                self.assertTrue(opcoes['noprogress'])
                self.assertEqual(len(opcoes['progress_hooks']), 1)
                self.assertNotIn('postprocessors', opcoes)
                self.assertEqual(ydl.call_args_list[0].args[0], {
                    'quiet': True, 'no_warnings': True, 'skip_download': True,
                    'js_runtimes': downloader.com_node({}, 'https://youtu.be/abc')['js_runtimes'],
                })
                audio.__enter__.return_value.download.assert_called_once_with(['https://www.youtube.com/watch?v=123'])


if __name__ == '__main__':
    unittest.main()
