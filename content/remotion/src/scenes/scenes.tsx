// Монтажёр, шаг 2 (Duet A, 19.12): грамматика — 4 типа сцен с рисованием + общий финал.
// Каждая сцена — чистая функция (время t в секундах от начала сцены, параметры из board.json) → слой SVG 1080×1920.
// Никаких параметров «под ролик» в коде: всё, что отличает один ролик от другого, лежит в board.json.
//   map       — КАРТА (факт «где»): улицы чертятся (главные первыми), точка встаёт, обводится от руки, подпись пишется.
//   timeline  — ЛИНИЯ ВРЕМЕНИ (факт «когда / сколько лет»): линия чертится, годы встают по очереди, отрезок заливается маркером,
//               счётчик лет крутится и встаёт, событие-конец зачёркивается от руки.
//   photo     — ФОТО ЦЕЛИКОМ + ОБВОДКА ДЕТАЛИ: фото без обрезки предмета, камера медленно к детали (не дальше, чем предмет
//               остаётся в окне — safeZoom), деталь обводится овалом от руки, стрелка, подпись пишется, автор фото внизу.
//   document  — ДОКУМЕНТ С МАРКЕРОМ: бумажная полоса с рваным краем въезжает, нужные слова выделяются маркером, остальное гаснет.
//   final     — «Չկա, բայց կա» + chka.am (общий для всех роликов).
import React from 'react';
import { evFor, planCuts } from './timing.mjs';
import { boardMotion, motionTransform } from './motion3.mjs';
import { SCENES3, exitD, entryD } from './scenes3';
import { inkCarry, inkWidth, carryK } from '../transitions/ink.mjs';
import { FxLayers, FxSpec, SNAP_DUR, snapState, Ghost, SelectFx, OrthoFx } from './fx';
import {
  TOK, W, H, SAFE, prog, lerp, easeOut, easeInOut, twos, drawn, drawnSeq, roughEllipse, roughArrow, roughLine, roughMarker,
  roughPoly, textW, writeK, projector, polyD, Stroke, clamp01, tk, ToneCtx, TONES,
} from './draw';

export type Img = (src: string) => string;   // путь из board.json → адрес картинки (staticFile в Remotion, file:// в листе)
export type Ev = (name: string, fallback?: number) => number;
export type SceneProps<P> = { t: number; dur: number; p: P; img: Img; seed?: number; ev?: Ev };

// первое событие каждой сцены — не позже 0,3 с от начала (гейт G5 в board_check.mjs читает эти числа)
export { FIRST_EVENT } from './grammar.mjs';

const Ink: React.FC<{ s: Stroke; color?: string; w?: number; op?: number }> = ({ s, color = tk().ink, w = TOK.hand, op = 1 }) =>
  s.offset >= s.len - 0.5 ? null : (
    <path d={s.d} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round"
      strokeDasharray={s.dash} strokeDashoffset={s.offset} opacity={op} />
  );

/** Текст, который пишется слева направо (маска растёт на двойках). anchor: start | middle. */
const Written: React.FC<{ text: string; x: number; y: number; size: number; k: number; font?: string; weight?: number; color?: string; anchor?: 'start' | 'middle'; id: string; op?: number }> =
  ({ text, x, y, size, k, font = TOK.sans, weight = 900, color = tk().ink, anchor = 'start', id, op = 1 }) => {
    if (k <= 0) return null;
    const w = textW(text, size) * 1.12 + 20;
    const x0 = anchor === 'middle' ? x - w / 2 : x - 10;
    return (
      <g opacity={op}>
        <clipPath id={id}><rect x={x0} y={y - size * 1.15} width={w * k} height={size * 1.6} /></clipPath>
        <text x={x} y={y} fontFamily={font} fontWeight={weight} fontSize={size} fill={color} textAnchor={anchor} clipPath={`url(#${id})`}>{text}</text>
      </g>
    );
  };

const Paper: React.FC = () => <rect x={0} y={0} width={W} height={H} fill={tk().paper} />;

