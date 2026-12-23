// Сборка роликов нового вида: живые съёмки + старые снимки + живая карта + текст. План готовит plan.mjs (build.mjs кладёт его в inputProps).
// Проход 2: мир ролика — карта (Mir.tsx) под всеми планами. Камера летит к месту, снимок встаёт крупно у метки (под ним улицы и дома),
// «до → сегодня» — раскрытие от предмета на той же точке; живая съёмка full — на весь экран.
// Код только двигает, режет и смешивает настоящие снимки и съёмки; рисует кодом только карту, линии и текст.
import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Easing, Img, OffthreadVideo, Sequence, continueRender, delayRender, staticFile, useCurrentFrame } from 'remotion';
import { Mir, Pin, camOf, projectOf, useMirData, crit } from './Mir';

type Pt = [number, number];
type Rect = { x: number; y: number; w: number; h: number };
type Move = { type: 'light' | 'outline' | 'push'; at?: Pt; r?: number; zoom?: number; path?: Pt[]; t0?: number };
type Step = { kind: string; t0: number; d: number };
export type PlanItem = {
  id: string; i: number; kind: 'photo' | 'video' | 'map' | 'final'; start: number; end: number; place?: string; full?: boolean;
  file?: string; rect?: Rect; move?: Move; matchC?: Pt; meaning: string; inn?: Step; out?: Step | null; arrival?: number;
  label?: { t0: number; t1: number }; plate?: { t0: number };
};
type Sub = { s: number; e: number; size: number; words: { w: string; s: number }[] };
type Place = { key: string; x: number; y: number; r: number; label: { hy: string; sub?: string } };
export type SborPlan = {
  name: string; fps: number; w: number; h: number; dur: number; win: { x0: number; x1: number; y0: number; y1: number }; anchor: Pt;
  layout: any; places: Place[]; cam: any; pins: { place: string; t: number }[]; rings: { place: string; t: number }[]; plans: PlanItem[]; subs: Sub[];
};
export type SborProps = { plan: SborPlan };

const C = { ink: '#1d1714', accent: '#c8412b', gold: '#f2c46d', cream: '#f8f1e3', plate: 'rgba(38,28,20,0.92)' };
const SHADOW = '0 1px 1px rgba(40,25,10,.22), 0 7px 8px rgba(40,25,10,.18), 0 26px 30px rgba(40,25,10,.22), 0 60px 70px rgba(40,25,10,.28)';

const FONTS: [string, string, string][] = [['SArmBlack', 'NotoSansArmenian-Black.woff2', '900'], ['SArmMed', 'NotoSansArmenian-Medium.woff2', '500'], ['SSerif', 'NotoSerif-latin-var.woff2', '100 900']];
let fontsReady: Promise<void> | null = null;
const loadFonts = () => (fontsReady ??= Promise.all(FONTS.map(async ([fam, file, w]) => {
  const f = new FontFace(fam, `url(${staticFile('fonts/' + file)})`, { weight: w }); await f.load(); (document.fonts as any).add(f);
})).then(() => undefined));

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const seg = (t: number, a: number, d: number) => clamp((t - a) / d);
// быстрый старт, мягкая посадка (docs/VIDEO.md «Кривые»); переход — inOut студии
const land = Easing.bezier(0.2, 0.7, 0.15, 1);
const inOut = Easing.bezier(0.65, 0, 0.35, 1);

