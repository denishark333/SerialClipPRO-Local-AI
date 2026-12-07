from pydantic import BaseModel, Field, field_validator
from typing import List, Literal
from core.textos import tr
from core.plataformas import limpar_entrada
# O formato do enquadramento mora no core: o pipeline valida com ele o que lê do disco.
from core.estudio import CropBox, StudioConfigRequest  # noqa: F401 - usados pelas rotas e testes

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
        valor = limpar_entrada(valor)
        if not valor:
            raise ValueError(tr('entrada.vazia'))
        return valor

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
