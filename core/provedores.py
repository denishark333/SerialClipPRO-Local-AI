"""IAs por API Key, opcionais: a curadoria e o texto para publicar usam o serviço escolhido no lugar do Ollama.

Todos falam o formato de chat da OpenAI. ``ClienteCompativel.chat`` aceita e devolve o mesmo que o cliente do
Ollama, então quem chama não precisa saber qual dos dois está em uso. O formato da resposta (schema JSON) é
sempre exigido do serviço: sem ele, os modelos esquecem campos.
"""
import ipaddress
import math
import re
import time
from urllib.parse import urlsplit

import httpx
import ollama

from core import registro
from core.erros import ErroEsperado
from core.textos import tr

#: Endereço e modelos avaliados de cada serviço, com o nome e o perfil de cada um. O primeiro modelo é o padrão.
#: ``extra`` vai em todo pedido do serviço; ``por_minuto`` é quantos pedidos ele aceita por minuto.
PROVEDORES = {
    'gemini': {'nome': 'Gemini', 'endereco': 'https://generativelanguage.googleapis.com/v1beta/openai',
               'modelos': {'gemini-3.1-flash-lite': ('Gemini 3.1 Flash-Lite', 'Recomendado'),
                           'gemini-3.5-flash-lite': ('Gemini 3.5 Flash-Lite', 'Seletivo')}},
    # Acesso grátis só para teste e avaliação (NVIDIA API Trial Terms, 19/09/2025): por isso, sempre Experimental.
    # Sem desligar o raciocínio, o modelo gasta a resposta pensando e demora bem mais.
    'nvidia': {'nome': 'NVIDIA', 'endereco': 'https://integrate.api.nvidia.com/v1',
               'extra': {'chat_template_kwargs': {'enable_thinking': False}},
               # A conta mostra "Up to 40 rpm" (17/12/2026); a folga evita encostar no limite.
               'por_minuto': 36,
               'modelos': {'nvidia/nemotron-3-ultra-550b-a55b': ('Nemotron 3 Ultra', 'Experimental')}},
    # Login com a conta, sem chave (core/chatgpt.py): os modelos são os que a conta da pessoa oferece.
    'chatgpt': {'nome': 'ChatGPT', 'conta': True, 'modelos': {}},
    # Opção avançada: um endereço no formato da OpenAI que a própria pessoa informa (9Router, LM Studio...).
    # O endereço e o modelo vêm dela; a chave é opcional. O nome mostrado é o endereço (nome_do_endereco).
    'personalizado': {'nome': 'Endpoint', 'personalizado': True, 'modelos': {}},
}

#: Falhas que costumam passar sozinhas, numa nova tentativa.
PASSAGEIRAS = frozenset({'limite', 'lotado', 'conexao', 'conexao_endereco', 'demora'})
#: Falhas que se repetem em todo pedido até a pessoa agir: insistir só gasta o tempo dela.
DEFINITIVAS = frozenset({'sem_chave', 'sem_endereco', 'chave', 'acesso', 'conta', 'sem_saldo', 'limite_dia', 'modelo',
                          'login', 'sem_plano', 'limite_plano'})
#: Nome mostrado para os modelos que o Ollama roda na nuvem dele.
NUVEM_OLLAMA = 'Ollama Cloud'


def normalizar_endereco(texto):
    """O endereço-base de um serviço no formato da OpenAI, como ``http://localhost:20128/v1``.

    Aceita o endereço colado com ``/chat/completions`` no fim. Levanta ErroEsperado se ele não serve:
    sem http(s), com usuário e senha, ou com http fora deste PC e da rede da casa (a chave iria aberta pela internet).
    """
    endereco = (texto or '').strip().rstrip('/')
    endereco = re.sub(r'/chat/completions$', '', endereco, flags=re.I).rstrip('/')
    try:
        partes = urlsplit(endereco)
        host = partes.hostname or ''
        partes.port  # noqa: B018 - porta fora do intervalo levanta ValueError aqui
    except ValueError:
        host, partes = '', None
    if (not partes or partes.scheme not in ('http', 'https') or not host or partes.username or partes.password
            or partes.query or partes.fragment or len(endereco) > 300 or re.search(r'\s', endereco)):
        raise ErroEsperado(tr('provedor.endereco_invalido'), 'ia')
    if partes.scheme == 'http' and not _rede_local(host):
        raise ErroEsperado(tr('provedor.endereco_inseguro'), 'ia')
    return endereco


def _rede_local(host):
    """Este PC ou a rede da casa: onde um endereço http (sem cadeado) ainda é aceitável."""
    if host == 'localhost' or host.endswith(('.localhost', '.local', '.lan')):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


