import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { NotasMarkdown } from '../src/components/layout/NotasMarkdown';

// Notas da Release como o GitHub entrega: português, a âncora e o inglês.
const NOTAS = [
  '# Serial ClipPRO 3.2.3',
  '',
  '**Português** · [English below](#english)',
  '',
  '## Novidades',
  '',
  '- Cortes que **terminam a frase**, até `120 s`.',
  '- Veja [as notas completas](https://github.com/exemplo/releases).',
  '',
  '```',
  '1401AC8D9614A1EF',
  '```',
  '',
  '---',
  '',
  '<a id="english"></a>',
  '## English',
  '',
  '- Clips that finish the sentence.',
].join('\n');

const html = (texto, idioma) => renderToStaticMarkup(<NotasMarkdown texto={texto} idioma={idioma} />);

describe('NotasMarkdown', () => {
  it('mostra só o trecho do idioma da interface', () => {
    const pt = html(NOTAS, 'pt-BR');
    expect(pt).toContain('Novidades');
    expect(pt).not.toContain('English');
    const en = html(NOTAS, 'en');
    expect(en).toContain('Clips that finish the sentence.');
    expect(en).not.toContain('Novidades');
  });

  it('títulos, listas, negrito, código, bloco de código e linha', () => {
    const pt = html(NOTAS, 'pt-BR');
    expect(pt).toMatch(/<p class="text-base font-bold[^"]*">Serial ClipPRO 3.2.3<\/p>/);
    expect(pt).toMatch(/<ul[^>]*><li>Cortes que <strong[^>]*>terminam a frase<\/strong>, até <code[^>]*>120 s<\/code>\.<\/li>/);
    expect(pt).toMatch(/<pre[^>]*>1401AC8D9614A1EF<\/pre>/);
    expect(pt).toContain('<hr');
  });

  it('a linha "English below" (só faz sentido no GitHub) não aparece', () => {
    expect(html(NOTAS, 'pt-BR')).not.toContain('English below');
  });

  it('links viram texto, sem abrir nada dentro do app', () => {
    const pt = html(NOTAS, 'pt-BR');
    expect(pt).not.toContain('<a ');
    expect(pt).toMatch(/<span[^>]*title="https:\/\/github.com\/exemplo\/releases"[^>]*>as notas completas<\/span>/);
  });

  it('HTML no texto das notas não é executado nem injetado', () => {
    const perigoso = '- antes <script>alert(1)</script> <img src=x onerror=alert(2)> depois\n- **<b>negrito</b>**';
    const saida = html(perigoso, 'pt-BR');
    expect(saida).not.toMatch(/<script|<img|onerror/);
    expect(saida).toContain('antes alert(1)  depois');
  });
});
