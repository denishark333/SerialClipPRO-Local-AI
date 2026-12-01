// Tamanho em disco para textos curtos da interface: GB com uma casa ou MB inteiros.
export const tamanho = bytes => bytes >= 1024 ** 3 ? `${(bytes / 1024 ** 3).toFixed(1)} GB` : `${(bytes / 1024 ** 2).toFixed(0)} MB`;
