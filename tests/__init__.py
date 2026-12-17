"""Ambiente das provas: rodam numa pasta de dados temporária e em português, como no CI.

Sem isto, rodadas no PC de quem desenvolve liam a pasta de dados real do app: o idioma escolhido na
interface e o modelo de IA em uso mudavam o resultado das provas. Roda antes de qualquer módulo do app
(``python -m unittest discover -s tests -t .`` ou ``python -m unittest tests.test_x``); o que o ambiente
já definir (o CI define as duas variáveis) continua valendo.
"""
import atexit
import os
import shutil
import tempfile

if not os.environ.get('CLIPPRO_DATA_DIR'):
    _pasta = tempfile.mkdtemp(prefix='clippro-provas-')
    os.environ['CLIPPRO_DATA_DIR'] = _pasta
    atexit.register(shutil.rmtree, _pasta, ignore_errors=True)
os.environ.setdefault('CLIPPRO_IDIOMA', 'pt-BR')