def nome_do_endereco(endereco):
    """Como o serviço aparece nas mensagens: o servidor e a porta ("localhost:20128")."""
    return urlsplit(endereco).netloc if endereco else PROVEDORES['personalizado']['nome']


class ErroProvedor(ErroEsperado):
    """Falha do serviço de IA, com a frase para a tela. ``detalhe`` é o texto técnico, sem a chave.

    tipo: sem_chave, sem_endereco, chave, conta, pensando, sem_saldo, limite, limite_dia, lotado, modelo, conexao, sem_resposta, formato ou recusou.
    Só da conta do ChatGPT: login, sem_plano, limite_plano, entrada, nao_autorizado, navegador ou demorou.
    ``esperar`` é quantos segundos o serviço pediu antes da próxima tentativa, quando ele diz.
    """

    #: Grupo das frases em core/textos.py e responsabilidade no log; a transcrição na nuvem tem os dela.
    TEXTOS, CATEGORIA = 'provedor', 'ia'

    def __init__(self, tipo, nome, modelo='', status=0, detalhe='', esperar=None):
        super().__init__(tr(f'{self.TEXTOS}.{tipo}', nome=nome, modelo=modelo, status=status), self.CATEGORIA)
        self.tipo, self.nome, self.status_code, self.detalhe, self.esperar = tipo, nome, status, detalhe, esperar

    @property
    def passageira(self):
        return self.tipo in PASSAGEIRAS

    @property
    def definitiva(self):
        return self.tipo in DEFINITIVAS


def tipo_da_falha(status, texto):
    """O que o código HTTP e o corpo dizem. A uma chave errada, o Google responde 400.

    A NVIDIA dá o mesmo 403 para chave errada e para conta sem acesso liberado: daí o tipo próprio.
    """
    texto = texto.lower()
    if status == 403 and 'authorization failed' in texto:
        return 'acesso'
    if status == 401 or (status in (400, 403) and re.search(r'api[ _]key|authorization header', texto)):
        return 'chave'
    if status == 402 or 'insufficient_quota' in texto:
        return 'sem_saldo'
    if status == 429:
        return 'limite_dia' if re.search(r'per[ _]?day|daily', texto) else 'limite'
    if status == 404:
        return 'modelo'
    return 'lotado' if status >= 500 else 'recusou'


def espera_pedida(resposta, texto):
    """Segundos do cabeçalho Retry-After ou do retryDelay do Google, ou None."""
    achado = re.search(r'"retryDelay"\s*:\s*"([\d.]+)s"', texto)
    for valor in (resposta.headers.get('retry-after'), achado and achado.group(1)):
        try:
            segundos = float(valor)
        except (TypeError, ValueError):
            continue
        if math.isfinite(segundos) and segundos >= 0:
            return segundos
    return None


class ClienteNuvemOllama(ollama.Client):
    """O Ollama do PC usando um modelo da nuvem dele: conta, saldo e limite viram ErroProvedor, com a frase certa."""

    def chat(self, model='', *args, **kwargs):
        try:
            return super().chat(model, *args, **kwargs)
        except ollama.ResponseError as erro:
            status, texto = erro.status_code, str(erro.error or '')
            if status not in (401, 402, 403, 429) and status < 500:
                raise
            tipo = ('conta' if status == 401 else 'sem_saldo' if re.search(r'subscri|credit|upgrade', texto, re.I)
                    else tipo_da_falha(status, texto))
            registro.atividade('ia', f'{NUVEM_OLLAMA}: {tipo} (HTTP {status}, modelo {model}). {texto[:300]}')
            raise ErroProvedor(tipo, NUVEM_OLLAMA, model, status, texto[:300]) from erro


