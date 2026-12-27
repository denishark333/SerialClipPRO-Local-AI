import React from 'react';

// Larguras (px) do nome mais comprido, "Webcam + Conteúdo", numa linha: com as letras espaçadas e juntas.
const ESPACADO = 104;
const JUNTO = 96;

// O nome da montagem em cima do celular. No celular estreito ele quebra em duas linhas, na largura dele: numa
// linha só, empurrava a lupa e os botões ao lado para fora do card. Os dois celulares começam na mesma altura.
export function RotuloCelular({ larguraCelular, children }) {
  const largura = larguraCelular || ESPACADO;
  const estreito = largura < JUNTO;
  return (
    <span style={estreito ? { width: larguraCelular } : undefined}
      className={`text-[10px] font-mono text-slate-300 font-bold uppercase ${estreito
        ? 'flex h-6 items-end justify-center text-center leading-3' : `whitespace-nowrap ${largura < ESPACADO ? '' : 'tracking-wider'}`}`}>
      {children}
    </span>
  );
}
