import { useEffect, useState } from 'react';

let quadro = null;

/** Larguras dos textos em vezes a altura das maiúsculas, e essa altura em vezes o tamanho da letra. */
export function medir(fonte, textos) {
  quadro ??= document.createElement('canvas').getContext?.('2d') ?? false;
  // Sem o canvas (nos testes), uma letra média: só a posição fica aproximada.
  if (!quadro) return { maiuscula: 0.72, larguras: textos.map(texto => texto.length * 0.55) };
  quadro.font = `${fonte.peso} 1000px '${fonte.familia}'`;
  const maiuscula = quadro.measureText('H').actualBoundingBoxAscent / 1000;
  return { maiuscula, larguras: textos.map(texto => quadro.measureText(texto).width / 1000 / maiuscula) };
}

/** A medida só vale com a fonte carregada: verdadeiro quando ela está. */
export function useFontePronta(fonte) {
  const [pronta, setPronta] = useState('');
  useEffect(() => {
    let vivo = true;
    Promise.resolve(document.fonts?.load(`${fonte.peso} 100px '${fonte.familia}'`)).catch(() => {}).then(() => { if (vivo) setPronta(fonte.id); });
    return () => { vivo = false; };
  }, [fonte]);
  return pronta === fonte.id;
}
