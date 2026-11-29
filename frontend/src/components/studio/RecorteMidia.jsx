import React from 'react';

// Trecho da mídia recortado numa área: usado pela lupa da webcam e pela prévia do Podcast.
export function RecorteMidia({ box, mediaUrl, videoRef, onError }) {
  return (
    <video
      ref={videoRef}
      src={mediaUrl}
      autoPlay loop muted playsInline
      className="absolute max-w-none"
      style={{
        width: `${100 * (100 / box.width)}%`,
        height: `${100 * (100 / box.height)}%`,
        left: `-${box.x * (100 / box.width)}%`,
        top: `-${box.y * (100 / box.height)}%`,
      }}
      onError={onError}
    />
  );
}
