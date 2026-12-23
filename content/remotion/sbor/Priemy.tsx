// Приёмы 24.12 (README «Приёмы»): шесть видов плана-сцены на всё окно смысла. Код только двигает, режет и смешивает настоящие снимки
// и съёмки (слои, поле контура, линии самого снимка — их готовит tools/priemy.py); кодом рисуются только линии, схема и текст.
// У каждой сцены свой вход и выход: соседние сцены стыкуются друг с другом без возврата к карте.
import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Easing, Img, OffthreadVideo, Sequence, continueRender, delayRender, staticFile } from 'remotion';

type Pt = [number, number];
type Rect = { x: number; y: number; w: number; h: number };
type W = { w: string; s: number; e?: number; key?: boolean };
export type StageItem = {
  id: string; kind: 'depth' | 'swap' | 'desk' | 'sketch' | 'grow' | 'quiet'; start: number; end: number; stage: Rect;
  inn: { t0: number; d: number; under?: boolean }; out: { t0: number; d: number } | null; caption?: string;
  files: any; pr: any; focus?: Pt; items?: { at: Pt; w: number; rot?: number; type?: string }[]; desk?: [number, number];
  label?: string; growStats?: { all: number; dated: number };
};

const C = { ink: '#1d1714', accent: '#c8412b', gold: '#f2c46d', cream: '#f8f1e3', paper: '#efe5d1' };
const SHADOW = '0 1px 1px rgba(40,25,10,.22), 0 7px 8px rgba(40,25,10,.18), 0 26px 30px rgba(40,25,10,.22), 0 60px 70px rgba(40,25,10,.28)';
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const seg = (t: number, a: number, d: number) => (d <= 0 ? (t >= a ? 1 : 0) : clamp((t - a) / d));
const land = Easing.bezier(0.2, 0.7, 0.15, 1);
const inOut = Easing.bezier(0.65, 0, 0.35, 1);
const smoother = (x: number) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
const MAT = 14;

// ---------- пиксели: снимок + поле времени (16 бит в R/G) → маска по времени, на холсте, кадр в кадр ----------
const cache = new Map<string, Promise<ImageData>>();
function loadData(file: string): Promise<ImageData> {
  if (!cache.has(file)) cache.set(file, new Promise((res, rej) => {
    const im = new Image(); im.crossOrigin = 'anonymous';
    im.onload = () => { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
      const x = c.getContext('2d')!; x.drawImage(im, 0, 0); res(x.getImageData(0, 0, c.width, c.height)); };
    im.onerror = () => rej(new Error('нет ' + file)); im.src = staticFile(file);
  }));
  return cache.get(file)!;
}
function useData(files: string[]) {
  const [d, setD] = useState<ImageData[] | null>(null);
  const [h] = useState(() => delayRender('priem ' + files.join(',')));
  useEffect(() => { Promise.all(files.map(loadData)).then((x) => { setD(x); continueRender(h); }); }, []);   // eslint-disable-line
  return d;
}
/** Точка видна, когда p прошло её время f (мягкий край soft); line — полоса цвета по самому фронту (граница идёт по полю). */
const FieldReveal: React.FC<{ base: ImageData; field: ImageData; p: number; soft: number; line?: { rgb: [number, number, number]; w: number; a: number }; style?: React.CSSProperties }> = ({ base, field, p, soft, line, style }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const cv = ref.current!, x = cv.getContext('2d')!;
    const out = x.createImageData(base.width, base.height), o = out.data, b = base.data, fd = field.data;
    for (let i = 0; i < o.length; i += 4) {
      const f = (fd[i] * 256 + fd[i + 1]) / 65535;
      let a = clamp((p - f) / soft);
      let r = b[i], g = b[i + 1], bl = b[i + 2];
      if (line && line.a > 0) {
        const k = clamp(1 - Math.abs(f - p + line.w * 0.5) / line.w) * line.a;
        if (k > 0) { r = lerp(r, line.rgb[0], k); g = lerp(g, line.rgb[1], k); bl = lerp(bl, line.rgb[2], k); a = Math.max(a, k); }
      }
      o[i] = r; o[i + 1] = g; o[i + 2] = bl; o[i + 3] = b[i + 3] * a;
    }
    x.putImageData(out, 0, 0);
  });
  return <canvas ref={ref} width={base.width} height={base.height} style={{ position: 'absolute', left: 0, top: 0, width: '100%', height: '100%', ...style }} />;
};

