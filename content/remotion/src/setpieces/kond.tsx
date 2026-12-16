// Номера ролика r28 «Мечеть в Конде» (сцена content/scenes/g-kond.json; форма рассказа «через один предмет» — окно в арке).
// v2 (12.12, отзыв Нарека «графика как в старом Paint»): ничего не нарисовано кодом. Всё видимое в отпечатке — рисунки Gemini
// в стиле музея (карандаш + тушь + лёгкая акварель): work/kond-art/ → слои в public/kond/ (готовит work/kond-art/prep.py, карта — kond-layers.json).
// Код только двигает и смешивает: наезд камеры, свет окна — тот же рисунок через маску (тёмный слой → светлый), огни — куски того же
// ночного рисунка по одному, листы проекта (вырезаны из рисунка листов) ложатся на стол со старым фото.
// Вид — C «Галерея» (kit/looks/look-C): светлая стена, свет сверху, отпечаток в паспарту с многослойной мягкой тенью — та же геометрия,
// что у фото-планов build_v2 (GAL_CARD 110,170,860,960, паспарту 26), подпись — музейная этикетка под отпечатком (y 1160–1272), субтитры kit — ниже (y 1290).
// v3 (A13, 12.12, пилот закона студии docs/STUDIO.md): порядок рассказа «три жизни одного здания». Окно со светом — теперь ФИНАЛ
// (этикетка «Տուն» → «Չկա, բայց կա · chka.am», final_words в реестре); листы проекта — короткий план без окна; огни Конда — по одному на всю фразу,
// камера к арке медленно и со стопом (С9 по духу: ≤ 8 %/с, стоп ≥ 0,6 с). Крючок теперь — рисунок куполов в фото-плане build_v2 (не номер).
// v4 (A17, 12.12, Duet B: «Одно окно — 339 лет», идея №9 из A14): окно в арке стоит в ОДНОЙ точке экрана весь ролик (match-cut эпох).
// props.anchor = [x, y, w] — центр окна в кадре 1080×1920 и ширина окна на экране (px); точку окна на рисунке задаёт focus слоя, ширину — winW (px рисунка).
// Новый номер KondNight (ночь 1915, рисунок Г4: свет в окне + счёт семей); KondSheets: контур окна на листе (contourAt) → свет (windowAt) → «Տուն» (homeAt).
// Раскладки A16 (kinetic / split / table, content/remotion/src/layouts/) ставит «C»: стена и отпечаток здесь — как в v3, пока раскладок нет в ветке.
import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, rnd, clamp01, ease, lerp } from './common';
import { FitBlock } from '../kit/fit';
import { SERIF, SANS, LOOK, ACCENT } from '../kit/core';
import LAYERS from './kond-layers.json';

type Box = { src: string; x: number; y: number; w: number; h: number };
type Win = { w: number; h: number; base: string; lit: string; focus: [number, number]; winW?: number };
type Art = { w: number; h: number; base: string; lit?: string; focus: [number, number]; winW?: number; lights?: Box[]; arch?: [number, number]; archLight?: number;
  sheets?: (Box & { rot: number })[]; window?: Win; contour?: Box };
const L = LAYERS as unknown as { a: Art; b: Art; c: Art; d?: Art };

// ---------- стена и отпечаток (как build_v2.gallery_wall) ----------
const CARD = { x: 110, y: 170, w: 860, h: 960, mat: 26 };
const IW = CARD.w - 2 * CARD.mat, IH = CARD.h - 2 * CARD.mat;
const SHADOW = '0px 1px 2px rgba(40,30,20,0.28), 0px 12px 22px rgba(40,30,20,0.20), 0px 54px 90px rgba(40,30,20,0.26)';

const Wall: React.FC = () => (
  <AbsoluteFill style={{ background: 'rgb(239,236,230)' }}>
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse 80% 55% at 50% -5%, rgba(255,255,255,0.55), rgba(255,255,255,0) 70%)' }} />
    <AbsoluteFill style={{ background: 'radial-gradient(ellipse 120% 90% at 50% 40%, rgba(0,0,0,0) 55%, rgba(40,30,20,0.22) 100%)' }} />
  </AbsoluteFill>
);

