import { useEffect } from 'react';
import { so, usePreferencia } from './preferencias';

// Tema da interface: Claro, Escuro ou Sistema (acompanha o Windows). As cores ficam em temas.css;
// aqui só se decide qual vale, no data-tema do <html>. O index.html faz a mesma conta antes de a
// tela aparecer, para o app não piscar escuro ao abrir no claro.
export const CHAVE_TEMA = 'clippro_tema';
export const TEMAS = ['claro', 'escuro', 'sistema'];
export const TEMA_PADRAO = 'escuro';

const sistemaClaro = () => window.matchMedia?.('(prefers-color-scheme: light)');

/** O tema que vale na tela: a escolha ou, em Sistema, o do Windows. */
export function temaEmUso(escolha) {
  if (escolha !== 'sistema') return escolha;
  return sistemaClaro()?.matches ? 'claro' : 'escuro';
}

/** Escolha de tema lembrada, já aplicada na página; em Sistema, muda junto com o Windows. */
export function useTema() {
  const [tema, setTema] = usePreferencia(CHAVE_TEMA, TEMA_PADRAO, so.opcao(TEMAS));
  useEffect(() => {
    const aplicar = () => { document.documentElement.dataset.tema = temaEmUso(tema); };
    aplicar();
    const consulta = tema === 'sistema' ? sistemaClaro() : null;
    consulta?.addEventListener('change', aplicar);
    return () => consulta?.removeEventListener('change', aplicar);
  }, [tema]);
  return [tema, setTema];
}
