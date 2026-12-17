// A16 раскладка «Сплит» (split, эскиз B10-4): экран делится и меняется в такт голосу — «тогда | сейчас».
// Фазы плана: "v" — вертикальный разделитель въезжает справа и (scrub) ходит по зданию туда-обратно; "h" — верхняя картинка
// опускается до середины, справа — линейка лет и счётчик года; "bands" — 2–4 полосы одной высоты въезжают по очереди с разных
// сторон, и здание совпадает по всем полосам (одна и та же полоса кадра у каждой картинки). Картинки — только настоящие.
// Разделитель — акцентная линия с мягкой тенью и ручкой; подписи — год засечным и строка рубленым, светлой тушью с тенью.
// Звук на въезде каждой фазы, каждой полосы и на счётчике — tools/layouts.py.
//
// props: {
//   phases: [{ at, kind: "v"|"h"|"bands",
//              a?: {src, focus?, label?, sub?}, b?: {…},          — v: a слева / b справа; h: a сверху / b снизу
//              scrub?: true (v), ruler?: [год от, год до] (h),
//              bands?: [{src, focus?, label?, sub?}], slice?: y0 (px кадра — какая полоса картинки видна во всех полосах) }],
//   subBand?: [y0, y1] | false   — светлая полоса под субтитры kit в фазах v/h (в «bands» её нет: подписи полос внизу кадра)
//   v4 Конд (15.12, эталоны Нарека): фаза "one" — одна картинка на весь кадр (a), медленный подход к focus и стоп (zoom: [от, до], по умолчанию 1 → 1,05);
//   mark?: { at, box: [x0, y0, x1, y1] (px кадра), label?, lx?, ly? } у любой фазы — пунктирная рамка выделения с 8 маркерами (приём 7)
//   и ортогональная Г-выноска с точками на концах к подписи на карточке (вместо мультяшной стрелки)
// }
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { FitBlock } from '../kit/fit';
import { camEase } from '../kit/looks/spec';
import { SPProps, useLayoutFonts, W, H, ACC, INK, LIGHT_INK, SERIF, SANS, WALL_RGB, ZONE, Photo, SubBand, enter, ramp, smooth } from './common';

type Pic = { src: string; focus?: [number, number]; label?: string; sub?: string };
type Mark = { at: number; box: [number, number, number, number]; label?: string; lx?: number; ly?: number };
type Phase = { at: number; kind: 'v' | 'h' | 'bands' | 'one'; a?: Pic; b?: Pic; scrub?: boolean; ruler?: [number, number]; bands?: Pic[]; slice?: number;
  zoom?: [number, number]; mark?: Mark;
  cap_at?: number /* когда проявляется подпись a: по умолчанию 0 у первой фазы плана (на кадре 0, С41б) — сразу, у остальных фаз 0,1–0,15 с; > 0 — проявление с этой секунды */ };

// подпись a: первая фаза (at 0) — сразу полностью (обложка = кадр 0), иначе мягкое проявление; cap_at задаёт явно
const capA = (ph: Phase, tl: number, lag: number) => {
  const c = ph.cap_at ?? (ph.at <= 0 ? 0 : lag);
  return c <= 0 ? 1 : smooth(ramp(tl, c, 0.3));
};

const LABEL_SHADOW = '0 2px 16px rgba(0,0,0,0.5), 0 1px 3px rgba(0,0,0,0.55)';

const Label: React.FC<{ p?: Pic; x: number; y: number; w: number; align?: 'left' | 'right'; a?: number; size?: number }> = ({ p, x, y, w, align = 'left', a = 1, size = 104 }) => {
  if (!p || (!p.label && !p.sub)) return null;
  return (
    <div style={{ opacity: a, transform: `translateY(${((1 - a) * 10).toFixed(1)}px)` }}>
      {p.label ? <FitBlock text={p.label} x={x} y={y} w={w} family={SERIF} size={size} weight={600} color={LIGHT_INK} maxLines={1} align={align} style={{ textShadow: LABEL_SHADOW }} /> : null}
      {p.sub ? <FitBlock text={p.sub} x={x} y={y + size * 1.34} w={w} family={SANS} size={40} weight={500} color={LIGHT_INK} maxLines={1} align={align} style={{ textShadow: LABEL_SHADOW }} /> : null}
    </div>
  );
};