class ClienteCompativel:
    """Cliente de um serviço com o formato de chat da OpenAI, com a interface que o app usa do Ollama."""

    def __init__(self, nome, endereco, chave, timeout=180, transporte=None, extra=None, por_minuto=None, proprio=False):
        """``proprio``: endereço informado pela pessoa; sem resposta, o mais comum é o programa estar fechado."""
        self.nome, self._chave, self._extra, self._proprio = nome, chave, extra or {}, proprio
        # No endereço próprio, o app pede para desligar o raciocínio, como faz no Ollama (think=False).
        # Se o programa recusar o campo, o cliente desiste dele e não pede de novo.
        self._desligar_raciocinio = proprio
        self._intervalo, self._proximo = 60 / por_minuto if por_minuto else 0, 0.0
        # Sem seguir redirecionamento (padrão do httpx): a chave só vai para o endereço configurado.
        self._http = httpx.Client(timeout=timeout, transport=transporte, follow_redirects=False)
        self._base = endereco.rstrip('/')
        self._url = self._base + '/chat/completions'
        # Sem chave (servidor no próprio PC, por exemplo), o pedido vai sem o cabeçalho de autorização.
        self._cabecalhos = {'Authorization': f'Bearer {chave}'} if chave else {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()

    def fechar(self):
        self._http.close()

    def _respeitar_ritmo(self):
        """Espaça os pedidos: passar do limite pode fazer o serviço bloquear a chave."""
        espera = self._proximo - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        self._proximo = time.monotonic() + self._intervalo

    def _erro(self, tipo, modelo, status=0, detalhe='', esperar=None):
        if tipo == 'conexao' and self._proprio:
            tipo = 'conexao_endereco'
        detalhe = ' '.join(str(detalhe).split())
        if self._chave:
            detalhe = detalhe.replace(self._chave, '***')
        detalhe = detalhe[:300]
        registro.atividade('ia', f'{self.nome}: {tipo} (HTTP {status}, modelo {modelo}). {detalhe}')
        return ErroProvedor(tipo, self.nome, modelo, status, detalhe, esperar)

    def chat(self, model, messages, format=None, options=None, think=None):  # noqa: A002 - nomes do cliente do Ollama
        """Como ``ollama.Client.chat``. ``num_ctx`` é do Ollama e não tem uso aqui.

        ``think=False`` só vale no endereço próprio: lá pode estar um modelo que pensa antes de responder (Gemma 4
        no Ollama, por exemplo) e gastaria a resposta inteira pensando.
        """
        opcoes = options or {}
        corpo = {'model': model, 'messages': messages, **self._extra}
        if think is False and self._desligar_raciocinio:
            corpo['reasoning_effort'] = 'none'
        if 'temperature' in opcoes:
            corpo['temperature'] = opcoes['temperature']
        if 'num_predict' in opcoes:
            corpo['max_tokens'] = opcoes['num_predict']
        if format:
            corpo['response_format'] = {'type': 'json_schema', 'json_schema': {'name': 'resposta', 'schema': format}}
        self._respeitar_ritmo()
        try:
            resposta = self._http.post(self._url, json=corpo, headers=self._cabecalhos)
        except httpx.ReadTimeout as erro:
            raise self._erro('demora', model, detalhe=type(erro).__name__) from erro
        except httpx.TransportError as erro:
            raise self._erro('conexao', model, detalhe=type(erro).__name__) from erro
        if resposta.status_code != 200:
            texto = resposta.text
            if resposta.status_code in (400, 422) and 'reasoning_effort' in corpo and 'reasoning' in texto.lower():
                self._desligar_raciocinio = False
                return self.chat(model, messages, format, options, think)
            raise self._erro(tipo_da_falha(resposta.status_code, texto), model, resposta.status_code, texto,
                             espera_pedida(resposta, texto))
        try:
            escolha = resposta.json()['choices'][0]
            conteudo = escolha['message']['content']
        except (ValueError, KeyError, IndexError, TypeError) as erro:
            raise self._erro('sem_resposta', model, 200, type(erro).__name__) from erro
        mensagem = escolha['message'] if isinstance(escolha.get('message'), dict) else {}
        if not conteudo and (mensagem.get('reasoning') or mensagem.get('reasoning_content')):
            # Só pensou: o limite de tamanho acabou antes da resposta.
            raise self._erro('pensando', model, 200, escolha.get('finish_reason') or '')
        if not conteudo:
            # O serviço respondeu sem texto (filtro de conteúdo, por exemplo).
            raise self._erro('sem_resposta', model, 200, escolha.get('finish_reason') or '')
        return {'message': {'content': conteudo}}

    def modelos(self):
        """Os modelos que o serviço lista em ``/models``, em ordem alfabética (no máximo 500)."""
        try:
            resposta = self._http.get(self._base + '/models', headers=self._cabecalhos)
        except httpx.ReadTimeout as erro:
            raise self._erro('demora', '', detalhe=type(erro).__name__) from erro
        except httpx.TransportError as erro:
            raise self._erro('conexao', '', detalhe=type(erro).__name__) from erro
        if resposta.status_code != 200:
            raise self._erro(tipo_da_falha(resposta.status_code, resposta.text), '', resposta.status_code, resposta.text)
        try:
            lista = resposta.json()['data']
            ids = {item['id'] for item in lista if isinstance(item.get('id'), str) and item['id'].strip()}
        except (ValueError, KeyError, TypeError, AttributeError) as erro:
            raise self._erro('sem_resposta', '', 200, type(erro).__name__) from erro
        return sorted(ids, key=str.lower)[:500]
