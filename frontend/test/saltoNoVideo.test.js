// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { pontoDoVideo, saltar, vaiSaltar } from '../src/saltoNoVideo';

/** Um vídeo que leva um tempo em cada salto, como no navegador: ``acabar()`` termina o atual. */
function videoLento() {
  const video = document.createElement('video');
  const saltos = [];
  let tempo = 0, saltando = false;
  Object.defineProperties(video, {
    currentTime: { get: () => tempo, set: valor => { tempo = valor; saltando = true; saltos.push(valor); } },
    seeking: { get: () => saltando },
  });
  return { video, saltos, acabar() { saltando = false; video.dispatchEvent(new Event('seeked')); } };
}

describe('Salto no vídeo', () => {
  it('durante um salto, só o último ponto pedido vale, e ele vai quando o atual acaba', () => {
    const { video, saltos, acabar } = videoLento();
    [1, 2, 3, 4].forEach(ponto => saltar(video, ponto));
    expect(saltos).toEqual([1]);
    expect(vaiSaltar(video)).toBe(true);
    expect(pontoDoVideo(video)).toBe(4);
    acabar();
    expect(saltos).toEqual([1, 4]);
    expect(vaiSaltar(video)).toBe(false);
    acabar();
    expect(saltos).toEqual([1, 4]);
    saltar(video, 0);
    expect(saltos).toEqual([1, 4, 0]);
  });

  it('o ponto zero também espera a vez', () => {
    const { video, saltos, acabar } = videoLento();
    saltar(video, 5);
    saltar(video, 0);
    expect(pontoDoVideo(video)).toBe(0);
    acabar();
    expect(saltos).toEqual([5, 0]);
  });
});
