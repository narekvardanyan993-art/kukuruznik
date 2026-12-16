// A16 раскладка «Стол» (table, эскиз B10-2): предметы-слои на столе — отпечатки настоящих картинок, бирка, печать, линейка лет,
// записка; красная нить от вещи к детали; камера переезжает от предмета к предмету и в конце отъезжает, показывая стол.
// Каждый предмет падает в кадр на пружине с лёгким отскоком, тень из «воздушной» становится контактной (shadowAt) — звук события
// на каждом падении, нити и проезде камеры считает tools/layouts.py (events/auto_sfx) по тем же props.
//
// props: {
//   items: [{ kind: "print"|"tag"|"stamp"|"ruler"|"note", x, y (центр, px стола), w, h?, rot?, at (с от начала плана), z?,
//             src? + focus? (print — настоящая картинка), cap? (подпись на отпечатке), title?, text? (бирка/печать/записка), years? (линейка) }],
//   threads?: [{ from: [x, y], to: [x, y], at, dur? }],   — красная нить (px стола)
//   cam: [{ at, x, y, w }],                                 — центр кадра и ширина вида (px стола); между ключами — плавно
//   table?: { w, h, tone? }, subBand?: [y0, y1] | false
// }
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { camEase } from '../kit/looks/spec';
import { FitBlock } from '../kit/fit';
import { SPProps, useLayoutFonts, W, H, ACC, INK, CARD, SERIF, SANS, Photo, Wall, SubBand, enter, ramp, shadowAt, smooth } from './common';

type Item = { kind: 'print' | 'tag' | 'stamp' | 'ruler' | 'note'; x: number; y: number; w: number; h?: number; rot?: number; at: number; z?: number;
  src?: string; focus?: [number, number]; cap?: string; title?: string; text?: string; years?: number[] };
type Thread = { from: [number, number]; to: [number, number]; at: number; dur?: number };
type Key = { at: number; x: number; y: number; w: number };

const TABLE_TONE = '#E3DACB';   // тёплая бумага стола — тот же свет «Галереи», на тон темнее стены

export const camAt = (keys: Key[], t: number, TW: number, TH: number) => {
  const ks = keys && keys.length ? keys : [{ at: 0, x: TW / 2, y: TH / 2, w: TW }];
  let c = ks[ks.length - 1];
  if (t <= ks[0].at) c = ks[0];
  else for (let i = 0; i < ks.length - 1; i++) {
    const a = ks[i], b = ks[i + 1];
    if (t <= b.at) {
      const k = camEase((t - a.at) / Math.max(1e-6, b.at - a.at));
      // ширина вида — в логарифме: приближение кажется ровным
      c = { at: t, x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, w: Math.exp(Math.log(a.w) + (Math.log(b.w) - Math.log(a.w)) * k) };
      break;
    }
  }
  const vw = Math.min(c.w, TW, TH * W / H), vh = vw * H / W;
  return { x: Math.min(TW - vw / 2, Math.max(vw / 2, c.x)), y: Math.min(TH - vh / 2, Math.max(vh / 2, c.y)), z: W / vw };
};

const itemH = (it: Item) => it.h ?? (it.kind === 'print' ? Math.round(it.w * 1.12) : it.kind === 'stamp' ? it.w : it.kind === 'ruler' ? Math.round(it.w * 0.11) : Math.round(it.w * 0.47));

// ---- предметы (всё, кроме картинки отпечатка, — типографика и линии, не рисунок здания) ----
const Print: React.FC<{ it: Item }> = ({ it }) => {
  const h = itemH(it), mat = Math.round(it.w * 0.035), capH = it.cap ? Math.round(it.w * 0.11) : 0;
  return (
    <div style={{ position: 'absolute', inset: 0, background: CARD, height: h + capH }}>
      <div style={{ position: 'absolute', left: mat, top: mat, width: it.w - 2 * mat, height: h - 2 * mat, overflow: 'hidden', background: '#e9e4da' }}>
        <Photo src={it.src || ''} focus={it.focus} grade="sepia(0.12) saturate(0.9) contrast(1.03)" />
        <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(0,0,0,0.12)' }} />
      </div>
      {it.cap ? <div data-plate="" data-zone-free="" style={{ position: 'absolute', left: mat, top: h - mat * 0.5, width: it.w - 2 * mat, height: capH }}>
        {/* v5 (16.12): поле 8 % высоты подписи с боков — курсив выносит хвост буквы за ширину строки (v4 план 8: 2 px за рамку) */}
        <FitBlock text={it.cap} x={capH * 0.08} y={capH * 0.12} w={it.w - 2 * mat - capH * 0.16} family={SERIF} size={capH * 0.62} weight={500} color={INK} maxLines={1} align="left"
          style={{ fontStyle: 'italic' }} plate={false} />
      </div> : null}
      <div style={{ position: 'absolute', inset: 0, height: h + capH, boxShadow: 'inset 0 0 0 1px rgba(0,0,0,0.08)' }} />
    </div>
  );
};

