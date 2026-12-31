"""Transcrição na nuvem com a chave da pessoa, opcional: o Whisper grande de um serviço no lugar do Whisper do PC.

``ModeloNuvem.transcribe`` aceita e devolve o mesmo que o faster-whisper, então quem transcreve (amostras do
Híbrido, blocos do Aprofundado, bordas, trechos marcados e a margem da Revisão) não precisa saber qual está em uso.

O que muda em relação ao PC fica todo aqui:

- as pausas são tiradas antes do envio, com o mesmo detector de fala do faster-whisper: menos áudio cobrado e
  menos frases inventadas no silêncio;
- cada pedaço respondido fica guardado: repetir um vídeo, ou continuar depois de uma falha, nunca envia (nem
  cobra) o mesmo áudio duas vezes;
- o serviço devolve as palavras sem pontuação, e a frase com ela: as duas são casadas, porque o corte e a legenda
  dependem do ponto final;
- numa parte das palavras, os tempos do serviço se cruzam: cada uma passa a começar onde a anterior termina.
"""
import hashlib
import json
import math
import os
import re
import subprocess
import threading
import unicodedata
import uuid
import wave
from pathlib import Path
from types import SimpleNamespace

import httpx
from pydantic import BaseModel, Field, field_validator

from core import cofre, provedores, registro, transcription
from core.config import DATA_DIR, atualizar_estado, estado_lock, estado_pipeline, formatar_tempo
from core.erros import ErroFFmpeg
from core.execution import PipelineCancelado, aguardar, executar_comando
from core.provedores import ErroProvedor
from core.textos import tr

LOCAL = 'local'
#: O primeiro modelo é o padrão. Os dois devolvem o tempo de cada palavra, que a legenda precisa.
SERVICOS = {
    'groq': {'nome': 'Groq', 'endereco': 'https://api.groq.com/openai/v1',
             'modelos': {'whisper-large-v3-turbo': ('Whisper Large v3 Turbo', 'Rapido'),
                         'whisper-large-v3': ('Whisper Large v3', 'Preciso')}},
}
CONFIG_PATH = DATA_DIR / 'config_transcricao.json'
#: Muda quando o que é guardado de cada resposta muda.
VERSAO = 1
#: Muda quando muda o que o app faz com a resposta: o que foi guardado depois dela é refeito, sem enviar o áudio de novo.
TRATAMENTO = 2

TAXA = 16000
#: Maior pedaço de fala (s) num pedido. Em FLAC, 10 minutos ficam sempre abaixo dos 25 MB que a Groq aceita.
MAXIMO_POR_PEDIDO = 600
#: Uma fala sem pausa de 2 s (música, narração corrida) é dividida na última pausa curta antes disto (s).
MAXIMO_SEM_PAUSA = 240
#: O serviço aceita até 224 tokens de vocabulário; em português, isto (caracteres) fica abaixo.
MAXIMO_TERMOS = 450
#: Sem conexão ou com o serviço lotado, quanto (s) esperar antes de cada nova tentativa.
ESPERAS = (5, 20, 60)
#: O plano grátis limita os minutos de áudio por hora: vale esperar, com a contagem na tela. Mais do que isto (s)
#: é um limite que não volta logo, e é melhor avisar.
ESPERA_MAXIMA = 3600
#: O mesmo critério do faster-whisper para jogar fora uma frase inventada num trecho sem fala.
SEM_FALA, CONFIANCA_BAIXA = 0.6, -1.0
#: O menor tempo (s) que uma palavra guarda ao desfazer um cruzamento.
PALAVRA_MINIMA = 0.1
#: Até onde (letras) procurar uma palavra que saiu do passo da frase.
PROCURA = 200

_lock = threading.Lock()


class ErroTranscricao(ErroProvedor):
    """Falha do serviço de transcrição. O problema é de todos os vídeos, ou da conexão (que pode voltar)."""
    TEXTOS = 'transcricao_nuvem'
    CATEGORIA = 'transcricao'

    @property
    def motivo(self):
        return 'rede' if self.tipo in ('conexao', 'demora', 'lotado') else 'transcricao'


