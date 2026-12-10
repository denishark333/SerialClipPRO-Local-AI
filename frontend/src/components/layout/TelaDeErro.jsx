import { Component } from 'react';
import { registrarErroDaTela } from '../../registrarErroDaTela';
import { idiomaAtual, traduzir } from '../../i18n/traduzir';
import { relatarProblema } from '../../relatarProblema';

// Fora dos contextos do React de propósito: a falha pode ser justamente no provedor de idioma ou de diálogos.
const t = (chave, variaveis) => traduzir(idiomaAtual(), chave, variaveis);

/**
 * Quando uma parte da interface quebra ao desenhar, mostra o que aconteceu e o que fazer, em vez de uma
 * janela vazia. ``onde="app"`` cobre o app inteiro; com o id de uma aba, só ela (as outras seguem
 * funcionando). Quem usa com uma aba passa ``key`` com o id dela: trocar de aba começa do zero.
 */
export class TelaDeErro extends Component {
  state = { erro: null };

  static getDerivedStateFromError(erro) {
    return { erro };
  }

  componentDidCatch(erro, info) {
    registrarErroDaTela(erro, info, this.props.onde);
  }

  render() {
    const { erro } = this.state;
    if (!erro) return this.props.children;
    const daAba = this.props.onde && this.props.onde !== 'app';
    const recarregar = () => window.location.reload();
    return (
      <div role="alert" className={`${daAba ? '' : 'm-auto mt-[12vh] '}w-full max-w-xl rounded-2xl border border-purple-500/40 bg-[#0e0a1a] p-6 text-slate-100 shadow-2xl`}>
        <p className="mb-3 text-xs uppercase tracking-widest text-purple-400">Serial ClipPRO</p>
        <h2 className="text-xl font-bold">{t(daAba ? 'telaErro.tituloAba' : 'telaErro.titulo')}</h2>
        <p className="mt-3 text-sm leading-relaxed text-slate-300">{t(daAba ? 'telaErro.textoAba' : 'telaErro.texto')}</p>
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          {/* Quem viu o erro é quem melhor conta o que fez antes; a versão já vai preenchida. */}
          <button type="button" onClick={() => relatarProblema().catch(() => {})} title={t('relatar.dica')}
            className="mr-auto rounded-xl border border-slate-600 px-4 py-2 text-slate-300 hover:border-slate-400 hover:text-white">{t('relatar.botao')}</button>
          {daAba && (
            <button type="button" onClick={() => this.setState({ erro: null })}
              className="rounded-xl bg-[#1b1528] px-4 py-2">{t('telaErro.tentarDeNovo')}</button>
          )}
          <button type="button" autoFocus onClick={recarregar}
            className="rounded-xl bg-purple-600 px-4 py-2 font-semibold">{t('telaErro.recarregar')}</button>
        </div>
        <details className="mt-4 text-sm text-slate-400">
          <summary className="cursor-pointer text-purple-300">{t('telaErro.detalhe')}</summary>
          <pre className="mt-2 max-h-[30vh] overflow-auto whitespace-pre-wrap break-all text-xs">{String(erro?.message ?? erro)}</pre>
        </details>
      </div>
    );
  }
}
