import { PROPORCAO_PESSOA } from './enquadramento';

// Segue o mouse ou o dedo que começou o gesto até soltar, avisando quando termina. O navegador cancela
// o gesto (pointercancel) quando o dedo passa a rolar a página.
export function acompanharPonteiro({ pointerId }, aoMover, aoSoltar) {
  const mover = evento => { if (evento.pointerId === pointerId) aoMover(evento); };
  const soltar = evento => {
    if (evento.pointerId !== pointerId) return;
    window.removeEventListener('pointermove', mover);
    window.removeEventListener('pointerup', soltar);
    window.removeEventListener('pointercancel', soltar);
    aoSoltar();
  };
  window.addEventListener('pointermove', mover);
  window.addEventListener('pointerup', soltar);
  window.addEventListener('pointercancel', soltar);
}

// Gestos do editor sobre o vídeo, em porcentagem do container: arrastar a moldura do corte vertical
// e mover ou redimensionar a webcam ou as áreas 9:8 do Podcast. `editor` traz o container (o elemento,
// lido no evento), o valor atual, `atualizar` e `setIsInteracting`.
// Num arrasto só muda o campo arrastado, então o valor do início do gesto basta para o resto.
export function arrastarMoldura(e, larguraMoldura, { container, value, atualizar, setIsInteracting }) {
  if (!container || larguraMoldura >= 100 || e.isPrimary === false) return;
  e.preventDefault();
  setIsInteracting(true);
  const larguraContainer = container.getBoundingClientRect().width;
  const inicioX = e.clientX;
  const focoInicial = value.foco;
  const livre = 100 - larguraMoldura;
  acompanharPonteiro(e, (moveEvent) => {
    const deslocamento = (moveEvent.clientX - inicioX) / larguraContainer * 100;
    const novo = Math.max(0, Math.min(100, focoInicial + deslocamento / livre * 100));
    // Ímã no centro: fica fácil voltar exatamente para o meio.
    atualizar({ foco: Math.abs(novo - 50) < 1.5 ? 50 : novo });
  }, () => setIsInteracting(false));
}

// Menor lado (em %) de cada área de formato livre: um contador de FPS é bem menor que uma webcam.
const MINIMO_LIVRE = { webcam: 5, recorte: 3 };

// `chave`: 'webcam' ou 'recorte' (formato livre), ou 'esquerda'/'direita' do Podcast (9:8, a proporção de cada metade do corte).
// Cada lado do Podcast fica preso à sua metade do vídeo: as duas áreas nunca se sobrepõem.
export function iniciarArraste(e, mode, chave, { container, value, atualizar, setIsInteracting }) {
  if (!container || e.isPrimary === false) return;
  e.stopPropagation();
  e.preventDefault();

  setIsInteracting(true);
  const containerRect = container.getBoundingClientRect();
  const startX = e.clientX;
  const startY = e.clientY;
  const inicial = value[chave];
  // Altura / largura da área em pixels da imagem original.
  const proporcao = PROPORCAO_PESSOA;
  const larguraMaxima = 50;
  const [minX, maxX] = chave === 'esquerda' ? [0, 50] : chave === 'direita' ? [50, 100] : [0, 100];

  let currentX = inicial.x;
  let currentY = inicial.y;
  let currentW = inicial.width;
  let currentH = inicial.height;

  acompanharPonteiro(e, (moveEvent) => {
    const dxPercent = ((moveEvent.clientX - startX) / containerRect.width) * 100;
    const dyPercent = ((moveEvent.clientY - startY) / containerRect.height) * 100;

    if (mode === 'drag') {
      currentX = Math.max(minX, Math.min(maxX - currentW, inicial.x + dxPercent));
      currentY = Math.max(0, Math.min(100 - currentH, inicial.y + dyPercent));
    } else if (mode === 'resize' && chave in MINIMO_LIVRE) {
      currentW = Math.max(MINIMO_LIVRE[chave], Math.min(100 - currentX, inicial.width + dxPercent));
      currentH = Math.max(MINIMO_LIVRE[chave], Math.min(100 - currentY, inicial.height + dyPercent));
    } else if (mode === 'resize') {
      currentW = Math.max(10, Math.min(larguraMaxima, inicial.width + dxPercent));
      currentH = currentW * proporcao * (containerRect.width / containerRect.height);

      if (currentX + currentW > maxX) {
        currentW = maxX - currentX;
        currentH = currentW * proporcao * (containerRect.width / containerRect.height);
      }
      if (currentY + currentH > 100) {
        currentH = 100 - currentY;
        currentW = currentH / proporcao * (containerRect.height / containerRect.width);
      }
    }

    atualizar({ [chave]: {
      x: Number(currentX.toFixed(4)),
      y: Number(currentY.toFixed(4)),
      width: Number(currentW.toFixed(4)),
      height: Number(currentH.toFixed(4)),
    } });
  }, () => setIsInteracting(false));
}