/** Рамка сцены: паспарту и мягкие тени слоями, всё окно смысла. */
const Frame: React.FC<{ r: Rect; style?: React.CSSProperties; inner?: React.CSSProperties; children: React.ReactNode }> = ({ r, style, inner, children }) => (
  <div style={{ position: 'absolute', left: r.x - MAT, top: r.y - MAT, width: r.w + 2 * MAT, height: r.h + 2 * MAT, background: C.cream, borderRadius: 8, boxShadow: SHADOW, ...style }}>
    <div style={{ position: 'absolute', left: MAT, top: MAT, width: r.w, height: r.h, overflow: 'hidden', borderRadius: 3, ...inner }}>{children}</div>
  </div>
);
const Grain: React.FC<{ o?: number }> = ({ o = 0.22 }) => (
  <div style={{ position: 'absolute', inset: 0, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: o, pointerEvents: 'none' }} />
);

// ---------- 1. снимок с глубиной: окно открывается из точки, камера идёт внутрь, выход — насквозь ----------
const Depth: React.FC<{ q: StageItem; t: number }> = ({ q, t }) => {
  const r = q.stage, f = q.files, foc = q.focus ?? [0.5, 0.6];
  const kin = q.inn.d && !q.inn.under ? land(seg(t, q.inn.t0, q.inn.d + 0.15)) : 1;
  const g = land(seg(t, q.pr.go.t0, q.pr.go.d));
  const o = q.out ? inOut(seg(t, q.out.t0, q.out.d + 0.1)) : 0;
  // вход: круг из точки фокуса; слои садятся по очереди (дальний — сразу, средний и ближний — с задержкой снизу)
  const R = Math.hypot(r.w, r.h) * kin;
  const lay = (dl: number) => (q.inn.d ? land(seg(t, q.inn.t0 + dl, q.inn.d + 0.2)) : 1);
  const L = (file: string, s: number, ty: number, op = 1) => (
    <Img src={staticFile(file)} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', transformOrigin: '50% 100%', opacity: op,
      transform: `translateY(${ty.toFixed(2)}px) scale(${s.toFixed(5)})` }} />
  );
  return (
    <Frame r={r} style={{ opacity: 1 - smoother(seg(o, 0.55, 0.45)) }} inner={{ clipPath: kin < 1 ? `circle(${R.toFixed(1)}px at ${foc[0] * r.w}px ${foc[1] * r.h}px)` : undefined }}>
      {L(f.far, (1 + 0.02 * g) * (1 + 0.1 * o), 0)}
      {L(f.mid, (1 + 0.055 * g) * (1 + 0.3 * o), (1 - lay(0.05)) * 30)}
      {/* передний план — один слой целиком (ближнее здание, земля, машины): слой near режет предметы пополам — двоятся (24.12), не берём */}
      {L(f.mid2, (1 + 0.11 * g) * (1 + 1.0 * o), (1 - lay(0.12)) * 80, 1 - smoother(seg(o, 0.25, 0.6)))}
      <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.16)' }} />
    </Frame>
  );
};