// камера внутри паспарту: cover + зум z к точке (u, v) рисунка; дети — в пикселях рисунка
const cam = (a: { w: number; h: number }, z: number, u: number, v: number) => {
  const s = Math.max(IW / a.w, IH / a.h) * z;
  const pw = a.w * s, ph = a.h * s;
  let x = IW / 2 - u * pw, y = IH / 2 - v * ph;
  x = Math.min(0, Math.max(IW - pw, x)); y = Math.min(0, Math.max(IH - ph, y));
  return { s, x, y };
};

// v4 якорь: точка (u, v) рисунка — в точке экрана anchor[0..1], её ширина winW px рисунка = anchor[2] px экрана; зум z — вокруг якоря
// (окно не сдвигается). Без anchor или winW — обычная камера cam(). Отпечаток рисунок всегда покрывает: при нехватке — сдвиг к краю (поправить рисунок).
const camA = (a: { w: number; h: number }, z: number, u: number, v: number, anchor?: number[], winW?: number) => {
  if (!anchor || anchor.length < 3 || !winW) return cam(a, z, u, v);
  const s = Math.max(Number(anchor[2]) / winW, IW / a.w, IH / a.h) * z;
  const px = Number(anchor[0]) - CARD.x - CARD.mat, py = Number(anchor[1]) - CARD.y - CARD.mat;
  let x = px - u * a.w * s, y = py - v * a.h * s;
  x = Math.min(0, Math.max(IW - a.w * s, x)); y = Math.min(0, Math.max(IH - a.h * s, y));
  return { s, x, y };
};

const Print: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ position: 'absolute', left: CARD.x, top: CARD.y, width: CARD.w, height: CARD.h, background: '#FBFAF7', boxShadow: SHADOW }}>
    <div style={{ position: 'absolute', left: CARD.mat, top: CARD.mat, width: IW, height: IH, overflow: 'hidden', background: '#e9e4da' }}>{children}</div>
    <div style={{ position: 'absolute', left: CARD.mat - 1, top: CARD.mat - 1, width: IW + 2, height: IH + 2, boxShadow: 'inset 0 0 0 1px rgb(200,196,188)', pointerEvents: 'none' }} />
    <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 0 1px rgba(0,0,0,0.10)', pointerEvents: 'none' }} />
  </div>
);

// слой рисунка в координатах камеры
const Layer: React.FC<{ a: { w: number; h: number }; g: { s: number; x: number; y: number }; children: React.ReactNode }> = ({ a, g, children }) => (
  <div style={{ position: 'absolute', left: 0, top: 0, width: a.w, height: a.h, transformOrigin: '0 0', transform: `translate(${g.x}px, ${g.y}px) scale(${g.s})` }}>{children}</div>
);
const full: React.CSSProperties = { position: 'absolute', left: 0, top: 0, width: '100%', height: '100%', maxWidth: 'none' };

// музейная этикетка под отпечатком: белая карточка, засечный заголовок тушью, волосяная линия с акцентной чертой; вторая строка — рубленым
const Label: React.FC<{ title: string; sub?: string; a: number; subA?: number; w?: number; titleSize?: number }> = ({ title, sub, a, subA = 1, w = 560, titleSize = 54 }) => {
  const x = CARD.x, y = CARD.y + CARD.h + 30, h = 112;
  return (
    <div style={{ opacity: a, transform: `translateY(${(1 - a) * 8}px)` }}>
      <div style={{ position: 'absolute', left: x, top: y, width: w, height: h, background: '#fff', boxShadow: '0 4px 16px rgba(40,30,20,0.18), 0 1px 2px rgba(40,30,20,0.2)' }}>
        <div style={{ position: 'absolute', left: 28, right: 28, top: 94, height: 1, background: 'rgb(222,219,213)' }} />
        <div style={{ position: 'absolute', left: 28, top: 93, width: 60, height: 3, background: LOOK.accent }} />
      </div>
      <FitBlock text={title} x={x + 28} y={y + 12} w={sub ? w * 0.52 - 28 : w - 56} family={SERIF} size={titleSize} weight={600} color={LOOK.white} maxLines={1} align="left" lineHeight={1.1} />
      {sub ? <FitBlock text={sub} x={x + w * 0.52} y={y + 26} w={w * 0.48 - 28} family={SANS} size={34} weight={500} color={ACCENT} maxLines={1} align="right" style={{ opacity: subA }} /> : null}
    </div>
  );
};