/** Гладкая замкнутая линия через точки (Катмулл — Ром, центростремительная → кривые Безье): обводка идёт по краю предмета без изломов. */
export function smoothPath(p: Pt[]): string {
  const n = p.length, P = (i: number) => p[(i + n) % n];
  const d = (a: Pt, b: Pt) => Math.pow(Math.hypot(b[0] - a[0], b[1] - a[1]) || 1e-6, 0.5);
  let s = `M${P(0)[0].toFixed(2)} ${P(0)[1].toFixed(2)}`;
  for (let i = 0; i < n; i++) {
    const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
    const d1 = d(p0, p1), d2 = d(p1, p2), d3 = d(p2, p3);
    const c1: Pt = [p1[0] + ((p2[0] - p0[0]) / (d1 + d2)) * d2 / 3 * 1, p1[1] + ((p2[1] - p0[1]) / (d1 + d2)) * d2 / 3];
    const c2: Pt = [p2[0] - ((p3[0] - p1[0]) / (d2 + d3)) * d2 / 3, p2[1] - ((p3[1] - p1[1]) / (d2 + d3)) * d2 / 3];
    s += `C${c1[0].toFixed(2)} ${c1[1].toFixed(2)} ${c2[0].toFixed(2)} ${c2[1].toFixed(2)} ${p2[0].toFixed(2)} ${p2[1].toFixed(2)}`;
  }
  return s + 'Z';
}

/** Насколько карточка плана стоит (0 — свёрнута в метку, 1 — стоит) и как вошла. */
function cardK(q: PlanItem, t: number) {
  const inn = q.inn!, out = q.out;
  const kin = inn.kind === 'rise' ? land(seg(t, inn.t0, inn.d)) : 1;
  const kout = out?.kind === 'fold' ? 1 - inOut(seg(t, out.t0, out.d)) : 1;
  const reveal = inn.kind === 'reveal' ? inOut(seg(t, inn.t0, inn.d)) : 1;
  const visible = t >= inn.t0 && (!out || t < out.t0 + out.d + 0.02);
  return { k: Math.min(kin, kout), reveal, visible };
}

/** Содержимое карточки: снимок или съёмка, одно движение со смыслом (свет, обводка, подъезд). */
const Photo: React.FC<{ q: PlanItem; t: number }> = ({ q, t }) => {
  const r = q.rect!, m = q.move;
  const k = m && m.t0 != null ? seg(t, m.t0, m.type === 'push' ? 0.9 : m.type === 'outline' ? 0.9 : 0.7) : 0;
  const at = m?.at ?? [0.5, 0.5];
  const zoom = m?.type === 'push' ? 1 + ((m.zoom ?? 1.3) - 1) * land(k) : 1;
  const pts = (m?.path ?? []).map(([x, y]) => [x * r.w, y * r.h] as Pt);
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, transform: `scale(${zoom.toFixed(5)})`, transformOrigin: `${at[0] * 100}% ${at[1] * 100}%` }}>
        {q.kind === 'video'
          ? <OffthreadVideo src={staticFile(q.file!)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
          : <Img src={staticFile(q.file!)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />}
      </div>
      {m?.type === 'light' && (
        <div style={{ position: 'absolute', inset: 0, opacity: land(k),
          background: `radial-gradient(circle at ${at[0] * 100}% ${at[1] * 100}%, rgba(255,236,200,0.14) 0px, rgba(255,236,200,0) ${(m.r ?? 0.2) * r.w}px, rgba(30,20,12,0.6) ${(m.r ?? 0.2) * r.w * 1.9}px)` }} />
      )}
      {m?.type === 'outline' && pts.length > 2 && (
        <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0, overflow: 'visible', filter: 'drop-shadow(0 2px 3px rgba(30,15,5,.45))' }}>
          <path d={smoothPath(pts)} pathLength={1} fill="none" stroke={C.accent} strokeWidth={7} strokeLinejoin="round" strokeLinecap="round"
            strokeDasharray="1 1" strokeDashoffset={1 - inOut(k)} />
        </svg>
      )}
      <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.16)' }} />
    </>
  );
};