const Tag: React.FC<{ it: Item }> = ({ it }) => {
  const h = itemH(it), notch = h * 0.24;
  return (
    <div style={{ position: 'absolute', inset: 0, height: h }}>
      <div style={{ position: 'absolute', inset: 0, background: '#F1E6CF', clipPath: `polygon(${notch}px 0, 100% 0, 100% 100%, ${notch}px 100%, 0 50%)` }} />
      <div style={{ position: 'absolute', left: notch * 0.62 - h * 0.06, top: h / 2 - h * 0.06, width: h * 0.12, height: h * 0.12, borderRadius: '50%',
        background: '#d8ccb4', boxShadow: 'inset 0 1px 2px rgba(40,30,20,0.45)' }} />
      <div data-plate="" data-zone-free="" style={{ position: 'absolute', left: notch + h * 0.08, top: 0, width: it.w - notch - h * 0.16, height: h }}>
        {it.title ? <FitBlock text={it.title} x={0} y={h * 0.06} w={it.w - notch - h * 0.16} family={SERIF} size={h * 0.44} weight={600} color={ACC} maxLines={1} align="left" plate={false} /> : null}
        {it.text ? <FitBlock text={it.text} x={0} y={h * 0.6} w={it.w - notch - h * 0.16} family={SANS} size={h * 0.2} weight={500} color={INK} maxLines={1} align="left" plate={false} /> : null}
      </div>
    </div>
  );
};

// печать тушью: двойное кольцо акцентом, слово по центру; ложится с нажимом (масштаб 1,25 → 1) и чуть просвечивает бумагу
const Stamp: React.FC<{ it: Item; p: number }> = ({ it, p }) => {
  const s = it.w;
  return (
    <div style={{ position: 'absolute', inset: 0, height: s, mixBlendMode: 'multiply', opacity: 0.86 * Math.min(1, p * 1.6) }}>
      <div style={{ position: 'absolute', inset: s * 0.02, borderRadius: '50%', border: `${s * 0.028}px solid ${ACC}` }} />
      <div style={{ position: 'absolute', inset: s * 0.085, borderRadius: '50%', border: `${s * 0.011}px solid ${ACC}` }} />
      <div data-plate="" data-zone-free="" style={{ position: 'absolute', left: s * 0.16, top: s * 0.16, width: s * 0.68, height: s * 0.68 }}>
        {it.title ? <FitBlock text={it.title} x={0} y={s * 0.04} w={s * 0.68} family={SERIF} size={s * 0.34} weight={700} color={ACC} maxLines={1} plate={false} /> : null}
        {it.text ? <FitBlock text={it.text} x={0} y={s * 0.46} w={s * 0.68} family={SANS} size={s * 0.1} weight={700} color={ACC} maxLines={1} letterSpacing={2} plate={false} /> : null}
      </div>
    </div>
  );
};

