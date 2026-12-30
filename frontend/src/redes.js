import { FacebookIcon, InstagramIcon, KickIcon, TikTokIcon, TwitchIcon, YouTubeIcon } from './components/icons/Icons';

/** O logo, a cor e o nome de cada rede, na ordem de core/redes.py. */
export const REDES = {
  twitch: { nome: 'Twitch', Icone: TwitchIcon, cor: 'text-twitch' },
  youtube: { nome: 'YouTube', Icone: YouTubeIcon, cor: 'text-red-500' },
  kick: { nome: 'Kick', Icone: KickIcon, cor: 'text-kick' },
  instagram: { nome: 'Instagram', Icone: InstagramIcon, cor: 'text-pink-400' },
  tiktok: { nome: 'TikTok', Icone: TikTokIcon, cor: 'text-cyan-300' },
  facebook: { nome: 'Facebook', Icone: FacebookIcon, cor: 'text-[#3b82ff]' },
};