// ---------- финал: «Տուն» → «Չկա, բայց կա»: отпечаток рисунка — окно в арке; в окне загорается тёплый свет (маска того же рисунка), камера подходит и стоит ----------
export const KondLight: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const lightAt = Number(P.lightAt ?? 0.25), homeAt = Number(P.homeAt ?? 2.4), finalAt = Number(P.finalAt ?? 5.3);
  const A = L.a;
  // свет включается не сразу: короткое неровное «включение», потом ровный
  const flick = t > lightAt && t < lightAt + 0.4 ? (rnd(Math.floor(t * 20)) > 0.5 ? 0.55 : 1) : 1;
  const on = ease((t - lightAt) / 0.8) * flick;
  const z = 1.0 + 0.06 * ease(t / Math.max(0.5, finalAt));      // к девизу камера доходит и стоит (стоп на главной фразе)
  const g = cam(A, z, A.focus[0], A.focus[1]);
  const home = lerp(t, homeAt, homeAt + 0.5, 0, 1) * lerp(t, finalAt - 0.25, finalAt + 0.1, 1, 0);
  const fin = lerp(t, finalAt, finalAt + 0.5, 0, 1);
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Wall />
      <Print>
        <Layer a={A} g={g}>
          <Img src={staticFile(A.base)} style={full} />
          <Img src={staticFile(A.lit!)} style={{ ...full, opacity: on }} />
        </Layer>
      </Print>
      {home > 0 && <Label title="Տուն" a={home} w={560} titleSize={60} />}
      {fin > 0 && <Label title="Չկա, բայց կա" sub="chka.am" a={fin} subA={lerp(t, finalAt + 0.4, finalAt + 0.8, 0, 1)} w={720} titleSize={56} />}
    </AbsoluteFill>
  );
};

// ---------- 2. «1915 · 17 ընտանիք»: ночной Конд сверху; в окнах по одному загораются огни (куски того же рисунка); на «տուն» камера идёт к арке мечети ----------
export const Kond17: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const lightsFrom = Number(P.lightsFrom ?? 0.3), lightsStep = Number(P.lightsStep ?? 0.11), homeAt = Number(P.homeAt ?? 2.6);
  const B = L.b;
  const lights = B.lights || [];
  const lit = lights.filter((_, i) => t >= lightsFrom + i * lightsStep).length;
  const count = Math.min(17, Math.max(1, Math.round(17 * lit / Math.max(1, lights.length))));
  const go = ease((t - homeAt) / Math.max(0.5, Math.min(1.25, T - homeAt - 0.6)));   // к арке за ≤ 1,25 с, потом стоп ≥ 0,6 с на арке
  const z = 1.0 + 0.04 * ease(t / homeAt) + 0.09 * go;            // v3: +9 % за ~1,2 с (было +32 % — «наплыв»)
  const [ua, va] = B.arch || [0.5, 0.5];
  const u = B.focus[0] + (ua - B.focus[0]) * go, v = B.focus[1] + (va - B.focus[1]) * go;
  const g = cam(B, z, u, v);
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Wall />
      <Print>
        <Layer a={B} g={g}>
          <Img src={staticFile(B.base)} style={full} />
          {lights.map((b, i) => {
            const t0 = lightsFrom + i * lightsStep;
            let a = ease((t - t0) / 0.3);
            if (i === B.archLight) a = Math.max(a, 0) * (1 + 0.25 * ease((t - homeAt) / 0.8));   // окно в арке теплеет на «տուն»
            if (a <= 0) return null;
            return <Img key={i} src={staticFile(b.src)} style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, maxWidth: 'none', opacity: Math.min(1, a) }} />;
          })}
        </Layer>
      </Print>
      <Label title="1915" sub={`${count} ընտանիք`} a={lerp(t, 0.15, 0.55, 0, 1)} subA={lerp(t, lightsFrom, lightsFrom + 0.3, 0, 1)} w={600} />
    </AbsoluteFill>
  );
};

