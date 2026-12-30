// Confere, num navegador de verdade (Edge), que nenhum botão ou campo fica cortado em telas menores.
// O Vitest roda num navegador simulado que não calcula tamanhos: foi assim que o botão Link sumiu em
// 1366 px na 3.4.0 sem nenhum teste perceber.
// Confere também, em tela larga, que nada do card do Pipeline (modo, vídeo escolhido, aviso de IA fora do
// PC, seção aberta) muda a altura do Modo Estúdio, que a Galeria abre espaço ao lado dele e que o Estúdio, no
// Pipeline e na Fila, não estica com vazio no meio nem passa da própria margem.
//
// Precisa do app rodando com o build do frontend (o backend serve o frontend/dist):
//   CLIPPRO_DATA_DIR=<pasta vazia> python -m uvicorn main:app --port 8765
//   npm run check:larguras            (outra porta: CLIPPRO_URL=http://127.0.0.1:8799;
//                                      outras larguras: CLIPPRO_LARGURAS=1024,1440)
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
import pt from '../src/i18n/pt.js';
import en from '../src/i18n/en.js';
import { CONVITES_RESOLVIDOS } from '../src/components/layout/convites.js';

// A menor janela que o app aceita vem do próprio desktop.py (min_size), menos as bordas do Windows:
// é o pior caso real. Se o mínimo mudar lá, o teste acompanha. Depois, 1100 (notebook pequeno com
// escala alta), 1280 (Full HD a 150%) e 1366 (notebook 1366x768), onde a 3.4.0 cortou o Link.
const BORDAS_DA_JANELA = 16;
const desktop = readFileSync(new URL('../../desktop.py', import.meta.url), 'utf8');
const minimo = Number(desktop.match(/min_size=\((\d+),/)?.[1]);
if (!minimo) throw new Error('min_size não encontrado no desktop.py');

const URL_APP = process.env.CLIPPRO_URL || 'http://127.0.0.1:8765';
const LARGURAS = process.env.CLIPPRO_LARGURAS
  ? process.env.CLIPPRO_LARGURAS.split(',').map(Number)
  : [minimo - BORDAS_DA_JANELA, 1100, 1280, 1366];
const IDIOMAS = { 'pt-BR': pt, en };
const ABAS = ['pipeline', 'livre', 'fila', 'revisao', 'marca', 'social', 'copyright', 'celular', 'passos', 'comoUsar', 'novidades'];

// Roda dentro da página: lista o que está visível mas cortado na horizontal por um pai que esconde o
// que passa (overflow hidden/clip) ou pela própria janela. Pais com rolagem horizontal são legítimos
// (o usuário alcança rolando). Painéis ocultos de propósito (aria-hidden, inert, sr-only) ficam fora.
function cortados() {
  const problemas = [];
  const doc = document.documentElement;
  if (doc.scrollWidth > doc.clientWidth + 1) problemas.push(`a página rola na horizontal (${doc.scrollWidth} > ${doc.clientWidth} px)`);
  const alvos = document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, [role=switch]');
  for (const el of alvos) {
    if (el.closest('[aria-hidden="true"], [inert], .sr-only')) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 2 || r.height <= 2) continue;
    const estilo = getComputedStyle(el);
    if (estilo.visibility === 'hidden' || estilo.display === 'none') continue;
    const nome = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder') || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 50);
    let limite = { left: 0, right: window.innerWidth };
    let rolavel = false;
    for (let pai = el.parentElement; pai && pai !== document.body; pai = pai.parentElement) {
      const ox = getComputedStyle(pai).overflowX;
      if (ox === 'auto' || ox === 'scroll') { rolavel = true; break; }
      if (ox === 'hidden' || ox === 'clip') {
        const p = pai.getBoundingClientRect();
        limite = { left: Math.max(limite.left, p.left), right: Math.min(limite.right, p.right) };
      }
    }
    if (rolavel) continue;
    const fora = Math.max(limite.left - r.left, r.right - limite.right);
    if (fora > 1) problemas.push(`"${nome}" cortado em ${Math.round(fora)} px`);
  }
  return problemas;
}