// ====================================================== map ======================================================
export type Street = { name?: string; kind?: 'major' | 'minor'; pts: number[][] };
export type MapP = {
  bbox: number[]; streets: Street[]; target: { lon: number; lat: number; label: string };
  source: 'osm' | 'placeholder'; credit?: string; streetLabel?: { name: string; text: string }; zoom?: number;
};
export const MapScene: React.FC<SceneProps<MapP>> = ({ t, dur, p, seed = 3, ev = evFor('map') }) => {
  const box = [90, 330, 990, 1330];
  const pr = projector(p.bbox, box);
  const [tx, ty] = pr(p.target.lon, p.target.lat);
  const major = p.streets.filter((s) => s.kind !== 'minor'), minor = p.streets.filter((s) => s.kind === 'minor');
  // камера: плавный наезд к точке (×1 → ×zoom за всю сцену)
  const z = lerp(1, p.zoom ?? 1.22, easeInOut(prog(t, 0, dur)));
  const tr = `translate(${tx} ${ty}) scale(${z}) translate(${-tx} ${-ty})`;
  const tt = twos(t);
  const t0 = ev('streets', 0);
  const kMaj = easeOut(prog(tt, t0, 1.0)), kMin = easeOut(prog(tt, t0 + 0.35, 1.0));
  const dot = easeOut(prog(t, ev('dot', 1.15), 0.3));
  const ring = drawnSeq(roughEllipse([tx - 26, ty - 26, tx + 26, ty + 26], 30, { seed, roughness: 1.4 }), prog(tt, ev('ring', 1.4), 0.6));
  const lab = writeK(t, ev('label', 1.5), 0.6);
  const lx = Math.min(tx + 70, SAFE.btnX1 - textW(p.target.label, 72) - 10);
  const ly = ty - 150 < SAFE.y0 + 80 ? ty + 200 : ty - 150;
  const sl = p.streetLabel && p.streets.find((s) => s.name === p.streetLabel!.name);
  let slPos: number[] | null = null, slAng = 0;
  if (sl) {
    const a = pr(sl.pts[0][0], sl.pts[0][1]), b = pr(sl.pts[sl.pts.length - 1][0], sl.pts[sl.pts.length - 1][1]);
    slPos = [lerp(a[0], b[0], 0.28), lerp(a[1], b[1], 0.28)];   // подпись улицы — не у точки, а на четверти пути slAng = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    if (slAng > 90) slAng -= 180; if (slAng < -90) slAng += 180;
  }
  return (
    <g>
      <Paper />
      <g transform={tr}>
        {minor.map((s, i) => <Ink key={'n' + i} s={drawn(polyD(s.pts.map((q) => pr(q[0], q[1]))), clamp01(kMin * 1.25 - i * 0.03))} w={3} color={tk().ink2} />)}
        {major.map((s, i) => <Ink key={'m' + i} s={drawn(polyD(s.pts.map((q) => pr(q[0], q[1]))), clamp01(kMaj * 1.3 - i * 0.06))} w={7} />)}
        {sl && slPos && (
          <g transform={`translate(${slPos[0]} ${slPos[1]}) rotate(${slAng})`} opacity={prog(tt, t0 + 1.0, 0.25)}>
            <text x={0} y={-16} fontFamily={TOK.sans} fontWeight={700} fontSize={34} fill={tk().ink2} textAnchor="middle">{p.streetLabel!.text}</text>
          </g>
        )}
        <circle cx={tx} cy={ty} r={20 * dot} fill={tk().accent} />
        {ring.map((s, i) => <Ink key={'r' + i} s={s} color={tk().accent} w={5.5} />)}
      </g>
      <Written id="map-lab" text={p.target.label} x={lx} y={ly} size={72} k={lab} />
      {p.source === 'osm' && <text x={SAFE.x0} y={1500} fontFamily={TOK.sans} fontWeight={500} fontSize={26} fill={tk().ink2}>{p.credit ?? '© OpenStreetMap'}</text>}
    </g>
  );
};

