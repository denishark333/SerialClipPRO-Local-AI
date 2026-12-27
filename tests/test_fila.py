"""Fila de vídeos (core/fila.py): um depois do outro, e o que acontece quando algo falha sem ninguém por perto."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from core import branding, estudio, execution, fila as modulo
from core import resultado as r
from core.execution import finalizar_execucao, liberar_manutencao, reservar_execucao, reservar_manutencao, solicitar_cancelamento
from core.fila import AGUARDANDO, PELA_PESSOA, ErroFila, Fila

TWITCH, KICK, YOUTUBE = 'https://www.twitch.tv/videos/{}', 'https://kick.com/canal/videos/{}', 'https://youtu.be/{}'
OK = r.Resultado(r.CONCLUIDO, ['a.mp4'])


def falha(motivo, cortes=()):
    return r.Resultado(r.FALHOU, list(cortes), motivo, f'frase de {motivo}')


class Base(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        for alvo, nome, valor in ((branding, 'BRAND_DIR', self.pasta / 'marca_salva'), (modulo, 'ESPERA_REDE', .05),
                                  (modulo, 'ESPERA_VEZ', .01)):
            troca = patch.object(alvo, nome, valor)
            troca.start()
            self.addCleanup(troca.stop)
        self.chamadas = []
        self.respostas = {}
        self.fila = self.nova()

    def nova(self):
        fila = Fila(self.pasta / 'fila', self.executar)
        self.addCleanup(fila.encerrar)
        return fila

    def executar(self, entrada, execucao, enquadramento, marca_de, **opcoes):
        self.chamadas.append({'entrada': entrada, 'enquadramento': enquadramento, 'marca': marca_de, **opcoes})
        resposta = self.respostas.get(entrada, OK)
        if isinstance(resposta, list):
            resposta = resposta.pop(0)
        if callable(resposta):
            resposta = resposta(execucao)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    def por(self, *entradas, fila=None, **opcoes):
        return [(fila or self.fila).adicionar(e, {'max_cortes': 5, 'modo_curadoria': 'hibrido', **opcoes},
                                              estudio.padrao())['id'] for e in entradas]

    def ate(self, condicao, o_que):
        limite = time.monotonic() + 5
        while not condicao():
            self.assertLess(time.monotonic(), limite, f'não aconteceu: {o_que}')
            time.sleep(.005)

    def rodar(self, fila=None):
        fila = fila or self.fila
        fila.iniciar()
        self.ate(lambda: not fila.rodando, 'a fila terminar')
        return fila.status()

    def ordem(self):
        return [c['entrada'] for c in self.chamadas]

    @staticmethod
    def estados(status):
        return [i['estado'] for i in status['itens']]


class OrdemTests(Base):
    def test_todos_em_ordem_e_o_resumo(self):
        self.por('a.mp4', 'b.mp4', 'c.mp4')
        self.respostas['b.mp4'] = r.Resultado(r.CONCLUIDO, [], r.SEM_CORTES, 'nada')
        status = self.rodar()
        self.assertEqual(self.ordem(), ['a.mp4', 'b.mp4', 'c.mp4'])
        self.assertEqual(self.estados(status), [r.CONCLUIDO] * 3)
        self.assertEqual(status['itens'][1]['motivo'], r.SEM_CORTES)
        self.assertEqual((status['rodada'], status['pausa']), ({'feitos': 3, 'cortes': 2, 'falhas': 0}, None))
        self.assertFalse(execution.operacao_em_andamento())

    def test_cada_video_leva_as_suas_opcoes_e_o_seu_enquadramento(self):
        outro = {**estudio.padrao(), 'crop_webcam': {'x': 1, 'y': 1, 'w': 20, 'h': 20}}
        self.fila.adicionar('a.mp4', {'max_cortes': 5, 'idioma': 'pt'}, estudio.padrao())
        self.fila.adicionar('b.mp4', {'max_cortes': 9, 'idioma': 'en', 'desconhecida': 1}, outro)
        outro['crop_webcam']['x'] = 50   # mexer na tela depois não muda o que está na fila
        self.rodar()
        a, b = self.chamadas
        self.assertEqual((a['max_cortes'], a['idioma'], b['max_cortes'], b['idioma']), (5, 'pt', 9, 'en'))
        self.assertEqual((a['enquadramento']['crop_webcam']['x'], b['enquadramento']['crop_webcam']['x']), (60, 1))
        self.assertNotIn('desconhecida', b)

    def test_uma_marca_so_mesmo_se_mudar_no_meio(self):
        branding.salvar(branding.MarcaConfig(altura_legenda=30))
        vistas = []

        def mudar(_):
            vistas.append(branding.config_legenda(self.fila.pasta_marca)['altura_legenda'])
            branding.salvar(branding.MarcaConfig(altura_legenda=80))
            return OK
        self.respostas = {'a.mp4': mudar, 'b.mp4': mudar}
        self.por('a.mp4', 'b.mp4')
        self.rodar()
        self.assertEqual(vistas, [30, 30])

    def test_mover_remover_repetir_e_limpar(self):
        a, b, c = self.por('a.mp4', 'b.mp4', 'c.mp4')
        self.fila.mover(c, 0)
        self.fila.remover(a)
        self.assertEqual([i['id'] for i in self.fila.status()['itens']], [c, b])
        self.rodar()
        self.fila.repetir(b)
        self.fila.limpar()
        status = self.fila.status()
        self.assertEqual([(i['id'], i['estado'], i['cortes']) for i in status['itens']], [(b, AGUARDANDO, ['a.mp4'])])
        with self.assertRaises(ErroFila):
            self.fila.remover(a)

    def test_a_fila_nova_nao_conta_a_que_ja_terminou(self):
        a, b = self.por('a.mp4', 'b.mp4')
        self.rodar()
        c, d = self.por('c.mp4', 'd.mp4')

        def anteriores():
            return [i['id'] for i in self.nova().status()['itens'] if i.get('anterior')]   # fica salvo
        self.assertEqual(anteriores(), [a, b])
        self.assertEqual(self.fila.status()['total'], 2)
        # De uma fila anterior, "rodar de novo" entra no fim da atual.
        self.fila.repetir(a)
        self.assertEqual((anteriores(), [i['id'] for i in self.fila.status()['itens']]), ([b], [b, c, d, a]))
        # Pausar e continuar é a mesma fila.
        self.respostas['c.mp4'] = lambda _: self.fila.pausar() or OK
        self.rodar()
        status = self.fila.status()
        self.assertEqual((anteriores(), status['posicao'], status['total']), ([b], 1, 3))

    def test_editar_no_mesmo_lugar_e_terminado_volta_a_esperar(self):
        self.respostas['b.mp4'] = falha(r.OUTRO)
        self.por('a.mp4', 'b.mp4', 'c.mp4')
        self.rodar()
        _, b, _ = self.fila.status()['itens']
        self.fila.editar(b['id'], 'b.mp4', {'max_cortes': 7}, {'foco_conteudo': 12})
        item = self.fila.status()['itens'][1]
        self.assertEqual((item['id'], item['estado'], item['mensagem']), (b['id'], AGUARDANDO, ''))
        self.assertEqual((item['opcoes'], item['enquadramento']), ({'max_cortes': 7}, {'foco_conteudo': 12}))
        self.fila.editar(b['id'], 'd.mp4', {'max_cortes': 3})
        item = self.nova().status()['itens'][1]
        self.assertEqual((item['entrada'], item['enquadramento']), ('d.mp4', {'foco_conteudo': 12}))

    def test_adicionar_com_a_fila_rodando_entra_na_mesma_rodada(self):
        def mais_um(_):
            self.por('b.mp4')
            return OK
        self.respostas['a.mp4'] = mais_um
        self.por('a.mp4')
        self.assertEqual(self.rodar()['rodada']['feitos'], 2)

    def test_fila_vazia_nao_inicia(self):
        with self.assertRaises(ErroFila):
            self.fila.iniciar()


class FalhaTests(Base):
    def test_um_video_com_problema_nao_para_os_outros(self):
        for problema in (falha(r.VIDEO), falha(r.OUTRO), RuntimeError('defeito')):
            with self.subTest(problema):
                self.fila = Fila(self.pasta / str(id(problema)), self.executar)
                self.respostas = {'a.mp4': problema}
                self.por('a.mp4', 'b.mp4')
                status = self.rodar()
                self.assertEqual(self.estados(status), [r.FALHOU, r.CONCLUIDO])
                self.assertTrue(status['itens'][0]['mensagem'])
                self.assertIsNone(status['pausa'])

    def test_rede_tenta_uma_vez_no_fim(self):
        self.respostas = {'a.mp4': [falha(r.REDE), OK], 'b.mp4': falha(r.REDE)}
        self.por('a.mp4', 'b.mp4', 'c.mp4')
        status = self.rodar()
        self.assertEqual(self.ordem(), ['a.mp4', 'b.mp4', 'c.mp4', 'a.mp4', 'b.mp4'])
        self.assertEqual(self.estados(status), [r.CONCLUIDO, r.FALHOU, r.CONCLUIDO])
        self.assertEqual(status['rodada'], {'feitos': 3, 'cortes': 2, 'falhas': 1})

    def test_rede_que_caiu_depois_de_sair_corte_nao_repete_sozinha(self):
        self.respostas['a.mp4'] = falha(r.REDE, ['um.mp4'])
        self.por('a.mp4')
        status = self.rodar()
        self.assertEqual((len(self.chamadas), status['itens'][0]['estado'], status['itens'][0]['cortes']),
                         (1, r.FALHOU, ['um.mp4']))

    def test_faltou_um_corte_mostra_o_problema_sem_parar_nem_repetir(self):
        self.respostas['a.mp4'] = falha(r.PARCIAL, ['um.mp4', 'tres.mp4'])
        self.por('a.mp4', 'b.mp4')
        status = self.rodar()
        self.assertEqual((len(self.chamadas), self.estados(status), status['pausa']), (2, [r.FALHOU, r.CONCLUIDO], None))
        self.assertEqual((status['itens'][0]['cortes'], status['itens'][0]['mensagem']),
                         (['um.mp4', 'tres.mp4'], 'frase de parcial'))

    def test_youtube_bloqueado_segue_com_as_outras_plataformas(self):
        y1, y2, t, k = YOUTUBE.format(1), YOUTUBE.format(2), TWITCH.format(1), KICK.format(1)
        self.respostas[y1] = falha(r.BLOQUEIO)
        self.por(y1, y2, t, k)
        status = self.rodar()
        self.assertEqual(self.ordem(), [y1, t, k])
        self.assertEqual(self.estados(status), [AGUARDANDO, AGUARDANDO, r.CONCLUIDO, r.CONCLUIDO])
        self.assertEqual(status['pausa'], {'motivo': r.BLOQUEIO, 'mensagem': 'frase de bloqueio'})

    def test_ia_fora_do_ar_pausa_e_continuar_funciona(self):
        self.respostas['b.mp4'] = [falha(r.IA), OK]
        self.por('a.mp4', 'b.mp4', 'c.mp4')
        self.por('m.mp4', modo_curadoria='manual')
        status = self.rodar()
        # Os trechos marcados à mão não precisam da IA.
        self.assertEqual(self.ordem(), ['a.mp4', 'b.mp4', 'm.mp4'])
        self.assertEqual(status['pausa']['motivo'], r.IA)
        self.assertEqual(self.estados(status), [r.CONCLUIDO, AGUARDANDO, AGUARDANDO, r.CONCLUIDO])
        self.assertEqual(self.estados(self.rodar()), [r.CONCLUIDO] * 4)

    def test_problema_geral_num_video_que_nao_depende_dele_nao_repete_para_sempre(self):
        self.respostas = {'m.mp4': falha(r.IA), 'l.mp4': falha(r.BLOQUEIO)}
        self.por('m.mp4', 'l.mp4', modo_curadoria='manual')
        self.assertEqual(self.estados(self.rodar()), [r.FALHOU, r.FALHOU])
        self.assertEqual(len(self.chamadas), 2)

    def test_disco_cheio_pausa_na_hora(self):
        self.respostas['a.mp4'] = falha(r.DISCO, ['um.mp4'])
        self.por('a.mp4', 'b.mp4')
        status = self.rodar()
        self.assertEqual((self.ordem(), status['pausa']['motivo']), (['a.mp4'], r.DISCO))
        self.assertEqual(self.estados(status), [AGUARDANDO, AGUARDANDO])
        self.assertTrue(status['itens'][0]['interrompido'])

    def test_lista_que_nao_salva_nao_derruba_a_noite(self):
        self.por('a.mp4', 'b.mp4')
        original = modulo.salvar_json
        with patch.object(modulo, 'salvar_json', side_effect=[original(self.fila.arquivo, {}), *[OSError('cheio')] * 9]):
            status = self.rodar()
        self.assertEqual(self.estados(status), [r.CONCLUIDO] * 2)


class ControleTests(Base):
    def segurar(self, entrada='a.mp4'):
        """Um vídeo que só termina quando ``soltar`` é acionado, ou quando é cancelado."""
        self.soltar = threading.Event()

        def esperar(execucao):
            while not self.soltar.is_set():
                if execucao.cancelamento.is_set():
                    return r.Resultado(r.CANCELADO, [])
                time.sleep(.005)
            return OK
        self.respostas[entrada] = esperar
        self.addCleanup(self.soltar.set)

    def comecar(self, *entradas):
        self.segurar()
        ids = self.por(*entradas)
        self.fila.iniciar()
        self.ate(lambda: self.chamadas, 'o primeiro vídeo começar')
        return ids

    def terminar(self):
        self.ate(lambda: not self.fila.rodando, 'a fila parar')
        return self.fila.status()

    def test_pausar_depois_deste_video_libera_a_revisao(self):
        self.comecar('a.mp4', 'b.mp4')
        self.assertFalse(reservar_manutencao())
        self.fila.pausar()
        self.soltar.set()
        status = self.terminar()
        self.assertEqual((self.estados(status), status['pausa']['motivo']), ([r.CONCLUIDO, AGUARDANDO], PELA_PESSOA))
        self.assertTrue(reservar_manutencao())
        liberar_manutencao()

    def test_parar_agora_devolve_o_video(self):
        ids = self.comecar('a.mp4', 'b.mp4')
        with self.assertRaises(ErroFila):
            self.fila.remover(ids[0])
        self.assertTrue(self.fila.parar())
        status = self.terminar()
        self.assertEqual((self.estados(status), status['pausa']['motivo'], self.ordem()),
                         ([AGUARDANDO] * 2, PELA_PESSOA, ['a.mp4']))

    def test_cancelar_na_tela_desiste_do_video_e_pausa(self):
        self.comecar('a.mp4', 'b.mp4')
        solicitar_cancelamento()
        status = self.terminar()
        self.assertEqual((self.estados(status), status['pausa']['motivo']), ([r.CANCELADO, AGUARDANDO], PELA_PESSOA))

    def test_posicao_e_app_ocupado_enquanto_roda(self):
        self.comecar('a.mp4', 'b.mp4')
        status = self.fila.status()
        self.assertEqual((status['posicao'], status['total'], status['rodando']), (1, 2, True))
        self.assertTrue(execution.operacao_em_andamento())
        with self.assertRaises(ErroFila):
            self.fila.iniciar()

    def test_espera_a_execucao_avulsa_terminar_e_parar_nao_mexe_nela(self):
        avulsa = reservar_execucao()
        try:
            self.por('a.mp4')
            self.fila.iniciar()
            self.ate(lambda: self.fila.status()['esperando'] == 'vez', 'esperar a vez')
            self.fila.parar()
            self.terminar()
            self.assertFalse(avulsa.cancelamento.is_set())
            self.fila.iniciar()
            self.ate(lambda: self.fila.status()['esperando'] == 'vez', 'esperar a vez')
            self.assertEqual(self.chamadas, [])
        finally:
            finalizar_execucao(avulsa)
        self.assertEqual(self.estados(self.terminar()), [r.CONCLUIDO])

    def test_pausar_durante_a_espera_da_rede_nao_fica_preso(self):
        with patch.object(modulo, 'ESPERA_REDE', 600):
            self.respostas['a.mp4'] = falha(r.REDE)
            self.por('a.mp4')
            self.fila.iniciar()
            self.ate(lambda: self.fila.status()['esperando'] == 'rede', 'esperar a rede')
            self.fila.pausar()
            self.assertEqual(self.terminar()['pausa']['motivo'], PELA_PESSOA)

    def test_o_windows_fica_acordado_da_primeira_a_ultima(self):
        pedidos = []
        with patch('core.energia._definir_estado', side_effect=lambda f: pedidos.append(f) or True):
            from core.energia import manter_acordado

            def video(_):
                with manter_acordado():
                    return OK
            self.respostas = {'a.mp4': video, 'b.mp4': video}
            self.por('a.mp4', 'b.mp4')
            self.rodar()
            self.ate(lambda: len(pedidos) == 2, 'retirar o pedido')
        self.assertEqual(len(pedidos), 2)


class ArquivoTests(Base):
    def test_app_encerrado_no_meio_volta_com_a_lista(self):
        self.por('a.mp4', 'b.mp4')
        dados = json.loads(self.fila.arquivo.read_text(encoding='utf-8'))
        dados['itens'][0]['estado'] = 'processando'
        self.fila.arquivo.write_text(json.dumps(dados), encoding='utf-8')
        status = self.nova().status()
        self.assertEqual(self.estados(status), [AGUARDANDO] * 2)
        self.assertTrue(status['itens'][0]['interrompido'])
        self.assertFalse(status['rodando'])   # não recomeça sozinha

    def test_arquivo_estragado_e_guardado_a_parte(self):
        self.fila.pasta.mkdir(parents=True)
        self.fila.arquivo.write_text('{"versao": 1, "itens": [', encoding='utf-8')
        fila = self.nova()
        self.por('a.mp4', fila=fila)
        self.assertEqual(len(self.nova().status()['itens']), 1)
        self.assertIn('"itens": [', (fila.pasta / 'fila.antiga.json').read_text(encoding='utf-8'))

    def test_pc_desligado_ao_salvar_a_lista_volta_da_copia(self):
        self.por('a.mp4', 'b.mp4')
        tamanho = self.fila.arquivo.stat().st_size
        for estrago in (bytes(tamanho), b'', None):   # zerado, vazio, sumido
            with self.subTest(estrago=estrago and 'zerado'):
                if estrago is None:
                    self.fila.arquivo.unlink()
                else:
                    self.fila.arquivo.write_bytes(estrago)
                fila = self.nova()
                self.assertEqual([item['entrada'] for item in fila.status()['itens']], ['a.mp4', 'b.mp4'])
                fila._salvar()   # volta a ter os dois arquivos inteiros

    def test_copia_que_nao_salva_nao_impede_a_lista(self):
        salvar = modulo.salvar_json

        def so_o_principal(caminho, dados):
            if caminho.name == 'fila.copia.json':
                raise OSError('cheio')
            salvar(caminho, dados)
        with patch.object(modulo, 'salvar_json', so_o_principal):
            self.por('a.mp4')
        self.assertEqual(len(self.nova().status()['itens']), 1)

    def test_se_nao_salvar_a_lista_nao_muda(self):
        with patch.object(modulo, 'salvar_json', side_effect=OSError('cheio')), self.assertRaises(OSError):
            self.por('a.mp4')
        self.assertEqual(self.fila.status()['itens'], [])


class RotasTests(Base):
    def test_do_adicionar_ao_fim(self):
        from api import fila as rotas
        from main import app
        video = self.pasta / 'live.mp4'
        video.write_bytes(b'x')
        with patch.object(rotas, 'fila', self.fila):
            cliente = TestClient(app, base_url='http://127.0.0.1')
            self.assertEqual(cliente.post('/api/fila/iniciar').status_code, 409)
            self.assertEqual(cliente.post('/api/fila/itens', json={'entrada': 'Z:/nao-existe.mp4'}).status_code, 422)
            status = cliente.post('/api/fila/itens', json={
                'entrada': str(video), 'modo_curadoria': 'manual', 'trechos': [{'inicio': 1, 'fim': 9}]}).json()
            identificador = status['itens'][0]['id']
            cliente.post('/api/fila/itens', json={'entrada': TWITCH.format(7)})
            self.assertEqual(cliente.post(f'/api/fila/itens/{identificador}/mover', json={'posicao': 1}).status_code, 200)
            area = {'x': 60, 'y': 55, 'w': 35, 'h': 35}
            quadro = {'modo_estudio_ativo': True, 'foco_conteudo': 30, 'crop_webcam': area, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}}
            editado = cliente.put(f"/api/fila/itens/{identificador}", json={
                'entrada': str(video), 'modo_curadoria': 'manual', 'trechos': [{'inicio': 2, 'fim': 9}], 'enquadramento': quadro}).json()
            self.assertEqual(editado['itens'][1]['enquadramento']['crop_webcam'], area)
            self.assertTrue(editado['itens'][1]['enquadramento']['enquadramento_feito'])
            self.assertNotIn('enquadramento', editado['itens'][1]['opcoes'])
            self.assertEqual(cliente.put('/api/fila/itens/x', json={'entrada': str(video)}).status_code, 409)
            self.assertEqual(cliente.post('/api/fila/iniciar').status_code, 200)
            self.ate(lambda: not cliente.get('/api/fila').json()['rodando'], 'a fila terminar')
            self.assertEqual(self.ordem(), [TWITCH.format(7), str(video)])
            self.assertEqual(self.chamadas[1]['trechos'], [{'inicio': 2.0, 'fim': 9.0}])
            self.assertEqual(cliente.post('/api/fila/pausar', json={}).status_code, 409)
            self.assertEqual(cliente.delete(f'/api/fila/itens/{identificador}').status_code, 200)
            self.assertEqual(cliente.post('/api/fila/limpar').json()['itens'], [])


if __name__ == '__main__':
    unittest.main()
