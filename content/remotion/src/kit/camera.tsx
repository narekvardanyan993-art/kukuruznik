// kit (A6): «камера по фото» — плавный проезд/зум по ключевым точкам (без дрожи: позиция и масштаб считаются из времени,
// ничего не накапливается; субпиксельные сдвиги через transform, кривая easeInOut между точками), и параллакс 2 слоя
// (фон — то же фото, размытое и чуть крупнее, ползёт медленнее; передний — маска/вырез, ползёт быстрее).
// Фото не дорисовывается и не меняется — только кадрирование, масштаб, сдвиг (CLAUDE.md §4).
import React from 'react';
import { Img, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { easeInOut, prog, SfxEvent } from './core';

// ключ камеры: время (с), центр кадра в долях фото (u, v 0…1), zoom 1 = фото вписано по ширине «cover»
export type CamKey = { t: number; u: number; v: number; zoom: number };
type Props = { src: string; w: number; h: number; keys: CamKey[]; W?: number; H?: number; grade?: string; children?: React.ReactNode };

export const camAt = (keys: CamKey[], t: number): CamKey => {
  if (t <= keys[0].t) return keys[0];
  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i], b = keys[i + 1];
    if (t <= b.t) {
      const k = easeInOut(prog(t, a.t, b.t - a.t));
      // зум — в логарифме: скорость приближения кажется ровной
      return { t, u: a.u + (b.u - a.u) * k, v: a.v + (b.v - a.v) * k, zoom: Math.exp(Math.log(a.zoom) + (Math.log(b.zoom) - Math.log(a.zoom)) * k) };
    }
  }
  return keys[keys.length - 1];
};

// геометрия: масштаб фото на экране и левый верхний угол; центр не даёт выйти краю фото в кадр
export const camGeom = (c: CamKey, w: number, h: number, W = 1080, H = 1920) => {
  const s = Math.max(W / w, H / h) * c.zoom;
  const pw = w * s, ph = h * s;
  let x = W / 2 - c.u * pw, y = H / 2 - c.v * ph;
  x = Math.min(0, Math.max(W - pw, x));
  y = Math.min(0, Math.max(H - ph, y));
  return { s, x, y };
};
export const toScreen = (keys: CamKey[], t: number, w: number, h: number, u: number, v: number): [number, number] => {
  const g = camGeom(camAt(keys, t), w, h);
  return [g.x + u * w * g.s, g.y + v * h * g.s];
};

export const PhotoCamera: React.FC<Props> = ({ src, w, h, keys, W = 1080, H = 1920, grade = 'sepia(0.18) contrast(1.04) saturate(0.85)', children }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const g = camGeom(camAt(keys, t), w, h, W, H);
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', background: '#000' }}>
      <Img src={staticFile(src)} style={{ position: 'absolute', left: 0, top: 0, width: w, height: h, transformOrigin: '0 0',
        transform: `translate(${g.x}px, ${g.y}px) scale(${g.s})`, filter: grade, willChange: 'transform' }} />
      {children}
    </div>
  );
};

// Параллакс 2 слоя: back — фото (или его размытая копия), front — вырез переднего плана (PNG с прозрачностью, подготовленный заранее,
// например кадр фото с маской). Без front — «мягкий» параллакс: размытая копия фона + резкое фото в рамке-паспарту.
export const Parallax: React.FC<{ back: string; front?: string; w: number; h: number; dur: number; dx?: number; dy?: number; zoom?: number }> =
  ({ back, front, w, h, dur, dx = 60, dy = 0, zoom = 1.08 }) => {
    const f = useCurrentFrame();
    const { fps } = useVideoConfig();
    const k = easeInOut(prog(f / fps, 0, dur));
    const W = 1080, H = 1920;
    const sB = Math.max(W / w, H / h) * zoom * 1.06;
    const bx = (W - w * sB) / 2 + dx * 0.4 * (k - 0.5) * 2, by = (H - h * sB) / 2 + dy * 0.4 * (k - 0.5) * 2;
    if (front) {
      const sF = Math.max(W / w, H / h) * zoom;
      const fx = (W - w * sF) / 2 + dx * (k - 0.5) * 2, fy = (H - h * sF) / 2 + dy * (k - 0.5) * 2;
      return (
        <div style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
          <Img src={staticFile(back)} style={{ position: 'absolute', width: w, height: h, transformOrigin: '0 0', transform: `translate(${bx}px,${by}px) scale(${sB})` }} />
          <Img src={staticFile(front)} style={{ position: 'absolute', width: w, height: h, transformOrigin: '0 0', transform: `translate(${fx}px,${fy}px) scale(${sF})` }} />
        </div>
      );
    }
    // фото «на столе»: размытый фон + резкая карточка фото ползёт быстрее, с тенью
    const cw = 900, ch = (cw * h) / w;
    const cx = (W - cw) / 2 + dx * (k - 0.5) * 2, cy = (H - ch) / 2 - 80 + dy * (k - 0.5) * 2;
    return (
      <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', background: '#000' }}>
        <Img src={staticFile(back)} style={{ position: 'absolute', width: w, height: h, transformOrigin: '0 0', transform: `translate(${bx}px,${by}px) scale(${sB})`,
          filter: 'blur(26px) brightness(0.55) sepia(0.3)' }} />
        <Img src={staticFile(back)} style={{ position: 'absolute', left: cx, top: cy, width: cw, height: ch, transform: `scale(${1 + 0.03 * k})`,
          boxShadow: '0 30px 70px rgba(0,0,0,0.6)', outline: '14px solid #efe5d0', filter: 'sepia(0.15) contrast(1.04)' }} />
      </div>
    );
  };

// звук камеры: мягкий «воздух» под проезд, только на длинных (≥ 1,5 с) и не чаще раза на 6 с — иначе тишина
export const cameraSfx = (at: number, dur: number): SfxEvent[] => (dur >= 1.5 ? [{ event: 'camera:move', file: 'content/sfx/air_move-1.mp3', at, db: -26 }] : []);