// ==================================================== timeline ====================================================
export type TimelineP = {
  from: number; to: number; marks: { year: number; label?: string }[]; span?: number[];
  counter?: { from: number; to: number; suffix: string }; cross?: number; title?: string;
};
export const TimelineScene: React.FC<SceneProps<TimelineP>> = ({ t, p, seed = 5, ev = evFor('timeline') }) => {
  const x0 = 150, x1 = 930, y = 1010;
  const X = (yr: number) => lerp(x0, x1, (yr - p.from) / Math.max(1, p.to - p.from));
  const tt = twos(t);
  const line = drawnSeq(roughLine([x0 - 30, y], [x1 + 30, y], { seed, roughness: 0.9, strokeWidth: 6 }), easeOut(prog(tt, ev('axis', 0), 0.75)));
  const nM = p.marks.length;
  const mk = p.marks.map((m, i) => {
    const at = ev('marks' + (i + 1), 0.55 + i * (0.9 / Math.max(1, nM - 1)));
    return { ...m, x: X(m.year), k: prog(tt, at, 0.25), at };
  });
  const spanK = p.span ? easeOut(prog(tt, ev('span', 1.25), 0.9)) : 0;
  const sx0 = p.span ? X(p.span[0]) : 0, sx1 = p.span ? X(p.span[1]) : 0;
  const marker = p.span && spanK > 0.02 ? roughMarker([sx0, y - 30, lerp(sx0, sx1, spanK), y + 30], { seed: seed + 2 }) : [];
  // счётчик: крутится синхронно с маркером, встаёт с ударом (лёгкий подскок масштаба 0,12 с)
  const c = p.counter;
  const cK = c ? easeOut(prog(t, ev('counter', 1.25), 0.9)) : 0;
  const cv = c ? Math.round(lerp(c.from, c.to, cK)) : 0;
  const land = c ? prog(t, ev('land', 2.15), 0.14) : 0;
  const bump = 1 + 0.08 * Math.sin(Math.PI * land);
  const crossX = p.cross != null ? X(p.cross) : 0;
  const cross = p.cross != null ? drawnSeq([...roughLine([crossX - 46, y - 150], [crossX + 46, y - 40], { seed: seed + 4, strokeWidth: 8 }), ...roughLine([crossX + 46, y - 150], [crossX - 46, y - 40], { seed: seed + 5, strokeWidth: 8 })], prog(tt, ev('cross', 2.45), 0.45)) : [];
  return (
    <g>
      <Paper />
      {p.title && <Written id="tl-title" text={p.title} x={W / 2} y={560} size={64} k={writeK(t, 0.1, 0.5)} anchor="middle" weight={700} />}
      {marker.map((d, i) => <path key={'mk' + i} d={d} fill="none" stroke={tk().marker} strokeWidth={14} strokeLinecap="round" />)}
      {line.map((s, i) => <Ink key={'l' + i} s={s} w={6} />)}
      {mk.map((m, i) => m.k <= 0 ? null : (
        <g key={'m' + i} opacity={m.k} transform={`translate(0 ${(1 - easeOut(m.k)) * 18})`}>
          <line x1={m.x} y1={y - 22} x2={m.x} y2={y + 22} stroke={tk().ink} strokeWidth={6} strokeLinecap="round" />
          <text x={m.x} y={y - 64} fontFamily={TOK.sans} fontWeight={900} fontSize={60} fill={tk().ink} textAnchor="middle">{m.year}</text>
          {m.label && <text x={m.x} y={y + 92} fontFamily={TOK.sans} fontWeight={700} fontSize={40} fill={tk().ink2} textAnchor="middle">{m.label}</text>}
        </g>
      ))}
      {c && cK > 0 && (
        <g transform={`translate(${W / 2} 1330) scale(${bump})`}>
          <text x={0} y={0} fontFamily={TOK.sans} fontWeight={900} fontSize={190} fill={tk().accent} textAnchor="middle">{cv}</text>
          <text x={0} y={92} fontFamily={TOK.sans} fontWeight={700} fontSize={56} fill={tk().ink} textAnchor="middle">{c.suffix}</text>
        </g>
      )}
      {cross.map((s, i) => <Ink key={'x' + i} s={s} color={tk().accent} w={8} />)}
    </g>
  );
};

