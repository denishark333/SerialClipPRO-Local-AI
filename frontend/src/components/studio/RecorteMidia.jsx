import React from 'react';

import { QuadroDoVideo } from './QuadroDoVideo';

// Trecho da mídia recortado numa área: usado pela lupa da webcam e pela prévia do Podcast.
// ``espelho``: na Revisão, um vídeo próprio que segue o player (ele o acha pelo data-espelho).
export function RecorteMidia({ box, mediaUrl, espelho = false }) {
  if (!espelho) return <QuadroDoVideo box={box} />;
  return (
    <video
      src={mediaUrl} muted playsInline data-espelho preload="auto"
      className="absolute max-w-none"
      style={{
        width: `${100 * (100 / box.width)}%`,
        height: `${100 * (100 / box.height)}%`,
        left: `-${box.x * (100 / box.width)}%`,
        top: `-${box.y * (100 / box.height)}%`,
      }}
    />
  );
}
