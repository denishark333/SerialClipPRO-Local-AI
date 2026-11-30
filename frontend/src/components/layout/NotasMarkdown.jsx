import React from 'react';

// Notas da Release (Markdown do GitHub) em elementos React, sem HTML injetado.
// Cobre o que as notas usam: títulos, listas, negrito, código, blocos de código, links e linhas.
// As notas são bilíngues: o trecho do outro idioma (depois de <a id="english">) fica de fora.

function trechoDoIdioma(texto, idioma) {
  const marca = texto.search(/<a id="english"><\/a>/i);
  if (marca < 0) return texto;
  return idioma === 'en' ? texto.slice(marca) : texto.slice(0, marca);
}

// Negrito, código e links dentro de uma linha.
function emLinha(texto, chave) {
  const partes = [];
  const padrao = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let ultimo = 0;
  let achado;
  while ((achado = padrao.exec(texto))) {
    if (achado.index > ultimo) partes.push(texto.slice(ultimo, achado.index));
    const trecho = achado[0];
    const id = `${chave}-${achado.index}`;
    if (trecho.startsWith('**')) partes.push(<strong key={id} className="font-bold text-white">{trecho.slice(2, -2)}</strong>);
    else if (trecho.startsWith('`')) partes.push(<code key={id} className="rounded bg-purple-950/60 px-1 font-mono text-cyan-200">{trecho.slice(1, -1)}</code>);
    else {
      // Link: só o texto. Âncoras internas (#english) não levam a lugar nenhum dentro do app.
      const [, rotulo, url] = trecho.match(/\[([^\]]+)\]\(([^)]+)\)/);
      partes.push(url.startsWith('#') ? rotulo : <span key={id} className="text-cyan-300 underline decoration-dotted" title={url}>{rotulo}</span>);
    }
    ultimo = achado.index + trecho.length;
  }
  if (ultimo < texto.length) partes.push(texto.slice(ultimo));
  return partes;
}

export function NotasMarkdown({ texto, idioma }) {
  const linhas = trechoDoIdioma(texto, idioma).replace(/<[^>]+>/g, '').split(/\r?\n/);
  const blocos = [];
  let lista = null;
  let codigo = null;
  const fecharLista = () => {
    if (lista) blocos.push(<ul key={`l${blocos.length}`} className="ml-4 list-disc space-y-1.5 marker:text-purple-400">{lista}</ul>);
    lista = null;
  };

  linhas.forEach((linha, n) => {
    if (linha.trim().startsWith('```')) {
      if (codigo) {
        blocos.push(<pre key={`c${n}`} className="overflow-x-auto rounded-md bg-black/50 p-2 font-mono text-[11px] text-cyan-200">{codigo.join('\n')}</pre>);
        codigo = null;
      } else { fecharLista(); codigo = []; }
      return;
    }
    if (codigo) { codigo.push(linha); return; }

    const titulo = linha.match(/^(#{1,4})\s+(.*)$/);
    const item = linha.match(/^\s*[-*]\s+(.*)$/);
    if (item) { (lista ||= []).push(<li key={n}>{emLinha(item[1], n)}</li>); return; }
    fecharLista();
    // A linha "Português · [English below](#english)" só faz sentido na página da Release.
    if (!linha.trim() || /\]\(#english\)/i.test(linha)) return;
    if (titulo) {
      const nivel = titulo[1].length;
      const classe = nivel === 1 ? 'text-base font-bold text-cyan-200' : 'mt-1 text-sm font-bold text-purple-200';
      blocos.push(<p key={n} className={classe}>{emLinha(titulo[2], n)}</p>);
    } else if (/^\s*(-{3,}|\*{3,})\s*$/.test(linha)) {
      blocos.push(<hr key={n} className="border-purple-800/60" />);
    } else {
      blocos.push(<p key={n}>{emLinha(linha, n)}</p>);
    }
  });
  fecharLista();
  return <div className="space-y-2 leading-relaxed">{blocos}</div>;
}