// ===================================================== photo ======================================================
export type PhotoP = {
  src: string; iw: number; ih: number;
  subject: number[];          // рамка главного предмета в px фото — виден целиком всё время (гейт G7)
  detail: number[];           // рамка детали в px фото — её обводим
  label: string; labelSide?: 'left' | 'right';
  credit: string; zoom?: number;
  mark?: 'ring' | 'select';   // A-РЕФ: select — пунктирная рамка с ручками + Г-выноска с подписью (эталон narek-1/2, приём 7)
};
import { PHOTO_WIN, photoGeom } from './grammar.mjs';
export { PHOTO_WIN, photoGeom };
export const PhotoScene: React.FC<SceneProps<PhotoP>> = ({ t, dur, p, img, seed = 9, ev = evFor('photo') }) => {
  const g = photoGeom(p);
  const z = lerp(1, g.zMax, easeInOut(prog(t, 0, dur)));
  const M = (x: number, y: number) => [g.c[0] + (x - g.c[0]) * z, g.c[1] + (y - g.c[1]) * z];
  const d0 = M(g.det[0], g.det[1]), d1 = M(g.det[2], g.det[3]);
  const tt = twos(t);
  const ring = drawnSeq(roughEllipse([d0[0], d0[1], d1[0], d1[1]], 26, { seed, roughness: 1.3, strokeWidth: 7 }), prog(tt, ev('ring', 0.6), 0.7));
  const tLab = ev('label', 1.5);
  const right = (p.labelSide ?? 'right') === 'right';
  const lsize = 76;
  const lw = textW(p.label, lsize);
  const lx = right ? Math.min(SAFE.btnX1 - lw, d1[0] + 70) : Math.max(SAFE.x0, d0[0] - 70 - lw);
  const ly = Math.max(SAFE.y0 + lsize, Math.min(d0[1] - 40, 760));
  const tail = right ? [lx - 14, ly - lsize * 0.35] : [lx + lw + 14, ly - lsize * 0.35];
  const head = right ? [d1[0] + 10, (d0[1] + d1[1]) / 2 - 20] : [d0[0] - 10, (d0[1] + d1[1]) / 2 - 20];
  const arrow = drawnSeq(roughArrow(tail, head, { seed: seed + 3, strokeWidth: 6 }), prog(tt, ev('arrow', 1.25), 0.4));
  const mat = 14;
  const pin = easeOut(prog(t, 0, 0.28));     // фото ложится: с кадра 0 видно целиком, оседает ×1,04 → ×1 за 0,28 с (первое событие)
  const vw = g.view;
  return (
    <g>
      <Paper />
      <g transform={`translate(540 870) scale(${1 + 0.04 * (1 - pin)}) translate(-540 -870)`}>
        <rect x={vw[0] - mat + 8} y={vw[1] - mat + 12} width={vw[2] - vw[0] + 2 * mat} height={vw[3] - vw[1] + 2 * mat} rx={18} fill={tk().shadow} />
        <rect x={vw[0] - mat} y={vw[1] - mat} width={vw[2] - vw[0] + 2 * mat} height={vw[3] - vw[1] + 2 * mat} rx={18} fill={tk().paper2} />
        <clipPath id="ph-clip"><rect x={vw[0]} y={vw[1]} width={vw[2] - vw[0]} height={vw[3] - vw[1]} rx={6} /></clipPath>
        <g clipPath="url(#ph-clip)">
          <g transform={`translate(${g.c[0]} ${g.c[1]}) scale(${z}) translate(${-g.c[0]} ${-g.c[1]})`}>
            <image href={img(p.src)} x={g.f.x} y={g.f.y} width={g.f.w} height={g.f.h} preserveAspectRatio="none" />
          </g>
        </g>
      </g>
      {p.mark === 'select' ? (() => {
        const bx = [d0[0] - 12, d0[1] - 12, d1[0] + 12, d1[1] + 12];
        const ls = 52, lw2 = textW(p.label, ls) * 1.12 + 20;
        const my = (bx[1] + bx[3]) / 2;
        const ty = Math.max(SAFE.y0 + ls, Math.min(bx[1] - 70, 760));
        const lim = ty > SAFE.btnY0 ? SAFE.btnX1 : SAFE.x1;
        const goRight = bx[2] + 70 + 22 + lw2 <= lim;
        const from = goRight ? [bx[2], my] : [bx[0], my];
        const to = goRight ? [bx[2] + 70, ty] : [Math.max(SAFE.x0 + lw2 + 22, bx[0] - 70), ty];
        return (
          <g>
            <SelectFx t={t} p={{ box: bx, at: 0.45 }} />
            <OrthoFx t={t} p={{ from, to, label: p.label, at: 0.8, pill: true, size: ls }} id="ph-or" />
          </g>
        );
      })() : (<>
      {ring.map((s, i) => <Ink key={'r' + i} s={s} color={tk().accent} w={7} />)}
      {arrow.map((s, i) => <Ink key={'a' + i} s={s} color={tk().accent} w={6} />)}
      <g>
        {writeK(t, tLab, 0.6) > 0 && <rect x={lx - 18} y={ly - lsize * 0.95} width={(lw + 36) * writeK(t, tLab, 0.6)} height={lsize * 1.28} rx={10} fill={tk().paper2} opacity={0.92} />}
        <Written id="ph-lab" text={p.label} x={lx} y={ly} size={lsize} k={writeK(t, tLab, 0.6)} />
      </g>
      </>)}
    </g>
  );
};

