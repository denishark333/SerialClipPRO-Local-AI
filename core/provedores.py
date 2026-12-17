"""IAs por API Key, opcionais: a curadoria e o texto para publicar usam o serviço escolhido no lugar do Ollama.

Todos falam o formato de chat da OpenAI. ``ClienteCompativel.chat`` aceita e devolve o mesmo que o cliente do
Ollama, então quem chama não precisa saber qual dos dois está em uso. O formato da resposta (schema JSON) é
sempre exigido do serviço: sem ele, os modelos esquecem campos.
"""
import math
import re

import httpx

from core import registro
from core.erros import ErroEsperado
from core.textos import tr

#: Endereço e modelos avaliados de cada serviço, com o nome e o perfil de cada um. O primeiro modelo é o padrão.
PROVEDORES = {
    'gemini': {'nome': 'Gemini', 'endereco': 'https://generativelanguage.googleapis.com/v1beta/openai',
               'modelos': {'gemini-3.1-flash-lite': ('Gemini 3.1 Flash-Lite', 'Recomendado'),
                           'gemini-3.5-flash-lite': ('Gemini 3.5 Flash-Lite', 'Seletivo')}},
}

#: Falhas que costumam passar sozinhas, numa nova tentativa.
PASSAGEIRAS = frozenset({'limite', 'lotado', 'conexao'})


class ErroProvedor(ErroEsperado):
    """Falha do serviço de IA, com a frase para a tela. ``detalhe`` é o texto técnico, sem a chave.

    tipo: chave, sem_saldo, limite, limite_dia, lotado, modelo, conexao, sem_resposta, formato ou recusou.
    ``esperar`` é quantos segundos o serviço pediu antes da próxima tentativa, quando ele diz.
    """

    def __init__(self, tipo, nome, modelo='', status=0, detalhe='', esperar=None):
        super().__init__(tr(f'provedor.{tipo}', nome=nome, modelo=modelo, status=status), 'ia')
        self.tipo, self.status_code, self.detalhe, self.esperar = tipo, status, detalhe, esperar

    @property
    def passageira(self):
        return self.tipo in PASSAGEIRAS


def _tipo(status, texto):
    """O que o código HTTP e o corpo dizem. O Google responde 400, e não 401, a uma chave errada."""
    texto = texto.lower()
    if status == 401 or (status in (400, 403) and re.search(r'api[ _]key|authorization header', texto)):
        return 'chave'
    if status == 402 or 'insufficient_quota' in texto:
        return 'sem_saldo'
    if status == 429:
        return 'limite_dia' if re.search(r'per[ _]?day|daily', texto) else 'limite'
    if status == 404:
        return 'modelo'
    return 'lotado' if status >= 500 else 'recusou'


def _espera_pedida(resposta, texto):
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


class ClienteCompativel:
    """Cliente de um serviço com o formato de chat da OpenAI, com a interface que o app usa do Ollama."""

    def __init__(self, nome, endereco, chave, timeout=180, transporte=None):
        self.nome, self._chave = nome, chave
        # Sem seguir redirecionamento (padrão do httpx): a chave só vai para o endereço configurado.
        self._http = httpx.Client(timeout=timeout, transport=transporte, follow_redirects=False)
        self._url = endereco.rstrip('/') + '/chat/completions'

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()

    def fechar(self):
        self._http.close()

    def _erro(self, tipo, modelo, status=0, detalhe='', esperar=None):
        detalhe = ' '.join(str(detalhe).split()).replace(self._chave, '***')[:300]
        registro.atividade('ia', f'{self.nome}: {tipo} (HTTP {status}, modelo {modelo}). {detalhe}')
        return ErroProvedor(tipo, self.nome, modelo, status, detalhe, esperar)

    def chat(self, model, messages, format=None, options=None, think=None):  # noqa: A002 - nomes do cliente do Ollama
        """Como ``ollama.Client.chat``; ``num_ctx`` e ``think`` são do Ollama e não têm uso aqui."""
        opcoes = options or {}
        corpo = {'model': model, 'messages': messages}
        if 'temperature' in opcoes:
            corpo['temperature'] = opcoes['temperature']
        if 'num_predict' in opcoes:
            corpo['max_tokens'] = opcoes['num_predict']
        if format:
            corpo['response_format'] = {'type': 'json_schema', 'json_schema': {'name': 'resposta', 'schema': format}}
        try:
            resposta = self._http.post(self._url, json=corpo, headers={'Authorization': f'Bearer {self._chave}'})
        except httpx.TransportError as erro:
            raise self._erro('conexao', model, detalhe=type(erro).__name__) from erro
        if resposta.status_code != 200:
            texto = resposta.text
            raise self._erro(_tipo(resposta.status_code, texto), model, resposta.status_code, texto,
                             _espera_pedida(resposta, texto))
        try:
            escolha = resposta.json()['choices'][0]
            conteudo = escolha['message']['content']
        except (ValueError, KeyError, IndexError, TypeError) as erro:
            raise self._erro('sem_resposta', model, 200, type(erro).__name__) from erro
        if not conteudo:
            # O serviço respondeu sem texto (filtro de conteúdo, por exemplo).
            raise self._erro('sem_resposta', model, 200, escolha.get('finish_reason') or '')
        return {'message': {'content': conteudo}}
