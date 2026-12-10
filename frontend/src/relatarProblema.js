import { version } from '../../version.json';

// Botão "Relatar um problema": abre o formulário de bug do GitHub com a versão já preenchida.
// Sem o diagnóstico de propósito: o botão serve para qualquer problema (até um botão que some da
// tela), e o próprio formulário explica como colar o Copiar diagnóstico quando ele ajudar.
export const URL_RELATO = 'https://github.com/denishark333/SerialClipPRO-Local-AI/issues/new'
  + `?template=bug_report.yml&version=${encodeURIComponent(version)}`;

/**
 * Abre o formulário no navegador do sistema. No app desktop, pela ponte do pywebview (que só aceita
 * este formulário); no navegador comum (desenvolvimento), numa aba nova. false = o navegador não abriu.
 */
export async function relatarProblema() {
  if (window.pywebview?.api?.abrir_relato) return Boolean(await window.pywebview.api.abrir_relato(URL_RELATO));
  window.open(URL_RELATO, '_blank', 'noopener');
  return true;
}
