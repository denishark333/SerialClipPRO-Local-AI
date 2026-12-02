import { describe, expect, it } from 'vitest';
import { corDaNota, notaDoCorte, ordenarPelaNota } from '../src/notaCorte';

const avaliado = (interesse, clareza, desfecho, avaliacao = 'recomendado') => ({ avaliacao, interesse, clareza, desfecho });

describe('notaDoCorte', () => {
  it('soma 2 × interesse + clareza + desfecho e divide por 2, arredondando', () => {
    expect(notaDoCorte(avaliado(5, 5, 5))).toEqual({ valor: 10, bruta: 20, interesse: 5, clareza: 5, desfecho: 5 });
    expect(notaDoCorte(avaliado(3, 2, 2)).valor).toBe(5);
    expect(notaDoCorte(avaliado(3, 2, 1)).valor).toBe(5); // 9 / 2 = 4,5 arredonda para cima
    expect(notaDoCorte(avaliado(0, 0, 0)).valor).toBe(0);
  });

  it('vale para recomendado e revisar', () => {
    expect(notaDoCorte(avaliado(4, 4, 4, 'revisar')).valor).toBe(8);
  });

  it('sugestões automáticas, cortes antigos e notas faltando ficam sem nota', () => {
    expect(notaDoCorte(null)).toBeNull();
    expect(notaDoCorte(undefined)).toBeNull();
    expect(notaDoCorte(avaliado(5, 5, 5, 'sugestao'))).toBeNull();
    expect(notaDoCorte({ avaliacao: 'recomendado', interesse: 5, clareza: 5 })).toBeNull();
    expect(notaDoCorte({ avaliacao: 'recomendado', interesse: '5', clareza: 5, desfecho: 5 })).toBeNull();
    expect(notaDoCorte({ avaliacao: 'recomendado', interesse: NaN, clareza: 5, desfecho: 5 })).toBeNull();
  });
});

describe('corDaNota', () => {
  it('0 a 3 vermelho, 4 a 7 amarelo, 8 a 10 verde', () => {
    for (const valor of [0, 3]) expect(corDaNota(valor)).toContain('rose');
    for (const valor of [4, 7]) expect(corDaNota(valor)).toContain('amber');
    for (const valor of [8, 10]) expect(corDaNota(valor)).toContain('lime');
  });
});

describe('ordenarPelaNota', () => {
  it('maior nota primeiro; sem nota no fim, na ordem de geração; não altera a lista original', () => {
    const cortes = [
      { nome: 'a', curadoria: null },
      { nome: 'b', curadoria: avaliado(2, 2, 2) },
      { nome: 'c', curadoria: avaliado(5, 5, 5) },
      { nome: 'd', curadoria: avaliado(1, 1, 1, 'sugestao') },
      { nome: 'e', curadoria: avaliado(4, 3, 3) },
    ];
    const copia = [...cortes];
    expect(ordenarPelaNota(cortes, c => c.curadoria).map(c => c.nome)).toEqual(['c', 'e', 'b', 'a', 'd']);
    expect(cortes).toEqual(copia);
  });

  it('empate pela nota bruta, não pela arredondada', () => {
    // 4,5 e 5 arredondam para 5; a bruta (9 contra 10) decide.
    const cortes = [{ nome: 'x', curadoria: avaliado(3, 2, 1) }, { nome: 'y', curadoria: avaliado(3, 2, 2) }];
    expect(ordenarPelaNota(cortes, c => c.curadoria).map(c => c.nome)).toEqual(['y', 'x']);
  });
});