// ==================================================== document ====================================================
const DOC_K = 0.66;   // ширина знака жирного Serif Armenian (замер на листе 19.12)
export type DocP = { lines: { text: string; mark?: boolean; w?: number }[]; source: string; size?: number; heading?: string };
export const DocumentScene: React.FC<SceneProps<DocP>> = ({ t, p, seed = 11, ev = evFor('document') }) => {
  const x0 = 120, x1 = 960;
  // кегль: не больше заданного и такой, чтобы самая длинная строка легла на полосу (поля 60 слева, 50 справа)
  const size = Math.min(p.size ?? 64, Math.floor((x1 - x0 - 110) / Math.max(...p.lines.map((l) => textW(l.text, 1, DOC_K)))));
  const lh = size * 1.55;
  const y0 = 560, yEnd = y0 + (p.lines.length + (p.heading ? 1 : 0)) * lh + 90;
  // рваный край: ломаная с шумом по seed
  const torn = (yy: number, up: boolean) => {
    const pts: number[][] = [];
    for (let i = 0; i <= 24; i++) {
      const x = lerp(x0, x1, i / 24);
      const r = Math.sin((i + 1) * 12.9898 * (seed + (up ? 1 : 2))) * 43758.5453;
      pts.push([x, yy + ((r - Math.floor(r)) - 0.5) * 18]);
    }
    return pts;
  };
  const top = torn(y0 - 110, true), bot = torn(yEnd, false);
  const shape = `${polyD(top)} L${x1} ${bot[24][1]} ${polyD([...bot].reverse()).replace(/^M/, 'L')} Z`;
  const inK = easeOut(prog(t, ev('strip', 0), 0.45));       // полоса въезжает справа (первое событие)
  const dx = (1 - inK) * 1100;
  const fade = prog(t, 1.7, 0.4);
  let row = 0;
  const lineY = (i: number) => y0 + (i + (p.heading ? 1 : 0)) * lh;
  return (
    <g>
      <Paper />
      <g transform={`translate(${dx} 0) rotate(-1.2 540 ${(y0 + yEnd) / 2})`}>
        <path d={shape} fill={tk().shadow} transform="translate(8 12)" />
        <path d={shape} fill={tk().paper2} />
        {p.heading && <text x={x0 + 60} y={y0} fontFamily={TOK.sans} fontWeight={700} fontSize={size * 0.7} fill={tk().ink2}>{p.heading}</text>}
        {p.lines.map((ln, i) => {
          const y = lineY(i);
          if (!ln.mark) return null;
          const k = easeOut(prog(twos(t), ev('marker' + (row + 1), 0.75 + row * 0.35), 0.55)); row++;
          if (k < 0.02) return null;
          const w = ln.w ?? textW(ln.text, size, DOC_K);
          return roughMarker([x0 + 50, y - size * 0.82, x0 + 50 + (w + 24) * k, y + size * 0.22], { seed: seed + i }).map((d, j) =>
            <path key={`mk${i}-${j}`} d={d} fill="none" stroke={tk().marker} strokeWidth={14} strokeLinecap="round" />);
        })}
        {p.lines.map((ln, i) => (
          <text key={'t' + i} x={x0 + 60} y={lineY(i)} fontFamily={TOK.serif} fontWeight={ln.mark ? 800 : 600} fontSize={size}
            fill={tk().ink} opacity={ln.mark ? 1 : lerp(1, 0.35, fade)}>{ln.text}</text>
        ))}
        <text x={x0 + 60} y={yEnd - 34} fontFamily={TOK.sans} fontWeight={500} fontSize={26} fill={tk().ink2}>{p.source}</text>
      </g>
    </g>
  );
};