// ---------- 3. «Վերակառուցում»: на стол со старым фото Конда по одному ложатся листы проекта (вырезаны из рисунка); на «Իսկ պատուհանը դեռ կա» — снова окно со светом ----------
export const KondSheets: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  // v3: окно и финал — по желанию (props windowAt/finalAt); без них план — только листы на столе (короткий план A13)
  const sheetsAt = Number(P.sheetsAt ?? 0.5), sheetStep = Number(P.sheetStep ?? 0.4);
  const windowAt = P.windowAt == null ? Infinity : Number(P.windowAt), finalAt = P.finalAt == null ? Infinity : Number(P.finalAt);
  const C = L.c;
  const W2 = C.window!;
  const anchor = Array.isArray(P.anchor) ? (P.anchor as number[]) : undefined;
  const contourAt = P.contourAt == null ? Infinity : Number(P.contourAt), homeAt = P.homeAt == null ? Infinity : Number(P.homeAt);
  const K = C.contour;                                            // v4: контур окна на верхнем листе (линия карандаша, png того же размера, что окно)
  const z = 1.06 - 0.06 * ease(t / Math.max(0.5, Math.min(windowAt, T)));
  const g = anchor && K ? camA(C, z, (K.x + K.w / 2) / C.w, (K.y + K.h / 2) / C.h, anchor, K.w) : cam(C, z, C.focus[0], C.focus[1]);
  const draw = Number.isFinite(contourAt) ? clamp01((t - contourAt) / 0.9) : 0;   // контур «рисуется» слева направо за 0,9 с
  const win = ease((t - windowAt) / 0.9);                         // смена отпечатка: стол с листами → окно (растворение)
  const zw = 1.0 + 0.06 * ease((t - windowAt) / Math.max(0.5, T - windowAt));
  const gw = camA(W2, zw, W2.focus[0], W2.focus[1], anchor, W2.winW);
  const lab1 = lerp(t, sheetsAt + 0.1, sheetsAt + 0.5, 0, 1) * (Number.isFinite(windowAt) ? lerp(t, windowAt - 0.1, windowAt + 0.2, 1, 0) : 1);
  const labH = Number.isFinite(homeAt) ? lerp(t, homeAt, homeAt + 0.5, 0, 1) : 0;
  const lab2 = Number.isFinite(finalAt) ? lerp(t, finalAt, finalAt + 0.5, 0, 1) : 0;   // interpolate не берёт Infinity
  if (!ok) return <AbsoluteFill style={{ background: LOOK.nightBase }} />;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Wall />
      <Print>
        <Layer a={C} g={g}>
          <Img src={staticFile(C.base)} style={full} />
          {(C.sheets || []).map((s, i) => {
            const k = ease((t - sheetsAt - i * sheetStep) / 0.75);
            if (k <= 0) return null;
            const lift = 1 - k;                                     // лист опускается сверху-сбоку и ложится; тень сжимается
            const dx = (i % 2 ? 1 : -1) * 60 * lift, dy = -140 * lift;
            const sc = 1 + 0.08 * lift;
            return (
              <Img key={i} src={staticFile(s.src)} style={{ position: 'absolute', left: s.x, top: s.y, width: s.w, height: s.h, maxWidth: 'none',
                opacity: clamp01(k * 2.5), transformOrigin: '50% 50%', transform: `translate(${dx}px, ${dy}px) rotate(${s.rot * (0.5 + 0.5 * k) + 3 * lift}deg) scale(${sc})`,
                filter: `drop-shadow(0px ${3 + 22 * lift}px ${4 + 26 * lift}px rgba(40,30,20,${0.38 - 0.12 * lift}))` }} />
            );
          })}
          {K && draw > 0 && (
            <Img src={staticFile(K.src)} style={{ position: 'absolute', left: K.x, top: K.y, width: K.w, height: K.h, maxWidth: 'none',
              clipPath: `inset(0 ${(1 - draw) * 100}% 0 0)` }} />
          )}
        </Layer>
        {Number.isFinite(windowAt) && win > 0 && (
          <div style={{ position: 'absolute', inset: 0, opacity: win }}>
            <Layer a={W2} g={gw}>
              <Img src={staticFile(W2.lit)} style={full} />
            </Layer>
          </div>
        )}
      </Print>
      {lab1 > 0 && <Label title="Վերակառուցում" a={lab1} w={560} titleSize={50} />}
      {labH > 0 && <Label title="Տուն" a={labH} w={560} titleSize={60} />}
      {lab2 > 0 && <Label title="Դեռ կա" sub="chka.am" a={lab2} subA={lerp(t, finalAt + 0.4, finalAt + 0.8, 0, 1)} w={560} titleSize={60} />}
    </AbsoluteFill>
  );
};