class ConfigTranscricao(BaseModel):
    provedor: str = LOCAL
    #: Modelo escolhido em cada serviço. A chave fica no cofre do Windows, nunca aqui.
    modelos: dict[str, str] = Field(default_factory=dict)

    @field_validator('provedor')
    @classmethod
    def _conhecido(cls, valor):
        return valor if valor in SERVICOS else LOCAL


def carregar():
    with _lock:
        try:
            return ConfigTranscricao.model_validate_json(CONFIG_PATH.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return ConfigTranscricao()


def salvar(config):
    with _lock:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporario = CONFIG_PATH.with_name(f'{CONFIG_PATH.name}.{uuid.uuid4().hex}.tmp')
        try:
            temporario.write_text(json.dumps(config.model_dump()), encoding='utf-8')
            os.replace(temporario, CONFIG_PATH)
        finally:
            temporario.unlink(missing_ok=True)
    return config


def modelo_do_servico(provedor, config=None):
    """O modelo escolhido no serviço, ou o primeiro que ele oferece."""
    oferecidos = SERVICOS[provedor]['modelos']
    escolhido = (config or carregar()).modelos.get(provedor)
    return escolhido if escolhido in oferecidos else next(iter(oferecidos))


def servico():
    """Nome do serviço em uso ("Groq"), ou None com a transcrição no PC."""
    provedor = carregar().provedor
    return None if provedor == LOCAL else SERVICOS[provedor]['nome']


def identificador():
    """Serviço e modelo em uso, para a chave dos caches; None com a transcrição no PC."""
    config = carregar()
    return None if config.provedor == LOCAL else f'{config.provedor}:{modelo_do_servico(config.provedor, config)}'


def chave_final(provedor):
    """Os 4 últimos caracteres da chave guardada, só para a pessoa reconhecê-la; None sem chave."""
    try:
        chave = cofre.ler(_no_cofre(provedor))
    except cofre.ErroCofre as erro:
        registro.aviso('transcricao', str(erro))
        return None
    return chave[-4:] if chave else None


def _no_cofre(provedor):
    """Nome da credencial: separado do das IAs da curadoria, para uma chave nunca servir às duas coisas sem querer."""
    return f'transcricao-{provedor}'


def ler_chave(provedor):
    return cofre.ler(_no_cofre(provedor))


def guardar_chave(provedor, chave):
    cofre.guardar(_no_cofre(provedor), chave)


def apagar_chave(provedor):
    cofre.apagar(_no_cofre(provedor))


def descrever():
    """A situação para a tela: quem transcreve, os serviços, os modelos e o final de cada chave."""
    config = carregar()
    return {'provedor': config.provedor, 'servicos': [
        {'id': id_servico, 'nome': dados['nome'], 'chave_final': chave_final(id_servico),
         'modelo': modelo_do_servico(id_servico, config),
         'modelos': [{'id': id_modelo, 'nome': nome, 'perfil': tr(f'modelo.perfil.{perfil}'),
                      'descricao': tr(f'modelo.{id_modelo}')}
                     for id_modelo, (nome, perfil) in dados['modelos'].items()]}
        for id_servico, dados in SERVICOS.items()]}


def abrir(execucao=None):
    """O modelo do serviço em uso, pronto para transcrever; None com a transcrição no PC."""
    config = carregar()
    if config.provedor == LOCAL:
        return None
    return ModeloNuvem(config.provedor, modelo_do_servico(config.provedor, config), ler_chave(config.provedor), execucao)


def conferir(execucao):
    """Antes de baixar o vídeo: a chave ainda vale e o serviço responde. Não envia áudio, então não custa nada."""
    modelo = abrir(execucao)
    if modelo:
        modelo.conferir()
        registro.atividade('transcricao', f'[Transcrição] {modelo.nome} em uso, modelo {modelo.modelo}.')


def testar(provedor, modelo, chave):
    """Transcreve 1 s de silêncio. Levanta ErroTranscricao se a chave ou o modelo não servem."""
    ModeloNuvem(provedor, modelo, chave).testar()


# ------------------------------------------------------------------------------------------------ o que vai e o que volta

def _ler_wav(arquivo):
    """As amostras (int16) de um wav mono de 16 kHz, como o app extrai."""
    import numpy as np
    with wave.open(str(arquivo), 'rb') as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, TAXA):
            raise ValueError('O áudio para transcrever precisa ser wav mono de 16 kHz e 16 bits.')
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16)


