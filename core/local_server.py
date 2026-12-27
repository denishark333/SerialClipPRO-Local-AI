"""Servidor local com cancelamento antes de aguardar tarefas em andamento."""
import asyncio
import os
import uvicorn

from core.execution import encerrar_dispensaveis, esperar_dispensaveis, solicitar_cancelamento
from core.fila import fila
from core import registro


def parar_tudo():
    """A fila primeiro: ela precisa saber que é o app fechando, e não a pessoa desistindo do vídeo."""
    fila.parar()
    solicitar_cancelamento()
    encerrar_dispensaveis()


class LocalServer(uvicorn.Server):
    def run(self, sockets=None):
        if os.name != 'nt':
            return super().run(sockets=sockets)
        # HTTP local usa sockets; FFmpeg é executado via subprocess síncrono.
        # Evita o transporte Proactor que falha na limpeza de conexões resetadas.
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            return runner.run(self.serve(sockets=sockets))

    def handle_exit(self, sig, frame):
        if not self.should_exit:
            registro.atividade('app', 'Encerrando ClipPRO; cancelando pipeline e aguardando tarefas pendentes...')
            parar_tudo()
        super().handle_exit(sig, frame)

    async def shutdown(self, sockets=None):
        parar_tudo()
        await super().shutdown(sockets=sockets)
        # A cópia do player roda fora dos pedidos, que o servidor já esperou: sem isto, o FFmpeg dela sobrava.
        await asyncio.to_thread(esperar_dispensaveis)
