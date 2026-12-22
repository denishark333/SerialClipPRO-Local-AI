import { plataformaDoLink } from '../../opcoesPipeline';
import { FolderIcon, GlobeIcon, KickIcon, TwitchIcon, YouTubeIcon } from '../icons/Icons';

const ICONES = { youtube: YouTubeIcon, twitch: TwitchIcon, kick: KickIcon };

/** O ícone da origem: a plataforma do link, a pasta para um arquivo ou o globo enquanto não há vídeo. */
export function IconeOrigem({ entrada, className = 'h-4 w-4 shrink-0' }) {
  const Icone = ICONES[plataformaDoLink(entrada)] ?? (entrada.trim() ? FolderIcon : GlobeIcon);
  return <Icone metallic className={className} />;
}