// ===================================================== final ======================================================
export type FinalP = { lead?: string; motto: string; site: string; stack?: boolean };
/** Финал. stack: true — «3 шрифта в одной стопке» (эталон narek-1, приём 3): подводка тонким Sans, девиз огромным
 *  Black акцентом (слова проявляются из размытия по одному, приём 6), адрес — Serif курсивом, наезжает на девиз снизу. */
export const FinalScene: React.FC<SceneProps<FinalP>> = ({ t, p, seed = 13, ev = evFor('final') }) => {
  const tM = ev('motto', 0.55), tU = ev('underline', 1.2), tL = ev('lead', 0);
  const tt = twos(t);
  const c = tk();
  if (p.stack) {
    const words = p.motto.split(/\s+/);
    // слово девиза i встаёт в ev('motto' + (i+1)) — storyboard ставит по слову голоса; по умолчанию через 0,2 с от motto − 0,2
    const wAt = (i: number) => ev('motto' + (i + 1), tM - 0.2 + 0.2 * i);
    const tUs = Math.max(tU, wAt(words.length - 1) + 0.2);
    const big = Math.min(150, Math.floor(780 / (textW(p.motto, 1) * 1.04)));   // A-СТ3.2: 780 — место под обводку последнего слова
    const gap = textW(' ', big);
    const ws = words.map((w) => textW(w, big));
    let x = W / 2 - (ws.reduce((a, b) => a + b, 0) + gap * (words.length - 1)) / 2;
    const y = 1000;
    const uw = Math.min(880, ws.reduce((a, b) => a + b, 0) + gap * (words.length - 1));
    const under = drawnSeq(roughLine([W / 2 - uw / 2, y + 40], [W / 2 + uw / 2, y + 30], { seed, strokeWidth: 7 }), prog(tt, tUs, 0.35));
    return (
      <g>
        <Paper />
        {p.lead && <Written id="fn-lead" text={p.lead} x={W / 2} y={y - big - 40} size={54} k={writeK(t, tL, 0.5)} anchor="middle" weight={500} color={c.ink2} />}
        {words.map((w, i) => {
          const a = easeOut(prog(t, wAt(i), 0.22));
          const x0 = x; x += ws[i] + gap;
          return a <= 0 ? null : (
            <Ghost key={i} r={(1 - a) * 10} op={a}>
              <text x={x0} y={y} fontFamily={TOK.sans} fontWeight={900} fontSize={big} fill={c.accent}>{w}</text>
            </Ghost>
          );
        })}
        {under.map((s, i) => <Ink key={'u' + i} s={s} color={c.ink} w={5} />)}
        {(() => {   // A-СТ3.2: фирменный жест — последнее слово девиза обводится от руки, адрес встаёт штампом с ударом
          const lw = ws[words.length - 1] * 1.22, lx0 = x - gap - ws[words.length - 1], lx1 = lx0 + lw;   // Black шире оценки textW
          const ring = drawnSeq(roughEllipse([lx0, y - big * 0.78, lx1, y + big * 0.12], 24, { seed: seed + 5, roughness: 1.4, strokeWidth: 8 }), prog(tt, ev('ring', tUs + 0.1), 0.42));
          const tS = ev('stamp', tUs + 0.4), k = easeOut(prog(t, tS, 0.26));
          const sc = 1.4 - 0.4 * k, sx = W / 2 + 120, sy = y + 120;
          return (
            <g>
              {ring.map((s, i) => <Ink key={'fr' + i} s={s} color={c.ink} w={8} />)}
              {k > 0 && <text x={sx} y={sy} fontFamily={TOK.serif} fontStyle="italic" fontWeight={500} fontSize={72} fill={c.ink} textAnchor="middle"
                opacity={Math.min(1, k * 2.5).toFixed(3)} transform={`translate(${sx} ${sy - 24}) rotate(${(-4 * (1 - k)).toFixed(2)}) scale(${sc.toFixed(4)}) translate(${-sx} ${-(sy - 24)})`}>{p.site}</text>}
            </g>
          );
        })()}
      </g>
    );
  }
  const uw = Math.min(860, textW(p.motto, 104) * 0.95);   // подчёркивание по ширине девиза
  const under = drawnSeq(roughLine([W / 2 - uw / 2, 1010], [W / 2 + uw / 2, 1000], { seed, strokeWidth: 7 }), prog(tt, tU, 0.4));
  return (
    <g>
      <Paper />
      {p.lead && <Written id="fn-lead" text={p.lead} x={W / 2} y={700} size={58} k={writeK(t, tL, 0.6)} anchor="middle" weight={700} />}
      <Written id="fn-motto" text={p.motto} x={W / 2} y={960} size={104} k={writeK(t, tM, 0.6)} anchor="middle" />
      {under.map((s, i) => <Ink key={'u' + i} s={s} color={tk().accent} w={7} />)}
      <text x={W / 2} y={1180} fontFamily={TOK.serif} fontWeight={700} fontSize={64} fill={tk().ink} textAnchor="middle" opacity={prog(t, tU + 0.3, 0.3)}>{p.site}</text>
    </g>
  );
};