// Tela larga (a regra do useEstudioHorizontal): os três cards ficam lado a lado.
const TELA_LARGA = 1280;
// A prova das alturas roda uma vez por degrau de --altura-pipeline e de --altura-estudio, na largura mais estreita
// dele: dentro do degrau a altura é a mesma, e é na tela mais estreita que o texto quebra mais e tem mais
// dificuldade de caber. Um degrau novo no index.css entra aqui sozinho.
const DEGRAUS = [...readFileSync(new URL('../src/index.css', import.meta.url), 'utf8')
  .matchAll(/@media \(min-width: (\d+)px\) \{ :root \{ --altura-(?:pipeline|estudio):/g)].map(m => Number(m[1])).sort((a, b) => a - b);
if (!DEGRAUS.length) throw new Error('--altura-pipeline e --altura-estudio não encontrados no index.css');
const LARGURAS_ALTURA = process.env.CLIPPRO_LARGURAS ? LARGURAS.filter(largura => largura >= TELA_LARGA) : [TELA_LARGA, ...DEGRAUS];
const MODOS = ['hibrido', 'contexto', 'picos', 'manual'];

function cards() {
  const caixa = nome => {
    const r = document.querySelector(`[data-card="${nome}"]`).getBoundingClientRect();
    return { topo: r.top, base: r.bottom, esquerda: r.left, direita: r.right, altura: r.height };
  };
  const iniciar = document.querySelector('[data-iniciar]').getBoundingClientRect().top;
  const medida = nome => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(`--altura-${nome}`)) || 0;
  return { pipeline: caixa('pipeline'), estudio: caixa('estudio'), galeria: caixa('galeria'), iniciar,
    certa: { pipeline: medida('pipeline'), estudio: medida('estudio') } };
}

// Dentro do card do Modo Estúdio: a maior faixa, de cima a baixo, sem nada à vista (o card esticado) e o quanto
// alguma peça passa da margem direita (a lupa cortada).
function dentroDoEstudio() {
  const card = document.querySelector('[data-card="estudio"]').firstElementChild.firstElementChild;
  const caixa = card.getBoundingClientRect();
  const margem = caixa.right - parseFloat(getComputedStyle(card).paddingRight) - 1;
  const faixas = [];
  let passou = 0;
  for (const el of card.querySelectorAll('*')) {
    // O que fica dentro do vídeo e dos celulares é recortado por eles de propósito: vale a moldura.
    const moldura = el.closest('.sempre-escuro');
    if (el.closest('.sr-only') || (moldura && moldura !== el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) continue;
    passou = Math.max(passou, r.right - margem);
    const temTexto = [...el.childNodes].some(no => no.nodeType === 3 && no.textContent.trim());
    if (moldura || temTexto || el.matches('button, input')) faixas.push([r.top, r.bottom]);
  }
  faixas.sort((a, b) => a[0] - b[0]);
  let fim = caixa.top;
  let vazio = 0;
  for (const [topo, base] of [...faixas, [caixa.bottom, caixa.bottom]]) {
    vazio = Math.max(vazio, topo - fim);
    fim = Math.max(fim, base);
  }
  return { vazio: Math.round(vazio), passou: Math.round(passou) };
}

// Sem vídeo, o que falta (a pausa, a posição e, desligado, o celular) deixa um vazio natural, diferente em cada
// estado. Acima disto, o card esticou além do que tem para mostrar.
const VAZIO_MAXIMO = { webcam: 60, react: 60, podcast: 110, desligado: 170 };
async function conferirEstudio(contexto, idioma, textos) {
  const problemas = [];
  const pagina = await contexto.newPage();
  await pagina.addInitScript(convites => {
    for (const [chave, valor] of Object.entries(convites)) localStorage.setItem(chave, valor);
  }, CONVITES_RESOLVIDOS);
  // Ligar e desligar salva o enquadramento: aqui, só de mentira.
  await pagina.route('**/api/studio-config', rota => rota.request().method() === 'POST' ? rota.fulfill({ json: {} }) : rota.continue());
  await pagina.goto(URL_APP, { waitUntil: 'networkidle' });
  await pagina.locator(`button[lang="${idioma}"]`).first().click();
  await pagina.waitForFunction(id => document.querySelector(`button[lang="${id}"]`)?.getAttribute('aria-pressed') === 'true', idioma);
  for (const aba of ['pipeline', 'fila']) {
    await pagina.locator('nav').first().getByRole('button', { name: textos.compacto.itens[aba], exact: true }).first().click();
    const card = pagina.locator('[data-card="estudio"]');
    const chave = card.getByRole('checkbox').first();
    await card.getByRole('radio').first().waitFor();
    const conferir = async estado => {
      await pagina.waitForTimeout(200);
      const { vazio, passou } = await pagina.evaluate(dentroDoEstudio);
      if (vazio > VAZIO_MAXIMO[estado]) problemas.push(`${aba}, Estúdio (${estado}): ${vazio} px vazios dentro do card (até ${VAZIO_MAXIMO[estado]})`);
      if (passou > 0) problemas.push(`${aba}, Estúdio (${estado}): uma peça passa ${passou} px da margem direita`);
    };
    for (const ligado of [true, false]) {
      if (await chave.isChecked() !== ligado) await chave.evaluate(botao => botao.click());
      await pagina.waitForTimeout(200);
      if (!ligado) { await conferir('desligado'); continue; }
      for (const [i, tipo] of ['webcam', 'react', 'podcast'].entries()) {
        await card.getByRole('radio').nth(i).click();
        await conferir(tipo);
      }
    }
  }
  await pagina.close();
  return problemas;
}

// O carrossel gira: o modo pode estar fora da vista, então o clique vai direto no elemento.
async function escolherModo(pagina, nome) {
  await pagina.getByRole('radio', { name: nome, exact: true }).first().evaluate(botao => botao.click());
  await pagina.waitForTimeout(250);
}

// Tudo que pode aparecer no card fechado: a IA em uso (e o aviso dela), a origem do vídeo e o modo. Cada card
// fica sempre na altura dele, e o Iniciar não sai do lugar ao trocar de modo.
const IAS = {
  'IA local': { ollama_online: true, modelo_instalado: true },
  'API Key': { servico: 'teste', pronto: true },
  'conta do ChatGPT': { servico: 'teste', conta: true, pronto: true },
};
async function conferirAlturaFixa(contexto, idioma, textos) {
  const problemas = [];
  for (const [ia, estado] of Object.entries(IAS)) {
    const pagina = await contexto.newPage();
    // Cada IA começa do zero, sem o vídeo e a origem lembrados da anterior.
    await pagina.addInitScript(convites => {
      localStorage.clear();
      for (const [chave, valor] of Object.entries(convites)) localStorage.setItem(chave, valor);
    }, CONVITES_RESOLVIDOS);
    // Respostas de mentira: nada de abrir a janela de escolher arquivo nem de baixar o preview.
    await pagina.route('**/api/ia/estado', rota => rota.fulfill({ json: estado }));
    await pagina.route('**/api/selecionar-video', rota => rota.fulfill({ json: { caminho: 'C:/Videos/uma-live-com-nome-bem-comprido.mp4' } }));
    await pagina.route('**/api/gerar-preview', rota => rota.fulfill({ json: {} }));
    await pagina.goto(URL_APP, { waitUntil: 'networkidle' });
    await pagina.locator(`button[lang="${idioma}"]`).first().click();
    await pagina.waitForFunction(id => document.querySelector(`button[lang="${id}"]`)?.getAttribute('aria-pressed') === 'true', idioma);
    const card = pagina.locator('[data-card="pipeline"]');
    const origens = {
      'sem vídeo': async () => {},
      'arquivo escolhido': () => card.getByRole('button', { name: textos.pipeline.selecionarVideo, exact: true }).click(),
      link: async () => {
        await card.getByRole('button', { name: textos.pipeline.link, exact: true }).click();
        await pagina.locator('#url-pipeline').fill('https://www.twitch.tv/videos/1');
      },
    };
    for (const [origem, preparar] of Object.entries(origens)) {
      await preparar();
      let iniciar = null;
      for (const modo of MODOS) {
        const nome = textos.pipeline.modosCurtos[modo];
        await escolherModo(pagina, nome);
        const medida = await pagina.evaluate(cards);
        const onde = `${ia}, ${origem}, ${nome}`;
        iniciar ??= medida.iniciar;
        if (Math.abs(medida.estudio.altura - medida.certa.estudio) > 1) problemas.push(`${onde}: o Estúdio está com ${medida.estudio.altura} px, e a altura dele é ${medida.certa.estudio} px`);
        if (Math.abs(medida.pipeline.altura - medida.certa.pipeline) > 1) problemas.push(`${onde}: o conteúdo do Pipeline (${medida.pipeline.altura} px) não coube na altura dele (${medida.certa.pipeline} px)`);
        if (Math.abs(medida.iniciar - iniciar) > 1) problemas.push(`${onde}: o Iniciar geração saiu do lugar (${iniciar} para ${medida.iniciar} px)`);
      }
    }
    await pagina.close();
  }
  return problemas;
}

// Com as seções fechadas, a Galeria ocupa a largura toda, embaixo do Pipeline e do Estúdio.
// Abertas, o Estúdio não muda e a Galeria fica à direita do Pipeline, logo abaixo do Estúdio.
async function conferirAlturas(pagina, textos) {
  const problemas = [];
  const alternar = async () => {
    const secoes = pagina.locator('[data-card="pipeline"] summary');
    for (let i = 0; i < await secoes.count(); i += 1) await secoes.nth(i).click();
    await pagina.waitForTimeout(200);
  };
  for (const modo of MODOS) {
    const nome = textos.pipeline.modosCurtos[modo];
    await escolherModo(pagina, nome);
    const antes = await pagina.evaluate(cards);
    if (antes.galeria.topo < Math.max(antes.pipeline.base, antes.estudio.base)) problemas.push(`${nome}: fechado, a Galeria não está embaixo dos cards`);
    await alternar();
    const aberto = await pagina.evaluate(cards);
    if (aberto.pipeline.altura <= antes.pipeline.altura) problemas.push(`${nome}: as seções não abriram`);
    if (Math.abs(aberto.estudio.altura - antes.estudio.altura) > 1) problemas.push(`${nome}: o Estúdio mudou de ${antes.estudio.altura} para ${aberto.estudio.altura} px ao abrir as seções`);
    if (aberto.galeria.esquerda < aberto.pipeline.direita) problemas.push(`${nome}: aberto, a Galeria não está ao lado do Pipeline`);
    if (aberto.galeria.topo < aberto.estudio.base || aberto.galeria.topo > aberto.estudio.base + 40) problemas.push(`${nome}: aberto, a Galeria não está logo abaixo do Estúdio`);
    for (const problema of await pagina.evaluate(cortados)) problemas.push(`${nome}, seções abertas: ${problema}`);
    await alternar();
    const depois = await pagina.evaluate(cards);
    if (Math.abs(depois.pipeline.altura - antes.pipeline.altura) > 1 || depois.galeria.topo < depois.pipeline.base) problemas.push(`${nome}: fechar as seções não voltou ao layout de antes`);
  }
  return problemas;
}

// Com a barra de rolagem, como no app: ela estreita as colunas e muda onde os textos quebram.
const navegador = await chromium.launch({ channel: 'msedge', headless: true, ignoreDefaultArgs: ['--hide-scrollbars'] });
const falhas = [];
let conferidas = 0;
try {
  for (const [idioma, textos] of Object.entries(IDIOMAS)) {
    for (const largura of LARGURAS) {
        const contexto = await navegador.newContext({ viewport: { width: largura, height: 768 } });
        // Cada janela conferida sozinha: sem os controles compartilhados, uma não muda o que outra mostra.
        await contexto.route('**/api/painel', rota => rota.abort());
        await contexto.addInitScript(convites => {
          // Sem os convites do sino por cima da tela.
          for (const [chave, valor] of Object.entries(convites)) localStorage.setItem(chave, valor);
          // As abas conferem o painel completo (o padrão); o passo ① das etapas é conferido no fim (pipelineEtapas).
        }, CONVITES_RESOLVIDOS);
        const pagina = await contexto.newPage();
        pagina.on('pageerror', erro => falhas.push(`${idioma} ${largura}px: erro na página: ${erro.message}`));
        await pagina.goto(URL_APP, { waitUntil: 'networkidle' });
        // O idioma da interface fica no backend: troca pelo seletor PT/EN, como o usuário faria.
        const seletor = pagina.locator(`button[lang="${idioma}"]`).first();
        await seletor.click();
        await pagina.waitForFunction(id => document.querySelector(`button[lang="${id}"]`)?.getAttribute('aria-pressed') === 'true', idioma);
        for (const aba of ABAS) {
          const rotulo = textos.compacto.itens[aba] || textos.abas[aba];
          await pagina.locator('nav').first().getByRole('button', { name: rotulo }).first().click();
          await pagina.waitForTimeout(400); // transições de abrir e fechar painéis
          for (const problema of await pagina.evaluate(cortados)) falhas.push(`${idioma} ${largura}px ${aba}: ${problema}`);
          conferidas += 1;
          if (aba !== 'marca') continue;
          await pagina.getByRole('tab', { name: textos.marca.abas.legendas, exact: true }).click();
          await pagina.waitForTimeout(200);
          for (const problema of await pagina.evaluate(cortados)) falhas.push(`${idioma} ${largura}px marca (legendas): ${problema}`);
          await pagina.getByRole('tab', { name: textos.marca.abas.canal, exact: true }).click();
          conferidas += 1;
        }
        await pagina.locator('nav').first().getByRole('button', { name: textos.compacto.itens.pipeline, exact: true }).first().click();
        if (largura >= TELA_LARGA) {
          for (const problema of await conferirAlturas(pagina, textos)) falhas.push(`${idioma} ${largura}px pipeline: ${problema}`);
          conferidas += 1;
        }
        await pagina.getByRole('button', { name: textos.pipeline.etapas.verEtapas, exact: true }).click();
        await pagina.waitForTimeout(400);
        for (const problema of await pagina.evaluate(cortados)) falhas.push(`${idioma} ${largura}px pipelineEtapas: ${problema}`);
        conferidas += 1;
        await contexto.close();
    }
    for (const largura of LARGURAS_ALTURA) {
      const contexto = await navegador.newContext({ viewport: { width: largura, height: 950 } });
      // Cada janela conferida sozinha: sem os controles compartilhados, uma não muda o que outra mostra.
      await contexto.route('**/api/painel', rota => rota.abort());
      for (const problema of await conferirAlturaFixa(contexto, idioma, textos)) falhas.push(`${idioma} ${largura}px alturas: ${problema}`);
      for (const problema of await conferirEstudio(contexto, idioma, textos)) falhas.push(`${idioma} ${largura}px: ${problema}`);
      conferidas += 3;
      await contexto.close();
    }
  }
} finally {
  await navegador.close();
}

if (falhas.length) {
  console.error(falhas.join('\n'));
  process.exit(1);
}
console.log(`larguras ok: ${conferidas} telas (${LARGURAS.join(', ')} px; alturas em ${LARGURAS_ALTURA.join(', ')} px; PT e EN), nada cortado.`);