/** Карточка на карте: встаёт из метки (круг → карточка), стоит, уходит обратно в метку; при «до → сегодня» — раскрытие от предмета. */
const Card: React.FC<{ q: PlanItem; t: number; mat: number; anchor: Pt }> = ({ q, t, mat, anchor }) => {
  const { k, reveal } = cardK(q, t);
  const r = q.rect!;
  const cw = r.w + 2 * mat, ch = r.h + 2 * mat, cx = r.x - mat, cy = r.y - mat;
  const side = Math.min(cw, ch);
  const insX = (1 - k) * (cw - side) / 2, insY = (1 - k) * (ch - side) / 2, rad = lerp(side / 2, 8, smoother(k));
  const ox = anchor[0] - cx, oy = anchor[1] - cy;
  // раскрытие: круг от предмета (точка совпадения) до дальнего угла, по краю — линия
  let clip: string | undefined, ring: React.ReactNode = null;
  if (q.inn!.kind === 'reveal' && reveal < 1) {
    const m = q.matchC ?? [0.5, 0.5], px = m[0] * r.w, py = m[1] * r.h;
    const R = Math.max(...[[0, 0], [r.w, 0], [0, r.h], [r.w, r.h]].map(([x, y]) => Math.hypot(x - px, y - py))) * reveal;
    clip = `circle(${R.toFixed(2)}px at ${px.toFixed(2)}px ${py.toFixed(2)}px)`;
    ring = (
      <svg width={r.w} height={r.h} style={{ position: 'absolute', left: mat, top: mat, overflow: 'hidden' }}>
        <circle cx={px} cy={py} r={R} fill="none" stroke={C.accent} strokeWidth={8} opacity={1 - smoother(seg(reveal, 0.75, 0.25))} />
      </svg>
    );
  }
  return (
    <div style={{ position: 'absolute', left: cx, top: cy, width: cw, height: ch, transformOrigin: `${ox}px ${oy}px`,
      transform: k < 1 ? `perspective(1800px) rotateX(${lerp(22, 0, k).toFixed(3)}deg) scale(${lerp(0.1, 1, k).toFixed(4)})` : undefined,
      opacity: clamp(k * 5), filter: `drop-shadow(0 ${lerp(4, 16, k)}px ${lerp(6, 20, k)}px rgba(40,25,10,.30)) drop-shadow(0 ${lerp(10, 54, k)}px ${lerp(14, 64, k)}px rgba(40,25,10,.30))` }}>
      {/* носик карточки к метке: карточка стоит на своём месте карты */}
      <svg width={cw} height={ch + 60} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', opacity: smoother(seg(k, 0.6, 0.4)) }}>
        <path d={`M${ox - 30} ${ch - 4} Q${ox - 8} ${ch + 18} ${ox} ${oy - 8} Q${ox + 8} ${ch + 18} ${ox + 30} ${ch - 4} Z`} fill={C.cream} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, clipPath: `inset(${insY.toFixed(2)}px ${insX.toFixed(2)}px round ${rad.toFixed(2)}px)` }}>
        <div style={{ position: 'absolute', inset: 0, background: C.cream, borderRadius: 8, clipPath: clip }}>
          <div style={{ position: 'absolute', left: mat, top: mat, width: r.w, height: r.h, overflow: 'hidden', borderRadius: 3 }}><Photo q={q} t={t} /></div>
        </div>
        {ring}
      </div>
    </div>
  );
};
const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };

/** Живая съёмка на весь экран (full): въезжает снизу с инерцией и уходит вверх (push студии). */
const Full: React.FC<{ q: PlanItem; t: number; H: number }> = ({ q, t, H }) => {
  const inn = q.inn!, out = q.out;
  const ty = (1 - land(seg(t, inn.t0, inn.d))) * H - (out ? land(seg(t, out.t0, out.d)) * H : 0);
  return (
    <AbsoluteFill style={{ transform: `translateY(${ty.toFixed(2)}px)`, boxShadow: '0 -30px 60px rgba(30,20,10,.35)' }}>
      <OffthreadVideo src={staticFile(q.file!)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
    </AbsoluteFill>
  );
};

const plateStyle: React.CSSProperties = { background: '#1d1714', color: '#fbf5e9', borderRadius: 20, boxShadow: SHADOW };

/** Название места на карте (после перелёта): плашка над меткой, подпись под ней. */
const Label: React.FC<{ q: PlanItem; place: Place; t: number }> = ({ q, place, t }) => {
  const L = q.label!, a = crit(t - L.t0, 0.45), b = crit(t - L.t0 - 0.4, 0.45), o = smoother(seg(t, L.t1, 0.3));
  if (a <= 0 || o >= 1) return null;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: 880, textAlign: 'center', opacity: 1 - o, transform: `translateY(${(40 * o).toFixed(2)}px)` }}>
      <div style={{ ...plateStyle, display: 'inline-block', padding: '16px 34px 22px', fontFamily: 'SArmBlack', fontSize: 66, lineHeight: 1.05, whiteSpace: 'nowrap',
        opacity: clamp(a * 2.2), transform: `translateY(${lerp(30, 0, a).toFixed(2)}px) scale(${lerp(0.94, 1, a).toFixed(4)})` }}>{place.label.hy}</div>
      {place.label.sub ? <div style={{ marginTop: 12, fontFamily: 'SArmMed', fontSize: 38, color: C.ink, opacity: b, transform: `translateY(${lerp(16, 0, b).toFixed(2)}px)`,
        textShadow: '0 1px 0 rgba(255,250,240,.95), 0 0 14px rgba(255,250,240,1), 0 0 4px rgba(255,250,240,1)' }}>{place.label.sub}</div> : null}
    </div>
  );
};

/** Финал на карте: плашка девиза встаёт над городом, черта под девизом, chka.am. */
const Final: React.FC<{ t: number; q: PlanItem; box: { x0: number; x1: number; y0: number; y1: number } }> = ({ t, q, box }) => {
  const t0 = q.plate!.t0;
  const p = land(seg(t, t0, 0.45)), u = inOut(seg(t, t0 + 0.35, 0.5)), c = land(seg(t, t0 + 0.75, 0.4));
  const w = box.x1 - box.x0, h = box.y1 - box.y0;
  return (
    <div style={{ position: 'absolute', left: box.x0, top: box.y0, width: w, height: h, background: C.cream, borderRadius: 26, boxShadow: SHADOW,
      opacity: clamp(p * 3), transform: `translateY(${((1 - p) * 60).toFixed(2)}px) scale(${lerp(0.94, 1, p).toFixed(4)})` }}>
      <div style={{ position: 'absolute', inset: 0, borderRadius: 26, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.25 }} />
      <div style={{ position: 'absolute', left: 0, width: w, top: 70, textAlign: 'center', whiteSpace: 'nowrap', fontFamily: 'SArmBlack', fontSize: 96, color: C.ink }}>Չկա, բայց կա</div>
      <svg width={w} height={40} style={{ position: 'absolute', left: 0, top: 208 }}>
        <path d={`M${w / 2 - 220} 22 C ${w / 2 - 80} 12, ${w / 2 + 80} 30, ${w / 2 + 220} 16`} fill="none" stroke={C.accent} strokeWidth={9} strokeLinecap="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - u} />
      </svg>
      <div style={{ position: 'absolute', left: 0, width: w, top: 280, textAlign: 'center', fontFamily: 'SSerif', fontWeight: 600, fontSize: 76, color: C.ink, opacity: c, transform: `translateY(${((1 - c) * 22).toFixed(2)}px)` }}>chka.am</div>
    </div>
  );
};