export const SCENES: Record<string, React.FC<SceneProps<any>>> = {
  map: MapScene, timeline: TimelineScene, photo: PhotoScene, document: DocumentScene, final: FinalScene, ...SCENES3,
};

// ===================================================== доска ======================================================
export type BoardScene = { id: string; type: string; beats?: string[]; facts?: string[]; dur: number; p: any; fx?: FxSpec; at?: Record<string, number>; trans?: any };
export type Board = { name: string; fps: number; scenes: BoardScene[]; release?: boolean; credits?: string[]; voice?: any; story?: string };
export const boardFrames = (b: Board) => Math.round(b.scenes.reduce((a, s) => a + s.dur, 0) * b.fps);

// ================================================== субтитры (A-СТ4) ==================================================
// Целая фраза голоса на одной плашке (≤ 2 строки), смена только на границе фразы или смысловой паузы (запятая, «՝», «ու»).
// Плашка — бумага2 почти без прозрачности, тушь, кегль 50; окно x 110–840 (кнопки TikTok справа), низ y ≤ 1440.
export const SUBS = { size: 50, line: 1.28, x0: 110, x1: 840, yBottom: 1430, padX: 26, padY: 18, inDur: 0.12, outDur: 0.1, maxLines: 2, k: 0.62 };
// сцена ужимается над субтитрами: 0,84 от (540, 300) — всё, что сцена рисовала до y 1440, встаёт выше y ≈ 1257
export const FIT = { k: 0.84, c: [540, 300] };
const fitT = `translate(${FIT.c[0]} ${FIT.c[1]}) scale(${FIT.k}) translate(${-FIT.c[0]} ${-FIT.c[1]})`;
export const subLines = (text: string, size = SUBS.size) => {
  const maxW = SUBS.x1 - SUBS.x0 - 2 * SUBS.padX, words = text.split(/\s+/).filter(Boolean), lines: string[] = [];
  let cur = '';
  for (const w of words) { const nx = cur ? cur + ' ' + w : w; if (cur && textW(nx, size, SUBS.k) > maxW) { lines.push(cur); cur = w; } else cur = nx; }
  if (cur) lines.push(cur);
  return lines;
};
export const Subs: React.FC<{ b: Board; t: number }> = ({ b, t }) => {
  const s = (b as any).subs?.find((x: any) => t >= x.start && t < x.end);
  if (!s) return null;
  const lines = subLines(s.text), lh = SUBS.size * SUBS.line;
  const w = Math.max(...lines.map((l) => textW(l, SUBS.size, SUBS.k))) + 2 * SUBS.padX;
  const h = lines.length * lh + 2 * SUBS.padY;
  const cx = (SUBS.x0 + SUBS.x1) / 2, x0 = cx - w / 2, y0 = SUBS.yBottom - h;
  const kin = easeOut(prog(t, s.start, SUBS.inDur)), kout = s.end - t < SUBS.outDur ? (s.end - t) / SUBS.outDur : 1;
  const op = Math.min(kin, kout), dy = (1 - kin) * 18;
  return (
    <g id="subs" opacity={op.toFixed(3)} transform={`translate(0 ${dy.toFixed(2)})`}>
      <rect x={x0} y={y0} width={w} height={h} rx={18} fill={TONES.light.paper2} opacity={0.96} />
      {lines.map((l, i) => <text key={i} x={cx} y={y0 + SUBS.padY + (i + 0.78) * lh} fontFamily={TOK.sans} fontWeight={700} fontSize={SUBS.size} fill={TONES.light.ink} textAnchor="middle">{l}</text>)}
    </g>
  );
};