// ---------- 2. было — стало: новый снимок проступает от предмета, граница идёт формой его контура ----------
const Swap: React.FC<{ q: StageItem; t: number }> = ({ q, t }) => {
  const r = q.stage, f = q.files;
  const d = useData([f.b, f.field]);
  const kin = q.inn.d && !q.inn.under ? land(seg(t, q.inn.t0, q.inn.d)) : 1;
  const o = q.out ? land(seg(t, q.out.t0, q.out.d)) : 0;
  const s = q.pr.swap, p = inOut(seg(t, s.t0, s.d)) * 1.02;
  const tx = (1 - kin) * 980 - o * 980;   // вход и выход — сдвиг с инерцией (снимок едет целиком, как лист)
  return (
    <Frame r={r} style={{ transform: `translateX(${tx.toFixed(2)}px) rotate(${((1 - kin) * 2.5 - o * 2.5).toFixed(3)}deg)` }}>
      <Img src={staticFile(f.a)} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }} />
      {d && p > 0 ? <FieldReveal base={d[0]} field={d[1]} p={p} soft={0.025} line={{ rgb: [242, 196, 109], w: 0.012, a: 1 - smoother(seg(p, 0.85, 0.17)) }} /> : null}
      <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(40,25,10,.18), inset 0 0 24px rgba(40,25,10,.16)' }} />
    </Frame>
  );
};

// ---------- 3. стол архива: настоящие отпечатки и газета ложатся по одной, «рука» камеры переходит к вещи на её слове ----------
const Desk: React.FC<{ q: StageItem; t: number }> = ({ q, t }) => {
  const r = q.stage, items = q.items!, files = q.files.items as { file: string; ar: number }[], [DW, DH] = q.desk ?? [1200, 1500];
  const box = (k: number) => { const it = items[k], w = it.w, h = w / files[k].ar; return { cx: it.at[0], cy: it.at[1], w, h }; };
  // камера: весь стол → вещь (на её слове) → следующая; выход — внутрь последней вещи, пока она не закроет окно
  const fitAll = { cx: DW / 2, cy: DH / 2, s: Math.min(r.w / DW, r.h / DH) * 1.0 };
  const view = (k: number, fill = 0.86) => { const b = box(k); return { cx: b.cx, cy: b.cy, s: Math.min((r.w * fill) / b.w, (r.h * fill) / b.h) }; };
  let cam = fitAll;
  for (const L of q.pr.look as { k: number; t0: number; d: number }[]) {
    const k = inOut(seg(t, L.t0, L.d)); if (k <= 0) break;
    const to = view(L.k); cam = { cx: lerp(cam.cx, to.cx, k), cy: lerp(cam.cy, to.cy, k), s: cam.s * Math.pow(to.s / cam.s, k) };
  }
  let fade = 1;
  if (q.out) {
    const k = inOut(seg(t, q.out.t0, q.out.d)), last = (q.pr.look.at(-1)?.k ?? items.length - 1), to = view(last, 1.25);
    cam = { cx: lerp(cam.cx, to.cx, k), cy: lerp(cam.cy, to.cy, k), s: cam.s * Math.pow(to.s / cam.s, k) };
    fade = 1 - smoother(seg(t, q.out.t0 + q.out.d * 0.55, q.out.d * 0.5));
  }
  const kin = q.inn.d && !q.inn.under ? smoother(seg(t, q.inn.t0, 0.3)) : 1;
  return (
    <Frame r={r} style={{ opacity: kin * fade, background: '#e7d9bf' }} inner={{ background: '#e4d5b9' }}>
      <div style={{ position: 'absolute', left: 0, top: 0, width: DW, height: DH, transformOrigin: '0 0',
        transform: `translate(${(r.w / 2 - cam.cx * cam.s).toFixed(2)}px, ${(r.h / 2 - cam.cy * cam.s).toFixed(2)}px) scale(${cam.s.toFixed(5)})` }}>
        <div style={{ position: 'absolute', inset: -400, backgroundImage: `url(${staticFile('grain.png')})`, backgroundSize: '540px 960px', mixBlendMode: 'multiply', opacity: 0.55 }} />
        {items.map((it, k) => {
          const b = box(k), t0 = q.pr.land[k], u = seg(t, t0, 0.42), k1 = land(u);
          if (u <= 0) return null;
          // падает: чуть крупнее и выше, тень большая и мягкая → коснулась: тень короткая и плотная; бумага встала и стоит
          const lift = 1 - k1, rot = (it.rot ?? 0) + lift * 5;
          const print = it.type !== 'paper';
          return (
            <div key={k} style={{ position: 'absolute', left: b.cx - b.w / 2, top: b.cy - b.h / 2, width: b.w, height: b.h,
              transform: `translateY(${(-60 * lift).toFixed(2)}px) rotate(${rot.toFixed(3)}deg) scale(${(1 + 0.1 * lift).toFixed(4)})`, opacity: clamp(u * 6),
              boxShadow: `0 ${lerp(2, 30, lift).toFixed(1)}px ${lerp(3, 46, lift).toFixed(1)}px rgba(40,25,10,${lerp(0.42, 0.22, lift).toFixed(3)}), 0 ${lerp(8, 60, lift).toFixed(1)}px ${lerp(18, 80, lift).toFixed(1)}px rgba(40,25,10,.2)`,
              background: print ? '#f6f0e2' : undefined, padding: print ? 14 : 0, boxSizing: 'border-box' }}>
              <Img src={staticFile(files[k].file)} style={{ width: '100%', height: '100%', display: 'block', objectFit: 'cover' }} />
            </div>
          );
        })}
      </div>
      <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 40px rgba(60,40,20,.25)' }} />
    </Frame>
  );
};

