"""Escolher o áudio do To Be Continued: a análise roda à parte, e o resto do app continua respondendo."""
import asyncio
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI

from api.review import router
from core import efeitos

ID = 'a' * 16 + '.mp3'


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(router)

    def test_o_app_responde_durante_a_analise(self):
        def analisar(nome, conteudo, executar):
            time.sleep(.6)
            return {'id': ID, 'nome': nome, 'duracao': 1.0, 'virada': None}

        async def cenario():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(self.app), base_url='http://app') as cliente:
                ordem = []

                async def enviar():
                    resposta = await cliente.post('/revisao/audios?nome=musica.mp3', content=b'abc')
                    ordem.append(('audio', resposta.status_code))

                async def outra_tela():
                    await asyncio.sleep(.1)
                    resposta = await cliente.get('/revisao/status')
                    ordem.append(('status', resposta.status_code))

                await asyncio.gather(enviar(), outra_tela())
                return ordem

        with patch.object(efeitos, 'guardar_audio', side_effect=analisar):
            self.assertEqual(asyncio.run(cenario()), [('status', 200), ('audio', 200)])

    def test_a_analise_nao_abre_janela_preta(self):
        # No app instalado não há console: sem CREATE_NO_WINDOW, cada FFmpeg abriria uma janela.
        from core import execution
        opcoes = []

        def popen(comando, **kwargs):
            opcoes.append((comando[0], kwargs.get('creationflags', 0)))
            raise OSError('parou aqui')

        with tempfile.TemporaryDirectory() as pasta, patch.object(execution.subprocess, 'Popen', side_effect=popen):
            for analise in (lambda: efeitos.volume_por_fatia(Path(pasta) / 'x.mp3'), lambda: self.guardar(pasta)):
                with self.assertRaises(OSError):
                    analise()
        self.assertEqual([nome for nome, _ in opcoes], ['ffmpeg', 'ffprobe'])
        if hasattr(execution.subprocess, 'CREATE_NO_WINDOW'):
            self.assertTrue(all(flags & execution.subprocess.CREATE_NO_WINDOW for _, flags in opcoes), opcoes)

    def guardar(self, pasta):
        async def cenario():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(self.app), base_url='http://app') as cliente:
                return await cliente.post('/revisao/audios?nome=musica.mp3', content=b'abc')
        with patch.object(efeitos, 'pasta_audios', return_value=Path(pasta)):
            return asyncio.run(cenario())


if __name__ == '__main__':
    unittest.main()
