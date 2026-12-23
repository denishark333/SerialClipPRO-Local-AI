"""O que está nos controles do Pipeline, do enquadramento e da Fila, igual em todas as telas abertas do app.

O PC e o celular mostram a mesma interface. Cada tela publica aqui o que a pessoa mudou e recebe o que mudou na
outra; a versão vai junto do /api/status, que as telas já consultam a cada segundo. Fica só na memória: ao abrir o
app, a tela do PC publica as escolhas lembradas por ela.
"""
import json
import secrets
import threading

#: O que as telas publicam. O enquadramento salvo ('estudio_salvo') e a Marca do Canal ('marca_salva') só o servidor
#: escreve, ao salvar.
CHAVES = frozenset({'entrada', 'trechos', 'max_cortes', 'ignorar_inicio', 'modo', 'amostras', 'termos', 'idioma', 'foco',
                    'enquadramento', 'fila'})
MAXIMO = 256 * 1024
#: Campos que dizem qual vídeo usar: um link ou um arquivo do PC.
CAMPOS_DE_VIDEO = frozenset({'entrada', 'fonte', 'caminho'})


def videos_citados(valor, listas=False):
    """Todos os vídeos citados num pedido. ``listas``: também os das listas "videos", os das montagens."""
    if isinstance(valor, dict):
        for campo, item in valor.items():
            if campo in CAMPOS_DE_VIDEO and isinstance(item, str):
                yield item
            elif listas and campo == 'videos' and isinstance(item, list):
                yield from (video for video in item if isinstance(video, str))
            yield from videos_citados(item, listas)
    elif isinstance(valor, list):
        for item in valor:
            yield from videos_citados(item, listas)


class Painel:
    def __init__(self):
        self._lock = threading.Lock()
        #: Muda a cada abertura do app: a tela que ficou aberta percebe que a memória recomeçou.
        self._sessao = secrets.token_hex(4)
        self._versao = 0
        self._valores = {}

    def versao(self):
        with self._lock:
            return f'{self._sessao}:{self._versao}'

    def estado(self):
        with self._lock:
            return {'sessao': self._sessao, 'versao': self._versao, 'valores': dict(self._valores)}

    def mudar(self, mudancas):
        """Guarda os valores e devolve o estado. ValueError com uma chave desconhecida ou um valor grande demais."""
        if set(mudancas) - CHAVES or len(json.dumps(mudancas)) > MAXIMO:
            raise ValueError('mudança recusada')
        return self._guardar(mudancas)

    def enquadramento_salvo(self, config):
        self._guardar({'estudio_salvo': config})

    def marca_salva(self, config):
        self._guardar({'marca_salva': config})

    def _guardar(self, mudancas):
        with self._lock:
            novas = {chave: valor for chave, valor in mudancas.items()
                     if chave not in self._valores or self._valores[chave] != valor}
            if novas:
                self._valores.update(novas)
                self._versao += 1
        return self.estado()

    def videos(self):
        with self._lock:
            return set(videos_citados(self._valores, listas=True))


painel = Painel()