// ---------- 4. рисунок из линий: карандаш прочерчивает контур снимка, потом линия становится фотографией ----------
const Sketch: React.FC<{ q: StageItem; t: number }> = ({ q, t }) => {
  const r = q.stage, f = q.files;
  const d = useData([f.lines, f.tline, f.photo, f.tfill]);
  const kin = q.inn.d && !q.inn.under ? land(seg(t, q.inn.t0, q.inn.d)) : 1;
  const pd = seg(t, q.pr.draw.t0, q.pr.draw.d) * 1.02;
  let pf = inOut(seg(t, q.pr.fill.t0, q.pr.fill.d)) * 1.08;
  let fade = 1;
  if (q.out) { const k = seg(t, q.out.t0, q.out.d); pf *= 1 - inOut(k); fade = 1 - smoother(seg(k, 0.45, 0.55)); }   // выход — снимок уходит обратно в линии
  const lineOp = lerp(1, 0.18, smoother(seg(pf, 0.5, 0.55)));
  return (
    <Frame r={r} style={{ transform: `translateY(${((1 - kin) * 1000).toFixed(2)}px)`, opacity: fade }} inner={{ background: '#f4ecdc' }}>
      <Grain o={0.35} />
      {d && pf > 0 ? <FieldReveal base={d[2]} field={d[3]} p={pf} soft={0.07} /> : null}
      {d && pd > 0 ? <FieldReveal base={d[0]} field={d[1]} p={pd} soft={0.006} style={{ opacity: lineOp, mixBlendMode: 'multiply' }} /> : null}
    </Frame>
  );
};

