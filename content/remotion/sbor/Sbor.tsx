// Сборка роликов нового вида: живые съёмки + старые снимки + живая карта + текст. План готовит plan.mjs (build.mjs кладёт его в inputProps).
// Код только двигает, режет и смешивает настоящие снимки и съёмки; рисует кодом только карту (content/remotion/karta), линии и текст.
// Движение только со смыслом: свет ведёт взгляд, обводка линией, один короткий подъезд к детали — и стоит.
import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Easing, Img, OffthreadVideo, Sequence, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
import { Karta } from '../karta/Karta';

type Pt = [number, number];
type Rect = { x: number; y: number; w: number; h: number };
type Move = { type: 'light' | 'outline' | 'push'; at?: Pt; r?: number; zoom?: number; path?: Pt[]; t0?: number };
export type PlanItem = {
  id: string; i: number; kind: 'photo' | 'video' | 'map' | 'final'; start: number; end: number;
  file?: string; rect?: Rect; move?: Move; placeObj?: any; meaning: string;
};
type Cut = { at: number; kind: 'push' | 'ink'; dur: number; match?: boolean; from: string; to: string };
type Sub = { s: number; e: number; pos?: 'top' | 'bottom'; words: { w: string; s: number }[] };
export type SborPlan = { name: string; fps: number; w: number; h: number; dur: number; win: { x0: number; x1: number; y0: number; y1: number }; plans: PlanItem[]; cuts: Cut[]; subs: Sub[] };
export type SborProps = { plan: SborPlan };

const C = { paper: '#efe5d1', paper2: '#e6d8bd', cream: '#f8f1e3', ink: '#1d1714', accent: '#c8412b', gold: '#f2c46d', plate: 'rgba(38,28,20,0.92)' };
const SHADOW = '0 1px 1px rgba(40,25,10,.20), 0 7px 8px rgba(40,25,10,.16), 0 26px 30px rgba(40,25,10,.20), 0 60px 70px rgba(40,25,10,.24)';

const FONTS: [string, string, string][] = [['SArmBlack', 'NotoSansArmenian-Black.woff2', '900'], ['SSerif', 'NotoSerif-latin-var.woff2', '100 900']];
let fontsReady: Promise<void> | null = null;
const loadFonts = () => (fontsReady ??= Promise.all(FONTS.map(async ([fam, file, w]) => {
  const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: w }); await f.load(); (document.fonts as any).add(f);
})).then(() => undefined));

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const seg = (t: number, a: number, d: number) => clamp((t - a) / d);
// быстрый старт, мягкая посадка (docs/VIDEO.md «Кривые»); переход — inOut студии (style/tokens.ts)
const land = Easing.bezier(0.2, 0.7, 0.15, 1);
const inOut = Easing.bezier(0.65, 0, 0.35, 1);

/** Как слой плана входит и уходит: push — въезд снизу с инерцией, ink — линия-шторка слева направо. */
function layerStyle(t: number, cin: Cut | undefined, cout: Cut | undefined, H: number, W: number): React.CSSProperties {
  let ty = 0, clipL = 0, clipR = 0;
  if (cin) {
    const k = seg(t, cin.at - cin.dur / 2, cin.dur);
    if (cin.kind === 'push') ty += (1 - land(k)) * H;
    else clipR = (1 - inOut(k)) * W;                  // видна часть слева от линии
  }
  if (cout) {
    const k = seg(t, cout.at - cout.dur / 2, cout.dur);
    if (cout.kind === 'push') ty -= land(k) * H;
    else clipL = inOut(k) * W;                        // видна часть справа от линии
  }
  const st: React.CSSProperties = { transform: ty ? `translateY(${ty.toFixed(2)}px)` : undefined };
  if (clipL || clipR) st.clipPath = `inset(0px ${clipR.toFixed(2)}px 0px ${clipL.toFixed(2)}px)`;
  return st;
}

const PaperBg: React.FC = () => (
  <AbsoluteFill style={{ background: `radial-gradient(ellipse 70% 45% at 46% 40%, #f6eedd 0%, ${C.paper} 55%, ${C.paper2} 100%)` }}>
    <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.22 }} />
  </AbsoluteFill>
);