const Divider: React.FC<{ x?: number; y?: number }> = ({ x, y }) => {
  const v = x !== undefined;
  const line: React.CSSProperties = v ? { left: x! - 3, top: 0, width: 6, height: H } : { left: 0, top: y! - 3, width: W, height: 6 };
  const hx = v ? x! : W * 0.5, hy = v ? H * 0.5 : y!;
  return (
    <>
      <div style={{ position: 'absolute', ...line, background: ACC, boxShadow: '0 0 2px rgba(40,30,20,0.35), 0 0 24px rgba(40,30,20,0.3)' }} />
      <div style={{ position: 'absolute', left: hx - 28, top: hy - 28, width: 56, height: 56, borderRadius: '50%', background: ACC, border: `5px solid ${LIGHT_INK}`,
        boxShadow: '0 1px 2px rgba(40,30,20,0.35), 0 10px 22px rgba(40,30,20,0.3)' }} />
    </>
  );
};

const topScrim = <AbsoluteFill style={{ background: 'linear-gradient(rgba(20,16,12,0.5), rgba(20,16,12,0) 34%)' }} />;

const PhaseV: React.FC<{ ph: Phase; tl: number; fps: number }> = ({ ph, tl, fps }) => {
  let x = W - (W * 0.5) * enter(tl, 0, fps, 0, 0.55);
  if (ph.scrub && tl > 0.55) x = W * 0.5 + Math.sin(((tl - 0.55) / 1.3) * Math.PI * 2) * W * 0.17 * smooth(ramp(tl, 0.55, 0.3));
  return (
    <>
      {ph.a ? <Photo src={ph.a.src} focus={ph.a.focus} /> : null}
      {ph.b ? <div style={{ position: 'absolute', inset: 0, clipPath: `inset(0 0 0 ${x.toFixed(1)}px)` }}><Photo src={ph.b.src} focus={ph.b.focus} /></div> : null}
      {topScrim}
      <Divider x={x} />
      <Label p={ph.a} x={ZONE.x0 + 20} y={300} w={400} a={capA(ph, tl, 0.1)} />
      {x < W - 60 ? <Label p={ph.b} x={ZONE.x1 - 420} y={300} w={400} align="right" a={smooth(ramp(tl, 0.3, 0.3))} /> : null}
    </>
  );
};

