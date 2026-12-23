// A mesma interface roda na janela do app, no PC, e no navegador de um celular conectado (api/porta_celular.py).
// No PC o endereço é sempre o próprio computador; pela rede, é o endereço dele no roteador.
const LOCAIS = ['127.0.0.1', 'localhost', '[::1]'];

export const NO_CELULAR = typeof window !== 'undefined' && !LOCAIS.includes(window.location.hostname);
