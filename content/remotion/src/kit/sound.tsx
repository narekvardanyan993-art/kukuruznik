// kit (A7): звук-события элементов прямо в композиции Remotion. <SfxTrack events={...} /> ставит каждый файл на своё время.
// Файлы — content/sfx/ (в public/ лежит копия: Remotion читает staticFile). db — относительно голоса 0 dB.
import React from 'react';
import { Audio, Sequence, staticFile, useVideoConfig } from 'remotion';
import { SfxEvent } from './core';

export const dbToGain = (db: number) => Math.pow(10, db / 20);

export const SfxTrack: React.FC<{ events: SfxEvent[]; gain?: number }> = ({ events, gain = 0 }) => {
  const { fps } = useVideoConfig();
  return (
    <>
      {events.map((e, i) => (
        <Sequence key={i} from={Math.max(0, Math.round(e.at * fps))} layout="none">
          <Audio src={staticFile(e.file)} volume={dbToGain(e.db + gain)} />
        </Sequence>
      ))}
    </>
  );
};

// музыка-подложка: громкость по времени (ducking под голос — список отрезков голоса [t0, t1])
export const MusicBed: React.FC<{ file: string; db: number; duckDb?: number; voice?: [number, number][]; fadeOut?: number; total: number }> =
  ({ file, db, duckDb = -8, voice = [], fadeOut = 1.2, total }) => {
    const { fps } = useVideoConfig();
    return (
      <Audio src={staticFile(file)} volume={(f) => {
        const t = f / fps;
        const inV = voice.some(([a, b]) => t >= a - 0.15 && t <= b + 0.35);
        const out = Math.min(1, Math.max(0, (total - t) / fadeOut));
        return dbToGain(db + (inV ? duckDb : 0)) * out;
      }} />
    );
  };
