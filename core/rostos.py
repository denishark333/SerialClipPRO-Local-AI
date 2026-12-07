"""Detecção de rostos com o YuNet (OpenCV Zoo, MIT) no onnxruntime, sem OpenCV.

O modelo em assets/modelos/yunet sai de scripts/modelo_rostos.py: o oficial, com a entrada
declarada dinâmica. A decodificação e o NMS reproduzem o cv2.FaceDetectorYN.
"""
import threading

import numpy as np

from core.config import BASE_DIR

MODELO = BASE_DIR / 'assets' / 'modelos' / 'yunet' / 'yunet_2023mar_dinamico.onnx'
PASSOS = (8, 16, 32)
#: Abaixo disso, não conta como rosto. Medido num podcast real: rostos de 0,85 a 0,93,
#: falsos positivos até 0,68.
CONFIANCA = 0.75
#: Sobreposição (IoU) a partir da qual duas caixas são o mesmo rosto.
LIMIAR_NMS = 0.3

_sessao = None
_trava = threading.Lock()


def _sessao_onnx():
    global _sessao
    with _trava:
        if _sessao is None:
            import onnxruntime
            opcoes = onnxruntime.SessionOptions()
            opcoes.log_severity_level = 3
            _sessao = onnxruntime.InferenceSession(str(MODELO), opcoes, providers=['CPUExecutionProvider'])
        return _sessao


def _nms(caixas, notas, limiar):
    """Índices mantidos, da maior nota para a menor (caixas em x1, y1, x2, y2)."""
    ordem = np.argsort(-notas)
    areas = (caixas[:, 2] - caixas[:, 0]) * (caixas[:, 3] - caixas[:, 1])
    mantidos = []
    while ordem.size:
        i = ordem[0]
        mantidos.append(i)
        resto = ordem[1:]
        x1 = np.maximum(caixas[i, 0], caixas[resto, 0])
        y1 = np.maximum(caixas[i, 1], caixas[resto, 1])
        x2 = np.minimum(caixas[i, 2], caixas[resto, 2])
        y2 = np.minimum(caixas[i, 3], caixas[resto, 3])
        inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
        iou = inter / (areas[i] + areas[resto] - inter + 1e-9)
        ordem = resto[iou <= limiar]
    return mantidos


def diagnostico():
    """Estado do detector para o self-test do instalador.

    ``modelo``: o arquivo veio no pacote; sem ele é erro de build. ``carrega``: o onnxruntime abriu o
    modelo e analisou uma imagem nesta máquina. Se não carregar, o app segue sem acompanhar rostos
    (layout fixo), por isso isso fica registrado sem barrar a instalação.
    """
    resultado = {'modelo': MODELO.is_file(), 'carrega': False, 'erro': None}
    if resultado['modelo']:
        try:
            detectar(np.zeros((240, 320, 3), np.uint8))
            resultado['carrega'] = True
        except Exception as erro:  # noqa: BLE001 - qualquer falha do onnxruntime vira diagnóstico
            resultado['erro'] = f'{type(erro).__name__}: {erro}'
    return resultado


def detectar(imagem_bgr, confianca=CONFIANCA):
    """Rostos de uma imagem BGR (altura x largura x 3, uint8), da esquerda para a direita.

    Cada rosto: ``cx`` (centro) e ``x``, ``y``, ``w``, ``h`` em fração da imagem (0 a 1) e
    ``nota`` (0 a 1).
    """
    altura, largura = imagem_bgr.shape[:2]
    # A rede reduz a imagem por até 32: completa com preto até um múltiplo, como o OpenCV.
    alt_rede, larg_rede = -(-altura // 32) * 32, -(-largura // 32) * 32
    entrada = np.zeros((1, 3, alt_rede, larg_rede), np.float32)
    entrada[0, :, :altura, :largura] = imagem_bgr.transpose(2, 0, 1)
    saidas = dict(zip((s.name for s in _sessao_onnx().get_outputs()), _sessao_onnx().run(None, {'input': entrada}), strict=True))

    caixas, notas = [], []
    for passo in PASSOS:
        colunas = larg_rede // passo
        cls = np.clip(saidas[f'cls_{passo}'][0, :, 0], 0, 1)
        obj = np.clip(saidas[f'obj_{passo}'][0, :, 0], 0, 1)
        nota = np.sqrt(cls * obj)
        validos = np.nonzero(nota >= confianca)[0]
        if not validos.size:
            continue
        bbox = saidas[f'bbox_{passo}'][0, validos]
        coluna, linha = validos % colunas, validos // colunas
        cx = (coluna + bbox[:, 0]) * passo
        cy = (linha + bbox[:, 1]) * passo
        w = np.exp(bbox[:, 2]) * passo
        h = np.exp(bbox[:, 3]) * passo
        caixas.append(np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1))
        notas.append(nota[validos])
    if not caixas:
        return []
    caixas, notas = np.concatenate(caixas), np.concatenate(notas)
    rostos = []
    for i in _nms(caixas, notas, LIMIAR_NMS):
        x1, y1, x2, y2 = caixas[i]
        rostos.append({'x': float(x1 / largura), 'y': float(y1 / altura), 'w': float((x2 - x1) / largura),
                       'h': float((y2 - y1) / altura), 'cx': float((x1 + x2) / 2 / largura), 'nota': float(notas[i])})
    return sorted(rostos, key=lambda r: r['cx'])
