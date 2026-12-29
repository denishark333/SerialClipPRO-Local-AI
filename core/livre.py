"""Modo Livre: a pessoa sobe os takes gravados no celular e o app monta o vídeo sozinho.

Aqui ficam a lista de takes (na ordem do vídeo, guardada na pasta "livre" dos dados do app) e a montagem. A montagem
usa a mesma execução do Pipeline: os takes viram um vídeo só, sem silêncios (core/takes.py), as cenas que a fala pede
entram na imagem (core/cenas.py), e daí em diante a legenda, a Marca do Canal, a Galeria e a base da Revisão são as de
qualquer corte.
"""
import copy
import os
import subprocess
import threading
import uuid
from pathlib import Path

from core import cenas, cenas_fala, estudio, idiomas, interface, registro, takes
from core.config import DATA_DIR, PASTA_DESTINO, estado_lock, estado_pipeline, atualizar_estado, formatar_tempo
from core.disco import conferir_espaco
from core.erros import ErroEsperado, ErroFFmpeg, com_motivo
from core.execution import PipelineCancelado, executar_comando, solicitar_cancelamento
from core.resultado import CANCELADO
from core.textos import tr
from core.transcription import ler_json, salvar_json, substituir

VERSAO = 1
#: O que a Galeria guarda como origem do corte, no lugar do endereço de um vídeo.
ORIGEM = 'modo-livre'
MAXIMO_TAKES = 30
#: Um take passa disto (s) quando o arquivo errado é escolhido, como a gravação de uma live.
DURACAO_TAKE = 600.
#: O vídeo pronto: o mesmo limite dos outros cortes do app, que cabe no Shorts, no Reels e no TikTok.
DURACAO_MAXIMA = 180.
#: Quanto da barra cada passo ocupa, na ordem.
PASSOS = (('silencios', 6), ('juntar', 30), ('legenda', 13), ('achar', 1), ('cenas', 32), ('salvar', 18))
PARADO, MONTANDO, PRONTO = 'parado', 'montando', 'pronto'


class ErroLivre(ValueError):
    """Pedido que não vale agora; a mensagem é a frase para a tela."""


def _enquadramento():
    return {**estudio.padrao(), 'modo_estudio_ativo': False, 'enquadramento_vertical': 'preencher'}


def _executar(execucao, preparar, completar, idioma):
    from core.pipeline import executar_pipeline_background
    return executar_pipeline_background(ORIGEM, 1, execucao, 0, modo_curadoria='manual', idioma=idioma,
                                        enquadramento=_enquadramento(), preparar=preparar, completar=completar)


def _valido(take):
    return (isinstance(take, dict) and all(isinstance(take.get(campo), str) for campo in ('id', 'nome', 'arquivo'))
            and all(isinstance(take.get(campo), (int, float)) for campo in ('duracao', 'largura', 'altura', 'fps')))


