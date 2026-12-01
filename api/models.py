from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Literal
from core.textos import tr

class PipelineRequest(BaseModel):
    entrada: str = Field(min_length=1)
    max_cortes: int = Field(default=50, ge=1, le=50)
    ignorar_inicio_segundos: float = Field(default=0, ge=0, allow_inf_nan=False)
    modo_curadoria: Literal["hibrido", "contexto", "picos"] = "hibrido"
    limite_amostras: int = Field(default=40, ge=10, le=80)
    termos_jogo: str = Field(default="", max_length=500)
    idioma: Literal["pt", "en", "es", "fr", "de", "it", "ja", "ko", "auto"] = "pt"
    foco: str = Field(default="", max_length=500)

    @field_validator("entrada")
    @classmethod
    def limpar_entrada(cls, valor):
        valor = valor.strip().strip('\"').strip("'")
        if not valor:
            raise ValueError(tr('entrada.vazia'))
        return valor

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

class PlanosPreviewRequest(BaseModel):
    #: URL da mídia aberta no editor: o preview do estúdio ou o original de um corte da revisão.
    midia: str = Field(min_length=1, max_length=500)
    #: Áreas da tela dividida em edição (ainda não salvas), como em StudioConfigRequest.
    crop_esquerda: CropBox | None = None
    crop_direita: CropBox | None = None
    #: Webcam + conteúdo: o quadro desenhado é a referência para reencontrar a webcam em cada cena.
    layout_estudio: Literal["webcam", "react", "podcast"] = "podcast"
    crop_webcam: CropBox | None = None

class ExportRequest(BaseModel):
    videos: List[str]
