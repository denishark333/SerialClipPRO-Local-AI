"""Links de doação iguais em todo lugar: o app, a interface, os READMEs e o botão Sponsor do GitHub."""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from core.social import DOACOES, DesktopSocial

RAIZ = Path(__file__).resolve().parent.parent


def ler(caminho):
    return (RAIZ / caminho).read_text(encoding='utf-8')


class DoacoesTests(unittest.TestCase):
    def test_o_app_abre_cada_link_e_recusa_os_outros(self):
        with patch('webbrowser.open', return_value=True) as abrir:
            for metodo, link in DOACOES.items():
                self.assertTrue(DesktopSocial().abrir_doacao(metodo))
                abrir.assert_called_with(link)
            with self.assertRaises(ValueError):
                DesktopSocial().abrir_doacao('https://example.com')

    def test_o_cabecalho_tem_os_mesmos_botoes_e_links(self):
        # Fonte única dos dois layouts (cabeçalho normal e barra lateral do Compacto).
        cabecalho = ler('frontend/src/components/layout/useCabecalho.js')
        botoes = dict(re.findall(r"\['(\w+)', 'cabecalho\.doar\w+', '([^']+)'\]", cabecalho))
        self.assertEqual(botoes, DOACOES)

    def test_os_readmes_tem_todos_os_links(self):
        for readme in ('README.md', 'README.pt-BR.md'):
            texto = ler(readme)
            for link in DOACOES.values():
                with self.subTest(readme=readme, link=link):
                    self.assertIn(f']({link})', texto)

    def test_o_botao_sponsor_do_github_tem_todos_os_links(self):
        funding = ler('.github/FUNDING.yml')
        self.assertIn('ko_fi: serialhealer', funding)
        for metodo, link in DOACOES.items():
            if metodo != 'kofi':
                with self.subTest(link=link):
                    self.assertIn(link, funding)


if __name__ == '__main__':
    unittest.main()
