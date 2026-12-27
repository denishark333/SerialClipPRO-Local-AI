import { createContext } from 'react';

// O recorte da pessoa na prévia: os mesmos blocos de um segundo do vídeo final (core/pessoa.py), em tamanho pequeno. Com ele em
// volta, o QuadroDoVideo desenha só a pessoa, para o texto animado ficar entre ela e a imagem.
export const RecorteDaPessoa = createContext(null);

/** Um bloco como o app manda: 4 bytes com o tamanho do cabeçalho, ele (JSON) e as máscaras, um byte por ponto. */
export function lerBloco(conteudo) {
  const tamanho = new DataView(conteudo).getUint32(0, true);
  const cabecalho = JSON.parse(new TextDecoder().decode(new Uint8Array(conteudo, 4, tamanho)));
  let desde = 4 + tamanho;
  return cabecalho.map(faixa => {
    const pontos = new Uint8Array(conteudo, desde, faixa.largura * faixa.altura * faixa.quadros);
    desde += pontos.length;
    return { ...faixa, pontos };
  });
}

/** Onde ficam as máscaras do instante ``t`` (s do original): [[faixa, qual delas]]. */
export function mascarasDoInstante(blocos, taxa, passo, t) {
  const quadro = Math.floor(t * taxa + 0.25);
  return (blocos.get(Math.floor(quadro / taxa + 1e-6)) ?? []).map(faixa => [faixa, Math.floor((quadro - faixa.primeiro) / passo)])
    .filter(([faixa, k]) => k >= 0 && k < faixa.quadros);
}

function pintar({ largura, altura, pontos }, k) {
  const tela = document.createElement('canvas');
  tela.width = largura;
  tela.height = altura;
  const contexto = tela.getContext('2d');
  if (!contexto) return null;
  const imagem = contexto.createImageData(largura, altura);
  const desde = k * largura * altura;
  // A mesma firmeza de borda do vídeo final.
  for (let i = 0; i < largura * altura; i += 1) imagem.data[i * 4 + 3] = (pontos[desde + i] - 20) * 1.2;
  contexto.putImageData(imagem, 0, 0);
  return tela;
}

/** O valor do contexto. ``janelas``: [[início, fim]] em que o texto passa por trás de alguém; fora delas não há recorte. */
export function criarRecorte({ blocos, taxa, passo, janelas }) {
  let [quando, prontas] = [null, []];
  return {
    /** As máscaras do instante: [{ tela (canvas), area (% do vídeo) }]. As várias partes da montagem pedem as mesmas. */
    mascaras(t) {
      if (!janelas.some(([inicio, fim]) => t >= inicio - 0.05 && t <= fim)) return [];
      const achadas = mascarasDoInstante(blocos, taxa, passo, t);
      const chave = achadas.map(([faixa, k]) => faixa.primeiro + k * passo).join();
      if (chave !== quando) {
        quando = chave;
        prontas = achadas.map(([faixa, k]) => ({ tela: pintar(faixa, k), area: faixa.area })).filter(({ tela }) => tela);
      }
      return prontas;
    },
  };
}