// ---------- 5. город растёт: дома квартала по годам OSM вокруг места, которое стоит (схема; года нет — дом бледный) ----------
const Grow: React.FC<{ q: StageItem; t: number; data: any }> = ({ q, t, data }) => {
  const r = q.stage, c = q.pr.count, kin = q.inn.d && !q.inn.under ? smoother(seg(t, q.inn.t0, 0.35)) : 1;
  if (!data) return null;
  const year = Math.round(lerp(c.from, c.to, inOut(seg(t, c.t0, c.d))));
  const counting = t >= c.t0;
  const A = data.buildings[data.anchor], R = Math.hypot(r.w, r.h) / 2;
  const ac = A.p.reduce((s: Pt, p: Pt) => [s[0] + p[0] / A.p.length, s[1] + p[1] / A.p.length], [0, 0]);
  let s = 1, fade = 1;
  if (q.out) { const k = inOut(seg(t, q.out.t0, q.out.d)); s = lerp(1, 3.2, k); fade = 1 - smoother(seg(k, 0.5, 0.5)); }   // выход — к месту, которое стоит
  const pts = (p: Pt[]) => p.map((v) => `${v[0].toFixed(1)},${v[1].toFixed(1)}`).join(' ');
  return (
    <Frame r={r} style={{ opacity: kin * fade }} inner={{ background: '#f1e8d6' }}>
      <svg width={r.w} height={r.h} style={{ position: 'absolute', inset: 0, transformOrigin: `${ac[0]}px ${ac[1]}px`, transform: `scale(${s.toFixed(4)})` }}>
        {data.buildings.map((b: any, i: number) => {
          if (i === data.anchor) return null;
          const a = q.inn.d ? smoother(seg(t, q.inn.t0 + 0.1 + (b.d / (data.r_m * 1.4)) * 0.55, 0.25)) : 1;
          const on = counting && b.y && year >= b.y, k = on ? land(seg(t, c.t0 + ((b.y - c.from) / (c.to - c.from)) * c.d, 0.35)) : 0;
          return <polygon key={i} points={pts(b.p)} fill={k > 0 ? `rgb(${Math.round(lerp(214, 52, k))},${Math.round(lerp(203, 44, k))},${Math.round(lerp(184, 38, k))})` : '#d6cbb8'}
            opacity={a * (b.y ? 1 : 0.8)} />;
        })}
        <polygon points={pts(A.p)} fill={C.accent} stroke="#7a2215" strokeWidth={1.5} />
        <circle cx={ac[0]} cy={ac[1]} r={26} fill="none" stroke={C.accent} strokeWidth={4} opacity={0.9} />
      </svg>
      <Grain o={0.3} />
      <div style={{ position: 'absolute', left: 0, right: 0, top: r.h - 150, display: 'flex', justifyContent: 'center', opacity: smoother(seg(t, c.t0 - 0.3, 0.3)) }}>
        <div style={{ background: '#1d1714', color: '#fbf5e9', borderRadius: 18, padding: '6px 26px 10px', fontFamily: 'SSerif', fontWeight: 700, fontSize: 64, boxShadow: SHADOW, fontVariantNumeric: 'tabular-nums' }}>{year}</div>
      </div>
      <div style={{ position: 'absolute', left: 18, top: 16, fontFamily: 'SArmMed', fontSize: 26, color: '#6b5a48' }}>սխեմա · © OpenStreetMap</div>
    </Frame>
  );
};

// ---------- 6. тишина: почти пустой лист, слова крупно, одно главное; живой предмет — настоящая съёмка в маленьком окне ----------
const Quiet: React.FC<{ q: StageItem; t: number; fps: number }> = ({ q, t, fps }) => {
  const r = q.stage, kin = q.inn.d && !q.inn.under ? smoother(seg(t, q.inn.t0, q.inn.d + 0.1)) : 1;
  const op = q.pr.open, k = land(seg(t, op.t0, op.d));
  const o = q.out ? inOut(seg(t, q.out.t0, q.out.d)) : 0;
  const vw = 260, vh = 330, vx = (r.w - vw) / 2, vy = r.h - vh - 70;
  const Rr = Math.hypot(vw, vh) / 2 * k * (1 - o);
  const words = q.pr.words as W[];
  const from = Math.round(op.t0 * fps);
  return (
    <Frame r={r} style={{ opacity: kin * (1 - smoother(seg(o, 0.5, 0.5))) }} inner={{ background: '#f4ecdc' }}>
      <Grain o={0.3} />
      <div style={{ position: 'absolute', left: 0, right: 0, top: 70, display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'baseline', gap: '0 22px', padding: '0 40px' }}>
        {words.map((w, i) => {
          if (w.key) return null;
          const a = land(seg(t, w.s - 0.05, 0.35));
          return <span key={i} style={{ fontFamily: 'SArmBlack', fontSize: 60, color: C.ink,
            opacity: a, transform: `translateY(${((1 - a) * 14).toFixed(2)}px)`, display: 'inline-block', lineHeight: 1.25 }}>{w.w}</span>;
        })}
      </div>
      {/* главное слово — одно, крупно, своей строкой: золото, пока звучит, потом тёмное и стоит */}
      {words.filter((w) => w.key).map((w, i) => {
        const a = land(seg(t, w.s - 0.05, 0.45)), gold = clamp(seg(t, w.s - 0.04, 0.15) - seg(t, (w.e ?? w.s + 0.6) + 0.5, 0.4));
        return <div key={i} style={{ position: 'absolute', left: 0, right: 0, top: 250, textAlign: 'center', fontFamily: 'SArmBlack', fontSize: 190, lineHeight: 1,
          color: `rgb(${lerp(29, 200, gold)},${lerp(23, 65, gold)},${lerp(20, 43, gold)})`, opacity: a, transform: `scale(${lerp(0.92, 1, a).toFixed(4)})` }}>{w.w}</div>;
      })}
      <div style={{ position: 'absolute', left: vx, top: vy, width: vw, height: vh, borderRadius: 14, overflow: 'hidden', boxShadow: k > 0 ? SHADOW : undefined,
        clipPath: `circle(${Rr.toFixed(1)}px at 50% 50%)`, background: '#1b1410' }}>
        <Sequence from={from} layout="none"><OffthreadVideo src={staticFile(q.files.live)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} /></Sequence>
      </div>
    </Frame>
  );
};