def _gravar_wav(arquivo, amostras):
    with wave.open(str(arquivo), 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(TAXA)
        wav.writeframes(amostras.tobytes())


def _falas(amostras):
    """Onde há fala, em amostras: o mesmo detector que o faster-whisper usa no PC (vad_filter)."""
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    return get_speech_timestamps(amostras.astype(np.float32) / 32768.0,
                                 VadOptions(max_speech_duration_s=MAXIMO_SEM_PAUSA))


def _inteiro(amostras):
    """O áudio todo, sem o detector, em pedaços que cabem num pedido."""
    pedaco = MAXIMO_POR_PEDIDO * TAXA
    return [{'start': a, 'end': min(a + pedaco, len(amostras))} for a in range(0, len(amostras), pedaco)]


def _agrupar(falas, maximo=MAXIMO_POR_PEDIDO):
    """Junta as falas em pedidos de até ``maximo`` segundos."""
    grupos, soma = [], 0
    for fala in falas:
        tamanho = fala['end'] - fala['start']
        if not grupos or soma + tamanho > maximo * TAXA:
            grupos.append([])
            soma = 0
        grupos[-1].append(fala)
        soma += tamanho
    return grupos


def _numero(valor):
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if math.isfinite(numero) else None


def _limpar(resposta):
    """Só o que o app usa da resposta: frases e palavras com tempos válidos, sem as frases inventadas no silêncio.

    As palavras podem vir na raiz (formato da OpenAI) ou dentro de cada frase.
    """
    segmentos, palavras = [], []
    for seg in resposta.get('segments') or []:
        inicio, fim, texto = _numero(seg.get('start')), _numero(seg.get('end')), str(seg.get('text') or '').strip()
        if inicio is None or fim is None or not texto:
            continue
        palavras += seg.get('words') or []
        if (_numero(seg.get('no_speech_prob')) or 0) > SEM_FALA and (_numero(seg.get('avg_logprob')) or 0) < CONFIANCA_BAIXA:
            continue
        segmentos.append({'start': inicio, 'end': fim, 'text': texto, 'confianca': _numero(seg.get('avg_logprob'))})
    palavras = resposta.get('words') or palavras
    limpas = []
    for palavra in palavras:
        inicio, fim, texto = _numero(palavra.get('start')), _numero(palavra.get('end')), str(palavra.get('word') or '').strip()
        if inicio is not None and fim is not None and fim >= inicio and texto:
            limpas.append({'start': inicio, 'end': fim, 'word': texto})
    return {'segmentos': segmentos, 'palavras': limpas}


def _em_ordem(palavras):
    """As palavras sem cruzamento, como o faster-whisper entrega: a legenda e os limites dos cortes contam com isso.

    O serviço às vezes estica o fim da última palavra de uma frase por cima da seguinte, ou adianta o começo de uma.
    Nos dois casos, a palavra que sobra com tempo dos dois lados diz onde fica a divisa; sem isso, fica no meio.
    """
    ordenadas = []
    for palavra in palavras:
        palavra = dict(palavra)
        anterior = ordenadas[-1] if ordenadas else None
        if anterior and palavra['start'] < anterior['end']:
            fim = max(anterior['end'], palavra['end'])
            if palavra['end'] - anterior['end'] >= PALAVRA_MINIMA:
                divisa = anterior['end']
            elif palavra['start'] - anterior['start'] >= PALAVRA_MINIMA:
                divisa, fim = palavra['start'], palavra['end']
            else:
                divisa = (anterior['start'] + fim) / 2
            anterior['end'] = palavra['start'] = divisa
            palavra['end'] = max(divisa, fim)
        ordenadas.append(palavra)
    return ordenadas


def _letras(texto):
    """[(posição, letra minúscula)] das letras e dos números: o que a frase e a palavra solta têm em comum."""
    return [(i, c.lower()[:1]) for i, c in enumerate(texto) if c.isalnum()]


def _casar(segmentos, palavras):
    """As frases com as palavras delas dentro, já com a pontuação que só a frase tem.

    Frases e palavras saem da mesma transcrição, na mesma ordem. Cada palavra é procurada nas letras da frase, a
    partir de onde a anterior terminou, e ganha a grafia de lá ("dia" vira "dia."). Letra por letra porque nem
    todo idioma separa as palavras com espaço. A que não casa fica como veio, na frase em andamento.
    """
    texto, donos = '', []
    for indice, seg in enumerate(segmentos):
        parte = unicodedata.normalize('NFC', seg['text']) + ' '
        texto += parte
        donos += [indice] * len(parte)
    posicoes = _letras(texto)
    corrido = ''.join(c for _, c in posicoes)
    soltas = [''.join(c for _, c in _letras(unicodedata.normalize('NFC', p['word']))) for p in palavras]
    frases = [{**seg, 'palavras': []} for seg in segmentos]
    atual = cursor = usado = 0
    for j, palavra in enumerate(palavras):
        solta = soltas[j]
        onde = cursor if solta and corrido.startswith(solta, cursor) else -1
        if onde < 0 and solta and j + 1 < len(palavras):
            # Saiu do passo: só volta com esta palavra e a seguinte juntas, para um "a" não casar no meio de outra.
            onde = corrido.find(solta + soltas[j + 1], cursor, cursor + PROCURA)
        if onde >= 0:
            cursor = onde + len(solta)
            inicio, fim = posicoes[onde][0], posicoes[cursor - 1][0] + 1
            while inicio > usado and not texto[inicio - 1].isspace() and not texto[inicio - 1].isalnum():
                inicio -= 1
            while fim < len(texto) and not texto[fim].isspace() and not texto[fim].isalnum():
                fim += 1
            usado = fim
            atual, palavra = donos[posicoes[onde][0]], {**palavra, 'word': texto[inicio:fim]}
        elif not any(seg['start'] - .5 <= palavra['start'] <= seg['end'] + .5 for seg in segmentos):
            continue   # palavra de uma frase descartada (inventada no silêncio)
        frases[atual]['palavras'].append(palavra)
    return frases


def _no_tempo_original(frases, falas):
    """Desfaz a retirada das pausas: do áudio enviado para o arquivo inteiro."""
    from faster_whisper.transcribe import restore_speech_timestamps
    segmentos = [SimpleNamespace(start=f['start'], end=f['end'], text=f['text'], avg_logprob=f.get('confianca'),
                                 words=[SimpleNamespace(**p) for p in f['palavras']]) for f in frases]
    return list(restore_speech_timestamps(segmentos, falas, TAXA))


class ModeloNuvem:
    """O modelo de um serviço, com o ``transcribe`` do faster-whisper."""

    def __init__(self, provedor, modelo, chave, execucao=None, transporte=None):
        dados = SERVICOS[provedor]
        self.nome, self.modelo, self._provedor, self._chave = dados['nome'], modelo, provedor, chave
        self._base, self._execucao, self._transporte = dados['endereco'], execucao, transporte
        if not chave:
            raise ErroTranscricao('sem_chave', self.nome, modelo)

    def transcribe(self, arquivo, language=None, hotwords=None, vad_filter=True, **_):
        """(frases, None), como o faster-whisper: as frases saem conforme cada pedido responde."""
        return self._transcrever(Path(arquivo), language, _vocabulario(hotwords), vad_filter), None

    def _transcrever(self, arquivo, idioma, vocabulario, so_fala):
        import numpy as np
        amostras = _ler_wav(arquivo)
        for falas in _agrupar(self._aguardar(lambda: _falas(amostras)) if so_fala else _inteiro(amostras)):
            trecho = np.concatenate([amostras[f['start']:f['end']] for f in falas])
            resposta = self._pedaco(arquivo, trecho, idioma, vocabulario)
            yield from _no_tempo_original(_casar(resposta['segmentos'], _em_ordem(resposta['palavras'])), falas)

    def _aguardar(self, funcao, ao_cancelar=None):
        return aguardar(funcao, self._execucao, ao_cancelar) if self._execucao else funcao()

    def _pedaco(self, arquivo, trecho, idioma, vocabulario):
        """A resposta para um pedaço de fala: guardada, se este áudio já foi enviado, ou do serviço."""
        cache = transcription.CACHE_DIR / 'nuvem' / (transcription.chave(
            VERSAO, f'{self._provedor}:{self.modelo}', idioma, vocabulario, hashlib.sha256(trecho.tobytes()).hexdigest()) + '.json')
        salvo = transcription.ler_json(cache)
        if isinstance(salvo, dict) and isinstance(salvo.get('segmentos'), list) and isinstance(salvo.get('palavras'), list):
            return salvo
        wav, flac = arquivo.with_name(arquivo.stem + '.fala.wav'), arquivo.with_name(arquivo.stem + '.fala.flac')
        try:
            _gravar_wav(wav, trecho)
            resultado = executar_comando(['ffmpeg', '-y', '-v', 'error', '-i', str(wav), '-c:a', 'flac', str(flac)],
                                         execucao=self._execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if resultado.returncode:
                raise ErroFFmpeg(tr('ffmpeg.preparar_audio'), resultado.stderr)
            resposta = self._insistir(flac.read_bytes(), 'audio.flac', idioma, vocabulario)
        finally:
            wav.unlink(missing_ok=True)
            flac.unlink(missing_ok=True)
        transcription.salvar_json(cache, resposta)
        registro.atividade('transcricao', f'[Transcrição] {self.nome}: {len(trecho) / TAXA:.0f} s de fala enviados.')
        return resposta

    def _insistir(self, dados, nome, idioma, vocabulario):
        """Envia com novas tentativas nas falhas passageiras; a última sobe para quem chamou."""
        tentativa = 0
        while True:
            try:
                resposta = self._enviar(dados, nome, idioma, vocabulario)
                if resposta['segmentos'] and not resposta['palavras']:
                    # Sem o tempo das palavras não há legenda nem limite de corte: melhor parar do que cortar errado.
                    raise self._erro('sem_resposta', 200, 'sem o tempo das palavras')
                return resposta
            except ErroTranscricao as erro:
                espera = _proxima_espera(erro, tentativa)
                if espera is None:
                    raise
                tentativa += 1
                registro.aviso('transcricao', f'{erro} Nova tentativa em {espera} s ({tentativa}/{len(ESPERAS)}).')
                self._contar(erro, espera)

    def _contar(self, erro, segundos):
        """Espera mostrando a contagem no lugar do status, que volta depois. Cancelar vale na hora."""
        with estado_lock:
            status, etapa, pct = (estado_pipeline.get(c) for c in ('status', 'etapa', 'progresso_pct'))
        chave = 'status.transcricao_limite' if erro.tipo == 'limite' else 'status.transcricao_tentando'
        parar = self._execucao.cancelamento if self._execucao else threading.Event()
        for restante in range(segundos, 0, -1):
            atualizar_estado(tr(chave, nome=self.nome, tempo=formatar_tempo(restante)), etapa, pct)
            if parar.wait(1):
                break
        if self._execucao:
            self._execucao.verificar()
        atualizar_estado(status, etapa, pct)

    def _enviar(self, dados, nome, idioma, vocabulario):
        campos = {'model': self.modelo, 'response_format': 'verbose_json', 'temperature': '0',
                  'timestamp_granularities[]': ['word', 'segment']}
        if idioma:
            campos['language'] = idioma
        if vocabulario:
            campos['prompt'] = vocabulario
        # O nome do arquivo é sempre o mesmo: nada do vídeo da pessoa vai além do áudio.
        resposta = self._pedir('POST', '/audio/transcriptions', data=campos, files={'file': (nome, dados)})
        try:
            corpo = resposta.json()
            if not isinstance(corpo, dict) or 'text' not in corpo:
                raise ValueError('sem o campo text')
            return _limpar(corpo)
        except (ValueError, TypeError, AttributeError) as erro:
            raise self._erro('sem_resposta', 200, type(erro).__name__) from erro

    def conferir(self):
        """A chave e o modelo, sem enviar áudio."""
        tentativa = 0
        while True:
            try:
                self._pedir('GET', f'/models/{self.modelo}')
                return
            except ErroTranscricao as erro:
                espera = _proxima_espera(erro, tentativa)
                if espera is None:
                    raise
                tentativa += 1
                self._contar(erro, espera)

    def testar(self):
        """Um pedido de verdade, com 1 s de silêncio e nada da pessoa."""
        import io
        silencio = io.BytesIO()
        with wave.open(silencio, 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(TAXA)
            wav.writeframes(b'\0\0' * TAXA)
        self._enviar(silencio.getvalue(), 'audio.wav', None, '')

    def _pedir(self, metodo, caminho, **corpo):
        # Um cliente por pedido: cancelar fecha a conexão e interrompe o envio. Sem seguir redirecionamento, a
        # chave e o áudio só vão para o endereço do serviço.
        cliente = httpx.Client(timeout=httpx.Timeout(180, connect=15), transport=self._transporte, follow_redirects=False)

        def pedir():
            with cliente:
                return cliente.request(metodo, self._base + caminho, headers={'Authorization': f'Bearer {self._chave}'}, **corpo)
        try:
            resposta = self._aguardar(pedir, ao_cancelar=cliente.close)
        except PipelineCancelado:
            raise
        except (httpx.ReadTimeout, httpx.WriteTimeout) as erro:
            raise self._erro('demora', detalhe=type(erro).__name__) from erro
        except httpx.TransportError as erro:
            raise self._erro('conexao', detalhe=type(erro).__name__) from erro
        if resposta.status_code != 200:
            texto = resposta.text
            tipo = 'acesso' if resposta.status_code == 403 else provedores.tipo_da_falha(resposta.status_code, texto)
            raise self._erro(tipo, resposta.status_code, texto, provedores.espera_pedida(resposta, texto))
        return resposta

    def _erro(self, tipo, status=0, detalhe='', esperar=None):
        # O detalhe vai para o log, que a pessoa pode colar numa Issue: sem a chave e sem o número da conta dela.
        detalhe = re.sub(r'\borg_\w+', 'org_***', ' '.join(str(detalhe).split()).replace(self._chave, '***'))[:300]
        registro.atividade('transcricao', f'{self.nome}: {tipo} (HTTP {status}, modelo {self.modelo}). {detalhe}')
        return ErroTranscricao(tipo, self.nome, self.modelo, status, detalhe, esperar)


def _vocabulario(termos):
    """Os termos do jogo como o serviço aceita: até o limite dele, sem partir um termo ao meio."""
    termos = ' '.join((termos or '').split())
    if len(termos) > MAXIMO_TERMOS:
        termos = re.split(r'[,;\s]+\S*$', termos[:MAXIMO_TERMOS])[0]
    return termos


def _proxima_espera(erro, tentativa):
    """Segundos até a próxima tentativa, ou None para desistir."""
    if not erro.passageira or tentativa >= len(ESPERAS):
        return None
    if erro.esperar is None:
        return ESPERAS[tentativa]
    return math.ceil(erro.esperar) + 1 if erro.esperar <= ESPERA_MAXIMA else None
