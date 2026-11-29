"""Gera o detector de rostos do app a partir do YuNet oficial (OpenCV Zoo, licença MIT).

Uso (mantenedor, uma vez por versão do modelo): ``pip install onnx`` num ambiente à parte e
``python scripts/modelo_rostos.py``. O app não depende do pacote onnx.

O modelo oficial declara a entrada fixa em 640x640; o OpenCV a ajusta por dentro, mas o
onnxruntime não. A única mudança é declarar altura, largura e o número de âncoras das saídas
como dinâmicos: pesos e operações ficam iguais, e o app detecta no tamanho real do quadro.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

import onnx

URL = ('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/'
       'face_detection_yunet/face_detection_yunet_2023mar.onnx')
SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
DESTINO = Path(__file__).resolve().parent.parent / 'assets' / 'modelos' / 'yunet' / 'yunet_2023mar_dinamico.onnx'


def main():
    with urllib.request.urlopen(URL, timeout=60) as resposta:
        dados = resposta.read()
    if hashlib.sha256(dados).hexdigest() != SHA256:
        sys.exit('O modelo baixado não confere com o SHA-256 esperado.')
    modelo = onnx.load_from_string(dados)
    entrada = modelo.graph.input[0].type.tensor_type.shape.dim
    entrada[2].dim_param, entrada[3].dim_param = 'altura', 'largura'
    for saida in modelo.graph.output:
        saida.type.tensor_type.shape.dim[1].dim_param = 'ancoras'
    # Formas intermediárias calculadas para 640x640 também deixariam de valer.
    del modelo.graph.value_info[:]
    onnx.checker.check_model(modelo)
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(modelo, DESTINO)
    print(DESTINO, hashlib.sha256(DESTINO.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