/** Название приёма мелко внизу окна (только демо). */
const Caption: React.FC<{ text: string; t: number; q: StageItem }> = ({ text, t, q }) => {
  const a = smoother(seg(t, q.start + 0.2, 0.3)) * (1 - smoother(seg(t, q.end - 0.25, 0.25)));
  return (
    <div style={{ position: 'absolute', left: 120, width: 760, top: 1196, display: 'flex', justifyContent: 'center', opacity: a }}>
      <div style={{ background: 'rgba(29,23,20,.88)', color: '#f4ead6', borderRadius: 12, padding: '5px 16px 7px', fontFamily: 'Helvetica, Arial, sans-serif', fontSize: 24, letterSpacing: 0.3 }}>{text}</div>
    </div>
  );
};

const growCache = new Map<string, any>();
export const Stages: React.FC<{ plans: any[]; t: number; fps: number }> = ({ plans, t, fps }) => {
  const st = plans.filter((q) => q.stage && q.inn) as StageItem[];
  const growFiles = st.filter((q) => q.kind === 'grow').map((q) => q.files.grow as string);
  const [grow, setGrow] = useState<Record<string, any> | null>(growFiles.length ? null : {});
  const [h] = useState(() => (growFiles.length ? delayRender('grow') : null));
  useEffect(() => {
    if (!growFiles.length) return;
    Promise.all(growFiles.map((f) => (growCache.get(f) ?? fetch(staticFile(f)).then((r) => r.json())).then((j: any) => { growCache.set(f, j); return [f, j]; })))
      .then((x) => { setGrow(Object.fromEntries(x)); continueRender(h!); });
  }, []);   // eslint-disable-line
  return (
    <>
      {st.map((q) => {
        const vis = t >= q.inn.t0 - 0.001 && (!q.out || t < q.out.t0 + q.out.d + 0.02);
        if (!vis) return null;
        const C2 = { depth: Depth, swap: Swap, desk: Desk, sketch: Sketch, quiet: Quiet } as any;
        const body = q.kind === 'grow' ? <Grow q={q} t={t} data={grow?.[q.files.grow]} /> : React.createElement(C2[q.kind], { q, t, fps });
        // уходящая сцена — сверху (её выход открывает следующую), входящая — под ней
        const leaving = q.out && t >= q.out.t0;
        return <div key={q.id} style={{ position: 'absolute', inset: 0, zIndex: leaving ? 2 : 1 }}>{body}{q.caption ? <Caption text={q.caption} t={t} q={q} /> : null}</div>;
      })}
    </>
  );
};
export const stageK = (plans: any[], t: number) => Math.max(0, ...plans.filter((q) => q.stage && q.inn).map((q) => (t >= q.inn.t0 && (!q.out || t < q.out.t0 + q.out.d) ? 1 : 0)));
