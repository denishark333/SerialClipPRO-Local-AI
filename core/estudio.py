"""Enquadramento do estúdio: o formato válido da config e a leitura segura do que está salvo.

A mesma regra vale para o que a interface envia (``StudioConfigRequest`` na API) e para o que o
pipeline lê do disco: um ``config_layout.json`` antigo, cortado ou editado à mão não chega ao
render com valores que o FFmpeg não aceita.
"""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from core.textos import tr


class CropBox(BaseModel):
    w: float = Field(gt=0, le=100, allow_inf_nan=False)
    h: float = Field(gt=0, le=100, allow_inf_nan=False)
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)

    @model_validator(mode="after")
    def validar_limites(self):
        if self.x + self.w > 100.001 or self.y + self.h > 100.001:
            raise ValueError(tr('estudio.fora_do_video'))
        return self


class StudioConfigRequest(BaseModel):
    modo_estudio_ativo: bool
    crop_jogo: CropBox
    crop_webcam: CropBox
    #: Posição horizontal do recorte vertical do conteúdo: 0 = esquerda, 50 = centro, 100 = direita.
    foco_conteudo: float = Field(50, ge=0, le=100, allow_inf_nan=False)
    #: Corte vertical sem o estúdio: "preencher" amplia o vídeo até encher a tela (as laterais saem);
    #: "inteiro" mostra o vídeo todo no meio, com o fundo em cima e embaixo; "template" usa um template.
    enquadramento_vertical: Literal["preencher", "inteiro", "template"] = "preencher"
    #: Template do corte vertical (core/composition.TEMPLATES): o vídeo inteiro numa moldura lisa.
    template_vertical: Literal["moldura_branca", "moldura_preta", "fundo_desfocado"] = "moldura_branca"
    #: Recorte da tela: uma parte do vídeo escolhida à mão (FPS, minimapa, chat), mostrada à parte na
    #: montagem, sem reconhecimento de rosto. Por enquanto, só nos templates.
    recorte_ativo: bool = False
    crop_recorte: CropBox | None = None
    #: Fundo do vídeo inteiro: o próprio vídeo ampliado e desfocado, ou preto.
    fundo_inteiro: Literal["desfocado", "preto"] = "desfocado"
    #: "webcam": webcam em cima e conteúdo embaixo; "react": o mesmo, com o conteúdo seguindo o rosto
    #: das pessoas do vídeo; "podcast": duas pessoas, metade do corte cada.
    layout_estudio: Literal["webcam", "react", "podcast"] = "webcam"
    #: Perfil do Podcast: "dividido" (duas pessoas), "centralizado" (um corte vertical único) ou
    #: "automatico" (um ou outro em cada plano, pelos rostos que aparecem nele).
    perfil_podcast: Literal["dividido", "centralizado", "automatico"] = "dividido"
    #: Lados do plano aberto no Podcast: cada um preso à sua metade do vídeo.
    crop_esquerda: CropBox | None = None
    crop_direita: CropBox | None = None
    #: No corte vertical, o lado esquerdo fica em cima, a menos que este campo seja verdadeiro.
    podcast_direita_em_cima: bool = False

    @model_validator(mode="after")
    def validar_lados(self):
        if (self.crop_esquerda and self.crop_esquerda.x + self.crop_esquerda.w > 50.001) or \
                (self.crop_direita and self.crop_direita.x < 49.999):
            raise ValueError(tr('estudio.fora_do_lado'))
        return self


#: Config usada quando não há nada salvo (ou o salvo não serve): estúdio desligado.
CONFIG_PADRAO = {
    "modo_estudio_ativo": False,
    "crop_jogo": {"w": 100, "h": 100, "x": 0, "y": 0},
    "crop_webcam": {"w": 35, "h": 35, "x": 60, "y": 55},
    "foco_conteudo": 50,
}

#: Presets muito antigos guardavam os quadros em pixels de uma fonte 1920x1080, e não em %.
_LARGURA_ANTIGA, _ALTURA_ANTIGA = 1920, 1080


def _quadro_em_porcentagem(quadro):
    """Converte um quadro do formato antigo (pixels) para %; os atuais passam como estão."""
    if not isinstance(quadro, dict):
        return quadro
    try:
        em_pixels = float(quadro.get('w', 0)) > 100 or float(quadro.get('h', 0)) > 100
    except (TypeError, ValueError):
        return quadro
    if not em_pixels:
        return quadro
    convertido = dict(quadro)
    for campo, base in (('x', _LARGURA_ANTIGA), ('w', _LARGURA_ANTIGA), ('y', _ALTURA_ANTIGA), ('h', _ALTURA_ANTIGA)):
        if campo in convertido:
            convertido[campo] = float(convertido[campo]) / base * 100
    return convertido


def normalizar(dados):
    """A config salva, já no formato atual e validada; levanta ``ValueError`` se ela não servir.

    Campos desconhecidos saem; ``enquadramento_feito`` (marcado ao salvar pela interface) é mantido.
    """
    if not isinstance(dados, dict):
        raise ValueError('a config do estúdio não é um objeto JSON')
    migrados = {chave: _quadro_em_porcentagem(valor) if chave.startswith('crop_') else valor
                for chave, valor in dados.items()}
    try:
        config = StudioConfigRequest.model_validate(migrados).model_dump()
    except ValidationError as erro:
        raise ValueError(str(erro)) from erro
    if 'enquadramento_feito' in dados:
        config['enquadramento_feito'] = bool(dados['enquadramento_feito'])
    return config


def padrao():
    """Uma cópia da config padrão (quem recebe pode alterá-la sem afetar as próximas leituras)."""
    return {chave: dict(valor) if isinstance(valor, dict) else valor for chave, valor in CONFIG_PADRAO.items()}
