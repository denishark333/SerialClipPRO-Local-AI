// Arrastar uma linha do tempo pede dezenas de saltos por segundo, e cada um custa ao navegador baixar e decodificar o vídeo
// até o ponto. Enquanto um salto não termina, só o último ponto pedido fica guardado, e ele vai quando o atual acaba.
const guardados = new WeakMap();

function seguir({ currentTarget: video }) {
  const destino = guardados.get(video);
  guardados.delete(video);
  if (destino !== undefined) video.currentTime = destino;
}

export function saltar(video, destino) {
  if (!video.seeking) { guardados.delete(video); video.currentTime = destino; return; }
  if (!guardados.has(video)) video.addEventListener('seeked', seguir, { once: true });
  guardados.set(video, destino);
}

/** O vídeo ainda vai para outro ponto depois do salto atual: o tempo que ele informa agora não vale. */
export const vaiSaltar = video => guardados.has(video);

/** Onde o vídeo está, ou para onde ele vai. */
export const pontoDoVideo = video => guardados.get(video) ?? video.currentTime;
