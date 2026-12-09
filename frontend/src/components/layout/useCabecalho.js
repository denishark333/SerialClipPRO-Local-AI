import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { useDialog } from './useDialog';
import { useI18n } from '../../i18n/useI18n';

// O que o cabeçalho normal e a barra superior do modo Compacto têm em comum: a verificação
// silenciosa de atualização e os links de doação. Uma fonte só para os dois layouts.

/** Versão nova encontrada pela verificação silenciosa (null = nenhuma ou ainda não conferido). */
export function useNovaVersao() {
  const [novaVersao, setNovaVersao] = useState(null);
  useEffect(() => {
    let ativo = true;
    const conferir = async () => {
      try {
        const info = await (await apiFetch('/atualizacao/verificar')).json();
        if (ativo) setNovaVersao(info.disponivel ? info.ultima : null);
      } catch { /* Sem internet ou GitHub fora: o botão só fica no estado normal. */ }
    };
    // Ao abrir o app e depois a cada 6 horas, sem avisos: só o botão muda quando há versão nova.
    const primeira = setTimeout(conferir, 5000);
    const repetir = setInterval(conferir, 6 * 60 * 60 * 1000);
    return () => { ativo = false; clearTimeout(primeira); clearInterval(repetir); };
  }, []);
  return novaVersao;
}

const DOACOES = [
  ['pix', 'cabecalho.doarPix', 'https://livepix.gg/serialhealer'],
  ['paypal', 'cabecalho.doarPaypal', 'https://www.paypal.com/donate/?business=6KXEQHVYHLLQ8&no_recurring=0&item_name=Host%2FVPS&currency_code=BRL'],
  ['kofi', 'cabecalho.doarKofi', 'https://ko-fi.com/serialhealer'],
];

/** Links de doação prontos para <a>: no app desktop, abrem pelo navegador do sistema. */
export function useDoacoes() {
  const { notify } = useDialog();
  const { t } = useI18n();
  return DOACOES.map(([id, chave, url]) => ({
    id, url, rotulo: t(chave),
    onClick: async event => {
      if (!window.pywebview?.api?.abrir_doacao) return;
      event.preventDefault();
      try {
        if (!await window.pywebview.api.abrir_doacao(id)) notify(t('cabecalho.navegadorFalhou'), t('cabecalho.doacao'));
      } catch (error) { notify(error.message, t('cabecalho.doacao')); }
    },
  }));
}