class Livre:
    def __init__(self, pasta=None, executar=_executar):
        self.pasta = Path(pasta or DATA_DIR / 'livre')
        self._executar = executar
        self._lock = threading.RLock()
        self._takes = None
        self._pronto = None        # {'corte', 'duracao', 'silencio', 'takes', 'cenas'} do último vídeo montado
        self._execucao = None
        self._andamento = None     # {'passo', 'parte', 'silencio', 'takes', 'cenas', 'colocadas'} enquanto monta
        self._erro = ''

    # ------------------------------------------------------------------ arquivo
    @property
    def arquivo(self):
        return self.pasta / 'livre.json'

    def _carregar(self):
        """A lista salva, lida uma vez. Um take sem o arquivo dele sai; um envio que parou no meio é apagado."""
        if self._takes is None:
            dados = ler_json(self.arquivo)
            dados = dados if isinstance(dados, dict) and dados.get('versao') == VERSAO else {}
            guardados = dados.get('takes') if isinstance(dados.get('takes'), list) else []
            self._takes = [take for take in guardados if _valido(take) and self.caminho(take).is_file()]
            self._pronto = dados.get('pronto') if isinstance(dados.get('pronto'), dict) else None
            for sobra in self.pasta.glob('*.parcial'):
                self._apagar(sobra)
        return self._takes

    def _salvar(self):
        salvar_json(self.arquivo, {'versao': VERSAO, 'takes': self._takes, 'pronto': self._pronto})

    @staticmethod
    def _apagar(caminho):
        try:
            Path(caminho).unlink(missing_ok=True)
        except OSError as erro:
            registro.aviso('arquivos', f'[Modo Livre] Arquivo em uso, não apagado: {caminho} ({erro})')

    def caminho(self, take):
        return self.pasta / Path(take['arquivo']).name

    def miniatura(self, identificador):
        """O caminho da miniatura do take, ou None."""
        with self._lock:
            take = next((t for t in self._carregar() if t['id'] == identificador), None)
        arquivo = self.pasta / f'{identificador}.jpg'
        return arquivo if take and arquivo.is_file() else None

    def miniatura_da_cena(self, numero):
        """O caminho da miniatura da cena ``numero`` do vídeo pronto, ou None."""
        with self._lock:
            self._carregar()
            existe = 0 <= numero < len((self._pronto or {}).get('cenas') or [])
        arquivo = self.pasta / f'cena_{numero}.jpg'
        return arquivo if existe and arquivo.is_file() else None

    # ------------------------------------------------------------------ takes
    def fechar_envio(self, provisorio):
        """Apaga o que sobrou de um envio que não virou take."""
        self._apagar(provisorio)

    def _conferir_livre(self):
        if self._andamento is not None:
            raise ErroLivre(tr('livre.montando'))

    def _alterar(self, novos):
        antes, self._takes = self._takes, novos
        try:
            self._salvar()
        except Exception:
            self._takes = antes
            raise

    def abrir_envio(self, extensao, tamanho=0):
        """O arquivo provisório que vai receber um take. Confere antes se cabe na lista e no disco."""
        with self._lock:
            self._conferir_livre()
            if len(self._carregar()) >= MAXIMO_TAKES:
                raise ErroLivre(tr('livre.cheio', maximo=MAXIMO_TAKES))
        self.pasta.mkdir(parents=True, exist_ok=True)
        try:
            conferir_espaco(self.pasta, 2 * 1024 ** 3 + tamanho)
        except ErroEsperado as erro:
            raise ErroLivre(str(erro)) from erro
        return self.pasta / f'{uuid.uuid4().hex}{extensao}.parcial'

    def guardar(self, provisorio, nome):
        """O take recebido entra no fim da lista. ErroLivre se o arquivo não for um vídeo que sirva."""
        provisorio = Path(provisorio)
        identificador = provisorio.name.split('.')[0]
        try:
            medidas = _medir(provisorio)
            if medidas['duracao'] > DURACAO_TAKE:
                raise ErroLivre(tr('livre.take_longo', nome=nome, duracao=formatar_tempo(medidas['duracao']),
                                   maximo=int(DURACAO_TAKE // 60)))
            _fotografar(provisorio, medidas['duracao'], self.pasta / f'{identificador}.jpg')
            destino = provisorio.with_suffix('')
            with self._lock:
                self._conferir_livre()
                if len(self._carregar()) >= MAXIMO_TAKES:
                    raise ErroLivre(tr('livre.cheio', maximo=MAXIMO_TAKES))
                substituir(provisorio, destino)
                self._alterar([*self._takes, {'id': identificador, 'nome': nome, 'arquivo': destino.name, **medidas}])
                self._erro = ''
        except Exception:
            self._apagar(provisorio)
            self._apagar(provisorio.with_suffix(''))
            self._apagar(self.pasta / f'{identificador}.jpg')
            raise
        return self.estado()

    def tirar(self, identificador=None):
        """Tira um take da lista (ou todos) e apaga a cópia dele; o vídeo original, no celular, continua lá."""
        with self._lock:
            self._conferir_livre()
            saem = [t for t in self._carregar() if identificador in (None, t['id'])]
            if identificador and not saem:
                raise ErroLivre(tr('livre.ausente'))
            self._alterar([t for t in self._takes if t not in saem])
            self._erro = ''
        for take in saem:
            self._apagar(self.caminho(take))
            self._apagar(self.pasta / f"{take['id']}.jpg")
        return self.estado()

    def ordenar(self, ids):
        """A ordem nova da lista. Um take que chegou de outra tela nesse meio-tempo fica no fim, sem se perder."""
        with self._lock:
            self._conferir_livre()
            por_id = {t['id']: t for t in self._carregar()}
            pedidos = [por_id[i] for i in dict.fromkeys(ids) if i in por_id]
            self._alterar(pedidos + [t for t in self._takes if t not in pedidos])
        return self.estado()

    # ------------------------------------------------------------------ montagem
    def comecar(self, execucao):
        """Reserva a montagem para esta execução, com a lista como está agora."""
        with self._lock:
            self._conferir_livre()
            if not self._carregar():
                raise ErroLivre(tr('livre.sem_takes'))
            self._execucao, self._erro = execucao, ''
            self._andamento = {'passo': 'silencios', 'parte': 0., 'silencio': None, 'takes': len(self._takes), 'cenas': None, 'colocadas': 0}
            return copy.deepcopy(self._takes)

    def montar(self, lista, execucao, idioma='pt'):
        """Roda a montagem até o fim (na thread de quem chama). ``lista``: o que ``comecar`` devolveu."""
        feito, cortes = {}, []
        try:
            resultado = self._executar(execucao, lambda pasta, em_curso: self._preparar(lista, pasta, em_curso, feito, cortes),
                                       lambda corte, pasta, em_curso: self._por_cenas(corte, pasta, em_curso, feito, cortes, idioma), idioma)
            erro = resultado.mensagem
            if resultado.cortes:
                self._fotografar_cenas(resultado.cortes[0], feito)
        except Exception as falha:  # noqa: BLE001 - o pipeline já trata as dele; aqui, nada pode deixar a tela presa
            registro.erro('pipeline', f'[Modo Livre] Montagem interrompida: {falha}', falha)
            resultado, erro = None, tr('api.erro_inesperado')
        with self._lock:
            self._execucao = self._andamento = None
            if resultado and resultado.cortes:
                self._pronto = {'corte': resultado.cortes[0], **feito}
                try:
                    self._salvar()
                except OSError as falha:
                    registro.aviso('arquivos', f'[Modo Livre] O vídeo ficou pronto, mas a lista não foi salva: {falha}')
            elif not (resultado and resultado.situacao == CANCELADO):
                self._erro = erro or tr('livre.falhou')

    def cancelar(self):
        with self._lock:
            execucao = self._execucao
        if execucao:
            solicitar_cancelamento(execucao)
        return self.estado()

    def voltar(self):
        """Volta para a lista de takes. O vídeo pronto continua na Galeria."""
        with self._lock:
            self._conferir_livre()
            self._carregar()
            self._pronto = None
            self._erro = ''
            self._salvar()
        return self.estado()

    def _marcar(self, passo, parte, **mais):
        with self._lock:
            if self._andamento is not None:
                self._andamento.update(passo=passo, parte=parte, **mais)

    def _preparar(self, lista, pasta, execucao, feito, cortes):
        """O que o Pipeline recebe: (o vídeo dos takes juntados, o trecho único dele, as emendas). ``cortes`` recebe os instantes em que
        a imagem salta: as emendas e cada silêncio tirado."""
        fps = takes.fps_do_video([take['fps'] for take in lista])
        ouvidos, tirado = [], 0.
        for numero, take in enumerate(lista):
            execucao.verificar()
            atualizar_estado(tr('livre.status_silencios', atual=numero + 1, total=len(lista)), 1, 2)
            self._marcar('silencios', numero / len(lista))
            take = {**take, 'caminho': str(self.caminho(take))}
            if not os.path.isfile(take['caminho']):
                raise com_motivo(ErroEsperado(tr('livre.take_sumiu', numero=numero + 1)), 'video')
            ficam, som = takes.ouvir(take['caminho'], take['duracao'], pasta, numero, execucao)
            quadros = takes.em_quadros(ficam, fps, take['duracao'])
            tirado += take['duracao'] - sum(b - a for a, b in quadros) / fps
            ouvidos.append((take, quadros, som))
        total = sum(b - a for _, quadros, _ in ouvidos for a, b in quadros) / fps
        if total > DURACAO_MAXIMA + .01:
            raise com_motivo(ErroEsperado(tr('livre.longo', duracao=formatar_tempo(total),
                                             maximo=int(DURACAO_MAXIMA // 60))), 'video')
        tirado = max(0., round(tirado, 1))
        self._marcar('juntar', 0., silencio=tirado)

        def avisar(numero, parte):
            self._marcar('juntar', (numero + parte) / len(ouvidos))
        atualizar_estado(tr('livre.status_juntando', total=len(lista)), 1, 6)
        destino = os.path.join(pasta, 'takes.mp4')
        junto = takes.juntar(ouvidos, fps, pasta, destino, execucao, avisar)
        registro.atividade('pipeline', f"[Modo Livre] {len(lista)} take(s) juntados: {junto['duracao']:.1f}s a {fps} fps, "
                           f'{tirado:.1f}s de silêncio tirados.')
        quadro = 0
        for a, b in (trecho for _, quadros, _ in ouvidos for trecho in quadros):
            quadro += b - a
            cortes.append(quadro / fps)
        self._marcar('legenda', 0.)
        feito.update(duracao=junto['duracao'], silencio=tirado, takes=len(lista))
        return destino, [{'inicio': 0., 'fim': junto['duracao']}], junto['emendas']

    def _por_cenas(self, corte, pasta, execucao, feito, cortes, idioma):
        """Acha na fala as cenas que o app conhece e as põe na imagem do ``corte``. Se elas não derem certo, o vídeo sai sem elas."""
        if idioma == 'auto':
            # Fala pouca demais para reconhecer: vale o idioma em que a pessoa usa o app.
            idioma = idiomas.reconhecer(' '.join(p['word'] for p in corte['palavras'])) or interface.idioma()[:2]
        achadas = cenas_fala.achar(corte['palavras'], idioma, corte['duracao'])
        self._marcar('achar', 0., cenas=len(achadas))
        registro.atividade('pipeline', f'[Modo Livre] {len(achadas)} cena(s) na fala' + ''.join(
            f"; {c['tipo']} em {c['inicio']:.1f}s" for c in achadas) + '.')
        feito['cenas'] = []
        if achadas:
            def avisar(quantas, parte):
                atualizar_estado(tr('livre.status_cenas', atual=min(quantas + 1, len(achadas)), total=len(achadas)), 3, 50)
                self._marcar('cenas', parte, colocadas=quantas)
            avisar(0, 0.)
            destino = os.path.join(pasta, 'com_cenas.mp4')
            try:
                prontas = cenas.colocar(corte['trecho_path'], destino, achadas, corte['duracao'], pasta, _enquadramento(), execucao, cortes, avisar)
            except PipelineCancelado:
                raise
            except Exception as erro:  # noqa: BLE001 - as cenas são um acréscimo: sem elas, o vídeo ainda serve
                execucao.verificar()
                registro.erro('pipeline', f'[Modo Livre] O vídeo sai sem as cenas: {erro}', erro)
                feito['cenas_falharam'] = True
            else:
                corte.update(trecho_path=destino, cenas=prontas)
                # A Revisão guarda este vídeo, com as cenas, e não o trecho tirado de novo dos takes.
                corte.pop('reserva_origem', None)
                feito['cenas'] = [{campo: cena[campo] for campo in ('tipo', 'inicio', 'fim', 'falou', 'frase')} for cena in prontas]
        self._marcar('salvar', 0.)

    def _fotografar_cenas(self, corte, feito):
        video = os.path.join(PASTA_DESTINO, corte)
        for numero, cena in enumerate(feito.get('cenas') or []):
            _fotografar(video, feito['duracao'], self.pasta / f'cena_{numero}.jpg', max(cena['inicio'], min(cena['falou'] + .1, cena['fim'] - .55)))

    # ------------------------------------------------------------------ tela
    def estado(self):
        """O que a tela mostra: os takes na ordem, a montagem em curso ou o vídeo pronto."""
        with self._lock:
            lista = [{campo: take[campo] for campo in ('id', 'nome', 'duracao')} for take in self._carregar()]
            andamento, pronto, erro = copy.deepcopy(self._andamento), copy.deepcopy(self._pronto), self._erro
        if andamento is not None:
            with estado_lock:
                cancelando = bool(estado_pipeline['cancelando'])
            andamento.update(pct=_porcentagem(andamento), cancelando=cancelando)
            situacao = MONTANDO
        else:
            # Apagado na Galeria: não há mais o que mostrar aqui.
            pronto = pronto if pronto and os.path.isfile(os.path.join(PASTA_DESTINO, str(pronto.get('corte')))) else None
            situacao = PRONTO if pronto else PARADO
        return {'situacao': situacao, 'takes': lista, 'andamento': andamento, 'pronto': pronto if situacao == PRONTO else None,
                'erro': erro, 'maximo': MAXIMO_TAKES}


def _porcentagem(andamento):
    feito = 0.
    for passo, peso in PASSOS:
        if passo == andamento['passo']:
            return int(feito + peso * min(1., max(0., andamento['parte'])))
        feito += peso
    return int(feito)


def _medir(caminho):
    """Duração, tamanho e fps do take. ErroLivre se o arquivo não tiver imagem."""
    from core.audio import medir_duracao
    from core.efeitos import taxa_de_quadros
    from core.execution import tem_trilha
    from core.pipeline import obter_dimensoes_video
    sondar = lambda comando: executar_comando(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE,  # noqa: E731
                                              text=True, timeout=30)
    duracao = medir_duracao(str(caminho)) if tem_trilha(str(caminho), 'v') else None
    if not duracao:
        raise ErroLivre(tr('livre.nao_e_video'))
    try:
        largura, altura = obter_dimensoes_video(str(caminho))
    except (ErroEsperado, ErroFFmpeg, RuntimeError, ValueError) as erro:
        raise ErroLivre(tr('livre.nao_e_video')) from erro
    numerador, _, denominador = taxa_de_quadros(caminho, sondar).partition('/')
    return {'duracao': round(duracao, 3), 'largura': largura, 'altura': altura,
            'fps': round(float(numerador) / float(denominador or 1), 3)}


def _fotografar(caminho, duracao, destino, instante=1.):
    """A miniatura do take, ou de uma cena. Sem ela, a lista mostra um quadro liso: não impede nada."""
    from core import cores
    try:
        resultado = executar_comando(
            ['ffmpeg', '-v', 'error', '-y', '-ss', f'{instante if instante < duracao else duracao / 2:.3f}', '-i', str(caminho), '-frames:v', '1', '-vf',
             f'{cores.filtro_do_arquivo(caminho)},scale=180:320:force_original_aspect_ratio=increase,crop=180:320', '-q:v', '4',
             str(destino)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        if resultado.returncode:
            registro.aviso('ffmpeg', f'[Modo Livre] Miniatura não gerada: {resultado.stderr[-300:]}')
    except (OSError, subprocess.SubprocessError) as erro:
        registro.aviso('ffmpeg', f'[Modo Livre] Miniatura não gerada: {erro}')


livre = Livre()
