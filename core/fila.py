"""Fila de vídeos: roda um depois do outro, sem ninguém por perto.

A fila fica por cima do pipeline: reserva a mesma vez (core/execution.py) e chama a mesma execução,
um vídeo por vez. Cada item guarda uma cópia das opções e do enquadramento de quando foi adicionado;
a Marca do Canal é uma só para todos, fixada ao iniciar, para uma mudança no meio da noite não deixar
os cortes diferentes entre si.

Um vídeo com problema não para a fila. Ela só para sozinha quando o problema valeria para todos os que
restam (IA fora do ar, disco cheio, YouTube recusando a rede); aí o vídeo volta a esperar.
"""
import atexit
import copy
import threading
import time
import uuid

from core import branding, registro
from core.config import DATA_DIR, carregar_config_estudio
from core.energia import manter_acordado
from core.erros import ErroEsperado
from core.execution import finalizar_execucao, marcar_fila, reservar_execucao, solicitar_cancelamento
from core.plataformas import plataforma
from core.resultado import (BLOQUEIO, CANCELADO, CONCLUIDO, DISCO, FALHOU, IA, OUTRO, REDE, TRANSCRICAO,
                            Resultado)
from core.textos import tr
from core.transcription import ler_json, salvar_json, substituir

VERSAO = 1
AGUARDANDO, PROCESSANDO = 'aguardando', 'processando'   # os outros estados são os de core/resultado.py
ESTADOS = (AGUARDANDO, PROCESSANDO, CONCLUIDO, FALHOU, CANCELADO)
#: Por que a fila parou, além dos motivos de core/resultado.py.
PELA_PESSOA = 'pessoa'
MAXIMO_ITENS = 100
#: Vídeo que falhou pela rede: espera isto (s) antes da única nova tentativa, no fim da fila. Uma queda de
#: internet no meio da noite faria todos falharem em segundos, e a nova tentativa logo depois também.
ESPERA_REDE = 10 * 60
#: Quanto (s) esperar entre as tentativas de reservar a vez, quando a Revisão ou outra execução está usando.
ESPERA_VEZ = 1
#: Ao fechar o app, quanto (s) esperar o vídeo em andamento parar.
ESPERA_ENCERRAR = 15
OPCOES = ('max_cortes', 'ignorar_inicio_segundos', 'modo_curadoria', 'termos_jogo', 'limite_amostras', 'idioma',
          'foco', 'trechos', 'juntar')


class ErroFila(ValueError):
    """Pedido que não vale agora; a mensagem é a frase para a tela."""


def _executar(entrada, execucao, enquadramento, marca_de, max_cortes, **opcoes):
    from core.pipeline import executar_pipeline_background
    return executar_pipeline_background(entrada, max_cortes, execucao, enquadramento=enquadramento,
                                        marca_de=marca_de, **opcoes)


def usa_ia(item):
    return item['opcoes'].get('modo_curadoria') != 'manual'


def do_youtube(item):
    return plataforma(item['entrada']) == 'youtube'


def _valido(item):
    return (isinstance(item, dict) and isinstance(item.get('id'), str) and isinstance(item.get('entrada'), str)
            and item.get('estado') in ESTADOS and isinstance(item.get('opcoes'), dict)
            and 'max_cortes' in item['opcoes'] and isinstance(item.get('enquadramento'), dict)
            and isinstance(item.get('cortes'), list))


