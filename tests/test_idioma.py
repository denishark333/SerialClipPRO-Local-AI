"""Idioma da live e prioridades do criador."""
import contextlib
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.models import PipelineRequest
from api.routes import router
from core import curation, execution, hybrid, transcription
from core.execution import Execucao, finalizar_execucao
from core.idiomas import IDIOMAS, reconhecer


class PedidoTests(unittest.TestCase):
    def test_padrao_portugues_sem_foco(self):
        pedido = PipelineRequest(entrada='vod')
        self.assertEqual((pedido.idioma, pedido.foco), ('pt', ''))

    def test_recusa_idioma_desconhecido_e_foco_longo(self):
        with self.assertRaises(ValidationError):
            PipelineRequest(entrada='vod', idioma='xx')
        with self.assertRaises(ValidationError):
            PipelineRequest(entrada='vod', foco='x' * 501)

    def test_api_repassa_idioma_e_foco_ao_pipeline(self):
        app = FastAPI()
        app.include_router(router, prefix='/api')
        with patch('api.routes.executar_pipeline_background') as worker:
            resposta = TestClient(app).post('/api/iniciar-pipeline', json={
                'entrada': 'vod.mp4', 'idioma': 'en', 'foco': 'Lutas contra chefes'})
            self.assertEqual(resposta.status_code, 200)
            try:
                self.assertEqual(worker.call_args.kwargs['idioma'], 'en')
                self.assertEqual(worker.call_args.kwargs['foco'], 'Lutas contra chefes')
            finally:
                finalizar_execucao(worker.call_args.args[2])


class TranscricaoTests(unittest.TestCase):
    def test_chave_em_portugues_continua_a_mesma(self):
        # Caches criados antes do seletor de idioma continuam valendo.
        self.assertEqual(transcription.chave_transcricao('vod', ''),
                         transcription.chave(1, 'vod', 'small', 'cpu', 'int8', 'pt', ''))
        self.assertNotEqual(transcription.chave_transcricao('vod', ''),
                            transcription.chave_transcricao('vod', '', 'en'))

    def amostra(self, idioma, cache_dir, pasta):
        def extrair(cmd, **kwargs):
            with wave.open(cmd[-1], 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b'\0\0' * 16000 * 90)
            return SimpleNamespace(returncode=0, stderr=b'')

        with patch.object(transcription, 'CACHE_DIR', cache_dir), \
                patch.object(execution, 'executar_comando', side_effect=extrair), \
                patch.object(hybrid, 'detectar_segmentos_narrativos', return_value={'picos': [100], 'duracao': 300}), \
                patch.object(hybrid, 'carregar_modelo') as modelo, \
                contextlib.redirect_stdout(io.StringIO()):
            # Com fala: sem nenhuma, cada amostra seria ouvida (e guardada) de novo, sem o detector.
            fala = SimpleNamespace(start=1., end=2., text='stun', words=[])
            modelo.return_value.transcribe.side_effect = lambda *a, **k: (iter([fala]), None)
            hybrid.transcrever_hibrido('cdn', pasta, Execucao(), '', 0, 10, lambda d: None,
                                       entrada='https://twitch.tv/videos/1', modo='picos', idioma=idioma)
        return modelo

    def test_auto_deixa_o_whisper_detectar_e_cache_separa_idiomas(self):
        with tempfile.TemporaryDirectory() as pasta:
            cache = Path(pasta) / 'cache'
            modelo = self.amostra('auto', cache, pasta)
            self.assertIsNone(modelo.return_value.transcribe.call_args.kwargs['language'])
            # O mesmo trecho em outro idioma não reaproveita a transcrição.
            modelo = self.amostra('en', cache, pasta)
            self.assertEqual(modelo.return_value.transcribe.call_args.kwargs['language'], 'en')
            self.assertEqual(len(list((cache / 'amostras').glob('*.json'))), 2)


class CuradoriaTests(unittest.TestCase):
    def test_idioma_e_prioridades_chegam_a_ia(self):
        segmentos = [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'line {i}'} for i in range(4)]
        with patch.object(curation.ollama, 'Client') as cliente, contextlib.redirect_stdout(io.StringIO()):
            cliente.return_value.chat.return_value = {'message': {'content': json.dumps({'momentos': []})}}
            curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(),
                                       idioma='en', foco='Lutas contra chefes')
        enviado = json.loads(cliente.return_value.chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(enviado['idioma_da_live'], 'inglês')
        self.assertEqual(enviado['prioridades_do_criador'], 'Lutas contra chefes')


FALAS = {
    'pt': 'Então, eu não sei o que é isso aqui, mas você tá vendo que ele veio com uma força muito grande pra cima de mim. '
          'Eu tô falando, não é o que eu queria, mas é isso.',
    'en': 'So I was in the middle of the fight and you know what, this is the best thing that we have. '
          'It was not what I wanted to do, but that is it.',
    'es': 'Pero yo no sé qué es eso, está muy fuerte el jefe y los demás no están aquí. '
          'Con una espada como esta, entonces yo lo puedo matar, pero es muy difícil.',
    'fr': 'Mais je ne sais pas ce que c\'est, le boss est très fort et vous êtes dans une mauvaise position. '
          'Je pense que les autres ne sont pas là, on va dans la salle.',
    'de': 'Ich weiß nicht, was das ist, aber der Boss ist so stark und wir haben ein Problem. '
          'Du bist nicht hier, und die anderen sind auch nicht da, ja, das ist es.',
    'it': 'Ma io non so che cosa è questo, il boss è molto forte e gli altri non sono qui. '
          'Per me è una cosa di pazzi, mi ha colpito e ho perso, non è giusto.',
    'ja': 'これはとても強いボスですね。みんなはまだここにいないので、ちょっと待ってください。よし、行きましょう。',
    'ko': '이 보스는 정말 강하네요. 다른 사람들은 아직 여기에 없으니까 조금만 기다려 주세요. 좋아요, 이제 갑시다.',
}


class ReconhecerTests(unittest.TestCase):
    def test_reconhece_cada_idioma_da_lista(self):
        self.assertEqual(set(FALAS), set(IDIOMAS) - {'auto'})
        for codigo, fala in FALAS.items():
            with self.subTest(idioma=codigo):
                self.assertEqual(reconhecer(fala), codigo)

    def test_fala_pouca_ou_vazia_nao_e_reconhecida(self):
        for texto in ('', 'Ok.', 'Vamos lá, pessoal!', '123 !!!'):
            with self.subTest(texto=texto):
                self.assertIsNone(reconhecer(texto))

    def test_nomes_de_jogos_em_ingles_nao_mudam_o_idioma(self):
        self.assertEqual(reconhecer(FALAS['pt'] + ' Path of Exile, The Last of Us, Lord of the Rings.'), 'pt')


if __name__ == '__main__':
    unittest.main()