// линейка лет: деления по годам, отмеченные годы — акцентной чертой и подписью
const Ruler: React.FC<{ it: Item }> = ({ it }) => {
  const h = itemH(it), ys = (it.years && it.years.length ? it.years : [1687, 2026]).slice().sort((a, b) => a - b);
  const y0 = Math.floor(ys[0] / 50) * 50 - 10, y1 = Math.ceil(ys[ys.length - 1] / 50) * 50 + 10;
  const X = (yr: number) => it.w * 0.03 + (yr - y0) / (y1 - y0) * it.w * 0.94;
  const ticks: number[] = [];
  for (let yr = Math.ceil(y0 / 5) * 5; yr <= y1; yr += 5) ticks.push(yr);
  return (
    <div style={{ position: 'absolute', inset: 0, height: h, background: 'linear-gradient(#DCCBA8, #D2BF98)', boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.5), inset 0 -1px 0 rgba(40,30,20,0.2)' }}>
      <svg width={it.w} height={h} style={{ position: 'absolute', left: 0, top: 0 }}>
        {ticks.map((yr) => { const L = yr % 50 === 0 ? 0.42 : yr % 10 === 0 ? 0.26 : 0.12;
          return <line key={yr} x1={X(yr)} x2={X(yr)} y1={0} y2={h * L} stroke={INK} strokeOpacity={0.75} strokeWidth={yr % 50 === 0 ? 2.4 : 1.4} />; })}
        {ys.map((yr) => <line key={'m' + yr} x1={X(yr)} x2={X(yr)} y1={0} y2={h} stroke={ACC} strokeWidth={4} />)}
      </svg>
      {ys.map((yr, k) => (
        <div key={'t' + yr} data-plate="" data-zone-free="" style={{ position: 'absolute', left: X(yr) + 8, top: h * 0.44, width: h * 1.6, height: h * 0.5 }}>
          <FitBlock text={String(yr)} x={0} y={0} w={h * 1.6} family={SERIF} size={h * 0.4} weight={700} color={k === ys.length - 1 ? ACC : INK} maxLines={1} align="left" plate={false} />
        </div>
      ))}
    </div>
  );
};

const Note: React.FC<{ it: Item }> = ({ it }) => {
  const h = itemH(it);
  return (
    <div style={{ position: 'absolute', inset: 0, height: h, background: '#FFFDF8' }}>
      <div style={{ position: 'absolute', left: h * 0.12, right: h * 0.12, top: h * 0.2, height: 2, background: 'rgba(142,59,46,0.35)' }} />
      <div data-plate="" data-zone-free="" style={{ position: 'absolute', left: h * 0.12, top: h * 0.26, width: it.w - h * 0.24, height: h * 0.66 }}>
        <FitBlock text={it.text || ''} x={0} y={0} w={it.w - h * 0.24} family={SERIF} size={h * 0.24} weight={500} color={INK} maxLines={2} align="left" plate={false} />
      </div>
    </div>
  );
};

export const Table: React.FC<SPProps> = (P) => {
  useLayoutFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const TW = Number(P.table?.w ?? 3000), TH = Number(P.table?.h ?? 4700);
  const items: Item[] = (P.items || []).slice().sort((a: Item, b: Item) => (a.z ?? 0) - (b.z ?? 0) || a.at - b.at);
  const threads: Thread[] = P.threads || [];
  const c = camAt(P.cam || [], t, TW, TH);
  const tx = W / 2 - c.x * c.z, ty = H / 2 - c.y * c.z;
  return (
    <AbsoluteFill style={{ background: '#2a221c', overflow: 'hidden' }}>
      <div style={{ position: 'absolute', left: 0, top: 0, width: TW, height: TH, transformOrigin: '0 0', transform: `translate(${tx}px, ${ty}px) scale(${c.z})` }}>
        <div style={{ position: 'absolute', inset: 0, width: TW, height: TH }}><Wall tone={P.table?.tone || TABLE_TONE} /></div>
        {items.map((it, i) => {
          const p = enter(t, it.at, fps, it.kind === 'stamp' ? 0 : 0.18, it.kind === 'stamp' ? 0.45 : 1);
          if (p <= 0) return null;
          const h = itemH(it) + (it.kind === 'print' && it.cap ? Math.round(it.w * 0.11) : 0);
          const lift = it.kind === 'stamp' ? 1.25 - 0.25 * p : 1.16 - 0.16 * p;           // падает сверху: крупнее → на стол
          const rot = (it.rot ?? 0) + (1 - p) * (i % 2 ? 4 : -4);
          const fade = smooth(ramp(t, it.at, 0.12));
          return (
            <div key={i} style={{ position: 'absolute', left: it.x - it.w / 2, top: it.y - h / 2, width: it.w, height: h, opacity: fade,
              transform: `rotate(${rot.toFixed(2)}deg) scale(${lift.toFixed(4)})`, boxShadow: it.kind === 'stamp' ? undefined : shadowAt(p) }}>
              {it.kind === 'print' ? <Print it={it} /> : it.kind === 'tag' ? <Tag it={it} /> : it.kind === 'stamp' ? <Stamp it={it} p={p} />
                : it.kind === 'ruler' ? <Ruler it={it} /> : <Note it={it} />}
            </div>
          );
        })}
        <svg width={TW} height={TH} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', pointerEvents: 'none' }}>
          <defs><filter id="thr" x="-5%" y="-5%" width="110%" height="110%"><feDropShadow dx={0} dy={6} stdDeviation={5} floodColor="rgb(40,30,20)" floodOpacity={0.35} /></filter></defs>
          {threads.map((th, i) => {
            const k = camEase(ramp(t, th.at, th.dur ?? 0.65));
            if (k <= 0) return null;
            const ex = th.from[0] + (th.to[0] - th.from[0]) * k, ey = th.from[1] + (th.to[1] - th.from[1]) * k;
            const sag = Math.hypot(th.to[0] - th.from[0], th.to[1] - th.from[1]) * 0.06;     // нить провисает, а не линейка
            const mx = (th.from[0] + ex) / 2, my = (th.from[1] + ey) / 2 + sag * k;
            return (
              <g key={i} filter="url(#thr)">
                <circle cx={th.from[0]} cy={th.from[1]} r={13} fill={ACC} />
                <path d={`M ${th.from[0]} ${th.from[1]} Q ${mx} ${my} ${ex} ${ey}`} fill="none" stroke={ACC} strokeWidth={7} strokeLinecap="round" />
                <circle cx={ex} cy={ey} r={13 * smooth(ramp(t, th.at + (th.dur ?? 0.65) * 0.8, 0.2)) + 0.01} fill={ACC} stroke="#F7F3EA" strokeWidth={3} />
              </g>
            );
          })}
        </svg>
      </div>
      <AbsoluteFill style={{ background: 'radial-gradient(ellipse 110% 80% at 50% 45%, rgba(0,0,0,0) 60%, rgba(30,22,16,0.28) 100%)', pointerEvents: 'none' }} />
      <SubBand band={P.subBand} />
    </AbsoluteFill>
  );
};