class Fila:
    def __init__(self, pasta=None, executar=_executar):
        self.pasta = pasta or DATA_DIR / 'fila'
        self._executar = executar
        self._lock = threading.RLock()
        #: Acorda a fila que está esperando (a vez, a rede) quando algo muda.
        self._sinal = threading.Event()
        self._itens = None
        self._thread = None
        self._execucao = None
        self._em_curso = None      # id do vídeo em processamento
        self._esperando = None     # 'vez' ou 'rede'
        self._pausar_depois = self._parar = False
        self._sem_ia = self._sem_youtube = None   # a frase do problema, quando ele apareceu nesta rodada
        self._pausa = None         # {'motivo', 'mensagem'}: por que parou com vídeos esperando
        self._rodada = {'feitos': 0, 'cortes': 0, 'falhas': 0}

    # ------------------------------------------------------------------ arquivo
    @property
    def arquivo(self):
        return self.pasta / 'fila.json'

    @property
    def copia(self):
        """A última lista salva por inteiro, para quando o arquivo principal se estraga."""
        return self.pasta / 'fila.copia.json'

    @staticmethod
    def _ler(arquivo):
        """Os itens salvos no arquivo, ou None se ele não serve (ausente, estragado, de outra versão)."""
        dados = ler_json(arquivo)
        itens = dados.get('itens') if isinstance(dados, dict) and dados.get('versao') == VERSAO else None
        return itens if isinstance(itens, list) else None

    def _carregar(self):
        """A lista salva, lida uma vez. O vídeo que estava no meio quando o app fechou volta a esperar."""
        if self._itens is not None:
            return self._itens
        itens = self._ler(self.arquivo)
        if itens is None:
            if self.arquivo.exists():
                # Não serve para esta versão (ou está cortado): guarda à parte em vez de escrever por cima.
                registro.aviso('arquivos', '[Fila] A lista salva não pôde ser lida; ela foi guardada em fila.antiga.json.')
                substituir(self.arquivo, self.pasta / 'fila.antiga.json')
            itens = self._ler(self.copia) or []
            if itens:
                registro.aviso('arquivos', f'[Fila] A lista voltou da cópia, com {len(itens)} vídeo(s).')
        self._itens = [item for item in itens if _valido(item)]
        for item in self._itens:
            if item['estado'] == PROCESSANDO:
                item.update(estado=AGUARDANDO, interrompido=True)
        return self._itens

    def _salvar(self):
        dados = {'versao': VERSAO, 'itens': self._itens}
        salvar_json(self.arquivo, dados)
        # Só depois do principal estar no disco: em qualquer momento, pelo menos um dos dois está inteiro.
        try:
            salvar_json(self.copia, dados)
        except OSError as erro:
            registro.aviso('arquivos', f'[Fila] A cópia da lista não foi salva: {erro}')

    def _salvar_rodando(self):
        """No meio da noite, um disco cheio não pode derrubar a fila: a lista em memória continua valendo."""
        try:
            self._salvar()
        except OSError as erro:
            registro.aviso('arquivos', f'[Fila] A lista não foi salva: {erro}')

    # ------------------------------------------------------------------ lista
    def _achar(self, identificador, livre=True):
        item = next((i for i in self._carregar() if i['id'] == identificador), None)
        if item is None:
            raise ErroFila(tr('fila.ausente'))
        if livre and item['estado'] == PROCESSANDO:
            raise ErroFila(tr('fila.em_uso'))
        return item

    def _alterar(self, mudanca):
        """Aplica a mudança e salva; se não salvar, a lista em memória volta ao que era."""
        antes = copy.deepcopy(self._carregar())
        try:
            resultado = mudanca()
            self._salvar()
        except Exception:
            self._itens = antes
            raise
        self._sinal.set()
        return resultado

    def adicionar(self, entrada, opcoes, enquadramento=None):
        with self._lock:
            if len(self._carregar()) >= MAXIMO_ITENS:
                raise ErroFila(tr('fila.cheia', maximo=MAXIMO_ITENS))
            item = {'id': uuid.uuid4().hex, 'entrada': entrada, 'estado': AGUARDANDO,
                    'opcoes': {c: copy.deepcopy(opcoes[c]) for c in OPCOES if c in opcoes},
                    'enquadramento': copy.deepcopy(enquadramento or carregar_config_estudio()),
                    'cortes': [], 'motivo': None, 'mensagem': '', 'adicionado_em': time.time()}

            def incluir():
                self._abrir_lote()
                self._itens.append(item)
            self._alterar(incluir)
            return copy.deepcopy(item)

    def editar(self, identificador, entrada, opcoes, enquadramento=None):
        """Troca o vídeo, as opções e o enquadramento de um item, no mesmo lugar da lista. Um vídeo que já
        terminou volta a esperar, com as escolhas novas. Sem enquadramento, fica o que o item já tinha."""
        with self._lock:
            item = self._achar(identificador)

            def mudar():
                if item['estado'] != AGUARDANDO:
                    self._repor(item)
                if entrada != item['entrada']:
                    # Outro vídeo no lugar: o que se sabia do anterior não vale para ele.
                    self._devolver(item)
                    item['cortes'] = []
                item.update(entrada=entrada, opcoes={c: copy.deepcopy(opcoes[c]) for c in OPCOES if c in opcoes})
                if enquadramento:
                    item['enquadramento'] = copy.deepcopy(enquadramento)
            self._alterar(mudar)

    def remover(self, identificador):
        with self._lock:
            self._achar(identificador)
            self._alterar(lambda: self._itens.__setitem__(
                slice(None), [i for i in self._itens if i['id'] != identificador]))

    def mover(self, identificador, posicao):
        """Põe o vídeo na posição (a partir de 0) da lista inteira."""
        with self._lock:
            item = self._achar(identificador)

            def trocar():
                self._itens.remove(item)
                self._itens.insert(max(0, min(posicao, len(self._itens))), item)
            self._alterar(trocar)

    def repetir(self, identificador):
        """Um vídeo que já terminou (bem ou mal) volta a esperar; os cortes que ele deu ficam na Galeria."""
        with self._lock:
            item = self._achar(identificador)
            self._alterar(lambda: self._repor(item))

    def limpar(self):
        """Tira da lista os vídeos concluídos. Os cortes não são tocados."""
        with self._lock:
            self._carregar()
            self._alterar(lambda: self._itens.__setitem__(
                slice(None), [i for i in self._itens if i['estado'] != CONCLUIDO]))

    def _abrir_lote(self):
        """Um vídeo novo numa fila que já tinha terminado começa outra: os de antes ficam como ``anterior``.
        Pausar e continuar não: com alguém esperando, a fila ainda é a mesma."""
        if not any(i['estado'] in (AGUARDANDO, PROCESSANDO) for i in self._itens):
            for item in self._itens:
                item['anterior'] = True

    def _repor(self, item):
        """Um vídeo que já terminou entra na fila atual: no lugar dele, ou no fim, se era de uma fila anterior."""
        if item.get('anterior'):
            self._itens.remove(item)
            self._itens.append(item)
        self._abrir_lote()
        item.pop('anterior', None)
        self._devolver(item)

    @staticmethod
    def _devolver(item):
        item.update(estado=AGUARDANDO, motivo=None, mensagem='')
        for campo in ('interrompido', 'tentou_rede', 'repetir_em'):
            item.pop(campo, None)

    def status(self):
        with self._lock:
            itens = copy.deepcopy(self._carregar())
            lote = [i for i in itens if not i.get('anterior')]
            feitos = sum(i['estado'] not in (AGUARDANDO, PROCESSANDO) for i in lote)
            return {'itens': itens, 'rodando': self.rodando, 'em_curso': self._em_curso, 'esperando': self._esperando,
                    'pausar_depois': self._pausar_depois, 'parando': self._parar and self.rodando,
                    'posicao': feitos + 1 if self._em_curso else feitos,
                    'total': len(lote),
                    'pausa': dict(self._pausa) if self._pausa else None, 'rodada': dict(self._rodada)}

    # ------------------------------------------------------------------ controle
    @property
    def rodando(self):
        return self._thread is not None

    @property
    def pasta_marca(self):
        return self.pasta / 'marca'

    def iniciar(self):
        """Começa (ou continua) a fila. A marca salva neste momento vale para todos os vídeos."""
        with self._lock:
            if self.rodando:
                raise ErroFila(tr('fila.rodando'))
            itens = self._carregar()
            if not any(i['estado'] == AGUARDANDO for i in itens):
                raise ErroFila(tr('fila.vazia'))

            def preparar():
                for item in itens:
                    if item['estado'] == AGUARDANDO:
                        self._devolver(item)
            branding.copiar(self.pasta_marca)
            self._alterar(preparar)
            self._pausar_depois = self._parar = False
            self._sem_ia = self._sem_youtube = self._pausa = None
            self._rodada = {'feitos': 0, 'cortes': 0, 'falhas': 0}
            marcar_fila(True)
            self._thread = threading.Thread(target=self._rodar, name='fila', daemon=True)
            atexit.register(self.encerrar)
            self._thread.start()

    def pausar(self, ativo=True):
        """Pausar depois deste vídeo (ou desistir da pausa). O vídeo em andamento vai até o fim."""
        with self._lock:
            if not self.rodando:
                raise ErroFila(tr('fila.parada'))
            self._pausar_depois = ativo
            self._sinal.set()

    def parar(self):
        """Parar agora: interrompe o vídeo em andamento, que volta a esperar. Devolve se havia o que parar."""
        with self._lock:
            if not self.rodando:
                return False
            self._parar = True
            if self._em_curso:
                solicitar_cancelamento(self._execucao)
            self._sinal.set()
            return True

    def encerrar(self):
        """O app está fechando: para e espera o FFmpeg do vídeo em andamento terminar."""
        thread = self._thread
        if self.parar() and thread is not threading.current_thread():
            thread.join(ESPERA_ENCERRAR)

    # ------------------------------------------------------------------ execução
    def _rodar(self):
        registro.atividade('pipeline', '[Fila] Iniciada.')
        try:
            # Do primeiro ao último, inclusive as esperas: sem isto o Windows suspenderia entre dois vídeos.
            with manter_acordado():
                while (item := self._proximo()) is not None:
                    self._processar(item)
        except Exception as erro:
            registro.erro('pipeline', f'[Fila] Parou por uma falha inesperada: {erro}', erro)
            with self._lock:
                self._pausa = {'motivo': OUTRO, 'mensagem': tr('api.erro_inesperado')}
        finally:
            atexit.unregister(self.encerrar)
            with self._lock:
                if self._thread is threading.current_thread():
                    self._fechar()

    def _fechar(self):
        self._thread = self._esperando = None
        self._pausar_depois = self._parar = False
        marcar_fila(False)
        r = self._rodada
        registro.atividade('pipeline', f"[Fila] Encerrada: {r['feitos']} vídeo(s), {r['cortes']} corte(s), {r['falhas']} falha(s)."
                           + (f" Motivo da parada: {self._pausa['motivo']}." if self._pausa else ''))

    def _proximo(self):
        """O próximo vídeo, já com a vez reservada em ``self._execucao``; None quando a fila deve parar."""
        while True:
            with self._lock:
                self._sinal.clear()
                item, espera = self._escolher()
                if item is None and not espera:
                    self._fechar()
                    return None
                if item is not None:
                    execucao = reservar_execucao()
                    if execucao is not None:
                        self._execucao, self._em_curso, self._esperando = execucao, item['id'], None
                        item.update(estado=PROCESSANDO, inicio=time.time())
                        self._salvar_rodando()
                        return item
                    # A Revisão, o CapCut ou uma execução avulsa está usando a vez.
                    self._esperando, espera = 'vez', ESPERA_VEZ
                else:
                    self._esperando = 'rede'
            self._sinal.wait(espera)

    def _escolher(self):
        """(vídeo, espera em segundos). Sem os dois, a fila acabou ou parou, e ``_pausa`` diz o motivo."""
        esperando = [i for i in self._itens if i['estado'] == AGUARDANDO]
        if self._pausa or not esperando:
            return None, 0
        if self._parar or self._pausar_depois:
            self._pausa = {'motivo': PELA_PESSOA, 'mensagem': ''}
            return None, 0
        # Sem IA, só seguem os trechos marcados à mão; com o YouTube recusando a rede, os das outras plataformas.
        possiveis = [i for i in esperando
                     if not (self._sem_ia and usa_ia(i)) and not (self._sem_youtube and do_youtube(i))]
        if not possiveis:
            motivo, mensagem = (IA, self._sem_ia) if self._sem_ia else (BLOQUEIO, self._sem_youtube)
            self._pausa = {'motivo': motivo, 'mensagem': mensagem}
            return None, 0
        novos = [i for i in possiveis if 'repetir_em' not in i]
        if novos:
            return novos[0], 0
        proximo = min(possiveis, key=lambda i: i['repetir_em'])
        falta = proximo['repetir_em'] - time.time()
        # O relógio do PC pode ter sido acertado: nunca espera mais do que uma espera inteira.
        return (None, min(falta, ESPERA_REDE)) if falta > 0 else (proximo, 0)

    def _processar(self, item):
        execucao = self._execucao
        registro.atividade('pipeline', f"[Fila] Vídeo {self._rodada['feitos'] + 1} ({plataforma(item['entrada'])}).")
        try:
            resultado = self._executar(item['entrada'], execucao, copy.deepcopy(item['enquadramento']),
                                       self.pasta_marca, **copy.deepcopy(item['opcoes']))
        except Exception as erro:
            esperado = isinstance(erro, ErroEsperado)
            registro.erro('pipeline', f'[Fila] O vídeo falhou fora do pipeline: {erro}', None if esperado else erro)
            resultado = Resultado(FALHOU, [], OUTRO, str(erro) if esperado else tr('api.erro_inesperado'))
        finally:
            finalizar_execucao(execucao)
        with self._lock:
            self._em_curso = None
            self._registrar(item, resultado)
            self._salvar_rodando()

    def _registrar(self, item, resultado):
        """Anota como o vídeo terminou e decide o que acontece com os próximos."""
        saiu_corte = bool(resultado.cortes)
        item['cortes'] = list(dict.fromkeys([*item['cortes'], *resultado.cortes]))
        self._rodada['cortes'] += len(resultado.cortes)
        item.update(fim=time.time(), motivo=resultado.motivo, mensagem=resultado.mensagem)
        situacao = resultado.situacao
        # ``volta``: o vídeo espera de novo. Se já tinha dado cortes, recomeçar repete esses cortes na Galeria:
        # por isso só volta assim quando é a pessoa que vai continuar a fila, e o item avisa (``interrompido``).
        volta = False
        if situacao == CANCELADO:
            # "Parar agora" (e fechar o app) devolve o vídeo; o Cancelar da tela é desistir deste vídeo.
            volta = self._parar
            if not self._parar:
                self._pausa = {'motivo': PELA_PESSOA, 'mensagem': ''}
        elif situacao == FALHOU:
            mensagem = resultado.mensagem or tr('api.erro_inesperado')
            if resultado.motivo in (DISCO, TRANSCRICAO):
                self._pausa, volta = {'motivo': resultado.motivo, 'mensagem': mensagem}, True
            elif resultado.motivo == IA and usa_ia(item):
                self._sem_ia, volta = mensagem, True
            elif resultado.motivo == BLOQUEIO and do_youtube(item):
                self._sem_youtube, volta = mensagem, True
            elif resultado.motivo == REDE and not saiu_corte and not item.get('tentou_rede'):
                item.update(tentou_rede=True, repetir_em=time.time() + ESPERA_REDE)
                volta = True
        if volta:
            item.update(estado=AGUARDANDO, **({'interrompido': True} if saiu_corte else {}))
            return
        item['estado'] = situacao
        item.pop('repetir_em', None)
        self._rodada['feitos'] += 1
        self._rodada['falhas'] += situacao == FALHOU


fila = Fila()