// ---------- v4 (15.12, сборка «C»): номера на весь кадр — без отпечатка в паспарту и пустой стены (запрет «рамка сверху + пустота снизу», STUDIO §10).
// Рисунок 756×1344 = 9:16 — ложится в кадр целиком; камера — медленный подход к окну и стоп. Текст — по приёмам эталонов Нарека
// (report/refs/narek-README.md): крупная цифра рубленым + слово засечным курсивом (3 гарнитуры), проявление из размытия.
const LIGHT = '#F7F3EA', AMBER = '#D9A46A';
const camAround = (a: { w: number; h: number }, z: number, u: number, v: number) => {
  // точка (u, v) стоит на месте при зуме: там, где она была при z = 1
  const s1 = Math.max(1080 / a.w, 1920 / a.h);
  const px = u * a.w * s1, py = v * a.h * s1;                 // экранная точка окна при z = 1 (рисунок 9:16 — без сдвига)
  const s = s1 * z;
  return { s, x: px - u * a.w * s, y: py - v * a.h * s };
};
const reveal = (t: number, at: number, d = 0.3) => clamp01((t - at) / d);
const Rev: React.FC<{ k: number; children: React.ReactNode; dy?: number }> = ({ k, children, dy = 12 }) => {
  const e = ease(k);
  return <div style={{ opacity: e, filter: e < 1 ? `blur(${((1 - e) * 7).toFixed(2)}px)` : undefined, transform: `translateY(${((1 - e) * dy).toFixed(1)}px)` }}>{children}</div>;
};

// «1915»: рисунок Г4 — окно в арке ночью; на «լույս» в окне неровно загорается свет (тёмный слой → светлый, маска того же рисунка);
// «1915» и счёт семей «1 → 17 ընտանիք» крупно в ночном небе; камера подходит к окну +5 % и стоит
export const KondNight: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const labelAt = Number(P.labelAt ?? 0.1), lightAt = Number(P.lightAt ?? 0.3);
  const countFrom = Number(P.countFrom ?? 2), countDur = Number(P.countDur ?? 1.4);
  const D = L.d;
  if (!ok || !D) return <AbsoluteFill style={{ background: '#16130F' }} />;
  const flick = t > lightAt && t < lightAt + 0.35 ? (rnd(Math.floor(t * 18)) > 0.5 ? 0.5 : 1) : 1;
  const on = ease((t - lightAt) / 0.7) * flick;
  const z = 1.0 + 0.05 * ease(t / Math.max(1, T * 0.6));
  const g = camAround(D, z, D.focus[0], D.focus[1]);
  const n = t < countFrom ? 0 : Math.max(1, Math.min(17, Math.round(1 + 16 * ease((t - countFrom) / countDur))));
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#16130F' }}>
      <Layer a={D} g={g}>
        <Img src={staticFile(D.base)} style={full} />
        {D.lit ? <Img src={staticFile(D.lit)} style={{ ...full, opacity: on }} /> : null}
      </Layer>
      <AbsoluteFill style={{ background: 'linear-gradient(rgba(12,10,8,0.62), rgba(12,10,8,0.2) 34%, rgba(12,10,8,0) 48%, rgba(12,10,8,0) 62%, rgba(12,10,8,0.55) 100%)' }} />
      {/* v5 (16.12): «1915 / 17 / ընտանիք» — одна подпись-счётчик (data-text-group): аудит не сравнивает её строки между собой */}
      <div data-text-group="night-count">
      <Rev k={reveal(t, labelAt)}>
        <FitBlock text="1915" x={110} y={286} w={420} family={SERIF} size={120} weight={600} color={LIGHT} maxLines={1} align="left" />
      </Rev>
      {n > 0 && (
        <Rev k={reveal(t, countFrom, 0.25)}>
          <FitBlock text={String(n)} x={110} y={420} w={330} family={SANS} size={220} weight={900} color={AMBER} maxLines={1} align="left" lineHeight={1.0} />
          <FitBlock text="ընտանիք" x={110} y={650} w={460} family={SERIF} size={72} weight={500} color={LIGHT} maxLines={1} align="left" style={{ fontStyle: 'italic' }} />
        </Rev>
      )}
      </div>
    </AbsoluteFill>
  );
};