const PhaseH: React.FC<{ ph: Phase; tl: number; fps: number }> = ({ ph, tl, fps }) => {
  const y = H * 0.5 * enter(tl, 0, fps, 0, 0.6);
  const r = ph.ruler;
  const yr = r ? Math.round(r[0] + (r[1] - r[0]) * camEase(ramp(tl, 0.1, 1.1))) : 0;
  const RW = 110;
  return (
    <>
      {ph.b ? <Photo src={ph.b.src} focus={ph.b.focus} /> : null}
      {ph.a ? <div style={{ position: 'absolute', inset: 0, clipPath: `inset(0 0 ${(H - y).toFixed(1)}px 0)` }}><Photo src={ph.a.src} focus={ph.a.focus} /></div> : null}
      {topScrim}
      <Divider y={y} />
      {r ? (
        <>
          <div style={{ position: 'absolute', left: W - RW, top: 0, width: RW, height: H, background: `rgba(${WALL_RGB},0.88)`, backdropFilter: 'blur(8px)',
            boxShadow: '-1px 0 0 rgba(0,0,0,0.12), -12px 0 30px rgba(40,30,20,0.18)' }}>
            <svg width={RW} height={H} style={{ position: 'absolute', left: 0, top: 0 }}>
              {Array.from({ length: 121 }, (_, k) => {
                const year = Math.floor(yr / 5) * 5 + (k - 60) * 5;
                const yy = H / 2 + (year - yr) * 9;
                const L = year % 50 === 0 ? 64 : year % 10 === 0 ? 38 : 16;
                return yy < 0 || yy > H ? null : <line key={k} x1={RW - L} x2={RW} y1={yy} y2={yy} stroke={INK} strokeOpacity={0.8} strokeWidth={year % 50 === 0 ? 3 : 1.6} />;
              })}
              <line x1={0} x2={RW} y1={H / 2} y2={H / 2} stroke={ACC} strokeWidth={4} />
            </svg>
          </div>
          {/* счётчик года — плашка акцентом у разделителя, левее кнопок TikTok */}
          <div data-plate="18" style={{ position: 'absolute', left: ZONE.btnX - 300, top: Math.max(ZONE.y0, Math.min(ZONE.y1 - 150, y - 75)), width: 300, height: 150,
            background: ACC, boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 12px 26px rgba(40,30,20,0.28)', opacity: smooth(ramp(tl, 0.05, 0.2)) }}>
            <FitBlock text={String(yr)} x={18} y={14} w={264} family={SERIF} size={112} weight={600} color={LIGHT_INK} maxLines={1} plate={false} />
          </div>
        </>
      ) : null}
      <Label p={ph.a} x={ZONE.x0 + 20} y={300} w={460} size={92} a={capA(ph, tl, 0.15)} />
      <Label p={ph.b} x={ZONE.x0 + 20} y={Math.max(ZONE.y0, y + 30)} w={400} size={92} a={smooth(ramp(tl, 0.35, 0.3))} />
    </>
  );
};

// приём 7: рамка выделения редактора — пунктир рисуется за 0,3 с, 8 квадратных маркеров встают пружиной 1,08 → 1;
// Г-выноска от середины правой (или левой) стороны рамки к подписи, точки на обоих концах; подпись — на светлой карточке «Галереи»
const MarkView: React.FC<{ m: Mark; tl: number; fps: number }> = ({ m, tl, fps }) => {
  const k = tl - m.at;
  if (k < 0) return null;
  const [x0, y0, x1, y1] = m.box;
  const draw = smooth(ramp(k, 0, 0.3));
  const hs = enter(k, 0.12, fps, 0, 0.5);
  const lx = m.lx ?? ZONE.x0 + 20, ly = m.ly ?? Math.min(ZONE.y1 - 120, y1 + 120);
  const right = lx > (x0 + x1) / 2;
  const px = right ? x1 : x0, py = (y0 + y1) / 2;
  const cx = right ? Math.max(px + 40, lx - 30) : Math.min(px - 40, lx + 30);   // колено выноски
  const line = smooth(ramp(k, 0.35, 0.35));
  const path = `M ${px} ${py} L ${cx} ${py} L ${cx} ${ly + 40}`;
  const len = Math.abs(cx - px) + Math.abs(ly + 40 - py);
  const card = smooth(ramp(k, 0.62, 0.25));
  const handles: [number, number][] = [[x0, y0], [(x0 + x1) / 2, y0], [x1, y0], [x1, (y0 + y1) / 2], [x1, y1], [(x0 + x1) / 2, y1], [x0, y1], [x0, (y0 + y1) / 2]];
  const sh = 'drop-shadow(0 1px 2px rgba(0,0,0,0.55)) drop-shadow(0 6px 14px rgba(0,0,0,0.35))';
  return (
    <>
      <svg data-noaudit="" width={W} height={H} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', filter: sh }}>
        <g opacity={draw} transform={`translate(${(x0 + x1) / 2} ${(y0 + y1) / 2}) scale(${(1.08 - 0.08 * draw).toFixed(4)}) translate(${-(x0 + x1) / 2} ${-(y0 + y1) / 2})`}>
          <rect x={x0} y={y0} width={x1 - x0} height={y1 - y0} fill="none" stroke={LIGHT_INK} strokeWidth={3} strokeDasharray="14 10" strokeDashoffset={-k * 30} />
        </g>
        {hs > 0 ? handles.map(([hx, hy], i) => {
          const s = 18 * (1.08 - 0.08 * hs);
          return <rect key={i} x={hx - s / 2} y={hy - s / 2} width={s} height={s} fill={LIGHT_INK} stroke={ACC} strokeWidth={3} opacity={hs} />;
        }) : null}
        {line > 0 ? (
          <>
            <circle cx={px} cy={py} r={8} fill={ACC} stroke={LIGHT_INK} strokeWidth={3} />
            <path d={path} fill="none" stroke={LIGHT_INK} strokeWidth={4} strokeDasharray={`${(len * line).toFixed(1)} ${len + 10}`} />
            {line > 0.98 ? <circle cx={cx} cy={ly + 40} r={8} fill={ACC} stroke={LIGHT_INK} strokeWidth={3} /> : null}
          </>
        ) : null}
      </svg>
      {m.label && card > 0 ? (
        <div style={{ opacity: card, transform: `translateY(${((1 - card) * 10).toFixed(1)}px)` }}>
          <div style={{ position: 'absolute', left: right ? cx - 30 : lx - 20, top: ly + 80, width: 520, height: 104, background: '#FBFAF7',
            boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 14px 30px rgba(40,30,20,0.3)' }}>
            <div style={{ position: 'absolute', left: 24, top: 86, width: 56, height: 4, background: ACC }} />
          </div>
          <FitBlock text={m.label} x={(right ? cx - 30 : lx - 20) + 24} y={ly + 92} w={472} family={SERIF} size={58} weight={600} color={INK} maxLines={1} align="left" plate={false} />
        </div>
      ) : null}
    </>
  );
};

const PhaseOne: React.FC<{ ph: Phase; tl: number; T: number }> = ({ ph, tl, T }) => {
  const [z0, z1] = ph.zoom || [1, 1.05];
  const k = camEase(ramp(tl, 0, Math.max(0.6, (T - ph.at) * 0.6)));   // доходит за 60 % фазы и стоит (С9 по духу)
  const z = z0 + (z1 - z0) * k;
  const f = ph.a?.focus || [0.5, 0.5];
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, transformOrigin: `${(f[0] * 100).toFixed(1)}% ${(f[1] * 100).toFixed(1)}%`, transform: `scale(${z.toFixed(4)})` }}>
        {ph.a ? <Photo src={ph.a.src} focus={ph.a.focus} /> : null}
      </div>
      {topScrim}
      <Label p={ph.a} x={ZONE.x0 + 20} y={300} w={460} size={92} a={capA(ph, tl, 0.1)} />
    </>
  );
};

const PhaseBands: React.FC<{ ph: Phase; tl: number; fps: number }> = ({ ph, tl, fps }) => {
  const bands = (ph.bands || []).slice(0, 4);
  const n = Math.max(1, bands.length), bh = H / n;
  const slice = ph.slice ?? Math.round(H * 0.31);
  return (
    <>
      {bands.map((b, i) => {
        const u = enter(tl, i * 0.28, fps, 0, 0.5);
        if (u <= 0) return null;
        const dx = (1 - u) * W * (i % 2 ? -1 : 1);
        const top = i * bh;
        const ly = Math.max(ZONE.y0 + 10, Math.min(ZONE.y1 - 150, top + 24));
        return (
          <div key={i} style={{ position: 'absolute', left: 0, top: 0, width: W, height: H, transform: `translateX(${dx.toFixed(1)}px)` }}>
            <div style={{ position: 'absolute', left: 0, top, width: W, height: bh, overflow: 'hidden', boxShadow: '0 -1px 0 rgba(0,0,0,0.2), 0 -14px 30px rgba(40,30,20,0.28)' }}>
              <div style={{ position: 'absolute', left: 0, top: -Math.max(0, Math.min(H - bh, slice)), width: W, height: H }}><Photo src={b.src} focus={b.focus} /></div>
              <AbsoluteFill style={{ background: 'linear-gradient(90deg, rgba(20,16,12,0.42), rgba(20,16,12,0) 55%)' }} />
            </div>
            <div style={{ position: 'absolute', left: 0, top, width: W, height: 6, background: ACC }} />
            <Label p={b} x={ZONE.x0 + 20} y={ly} w={420} size={84} a={smooth(ramp(tl, i * 0.28 + 0.2, 0.25))} />
          </div>
        );
      })}
    </>
  );
};

export const Split: React.FC<SPProps> = (P) => {
  useLayoutFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const phases: Phase[] = (P.phases || []).slice().sort((a: Phase, b: Phase) => a.at - b.at);
  const ph = [...phases].reverse().find((p) => t >= p.at) || phases[0];
  if (!ph) return <AbsoluteFill style={{ background: `rgb(${WALL_RGB})` }} />;
  const tl = t - ph.at;
  return (
    <AbsoluteFill style={{ background: '#1d1814', overflow: 'hidden' }}>
      {ph.kind === 'v' ? <PhaseV ph={ph} tl={tl} fps={fps} /> : ph.kind === 'h' ? <PhaseH ph={ph} tl={tl} fps={fps} />
        : ph.kind === 'one' ? <PhaseOne ph={ph} tl={tl} T={(P.durationInFrames || 600) / fps} /> : <PhaseBands ph={ph} tl={tl} fps={fps} />}
      {ph.mark ? <MarkView m={{ ...ph.mark, at: ph.mark.at - ph.at }} tl={tl} fps={fps} /> : null}
      {ph.kind !== 'bands' ? <SubBand band={P.subBand} /> : null}
    </AbsoluteFill>
  );
};
