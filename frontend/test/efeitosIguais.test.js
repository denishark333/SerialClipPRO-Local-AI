import { describe, expect, it } from 'vitest';
import referencia from '../../tests/dados/efeitos_contas.json';
import { RAIO_CIRCULO, degrausDaRampa, duracaoFinal } from '../src/efeitosCorte';
import { LARGURA, caminhoDoCirculo, setaNoTempo } from '../src/sobreposicoes';
import { legendaNoInstante, montarLegenda, pecasDaLegenda, unidades } from '../src/legendaForte';
import { falaNoInstante, zoomNoInstante } from '../src/falaNaCena';
import { animadoNoInstante, montarAnimado } from '../src/textoAnimado';

// A prévia da tela e o vídeo final usam as mesmas contas: esta referência é gravada pelo Python
// (tests/test_efeitos_valores.py), que também se confere contra ela.
const pares = texto => texto.split(' ').map(par => par.split(',').map(Number));
const iguais = (obtidos, esperados, folga) => {
  expect(obtidos).toHaveLength(esperados.length);
  obtidos.forEach((valores, i) => valores.forEach((valor, k) =>
    expect(Math.abs(valor - esperados[i][k]), `ponto ${i}`).toBeLessThan(folga)));
};

describe('prévia dos efeitos igual ao vídeo final', () => {
  it('a seta, em vários pontos da tela e instantes', () => {
    for (const { alvo: [x, y], t, pontos } of referencia.seta) iguais(pares(setaNoTempo(x, y, t)), pontos, 0.06);
  });

  it('o círculo, nos três tamanhos', () => {
    for (const { centro: [x, y], tamanho, pontos } of referencia.circulo) {
      const caminho = caminhoDoCirculo(x, y, RAIO_CIRCULO[tamanho] * LARGURA);
      iguais(caminho.slice(1).split('L').map(par => par.split(' ').map(Number)), pontos, 0.06);
    }
  });

  it('o texto animado, em cada movimento, do começo ao fim', () => {
    for (const { movimento, frase: [tamanho, y, larguras, letras, duracao, x, frente], t, fortes, estados } of referencia.animado) {
      const plano = montarAnimado({ movimento, tamanho, x, y }, larguras, letras, duracao, frente);
      expect([...plano.fortes].sort((a, b) => a - b)).toEqual(fortes);
      iguais(animadoNoInstante(plano, t).map(e => [e.i, e.x, e.y, e.altura, e.escala, e.giro, e.alfa, e.volta, e.luz, e.atras, e.vazado, e.copia,
        ...(e.janela ?? [])].map(Number)), estados.map(estado => estado.map(Number)), 0.01);
    }
  });

  it('a legenda Palavra forte: as palavras juntas, a escolhida, os lugares e o movimento', () => {
    for (const { frase, escolhida, escala, unidades: juntas, pecas, total, lugares, estados } of referencia.legenda_forte) {
      const textos = frase.split(' ');
      expect(unidades(textos), frase).toEqual(juntas);
      expect(pecasDaLegenda(textos, escolhida), frase).toEqual(pecas);
      const plano = montarLegenda(pecas.map(([, , papel]) => papel), pecas.map(([texto]) => [...texto].length * 0.8), 74, escala);
      expect(plano.total, frase).toBeCloseTo(total, 2);
      iguais(plano.lugares, lugares, 0.01);
      for (const [t, lista] of estados) lista.forEach((esperado, i) => {
        const estado = legendaNoInstante(plano, i, pecas[i][2] === 'forte', i * 0.3, 2.6, t);
        expect(estado === null, `${frase} ${i} ${t}`).toBe(esperado === null);
        if (esperado) for (const chave of Object.keys(esperado)) expect(Math.abs(estado[chave] - esperado[chave]), `${frase} ${chave}`).toBeLessThan(0.001);
      });
    }
  });

  it('a legenda Fala na cena: a entrada, a saída e o rastro de cada palavra', () => {
    for (const [t, falta, esperado] of referencia.fala_na_cena) {
      const estado = falaNoInstante(t, falta);
      expect(estado === null, `${t} ${falta}`).toBe(esperado === null);
      if (esperado) iguais([[estado.dy, estado.alfa, estado.rastro]], [esperado], 0.001);
    }
  });

  it('a legenda Fala na cena: quanto a imagem se aproxima no zoom', () => {
    const { zoom, estados } = referencia.zoom_da_fala;
    for (const [t, esperado] of estados) expect(zoomNoInstante(zoom, t), t).toBeCloseTo(esperado, 4);
  });

  it('os degraus da velocidade em rampa', () => {
    for (const { de, ate, fator, degraus } of referencia.rampa) iguais(degrausDaRampa(de, ate, fator), degraus, 0.0002);
  });

  it('a duração do corte depois dos efeitos', () => {
    const [inicio, fim] = referencia.intervalo;
    for (const { nome, efeitos, segundos } of referencia.duracao) expect(duracaoFinal(efeitos, inicio, fim), nome).toBeCloseTo(segundos, 2);
  });
});