// «Տուն» (финал истории, перед девизом): рисунок окна в арке днём — то же окно в той же точке кадра, что ночью 1915 (рисунок Г4 сделан по нему:
// match-cut ночь → день); камера медленно подходит; на «տուն» в окне загорается тёплый свет (маска того же рисунка), на карточке «Галереи» — «Տուն»
export const KondHome: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const T = P.durationInFrames / fps;
  const homeAt = Number(P.homeAt ?? 3.2), wallsAt = Number(P.wallsAt ?? 0.4);
  const A = L.a;
  if (!ok) return <AbsoluteFill style={{ background: 'rgb(239,236,230)' }} />;
  const flick = t > homeAt && t < homeAt + 0.3 ? (rnd(Math.floor(t * 20)) > 0.5 ? 0.6 : 1) : 1;
  const on = ease((t - homeAt + 0.1) / 0.8) * flick;
  const z = 1.0 + 0.06 * ease(t / Math.max(1, homeAt + 0.3));    // доходит к «տուն» и стоит
  const g = camAround(A, z, A.focus[0], A.focus[1]);
  const card = ease(reveal(t, homeAt, 0.35));
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: 'rgb(239,236,230)' }}>
      <Layer a={A} g={g}>
        <Img src={staticFile(A.base)} style={full} />
        {A.lit ? <Img src={staticFile(A.lit)} style={{ ...full, opacity: on }} /> : null}
      </Layer>
      <AbsoluteFill style={{ background: 'linear-gradient(rgba(20,16,12,0.42), rgba(20,16,12,0) 30%, rgba(20,16,12,0) 60%, rgba(239,236,230,0.0) 70%)' }} />
      <Rev k={reveal(t, wallsAt)}>
        <FitBlock text="այս պատերը" x={110} y={300} w={560} family={SANS} size={64} weight={500} color={LIGHT} maxLines={1} align="left"
          style={{ textShadow: '0 2px 16px rgba(0,0,0,0.5), 0 1px 3px rgba(0,0,0,0.55)' }} />
      </Rev>
      {card > 0 && (
        <div style={{ opacity: card, transform: `translateY(${((1 - card) * 10).toFixed(1)}px)` }}>
          <div style={{ position: 'absolute', left: 110, top: 424, width: 470, height: 196, background: '#FBFAF7',
            boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 12px 22px rgba(40,30,20,0.22), 0 40px 70px rgba(40,30,20,0.26)' }}>
            <div style={{ position: 'absolute', left: 30, top: 172, width: 64, height: 4, background: LOOK.accent }} />
          </div>
          {/* v5: карточка ниже на 32 px — v4 налезала на «այս պատերը» (7 px, план 9) */}
          <FitBlock text="Տուն" x={140} y={430} w={410} family={SERIF} size={150} weight={600} color={LOOK.white} maxLines={1} align="left" lineHeight={1.05} />
        </div>
      )}
    </AbsoluteFill>
  );
};
