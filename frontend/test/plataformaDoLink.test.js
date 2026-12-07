import { describe, expect, it } from 'vitest';
import { plataformaDoLink } from '../src/opcoesPipeline';

// A mesma regra do backend (tests/test_plataformas.py): a tela troca para a plataforma certa ao colar o link.
describe('plataformaDoLink', () => {
  it('reconhece os links de cada plataforma, com e sem subdomínio', () => {
    expect(plataformaDoLink('https://www.youtube.com/watch?v=abc')).toBe('youtube');
    expect(plataformaDoLink('https://m.youtube.com/watch?v=abc')).toBe('youtube');
    expect(plataformaDoLink('https://youtu.be/abc?si=x')).toBe('youtube');
    expect(plataformaDoLink('https://www.youtube.com/shorts/abc')).toBe('youtube');
    expect(plataformaDoLink('https://www.twitch.tv/videos/123')).toBe('twitch');
    expect(plataformaDoLink('https://kick.com/canal/videos/abc')).toBe('kick');
    expect(plataformaDoLink('  "https://kick.com/canal/videos/abc"  ')).toBe('kick');
  });

  it('decide pelo endereço do site, não por um pedaço do texto', () => {
    expect(plataformaDoLink('https://www.twitch.tv/videos/1?ref=youtube.com')).toBe('twitch');
    expect(plataformaDoLink('https://twitch.tv.example/videos/1')).toBeUndefined();
    expect(plataformaDoLink('https://notyoutube.com/watch?v=1')).toBeUndefined();
  });

  it('reconhece o link colado sem https://', () => {
    expect(plataformaDoLink('youtube.com/watch?v=abc')).toBe('youtube');
    expect(plataformaDoLink('www.twitch.tv/videos/1')).toBe('twitch');
  });

  it('ignora o que não é link de plataforma', () => {
    for (const texto of ['', null, undefined, 'C:\\Videos\\live.mp4', 'site.example/video', 'https://']) {
      expect(plataformaDoLink(texto)).toBeUndefined();
    }
  });
});
