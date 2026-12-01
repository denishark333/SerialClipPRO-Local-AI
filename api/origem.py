"""Pedidos que mudam algo só valem vindos da própria interface do app.

O CORS impede um site aberto no navegador de LER as respostas da API, mas não de ENVIAR um
POST simples (sem corpo ou com formulário), e a porta do modo navegador é fixa (8765). Sem este
filtro, qualquer página poderia cancelar uma execução ou mandar o app instalar uma atualização.
Pedidos sem ``Origin`` (curl, scripts locais) continuam valendo: um site sempre manda o dele.
"""
import os

from fastapi import Request
from fastapi.responses import JSONResponse

from core.textos import tr

METODOS_SEGUROS = frozenset({'GET', 'HEAD', 'OPTIONS'})
#: Servidor de desenvolvimento do Vite, que repassa os pedidos para a API.
ORIGENS_DEV = ('http://localhost:5173', 'http://127.0.0.1:5173')


def origem_permitida(request: Request) -> bool:
    origin = request.headers.get('origin')
    if origin is None:
        return True
    # O Host já foi conferido pelo TrustedHostMiddleware: a base é a própria interface.
    permitidas = {str(request.base_url).rstrip('/'), *ORIGENS_DEV}
    permitidas.update(o.strip() for o in os.getenv('CLIPPRO_ALLOWED_ORIGINS', '').split(',') if o.strip())
    return origin in permitidas


class SoDaInterface:
    """Middleware ASGI: recusa com 403 os métodos que alteram algo vindos de outra origem."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] not in METODOS_SEGUROS \
                and not origem_permitida(Request(scope)):
            await JSONResponse({'detail': tr('seletor.origem')}, status_code=403)(scope, receive, send)
            return
        await self.app(scope, receive, send)