/** Одна сцена в своём тоне + слои-приёмы (fx.tsx). */
const SceneWithFx: React.FC<{ s: BoardScene; t: number; img: Img }> = ({ s, t, img }) => {
  const C = SCENES[s.type];
  return (
    <ToneCtx.Provider value={TONES[s.fx?.tone === 'dark' ? 'dark' : 'light']}>
      <C t={t} dur={s.dur} p={s.p} img={img} ev={evFor(s.type, s.at)} />
      <FxLayers t={t} fx={s.fx} type={s.type} sid={s.id} />
    </ToneCtx.Provider>
  );
};

/** Кадр доски: какая сцена и её местное время. Склейки — по парам «откуда → куда» (transitions/pairs.json B + pairs_a.json):
 *  cut — прямой рез (новая сцена входит своим событием ≤ 0,3 с, звук — J-cut); ink — последний штрих уходящей сцены
 *  перетекает в первую линию входящей (inkCarry, половина до склейки, половина после). У сцены с fx.snap — вход рывком 0,18 с. */
export const BoardFrame: React.FC<{ b: Board; frame: number; img: Img }> = ({ b, frame, img }) => {
  const t = frame / b.fps;
  let acc = 0, idx = 0;
  for (; idx < b.scenes.length - 1; idx++) { if (t < acc + b.scenes[idx].dur) break; acc += b.scenes[idx].dur; }
  const s = b.scenes[idx], lt = t - acc;
  const prev = idx > 0 ? b.scenes[idx - 1] : null;
  const snap = !!s.fx?.snap && prev && lt < SNAP_DUR;
  // A-СТ3.2: удар с кадра 0, дрейф, инерция на склейках (motion3.mjs); под сценой всегда бумага — без чёрного
  const mo = boardMotion(b, idx, lt);
  const raw = <SceneWithFx s={s} t={lt} img={img} />;
  const cur = (
    <g>
      <rect x={0} y={0} width={W} height={H} fill={TONES[s.fx?.tone === 'dark' ? 'dark' : 'light'].paper} />
      <g transform={motionTransform(mo)}>{(b as any).subs ? <g transform={fitT}>{raw}</g> : raw}</g>
    </g>
  );
  let body: React.ReactNode = cur;
  if (snap) {
    const st = snapState(lt);
    const tr = (dy: number) => `translate(540 ${960 + dy}) rotate(${st.rot.toFixed(2)}) scale(${st.scale.toFixed(4)}) translate(-540 -960)`;
    body = (
      <g>
        <rect x={0} y={0} width={W} height={H} fill={TONES[s.fx?.tone === 'dark' ? 'dark' : 'light'].paper} />
        <g transform={tr(0)}>{cur}</g>
      </g>
    );
  }
  // переход ink: штрих летит из линии выхода в линию входа
  let carry: React.ReactNode = null;
  const ink = planCuts(b).find((c) => c.kind === 'ink' && t >= c.at - c.dur / 2 && t <= c.at + c.dur / 2);
  if (ink) {
    const from = b.scenes[ink.idx - 1], to = b.scenes[ink.idx];
    const fd = exitD(from), td = entryD(to);
    if (fd && td) {
      const k = carryK(t, ink.at, ink.dur);   // A-СТ4: плавно, каждый кадр
      const tone = TONES[(k < 0.5 ? from : to).fx?.tone === 'dark' ? 'dark' : 'light'];
      if (k > 0 && k < 1) carry = <path d={inkCarry(fd, td, k)} fill="none" stroke={k < 0.5 ? tone.accent : tone.ink} strokeWidth={inkWidth(7, 6, k)} strokeLinecap="round" strokeLinejoin="round" />;
    }
  }
  return (
    <svg xmlns="http://www.w3.org/2000/svg" xmlnsXlink="http://www.w3.org/1999/xlink" width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
      {body}
      {carry && (b as any).subs ? <g transform={fitT}>{carry}</g> : carry}
      {/* A-СТ4 (Нарек 20.12, п. 4): субтитры — ВСЕГДА последний, самый верхний слой; после них в кадре ничего не рисуется */}
      <Subs b={b} t={t} />
    </svg>
  );
};
