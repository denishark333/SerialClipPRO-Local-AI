import { describe, expect, it } from 'vitest';
import {
  ENQUADRAMENTO_PADRAO, PROPORCAO_PESSOA, configParaEnquadramento, enquadramentoParaConfig, pessoasPadrao,
} from '../src/components/studio/enquadramento';

describe('pessoasPadrao', () => {
  it('as duas metades lado a lado, na proporção de cada metade do corte, sem uma invadir a outra', () => {
    const [esquerda, direita] = pessoasPadrao(16 / 9);
    expect(esquerda.x + esquerda.width).toBeCloseTo(50);
    expect(direita.x).toBe(50);
    for (const lado of [esquerda, direita]) {
      // Em pixels de 16:9, altura = largura × 8/9 (cada metade do corte é 1080 × 960).
      expect(lado.height / 100 * 9).toBeCloseTo(lado.width / 100 * 16 * PROPORCAO_PESSOA);
      expect(lado.y + lado.height).toBeLessThanOrEqual(100);
    }
  });

  it('vídeo alto demais: a altura fica em 100% e a largura se ajusta', () => {
    const [esquerda] = pessoasPadrao(3);
    expect(esquerda.height).toBe(100);
    expect(esquerda.y).toBe(0);
    expect(esquerda.width).toBeLessThan(50);
  });
});

describe('config do backend e estado do editor', () => {
  const editor = {
    ativo: true, layout: 'react', foco: 37.123456, direitaEmCima: true,
    webcam: { x: 70.123456, y: 5, width: 25, height: 30 },
    esquerda: { x: 5, y: 10, width: 40, height: 60 },
    direita: { x: 55, y: 10, width: 40, height: 60 },
  };

  it('ida e volta preservam o que o usuário enquadrou', () => {
    const config = enquadramentoParaConfig(editor);
    expect(config).toMatchObject({
      modo_estudio_ativo: true, layout_estudio: 'react', perfil_podcast: 'automatico', foco_conteudo: 37.12,
      crop_webcam: { x: 70.1235, y: 5, w: 25, h: 30 }, crop_jogo: { x: 0, y: 0, w: 100, h: 100 },
      podcast_direita_em_cima: true,
    });
    const volta = configParaEnquadramento(config);
    expect(volta.layout).toBe('react');
    expect(volta.webcam.x).toBeCloseTo(70.1235);
    expect(volta.esquerda).toEqual(editor.esquerda);
    expect(volta.direita).toEqual(editor.direita);
    expect(volta.direitaEmCima).toBe(true);
  });

  it('vídeo inteiro e o fundo vão e voltam; o que não for conhecido volta a preencher e desfocado', () => {
    const config = enquadramentoParaConfig({ ...editor, ativo: false, vertical: 'inteiro', fundo: 'preto' });
    expect(config).toMatchObject({ enquadramento_vertical: 'inteiro', fundo_inteiro: 'preto' });
    expect(configParaEnquadramento(config)).toMatchObject({ vertical: 'inteiro', fundo: 'preto' });
    expect(enquadramentoParaConfig(editor)).toMatchObject({ enquadramento_vertical: 'preencher', fundo_inteiro: 'desfocado' });
    expect(configParaEnquadramento({ enquadramento_vertical: 'esticar', fundo_inteiro: 'verde' }))
      .toMatchObject({ vertical: 'preencher', fundo: 'desfocado' });
  });

  it('o template vai e volta; um template desconhecido vira a moldura branca', () => {
    const config = enquadramentoParaConfig({ ...editor, ativo: false, vertical: 'template', template: 'moldura_preta' });
    expect(config).toMatchObject({ enquadramento_vertical: 'template', template_vertical: 'moldura_preta' });
    expect(configParaEnquadramento(config)).toMatchObject({ vertical: 'template', template: 'moldura_preta' });
    expect(configParaEnquadramento({ enquadramento_vertical: 'template', template_vertical: 'neon' }))
      .toMatchObject({ vertical: 'template', template: 'moldura_branca' });
  });

  it('o recorte da tela vai e volta; uma área fora do vídeo volta ao padrão', () => {
    const recorte = { x: 2, y: 3, width: 15, height: 40 };
    const config = enquadramentoParaConfig({ ...editor, recorteAtivo: true, recorte });
    expect(config).toMatchObject({ recorte_ativo: true, crop_recorte: { x: 2, y: 3, w: 15, h: 40 } });
    expect(configParaEnquadramento(config)).toMatchObject({ recorteAtivo: true, recorte });
    expect(enquadramentoParaConfig(editor).recorte_ativo).toBe(false);
    expect(configParaEnquadramento({ crop_recorte: { x: 90, y: 0, w: 20, h: 10 } }).recorte).toEqual(ENQUADRAMENTO_PADRAO.recorte);
  });

  it('sem config, o padrão (com o estúdio desligado)', () => {
    expect(configParaEnquadramento(null)).toEqual({ ...ENQUADRAMENTO_PADRAO, ativo: false });
  });

  it('presets antigos em pixels de 1920 × 1080 viram porcentagem', () => {
    const volta = configParaEnquadramento({ modo_estudio_ativo: true, crop_webcam: { x: 960, y: 540, w: 480, h: 270 } });
    expect(volta.webcam).toEqual({ x: 50, y: 50, width: 25, height: 25 });
  });

  it('foco limitado a 0–100 e layout desconhecido vira webcam', () => {
    expect(configParaEnquadramento({ foco_conteudo: 140 }).foco).toBe(100);
    expect(configParaEnquadramento({ foco_conteudo: -3 }).foco).toBe(0);
    expect(configParaEnquadramento({ layout_estudio: 'outro' }).layout).toBe('webcam');
  });

  it('área do Podcast fora da sua metade (o backend recusaria) volta ao padrão', () => {
    const volta = configParaEnquadramento({
      crop_esquerda: { x: 30, y: 0, w: 40, h: 50 }, // passa da metade do vídeo
      crop_direita: { x: 55, y: 60, w: 30, h: 50 }, // passa do fim da imagem
    });
    expect(volta.esquerda).toEqual(ENQUADRAMENTO_PADRAO.esquerda);
    expect(volta.direita).toEqual(ENQUADRAMENTO_PADRAO.direita);
  });
});