const polyLen = (p: Pt[]) => p.reduce((s, q, i) => s + Math.hypot(q[0] - p[(i + 1) % p.length][0], q[1] - p[(i + 1) % p.length][1]), 0);

/** Карточка снимка или съёмки: целиком, паспарту, мягкие тени слоями; движение — только одно и со смыслом. */
const Card: React.FC<{ q: PlanItem; t: number; mat: number }> = ({ q, t, mat }) => {
  const r = q.rect!, m = q.move;
  const k = m && m.t0 != null ? seg(t, m.t0, m.type === 'push' ? 0.9 : m.type === 'outline' ? 0.8 : 0.7) : 0;
  const at = m?.at ?? [0.5, 0.5];
  const zoom = m?.type === 'push' ? 1 + ((m.zoom ?? 1.3) - 1) * land(k) : 1;
  const pts = (m?.path ?? []).map(([x, y]) => [x * r.w, y * r.h] as Pt);
  const L = pts.length ? polyLen(pts) : 0;
  return (
    <div style={{ position: 'absolute', left: r.x - mat, top: r.y - mat, width: r.w + 2 * mat, height: r.h + 2 * mat, background: C.cream, borderRadius: 6, boxShadow: SHADOW }}>
      <div style={{ position: 'absolute', left: mat, top: mat, width: r.w, height: r.h, overflow: 'hidden', borderRadius: 2 }}>
        <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom.toFixed(5)})`, transformOrigin: `${at[0] * 100}% ${at[1] * 100}%` }}>
          {q.kind === 'video'
            ? <OffthreadVideo src={staticFile(q.file!)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            : <Img src={staticFile(q.file!)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />}
        </div>
        {m?.type === 'light' && (
          <div style={{ position: 'absolute', inset: 0, opacity: land(k),
            background: `radial-gradient(circle at ${at[0] * 100}% ${at[1] * 100}%, rgba(255,236,200,0.14) 0px, rgba(255,236,200,0) ${(m.r ?? 0.2) * r.w}px, rgba(30,20,12,0.62) ${(m.r ?? 0.2) * r.w * 1.9}px)` }} />
        )}
        {m?.type === 'outline' && (
          <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0, overflow: 'visible', filter: 'drop-shadow(0 2px 3px rgba(30,15,5,.45))' }}>
            <path d={'M' + pts.map((p) => p.join(' ')).join('L') + 'Z'} fill="none" stroke={C.accent} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round"
              strokeDasharray={L} strokeDashoffset={L * (1 - inOut(k))} />
          </svg>
        )}
        <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.18)' }} />
      </div>
    </div>
  );
};

const Final: React.FC<{ t: number; q: PlanItem }> = ({ t, q }) => {
  // девиз стоит с начала слоя — его открывает линия перехода (пустого кадра нет); потом черта под ним и chka.am
  const u = inOut(seg(t, q.start + 0.3, 0.5)), c = land(seg(t, q.start + 0.7, 0.4));
  const lift = (k: number) => `translateY(${((1 - k) * 22).toFixed(2)}px)`;
  const textShadow = '0 1px 1px rgba(40,25,10,.25), 0 8px 18px rgba(40,25,10,.18)';
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: 120, width: 760, top: 600, textAlign: 'center', whiteSpace: 'nowrap', fontFamily: 'SArmBlack', fontSize: 96, color: C.ink, textShadow }}>Չկա, բայց կա</div>
      <svg width={760} height={40} style={{ position: 'absolute', left: 120, top: 738 }}>
        <path d="M160 22 C 300 12, 460 30, 600 16" fill="none" stroke={C.accent} strokeWidth={9} strokeLinecap="round" strokeDasharray={450} strokeDashoffset={450 * (1 - u)} />
      </svg>
      <div style={{ position: 'absolute', left: 120, width: 760, top: 810, textAlign: 'center', fontFamily: 'SSerif', fontWeight: 600, fontSize: 76, color: C.ink, opacity: c, transform: lift(c), textShadow }}>chka.am</div>
    </AbsoluteFill>
  );
};

/** Субтитры по словам — верхний слой: кусок до 3 слов на плашке, слово появляется на своём времени, текущее — золотое. */
const Subs: React.FC<{ subs: Sub[]; t: number }> = ({ subs, t }) => {
  const s = subs.find((x) => x.s - 0.12 <= t && t < x.e + 0.15);
  if (!s) return null;
  const inK = land(seg(t, s.s - 0.12, 0.15)), outK = seg(t, s.e, 0.15);
  const chars = s.words.reduce((n, w) => n + w.w.length + 1, 0);
  const size = Math.min(66, 640 / (chars * 0.8));   // ширина буквы Noto Armenian Black ≈ 0,8 кегля: плашка не шире окна
  // золото текущего слова переходит плавно (0,12 с), без скачка цвета
  const goldK = (i: number) => clamp(seg(t, s.words[i].s - 0.04, 0.12) - (s.words[i + 1] ? seg(t, s.words[i + 1].s - 0.04, 0.12) : 0));
  const mix = (k: number) => `rgb(${[[248, 242], [241, 196], [227, 109]].map(([a, b]) => Math.round(a + (b - a) * k)).join(',')})`;
  return (
    <div style={{ position: 'absolute', left: 150, width: 700, top: s.pos === 'top' ? 372 : 1168, transform: 'translateY(-50%)', display: 'flex', justifyContent: 'center' }}>
      <div style={{ background: C.plate, borderRadius: 22, padding: '14px 28px 18px', boxShadow: '0 2px 3px rgba(20,10,5,.3), 0 14px 30px rgba(20,10,5,.28)',
        opacity: inK * (1 - outK), transform: `scale(${(0.96 + 0.04 * inK).toFixed(4)})`, display: 'flex', gap: size * 0.3, fontFamily: 'SArmBlack', fontSize: size, lineHeight: 1.15 }}>
        {s.words.map((w, i) => {
          // слово ещё не сказано — тускло на месте (плашка не пустая и не меняет ширину); сказано — светлое; звучит — золотое
          const k = land(seg(t, w.s - 0.04, 0.16));
          return <span key={i} style={{ color: mix(goldK(i)), opacity: 0.38 + 0.62 * k, transform: `translateY(${((1 - k) * -3).toFixed(2)}px)`, display: 'inline-block' }}>{w.w}</span>;
        })}
      </div>
    </div>
  );
};

export const Sbor: React.FC<SborProps> = ({ plan }) => {
  const frame = useCurrentFrame();
  const t = frame / plan.fps;
  const [handle] = useState(() => delayRender('sbor fonts'));
  useEffect(() => { loadFonts().then(() => continueRender(handle)); }, [handle]);
  const W = plan.w, H = plan.h, mat = 14;
  const ink = plan.cuts.find((c) => c.kind === 'ink' && Math.abs(t - c.at) < c.dur / 2);
  return (
    <AbsoluteFill style={{ background: C.paper }}>
      {plan.plans.map((q) => {
        const cin = plan.cuts[q.i - 1], cout = plan.cuts[q.i];
        const a = q.start - (cin ? cin.dur / 2 : 0), b = q.end + (cout ? cout.dur / 2 : 0);
        const from = Math.round(a * plan.fps), len = Math.max(1, Math.round(b * plan.fps) - from);
        return (
          <Sequence key={q.id} from={from} durationInFrames={len} layout="none">
            <AbsoluteFill style={layerStyle(t, cin, cout, H, W)}>
              {q.kind === 'map' ? <Karta place={q.placeObj} /> : <PaperBg />}
              {(q.kind === 'photo' || q.kind === 'video') && <Card q={q} t={t} mat={mat} />}
              {q.kind === 'final' && <Final t={t} q={q} />}
            </AbsoluteFill>
          </Sequence>
        );
      })}
      {ink && (() => {
        const x = inOut(seg(t, ink.at - ink.dur / 2, ink.dur)) * W;
        return <div style={{ position: 'absolute', left: x - 4, top: plan.win.y0, width: 8, height: plan.win.y1 - plan.win.y0, borderRadius: 4, background: C.accent, boxShadow: '0 0 0 1px rgba(120,30,15,.3), 0 6px 14px rgba(40,20,10,.35)' }} />;
      })()}
      <Subs subs={plan.subs} t={t} />
    </AbsoluteFill>
  );
};
