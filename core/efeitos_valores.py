"""Os valores dos efeitos da Edição (``efeitos.json``, na raiz): tipos, durações, forças, medidas dos desenhos e o
limite do título. O mesmo arquivo é importado pela tela (frontend/src/efeitosCorte.js e sobreposicoes.js), então o
que a prévia mostra e o que o vídeo final faz saem dos mesmos números."""
import json

from core.config import BASE_DIR

VALORES = json.loads((BASE_DIR / 'efeitos.json').read_text(encoding='utf-8'))