/** Субтитры по словам — верхний слой, вверху окна, один кегль во всех планах: кусок до 3 слов, слово появляется на своём времени, текущее — золотое. */
const Subs: React.FC<{ subs: Sub[]; t: number; y: number }> = ({ subs, t, y }) => {
  const s = subs.find((x) => x.s - 0.12 <= t && t < x.e + 0.15);
  if (!s) return null;
  const inK = land(seg(t, s.s - 0.12, 0.15)), outK = seg(t, s.e, 0.15);
  const size = s.size;
  const goldK = (i: number) => clamp(seg(t, s.words[i].s - 0.04, 0.12) - (s.words[i + 1] ? seg(t, s.words[i + 1].s - 0.04, 0.12) : 0));
  const mix = (k: number) => `rgb(${[[248, 242], [241, 196], [227, 109]].map(([a, b]) => Math.round(a + (b - a) * k)).join(',')})`;
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: y, transform: 'translateY(-50%)', display: 'flex', justifyContent: 'center' }}>
      <div style={{ background: C.plate, borderRadius: 22, padding: '12px 28px 16px', boxShadow: '0 2px 3px rgba(20,10,5,.3), 0 14px 30px rgba(20,10,5,.28)', whiteSpace: 'nowrap',
        opacity: inK * (1 - outK), transform: `scale(${(0.96 + 0.04 * inK).toFixed(4)})`, display: 'flex', gap: size * 0.3, fontFamily: 'SArmBlack', fontSize: size, lineHeight: 1.15 }}>
        {s.words.map((w, i) => {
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
  const data = useMirData();
  const mat = plan.layout.mat, anchor = plan.anchor;
  const cam = camOf(plan.cam, t);
  const byKey = Object.fromEntries(plan.places.map((p) => [p.key, p]));
  const cards = plan.plans.filter((q) => q.rect && q.inn);
  const up = (key: string) => Math.max(0, ...cards.filter((q) => q.place === key).map((q) => { const c = cardK(q, t); return c.visible ? c.k : 0; }));
  const dim = 0.1 * Math.max(0, ...cards.map((q) => { const c = cardK(q, t); return c.visible ? c.k : 0; }));
  if (!data) return <AbsoluteFill style={{ background: '#efe5d1' }} />;
  const origin: Pt = [plan.places[0]?.x ?? 0, plan.places[0]?.y ?? 0];
  return (
    <AbsoluteFill style={{ background: '#efe5d1' }}>
      <Mir t={t} cam={cam} data={data} places={plan.places} rings={plan.rings} origin={origin} dim={dim} />
      {/* метки мест: падают, когда камера прилетела; под стоящей карточкой прячутся (карточка встала из метки) */}
      {plan.pins.map((p) => {
        const pl = byKey[p.place]; if (!pl) return null;
        const pk = crit(t - p.t, 0.5); if (pk <= 0) return null;
        const sp = projectOf(cam, [pl.x, pl.y]);
        const hide = up(p.place);
        return <Pin key={p.place} x={sp.x} y={sp.y} scale={sp.f * 0.95 * lerp(1, 0.4, hide)} drop={(1 - pk) * -340 * sp.f} opacity={clamp(pk * 4) * (1 - hide)} />;
      })}
      {plan.plans.map((q) => (q.kind === 'map' && q.label ? <Label key={q.id} q={q} place={byKey[q.place!]} t={t} /> : null))}
      {cards.map((q) => {
        const c = cardK(q, t);
        return c.visible ? <Card key={q.id} q={q} t={t} mat={mat} anchor={anchor} /> : null;
      })}
      {plan.plans.filter((q) => q.full && q.inn).map((q) => {
        const from = Math.max(0, Math.round(q.inn!.t0 * plan.fps)), to = Math.round(((q.out ? q.out.t0 + q.out.d : plan.dur) + 0.05) * plan.fps);
        return <Sequence key={q.id} from={from} durationInFrames={Math.max(1, to - from)} layout="none"><Full q={q} t={t} H={plan.h} /></Sequence>;
      })}
      {plan.plans.map((q) => (q.kind === 'final' && q.plate && t >= q.plate.t0 ? <Final key={q.id} t={t} q={q} box={plan.layout.final} /> : null))}
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.08, pointerEvents: 'none' }} />
      <Subs subs={plan.subs} t={t} y={plan.layout.sub.y} />
    </AbsoluteFill>
  );
};
