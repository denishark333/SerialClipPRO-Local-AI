// Chaves dos convites do sino, num lugar só: o painel (Notificacao.jsx) e as provas que precisam da tela
// limpa (scripts/check-larguras.mjs) usam as mesmas. Um convite novo entra em CONVITES_RESOLVIDOS também.

// Marcado em "Já apoiei": o aviso deixa de abrir sozinho ao abrir o app (o sino continua abrindo).
export const CHAVE_APOIOU = 'clippro_apoio_github';
// O convite do fork: "feito" (Já fiz), "dispensado" (Não mostrar mais) ou "visto". Quem já deu a estrela vê o
// painel abrir sozinho uma única vez por causa dele; quem resolveu (fez ou dispensou) não o vê abrir de novo.
export const CHAVE_FORK = 'clippro_fork_github';

/** Todos os convites respondidos: com isto no localStorage, o painel não abre sozinho por cima da tela. */
export const CONVITES_RESOLVIDOS = { [CHAVE_APOIOU]: '1', [CHAVE_FORK]: 'feito' };
