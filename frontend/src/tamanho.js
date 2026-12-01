// Tamanho em disco para textos curtos da interface: GB com uma casa, MB ou KB inteiros
// (abaixo de 1 MB, como as cópias antigas dos registros, "0 MB" esconderia o que vai sair).
export const tamanho = bytes => bytes >= 1024 ** 3 ? `${(bytes / 1024 ** 3).toFixed(1)} GB`
  : bytes >= 1024 ** 2 ? `${(bytes / 1024 ** 2).toFixed(0)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
