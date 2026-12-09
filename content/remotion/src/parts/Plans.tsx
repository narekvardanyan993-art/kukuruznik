// Монтаж v3 (18.11): планы поверх шагов сюжета — docs/MOTION-V3.md §4 (азбука 18 приёмов), §7.
// Сценарий: "plans": [{ key, dur, … }] → plans.mjs (значения по умолчанию из §4, места, звуки, слои) → сюда.
// Код двигает, режет, маскирует; всё видимое внутри картинок — рисунки Gemini (и слои станка), архивное фото,
// запись сайта. Графика вокруг (уголки, полосы, круг акцента, подписи) — brand.tsx.
import React, { useContext, useMemo } from 'react';
import { Img, staticFile } from 'remotion';
import { IN, INOUT, IOS, OUT, clamp01, drop, lerp, sh } from './ease';
import { keyed } from './Card';
// @ts-ignore — геометрия шаблона одна на сборку и проверки (plans.mjs)
import { CHIP_FONT, COMMENT, FRAME_CHIP_FONT, MOTION_CHECK, frameChip, splitAt, splitChip, splitChipAt, stackAbove } from '../../plans.mjs';
import { FontCtx } from './Items';
import { AccentBar, AccentDisc, BRAND, CORNER_GAP, Corners, FRAME_R, Label, Particles, SANS, SERIF, TYPE, Underline, frameShadow, inkShadow, innerR } from './brand';

export type PImg = { path: string; w: number; h: number; kind?: 'image' | 'seq'; frames?: number; fps?: number; look?: { sepia?: number; gray?: number; dim?: number; blur?: number };
  under?: PImg; blend?: string };   // слой станка поверх подложки: снег (_snow — белое на чёрном) = {"file": …_snow, "under": …день, "blend": "screen"}
export type PWord = { s: string; big?: boolean; acc?: boolean; at: number; img?: boolean };
export type PlanP = {
  id: string; key: string; i: number; n: number; at: number; dur: number; vis: number;
  tin: { type: string; dur: number; cx?: number; cy?: number; dir?: string };
  tout: { type: string; dur: number; cx?: number; cy?: number; dir?: string };
  src?: PImg; src2?: PImg; srcs?: PImg[]; cut?: PImg; isrc?: PImg;
  cam?: (number | string)[][];        // [t, cx, cy, z, кривая?] — камера главной картинки (t от начала плана)
  box: number[];                      // где лежит главная картинка [x0, y0, x1, y1] (кадр целиком = «под обрез»)
  bleed: boolean;
  text?: { words: PWord[]; box: number[]; mode: string; size: number; big: number; color?: string; fault?: number };
  decor: { corners?: number[]; tiltCorners?: boolean; label?: string; label2?: string; particles?: boolean; num?: string };
  lane?: { word: string; y: number; size: number; speed: number; o: number; dir: number };
  accent: string;
  frame?: { mat: number; radius: number };   // паспарту и скругление рамки (plans.mjs, R16)
  motion_fault?: 'pan' | 'jerk' | 'fast';   // ТОЛЬКО для test_textaudit.mjs (пункт 4): движение портим после правила шаблона — проверка движения обязана покраснеть
  frame_fault?: 'mat' | 'radius' | 'gap' | 'corner';   // ТОЛЬКО для test_textaudit.mjs: рамку портим после раскладки — проверка рамок обязана покраснеть
  p: Record<string, any>;             // параметры приёма (§4)
  blur: number[][];                   // отрезки [от, до] (секунды плана), где включено размытие движения
};

const W = 1080, H = 1920;
const url = (im: PImg, t = 0) => {
  if (im.kind === 'seq') {
    const n = im.frames ?? 1, i = Math.max(0, Math.min(n - 1, Math.floor(t * (im.fps ?? 30) + 1e-6)));
    return staticFile(`${im.path}/${String(i).padStart(4, '0')}.jpg`);
  }
  return staticFile(im.path);
};
const lookOf = (lk?: PImg['look']) => {
  if (!lk) return undefined;
  const f: string[] = [];
  if (lk.sepia) f.push(`sepia(${lk.sepia}) contrast(1.06)`);
  if (lk.gray) f.push(`grayscale(${lk.gray})`);
  if (lk.dim) f.push(`brightness(${1 - lk.dim})`);
  if (lk.blur) f.push(`blur(${lk.blur}px)`);
  return f.length ? f.join(' ') : undefined;
};
const camAt = (keys: (number | string)[][] | undefined, t: number) => {
  if (!keys?.length) return { cx: 0.5, cy: 0.5, z: 1 };
  const K = keys.map(([kt, a, b, z, e]) => ({ t: +kt, a: +a, b: +b, z: +z, e: e as string | undefined }));
  const c = { cx: keyed(K, t, (k) => k.a), cy: keyed(K, t, (k) => k.b), z: keyed(K, t, (k) => k.z) };
  // только самотест (test_textaudit.mjs, пункт 4): портим движение ПОСЛЕ правила шаблона — проверка движения обязана покраснеть
  if (MFAULT === 'pan') return { cx: 0.2 + 0.25 * t, cy: c.cy, z: 1.6 };                  // проезд вбок
  if (MFAULT === 'jerk') return { ...c, z: 1.4, cx: 0.5 + (t > 1 ? 0.04 : 0) };           // рывок: скачок в один кадр
  if (MFAULT === 'fast') return { ...c, z: 1.05 * Math.exp(0.6 * t) };                    // наезд быстрее потолка
  return c;
};

/** Картинка в окне [x0,y0,x1,y1] по камере (cover, без полос фона); размер картинки постоянный — приближение только transform. */
const Pic: React.FC<{ im: PImg; box: number[]; cam: { cx: number; cy: number; z: number }; t?: number; radius?: number; shadow?: string; fit?: 'cover' | 'contain'; style?: React.CSSProperties; clip?: string; part?: boolean; nomo?: boolean }> = ({ im, box, cam, t = 0, radius = 0, shadow, fit = 'cover', style, clip, part, nomo }) => {
  if (FAULT === 'gap' && fit === 'cover') box = [box[0] + 9, box[1], box[2], box[3]];   // только самотест: окно картинки уже окна рамки
  const bw = box[2] - box[0], bh = box[3] - box[1];
  const s0 = fit === 'contain' ? Math.min(bw / im.w, bh / im.h) : Math.max(bw / im.w, bh / im.h);
  const dw = im.w * s0 * cam.z, dh = im.h * s0 * cam.z;
  let left = bw / 2 - cam.cx * dw, top = bh / 2 - cam.cy * dh;
  if (fit === 'cover') { left = Math.min(0, Math.max(bw - dw, left)); top = Math.min(0, Math.max(bh - dh, top)); }
  return (
    <div data-pic={fit} data-part={part ? '1' : undefined} data-mo={nomo ? undefined : im.path} style={{ position: 'absolute', left: box[0], top: box[1], width: bw, height: bh, overflow: 'hidden', borderRadius: radius, boxShadow: shadow, clipPath: clip, isolation: 'isolate', ...style }}>
      {im.under ? <Img src={url(im.under, t)} style={{ position: 'absolute', left: 0, top: 0, width: dw / cam.z, height: dh / cam.z, maxWidth: 'none',
        transform: `translate(${left}px, ${top}px) scale(${cam.z})`, transformOrigin: '0 0', filter: lookOf(im.under.look) }} /> : null}
      <Img src={url(im, t)} style={{ position: 'absolute', left: 0, top: 0, width: dw / cam.z, height: dh / cam.z, maxWidth: 'none',
        transform: `translate(${left}px, ${top}px) scale(${cam.z})`, transformOrigin: '0 0', filter: lookOf(im.look), mixBlendMode: (im.blend as any) ?? undefined }} />
      {/* 29.11, пункт 4: невидимый двойник картинки с той же геометрией — покадровая проверка (Audit.tsx) идёт без картинок
          (renderFrames imageFormat 'none' → Remotion <Img> не рисуется вовсе, и data-атрибуты он не передаёт); по нему меряются движение и «картинка закрывает окно» */}
      <div data-img="1" style={{ position: 'absolute', left: 0, top: 0, width: dw / cam.z, height: dh / cam.z, transform: `translate(${left}px, ${top}px) scale(${cam.z})`, transformOrigin: '0 0', visibility: 'hidden', pointerEvents: 'none' }} />
    </div>
  );
};

// ---------- рамка: паспарту светлой бумаги + мягкая тень (18.11, отзыв Нарека: «картинка без рамки и тени на фоне — ужасно») ----------
// Рамка стоит на месте (едет только вместе со всем полем плана), картинка зумится и едет ВНУТРИ неё.
// Дети рисуются в координатах кадра (1080×1920), видно только окно рамки — так любой приём кладёт картинку в рамку без пересчёта.
const PAPER_MAT = 'linear-gradient(170deg, #fffdf6 0%, #fbf6ea 60%, #f3e9d3 100%)';
// 28.11, пункт 2 починки монтажа: скругление картинки концентрично рамке (innerR = радиус − поле), поле одинаково по всему краю и в углах;
// data-frame / data-frame-in — метки для покадровой проверки (Audit.tsx: поле, скругления, картинка закрывает окно без щелей, уголки по краю).
let FAULT: string | undefined;   // PlanView ставит P.frame_fault (только самотест)
let MFAULT: string | undefined;  // PlanView ставит P.motion_fault (только самотест, пункт 4)
const Mat: React.FC<{ box: number[]; mat?: number; radius?: number; lift?: number; style?: React.CSSProperties; innerClip?: string; children?: React.ReactNode }> = ({ box, mat = 16, radius = FRAME_R, lift = 0, style, innerClip, children }) => {
  const [x0, y0, x1, y1] = box;
  const ix0 = x0 + mat, iy0 = y0 + mat;
  return (
    <div data-frame={mat} style={{ position: 'absolute', left: x0, top: y0, width: x1 - x0, height: y1 - y0, ...style }}>
      <div style={{ position: 'absolute', inset: 0, borderRadius: radius, background: PAPER_MAT, boxShadow: frameShadow(lift) }} />
      <div data-frame-in="1" style={{ position: 'absolute', left: mat + (FAULT === 'mat' ? 7 : 0), top: mat, width: x1 - x0 - 2 * mat, height: y1 - y0 - 2 * mat, overflow: 'hidden', borderRadius: FAULT === 'radius' ? 0 : innerR(radius, mat), background: '#e9dcc0', clipPath: innerClip, isolation: 'isolate' }}>
        <div style={{ position: 'absolute', left: -ix0, top: -iy0, width: W, height: H }}>{children}</div>
        <div style={{ position: 'absolute', inset: 0, borderRadius: 'inherit', boxShadow: `inset 0 0 0 1px ${sh(0.18)}, inset 0 0 40px ${sh(0.12)}`, pointerEvents: 'none' }} />
      </div>
    </div>
  );
};
const innerOf = (box: number[], mat = 16) => [box[0] + mat, box[1] + mat, box[2] - mat, box[3] - mat];
const matOf = (P: PlanP) => P.frame?.mat ?? 16;

// ---------- слова: мелкое связующее + крупное ключевое (slam / gather / line), раскладка по строкам с подгонкой ----------
const measure = (() => { let cv: CanvasRenderingContext2D | null = null; return (s: string, font: string) => { cv = cv ?? document.createElement('canvas').getContext('2d')!; cv.font = font; return cv.measureText(s).width; }; })();
type Line = { words: (PWord & { k: number })[]; big: boolean; size: number; h: number };
// 28.11, пункт 1 починки монтажа («текст вылезает за плашку»): плашка и текст считаются ВМЕСТЕ с движением слоя —
// поля 34 / 18 px, зазоры между словами, дрейф (наезд до +7 %, подъём до 36 px) входят в расчёт, а не добавляются сверху.
// Слово не выходит за плашку ни в одном кадре; плашка вместе с дрейфом лежит в своём окне tpos. Не помещается — дрейф слабеет (q),
// ещё не помещается — шрифт меньше. Проверка в сборке — покадровая, по DOM: audit_text.mjs (build.mjs гонит её перед рендером).
export const TXT = { padX: 34, padY: 18, gap: 0.14, drift: 0.07, shift: 36, qMin: 0.35, subH: 36 };
// 01.12 (формат 09): шапка наклейки-комментария — кружок, «ответ на комментарий» / ник, метка «ՕՐԻՆԱԿ» у образца; ширина и высота входят в раскладку плашки
// 09.12 (r24): comment.q — вопрос музея к комментарию-утверждению: отдельная бумажная плашка под белой карточкой (не внутри неё —
// слова зрителя и вопрос музея не смешиваются); комментарий остаётся дословным, вопрос первой секунды виден (build_video.py hook_seen_heard)
type Sticker = { head: string; badge?: string; mark: string; q?: string };
const stickerOf = (P: PlanP): Sticker | undefined => {
  if (P.key !== 'open' || P.p.open !== 'comment' || !P.p.comment) return undefined;
  const c = P.p.comment as { user?: string; head?: string; example?: boolean; q?: string };
  const user = String(c.user ?? '').trim();
  const q = String(c.q ?? '').trim() || undefined;
  return { head: c.head ?? (c.example ? COMMENT.head : `${COMMENT.head} · ${user}`), badge: c.example ? COMMENT.example : undefined, mark: c.example ? '?' : (user.replace(/^@/, '')[0] ?? '?').toUpperCase(), q };
};
const Q = { size: 56, gap: 16, padY: 14 };
const qFont = (sz: number) => `${TYPE.small.weight} ${sz}px ${TYPE.small.font}`;
const HEAD_FONT = `700 ${COMMENT.headFont}px ${SANS}`, BADGE_FONT = `800 22px ${SANS}`;
const stickerW = (s?: Sticker) => (s ? COMMENT.avatar + 14 + measure(s.head, HEAD_FONT) + (s.badge ? 14 + measure(s.badge, BADGE_FONT) + 28 : 0) + 4 : 0);
const layout = (tx: NonNullable<PlanP['text']>, ready: number, sub: boolean, st?: Sticker) => {
  const [x0, y0, x1, y1] = tx.box; const bw = x1 - x0, bh = y1 - y0;
  const availW = bw / (1 + TXT.drift * TXT.qMin) - 2 * TXT.padX;   // ширина строки, с которой дрейф ещё не меньше qMin
  const lineW = (ws: PWord[], sm: number) => measure(ws.map((q) => q.s).join(' '), `${TYPE.small.weight} ${sm}px ${TYPE.small.font}`) + ws.length * 2 * TXT.gap * sm + (ws.some((q) => q.img) ? sm * 1.5 : 0);
  const build = (k: number) => {
    const lines: Line[] = [];
    let cur: Line | null = null;
    tx.words.forEach((w, i) => {
      if (w.big) { lines.push({ words: [{ ...w, k: i }], big: true, size: tx.big, h: 0 }); cur = null; return; }
      const sm = tx.size;
      if (cur && lineW([...cur.words, w], sm) <= availW) cur.words.push({ ...w, k: i });
      else { cur = { words: [{ ...w, k: i }], big: false, size: sm, h: 0 }; lines.push(cur); }
    });
    // крупное слово — до ширины окна (с зазорами)
    for (const l of lines) if (l.big) {
      const wd = measure(l.words[0].s, `${TYPE.big.weight} 100px ${TYPE.big.font}`) || 1;
      l.size = Math.min(tx.big, availW / (wd / 100 + 2 * TXT.gap));
    }
    for (const l of lines) { l.size *= k; l.h = l.size * (l.big ? 1.02 : 1.25); }
    const wMax = Math.max(...lines.map((l) => (l.big ? measure(l.words[0].s, `${TYPE.big.weight} ${l.size}px ${TYPE.big.font}`) + 2 * TXT.gap * l.size : lineW(l.words, l.size))));
    // вопрос музея (comment.q): шрифт — до ширины окна, плашка — своя, ниже карточки на Q.gap
    const qSize = st?.q ? Math.min(Q.size * k, availW / ((measure(st.q, qFont(100)) || 1) / 100)) : 0;
    const qH = st?.q ? qSize * 1.25 + 2 * Q.padY + Q.gap : 0, qW = st?.q ? measure(st.q, qFont(qSize)) + 2 * TXT.padX : 0;
    const W = Math.max(Math.max(wMax, stickerW(st)) + 2 * TXT.padX, qW), H = lines.reduce((a, l) => a + l.h, 0) + 2 * TXT.padY + (sub ? TXT.subH : 0) + (st ? COMMENT.headH : 0) + qH;
    // сколько дрейфа помещается: ширина и высота окна
    const qw = (bw / W - 1) / TXT.drift, qh = (bh - H) / (TXT.shift + TXT.drift * H);
    return { lines, W, H, q: Math.max(0, Math.min(1, qw, qh)), k, qSize };
  };
  let r = build(1);
  for (let k = 0.97; r.q < TXT.qMin && k > 0.3; k *= 0.97) r = build(k);
  return { ...r, ready };
};

const Words: React.FC<{ P: PlanP; t: number; inline?: React.ReactNode }> = ({ P, t, inline }) => {
  const ready = useContext(FontCtx);
  const tx = P.text!;
  const st = stickerOf(P);
  const L = useMemo(() => layout(tx, ready, !!P.p.sub, st), [tx, ready, P.p.sub, st?.head, st?.badge, st?.q]);
  const [x0, y0, x1, y1] = tx.box;
  const mode = tx.mode;
  // слой текста живёт весь план: лёгкий наезд и дрейф (у референсов текст не замирает)
  // замер v3-test 18.11: дрейф 3,5 % / 10 px давал «мёртвое» удержание — теперь 7 % и 36 px, строки едут навстречу друг другу
  const u = clamp01(t / Math.max(0.3, P.dur));
  // дрейф слабеет по q (сколько помещается в окно tpos вместе с плашкой, см. layout); старт ниже на половину хода — ход симметричен вокруг окна
  const drift = 1 + TXT.drift * L.q * u;
  const dy = TXT.shift * L.q * (0.5 - u);
  // само поле плана плывёт (Body: масштаб z0 → z0 + 0,04, подъём 30 px) — текст это движение гасит, иначе плашка у верха уезжает за безопасный кадр
  const fl = P.p.float === false ? 0 : 1, uf = clamp01(t / Math.max(0.3, P.dur)), sf = (P.bleed ? 1.06 : 1) + 0.04 * uf;
  const comp = fl ? `translate(540px, 960px) translate(0px, ${(30 * uf) / sf}px) scale(${1 / sf}) translate(-540px, -960px)` : undefined;
  const seedOf = (k: number) => { const x = Math.sin((k + 1) * 91.7 + P.i * 13.1) * 43758.5; return x - Math.floor(x); };
  // 25.11 (лист r6): плашка без слов («пустая фишка») не стоит — входит вместе с первым словом
  const w0 = Math.min(...tx.words.map((w) => w.at));
  const plq = clamp01((t - w0 + 0.04) / 0.1);
  if (plq <= 0) return null;
  return (
    <div style={{ position: 'absolute', inset: 0, transform: comp, transformOrigin: '0 0' }}>
    <div style={{ position: 'absolute', left: x0, top: y0, width: x1 - x0, height: y1 - y0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      transform: `translateY(${dy}px) scale(${drift})` }}>
      <div data-plate="1" style={{ position: 'relative', opacity: plq, padding: `${TXT.padY}px ${TXT.padX}px`, whiteSpace: 'nowrap', display: 'flex', flexDirection: 'column', alignItems: st ? 'flex-start' : 'center', justifyContent: 'center',
        ...(st
          // наклейка-комментарий: белая карточка как нативная наклейка «ответ на комментарий»; садится каплей (0,96 → 1), не выше места — текст не вылезает (пункт 1)
          ? { background: '#FFFFFF', borderRadius: 24, boxShadow: frameShadow(0.35), border: '1.5px solid rgba(42, 36, 32, 0.10)', transform: `scale(${lerp(0.96, 1, OUT(clamp01((t - w0) / 0.25)))})`, transformOrigin: '20% 100%' }
          : { background: 'linear-gradient(170deg, #fffdf6 0%, #fbf6ea 60%, #f3e9d3 100%)', borderRadius: 18, boxShadow: frameShadow(0.2), border: `2px solid rgba(42, 36, 32, 0.22)` }) }}>
        {st ? (
          <div style={{ display: 'flex', alignItems: 'center', height: COMMENT.headH, gap: 14 }}>
            <div style={{ width: COMMENT.avatar, height: COMMENT.avatar, borderRadius: '50%', background: P.accent, color: '#FFFFFF', display: 'flex', alignItems: 'center', justifyContent: 'center', font: `800 24px/1 ${SANS}` }}>{st.mark}</div>
            <div style={{ font: `${HEAD_FONT}`, lineHeight: 1, color: 'rgba(42, 36, 32, 0.55)' }}>{st.head}</div>
            {st.badge ? <div style={{ font: `${BADGE_FONT}`, lineHeight: 1, color: P.accent, border: `2px solid ${P.accent}`, borderRadius: 8, padding: '6px 12px', letterSpacing: 1 }}>{st.badge}</div> : null}
          </div>
        ) : null}
        {L.lines.map((l, li) => (
          <div key={li} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: l.h, whiteSpace: 'nowrap',
            transform: `translateX(${(li % 2 ? 1 : -1) * (P.i % 2 ? -1 : 1) * 40 * (u - 0.5) * 0.5 * L.q}px)` }}>
            {l.words.map((w) => {
              const u = t - w.at;
              if (u < 0) return <span key={w.k} style={{ display: 'inline-block', width: 0 }} />;
              let tf = '', o = 1, bl = 0;
              if (mode === 'gather') {
                // слова врассыпную (±300 px, наклон ±8°, размытие 10 px) → слетаются за 0,3 с, задержки 0–0,08 с
                const d = clamp01((u - seedOf(w.k) * 0.08) / 0.3), e = OUT(d);
                // 28.11: слова слетаются ВНУТРИ плашки (раньше ±300 px и поворот ±8° — буквы летали вне плашки и кадра): сдвиг в пределах её полей, наклон ±2°
                const dx = (seedOf(w.k + 7) - 0.5) * 2 * (TXT.padX - 12), dy = (seedOf(w.k + 3) - 0.5) * 2 * (TXT.padY - 8), r = (seedOf(w.k + 5) - 0.5) * 4;
                tf = `translate(${lerp(dx, 0, e)}px, ${lerp(dy, 0, e)}px) rotate(${lerp(r, 0, e)}deg)`; bl = lerp(10, 0, e); o = clamp01(d * 4);
              } else {
                // удар: 0,18 с — масштаб 1,15 → 1, размытие 8 → 0, сдвиг 20 px (slam); мягче у подписей других приёмов
                const dd = mode === 'slam' ? 0.18 : 0.22, e = OUT(clamp01(u / dd));
                // 28.11: слово вырастает ДО места (0,9 → 1), а не «выше места» (1,15 → 1): удар не выходит за плашку; подъём 8 px — в пределах поля
                tf = `translateY(${lerp(8, 0, e)}px) scale(${lerp(mode === 'slam' ? 0.9 : 0.94, 1, e)})`; bl = lerp(8, 0, e); o = clamp01(u / 0.06);
              }
              const color = w.acc ? P.accent : tx.color ?? BRAND.ink;
              const fz = l.size * (tx.fault ?? 1);   // fault — ТОЛЬКО для test_textaudit.mjs: шрифт раздут после раскладки, проверка обязана покраснеть
              const font = l.big ? `${TYPE.big.weight} ${fz}px/1 ${TYPE.big.font}` : `${TYPE.small.weight} ${fz}px/1.1 ${TYPE.small.font}`;
              return (
                <span key={w.k} style={{ position: 'relative', display: 'inline-block', margin: `0 ${l.size * 0.14}px`, font, color, opacity: o, transform: tf, filter: bl > 0.3 ? `blur(${bl}px)` : undefined,
                  textShadow: inkShadow(l.big ? 1.4 : 1), letterSpacing: l.big ? '-0.01em' : '0' }}>
                  {w.img ? inline : w.s}
                  {/* 25.11 (лист r6): линия «от руки» — только под словом-акцентом на плашке (раньше — координаты кадра внутри плашки, линия шла поперёк телефона) */}
                  {P.p.underline && w.acc && !w.img ? <Underline x0={0} x1={measure(w.s, font)} y={l.size * 1.02} t={t} at={accentAt(P)} color={P.accent} w={Math.max(5, l.size * 0.09)} /> : null}
                </span>
              );
            })}
          </div>
        ))}
        {P.p.sub ? <div style={{ font: `700 28px/1.2 ${SANS}`, color: BRAND.ink2, marginTop: 8 }}>{P.p.sub}</div> : null}
      </div>
      {st?.q ? (() => {
        // вопрос музея входит на 0,25 с позже карточки: та же мягкая капля, бумага музея, акцентный цвет — видно, что это не слова зрителя
        const qa = clamp01((t - w0 - 0.25) / 0.22), e = OUT(qa);
        return (
          <div data-plate="1" style={{ position: 'relative', marginTop: Q.gap, opacity: qa, padding: `${Q.padY}px ${TXT.padX}px`, whiteSpace: 'nowrap',
            background: 'linear-gradient(170deg, #fffdf6 0%, #fbf6ea 60%, #f3e9d3 100%)', borderRadius: 18, boxShadow: frameShadow(0.2), border: '2px solid rgba(42, 36, 32, 0.22)',
            transform: `translateY(${lerp(8, 0, e)}px) scale(${lerp(0.96, 1, e)})` }}>
            <span style={{ display: 'inline-block', font: `${TYPE.small.weight} ${L.qSize}px/1.25 ${TYPE.small.font}`, color: P.accent, textShadow: inkShadow(1) }}>{st.q}</span>
          </div>
        );
      })() : null}
    </div>
    </div>
  );
};

/** Огибающая планового входа слова-акцента: когда подчёркивание. */
const accentAt = (P: PlanP) => (P.text?.words.find((w) => w.acc)?.at ?? 0) + 0.18;

// ---------- приёмы ----------
type KP = { P: PlanP; t: number };

const SlamK: React.FC<KP> = ({ P, t }) => {
  const tx = P.text!;
  const bx = tx.box;
  // 18.11: размытая картинка фоном убрана — картинка без рамки на бумаге запрещена (R16); slam — бумага, полоса, слова, лента
  return (
    <>
      <AccentBar x0={bx[0] + 30} x1={bx[2] - 30} y={(bx[1] + bx[3]) / 2 + (bx[3] - bx[1]) * 0.33} h={18} t={t} at={accentAt(P)} color={P.accent} o={0.9} />
      <Words P={P} t={t} />
    </>
  );
};

const GatherK: React.FC<KP> = ({ P, t }) => (
  <>
    <Words P={P} t={t} />
  </>
);

const TickerK: React.FC<KP> = ({ P, t }) => {
  const word = String(P.p.word ?? '');
  const sz = P.p.size ?? 380, sp = P.p.speed ?? 320, dir = P.p.dir ?? -1;
  const y = P.p.y ?? 1020;
  const x = P.p.x0 ?? (dir < 0 ? 60 : -1500);   // лента — слово три раза подряд, едет линейно весь план
  const cam = camAt(P.cam, t);
  const ib = innerOf(P.box, matOf(P));
  return (
    <>
      <Mat box={P.box} mat={matOf(P)}>
        {P.src ? <Pic im={P.src} box={ib} cam={cam} /> : null}
        <div style={{ position: 'absolute', left: x, top: y - sz * 0.55, whiteSpace: 'nowrap', font: `${TYPE.big.weight} ${sz}px/1.1 ${SANS}`, color: P.accent, opacity: P.p.o ?? 0.26,
          transform: `translateX(${dir < 0 ? -sp * t : sp * t}px)` }}>{`${word}  ${word}  ${word}`}</div>
        {P.cut ? <Pic nomo im={P.cut} box={ib} cam={{ ...cam, z: cam.z * (1 + 0.04 * clamp01(t / P.dur)) }} fit="cover" style={{ filter: `drop-shadow(0 18px 26px ${sh(0.35)})` }} /> : null}
      </Mat>
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Окно-маска растёт из точки 0 → 1 за 0,35 с; в окне — другая картинка; поверх — вырезка здания, входит на 0,08 с позже снизу на 40 px. */
const CutoutK: React.FC<KP> = ({ P, t }) => {
  const [wx, wy] = P.p.window_at ?? [540, 1000];
  const r = P.p.r ?? 380;
  const p = OUT(clamp01(t / 0.35));
  const cam = camAt(P.cam, t);
  const shape = P.p.shape ?? 'circle';
  const R = r * p;
  // окно — в координатах картинки (её прямоугольник P.box)
  const bx = wx - P.box[0], by = wy - P.box[1], bw = P.box[2] - P.box[0], bh = P.box[3] - P.box[1];
  const clip = shape === 'circle' ? `circle(${R}px at ${bx}px ${by}px)` : `inset(${by - R * 1.2}px ${bw - bx - R * 0.9}px ${bh - by - R * 1.2}px ${bx - R * 0.9}px round 18px)`;
  const cq = OUT(clamp01((t - 0.08) / 0.3));
  // уход вырезки вверх за кадр (план 19 §8): "cut_out": t — с какой секунды плана
  const up = P.p.cut_out !== undefined ? IN(clamp01((t - P.p.cut_out) / 0.35)) : 0;
  // 18.11: вся сцена приёма — в рамке (паспарту + тень): окно с фото и вырезка не висят на голой бумаге
  const ib = innerOf(P.box, matOf(P));
  return (
    <>
      <Mat box={P.box} mat={matOf(P)}>
        <div style={{ position: 'absolute', left: ib[0], top: ib[1], width: ib[2] - ib[0], height: ib[3] - ib[1], background: PAPER_MAT }} />
        <AccentDisc x={wx} y={wy} r={r + 26} t={t} color={P.accent} o={0.95} />
        {P.src ? <Pic im={P.src} box={P.box} cam={cam} clip={clip} /> : null}
        {P.cut ? <Pic nomo im={P.cut} box={ib} cam={{ cx: 0.5, cy: 0.5, z: 1 + 0.05 * clamp01(t / P.dur) }} style={{ transform: `translateY(${lerp(40, 0, cq) - 70 * clamp01(t / P.dur) - 1400 * up}px)`, opacity: clamp01((t - 0.08) / 0.08), filter: `drop-shadow(0 20px 28px ${sh(0.4)})` }} /> : null}
      </Mat>
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

const FramedPic: React.FC<{ P: PlanP; t: number; im?: PImg }> = ({ P, t, im }) => (
  <Mat box={P.box} mat={matOf(P)}>
    <Pic im={im ?? P.src!} box={innerOf(P.box, matOf(P))} cam={camAt(P.cam, t)} t={t} />
  </Mat>
);

const IrisK: React.FC<KP> = ({ P, t }) => (<><FramedPic P={P} t={t} />{P.text ? <Words P={P} t={t} /> : null}</>);
const PushK: React.FC<KP> = IrisK;

const MatchK: React.FC<KP> = ({ P, t }) => {
  // предмет плана A (src) уменьшается и едет в точку предмета плана B (src2), B раскрывается из этой точки — 0,45 с
  const d = P.p.match_dur ?? 0.5;
  const e = INOUT(clamp01(t / d));
  const [ax, ay] = P.p.a_at ?? [540, 960], [bx, by] = P.p.b_at ?? [540, 960];
  const s = lerp(1, P.p.a_scale ?? 0.16, e);
  const R = lerp(0, 1500, OUT(clamp01((t - d * 0.45) / (d * 0.9))));
  const ib = innerOf(P.box, matOf(P));
  // 26.11 (формат 08): "reveal": "up" — кадр B встаёт снизу вверх (от земли) за reveal_dur, а не кругом из точки
  const upE = IOS(clamp01((t - d * 0.45) / (P.p.reveal_dur ?? 0.9)));
  const clipB = P.p.reveal === 'up' ? `inset(${(1 - upE) * (ib[3] - ib[1])}px 0 0 0)` : `circle(${R}px at ${bx - ib[0]}px ${by - ib[1]}px)`;
  // 18.11: и A, и B — карточки в рамке с тенью; B раскрывается кругом внутри своей рамки
  return (
    <>
      <Mat box={P.box} mat={matOf(P)}>
        {/* reveal up: кадр A стоит целиком и не бледнеет, B закрывает его снизу вверх (раньше A таял в бумагу — «бледный» кадр, r7 26.11) */}
        {P.src && P.p.reveal === 'up' && upE < 0.999 ? <Pic im={P.src} box={ib} cam={camAt(P.cam, t)} /> : null}
        {P.src2 ? <Pic im={P.src2} box={ib} cam={camAt(P.cam, P.p.reveal === 'up' ? t : Math.max(0, t - d))} clip={clipB} /> : null}
        {P.p.reveal === 'up' && upE > 0.001 && upE < 0.999 ? (
          <div style={{ position: 'absolute', left: ib[0], top: ib[3] - upE * (ib[3] - ib[1]) - 4, width: ib[2] - ib[0], height: 8, background: BRAND.paper2, boxShadow: `0 0 16px ${sh(0.4)}` }} />
        ) : null}
      </Mat>
      {P.src && P.p.reveal !== 'up' && e < 0.999 ? (
        <div style={{ position: 'absolute', inset: 0, transformOrigin: `${ax}px ${ay}px`, transform: `translate(${(bx - ax) * e}px, ${(by - ay) * e}px) scale(${s})`, opacity: 1 - clamp01((e - 0.8) / 0.2) }}>
          <Mat box={P.box} mat={matOf(P)} lift={0.4}>
            <Pic im={P.src} box={ib} cam={{ cx: 0.5, cy: 0.5, z: 1.05 }} />
          </Mat>
        </div>
      ) : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Полосы-шторки: n полос разных версий одного рисунка (день / ночь / снег) въезжают по очереди: 0,18 с, нахлёст 0,08 с. */
const PanelsK: React.FC<KP> = ({ P, t }) => {
  const S = P.srcs ?? [];
  // 18.11: полосы входят по одной раз в step (0,6 с по умолчанию — R17), каждая — 0,3 с; всё внутри одной рамки с тенью
  const n = S.length, step = P.p.step ?? 0.6, strip = P.p.strip ?? 0.3;
  const cam = camAt(P.cam, t);
  const ib = innerOf(P.box, matOf(P));
  const [x0, y0, x1, y1] = ib, sw = (x1 - x0) / n;
  return (
    <>
      <Mat box={P.box} mat={matOf(P)}>
        {S.map((im, k) => {
          const u = OUT(clamp01((t - k * step) / strip));
          if (u <= 0) return null;
          const from = k % 2 ? 1 : -1;   // через одну — сверху и снизу
          const clip = `inset(0 ${x1 - (x0 + (k + 1) * sw)}px 0 ${k * sw}px)`;
          return (
            <div key={k} data-enter={t - k * step < strip + 0.05 ? '1' : undefined} style={{ position: 'absolute', inset: 0, transform: `translateY(${from * (1 - u) * (y1 - y0)}px)` }}>
              <Pic im={im} box={ib} cam={{ ...cam, cy: cam.cy + 0.01 * k * Math.sin(t * 2) }} clip={clip} part />
            </div>
          );
        })}
        {S.map((_, k) => k ? <div key={`l${k}`} style={{ position: 'absolute', left: x0 + k * sw - 3, top: y0, width: 6, height: y1 - y0, background: BRAND.paper2, boxShadow: `0 0 12px ${sh(0.3)}`, opacity: clamp01((t - k * step - 0.1) / 0.1) }} /> : null)}
      </Mat>
      {(P.p.labels ?? []).map((s: string, k: number) => (
        <Label key={`t${k}`} x={x0 + k * sw + sw / 2 - 60} y={(P.p.labels_y ?? 1330)} text={s} t={t} delay={k * step + 0.12} color={BRAND.paper2} size={44} />
      ))}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Стопка карточек: фото влетают по одному (шаг 0,25–0,35 с, вход 0,25 с), ложатся со сдвигом и наклоном ±3°, нижние отступают. */
const StackK: React.FC<KP> = ({ P, t }) => {
  const S = (P.srcs ?? []).slice(0, 4);
  const step = P.p.step ?? 0.6;
  // 25.11 (лист r6: «карточки маленькие, пол-кадра пустой бумаги»): "boxes" — своя рамка у каждой карточки (лесенка крупных карточек),
  // "times" — когда ложится каждая (под слова голоса); с "boxes" нижние не уменьшаются. = stackCard в plans.mjs
  const ladder = Array.isArray(P.p.boxes);
  const tk = (k: number) => P.p.times?.[k] ?? k * step;
  return (
    <>
      {S.map((im, k) => {
        const [x0, y0, x1, y1] = ladder ? P.p.boxes[k] ?? P.box : P.box, bw = x1 - x0, bh = y1 - y0;
        const u = t - tk(k);
        if (u < 0) return null;
        const e = OUT(clamp01(u / 0.25));
        const above = stackAbove(S.length, k, t, tk);   // 29.11, пункт 4: плавно (было целым — нижняя карточка прыгала в один кадр)
        const sc = (ladder ? 1 : Math.pow(0.94, above)) * lerp(ladder ? 1.06 : 1.12, 1, e);
        const rot = (ladder ? [-1.2, 1, -0.8, 1.1][k] : [-3, 2.4, -1.6, 3][k]) + 0.4 * Math.sin(t * 1.6 + k);
        const from = ladder ? [0, 120] : k % 2 ? [60, 380] : [-60, 420];   // лесенка: крупная карточка входит строго снизу — бок не уходит за край   // v3c: снизу и чуть вбок (было ±520 px — половина карточки за кадром); = STACK_FROM в plans.mjs
        const dx = ladder ? 0 : [-24, 22, -12, 16][k] - above * 8, dy = ladder ? 0 : [-18, 12, 20, -8][k] - above * 26;
        return (
          <div key={k} data-enter={u < MOTION_CHECK.enter ? '1' : undefined} style={{ position: 'absolute', left: x0, top: y0, width: bw, height: bh, transform: `translate(${lerp(from[0], dx, e)}px, ${lerp(from[1], dy, e)}px) rotate(${lerp(rot * 3, rot, e)}deg) scale(${sc})`,
            filter: e < 0.98 ? `blur(${lerp(6, 0, e)}px)` : undefined }}>
            <div style={{ position: 'absolute', inset: 0, background: BRAND.paper2, borderRadius: 14, boxShadow: frameShadow(1 - e + 0.25 * above), padding: 16, boxSizing: 'border-box' }}>
              <Pic im={im} box={[16, 16, bw - 16, bh - 16]} cam={{ cx: 0.5, cy: 0.5, z: 1 + 0.04 * clamp01(u / 1.5) }} radius={innerR(14, 16)} />
              {P.p.labels?.[k] ? (
                <div style={{ position: 'absolute', left: 24, ...(ladder ? { top: 24 } : { bottom: 24 }), background: BRAND.paper2, borderRadius: 8, padding: ladder ? '8px 18px' : '6px 14px', font: `700 ${ladder ? 32 : 24}px/1 ${SANS}`, color: BRAND.ink, boxShadow: frameShadow(0.2), border: ladder ? `1.5px solid ${BRAND.ink}` : undefined }}>
                  {P.p.labels[k]}
                </div>
              ) : null}
              <div style={{ position: 'absolute', inset: 0, borderRadius: 14, background: `rgba(42,36,32,${0.1 * above})` }} />
            </div>
          </div>
        );
      })}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Наклонная плоскость: карточка в перспективе rx 20–35°, ry ±15°, камера скользит вдоль 300–500 px; уходит по своей оси. */
const Tilt3dK: React.FC<KP> = ({ P, t }) => {
  const rx = P.p.rx ?? 28, ry = P.p.ry ?? -12, slide = P.p.slide ?? 0;   // v3c: вбок едет только «панорама» (plans.mjs ставит slide)
  const u = clamp01(t / P.dur);
  const [x0, y0, x1, y1] = P.box;
  const bw = x1 - x0, bh = y1 - y0;
  return (
    <>
      <div style={{ position: 'absolute', inset: 0, perspective: 1600, perspectiveOrigin: `540px ${(y0 + y1) / 2 - 200}px` }}>
        <div style={{ position: 'absolute', left: x0, top: y0, width: bw, height: bh, transformStyle: 'preserve-3d',
          transform: `rotateX(${rx}deg) rotateY(${ry}deg) translateX(${lerp(slide / 2, -slide / 2, INOUT(u))}px) translateZ(${lerp(-60, 40, u)}px)` }}>
          {P.src2 ? (
            <>
              <div style={{ position: 'absolute', left: 0, top: 0, width: bw, height: bh * 0.49, borderRadius: 18, background: PAPER_MAT, boxShadow: frameShadow(0.5) }}>
                <Pic im={P.src!} box={[matOf(P), matOf(P), bw - matOf(P), bh * 0.49 - matOf(P)]} cam={camAt(P.cam, t)} radius={innerR(18, matOf(P))} />
              </div>
              <div style={{ position: 'absolute', left: 0, top: bh * 0.51, width: bw, height: bh * 0.49, borderRadius: 18, background: PAPER_MAT, boxShadow: frameShadow(0.5) }}>
                <Pic im={P.src2!} box={[matOf(P), matOf(P), bw - matOf(P), bh * 0.49 - matOf(P)]} cam={{ cx: 0.5, cy: 0.5, z: 1.05 }} radius={innerR(18, matOf(P))} />
              </div>
            </>
          ) : (
            <>
              <div style={{ position: 'absolute', inset: 0, borderRadius: FRAME_R, background: PAPER_MAT, boxShadow: frameShadow(0.6) }} />
              <Pic im={P.src!} box={[matOf(P), matOf(P), bw - matOf(P), bh - matOf(P)]} cam={camAt(P.cam, t)} radius={innerR(FRAME_R, matOf(P))} />
            </>
          )}
          {P.decor.tiltCorners ? <Corners box={[0, 0, bw, bh]} t={t} r={FRAME_R} tilted /> : null}
        </div>
      </div>
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Сайт крупно: запись экрана (кадры) в рамке телефона, камера летит к месту тапа; тап-кольцо на главное нажатие. */
/** Экран блокировки (19.11, ролик обоев): часы и дата как на iPhone поверх обоев — графика интерфейса, не рисунок.
 *  lock: { times: ["10:24", …], dates: ["…", …] } — по строке на картинку srcs; смена — раз в step (по умолчанию 0,6 с). */
const LockUI: React.FC<{ w: number; h: number; time: string; date: string; prev?: { time: string; date: string }; u: number }> = ({ w, h, time, date, prev, u }) => {
  const k = w / 393;                                  // точки iPhone 15 → пиксели экрана в кадре
  const FONT = '-apple-system, "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
  const ts = '0 1px 6px rgba(0,0,0,0.28)';
  const roll = (a: string, b: string | undefined, size: number, weight: number, top: number, ls: number) => {
    const e = OUT(u), changed = b !== undefined && b !== a;
    const box: React.CSSProperties = { position: 'absolute', left: 0, width: w, top, textAlign: 'center', font: `${weight} ${size}px/1 ${FONT}`, color: 'rgba(255,255,255,0.94)', textShadow: ts, letterSpacing: ls, whiteSpace: 'nowrap' };
    return changed && e < 1 ? (
      <>
        <div style={{ ...box, transform: `translateY(${-size * 0.35 * e}px)`, opacity: 1 - e }}>{b}</div>
        <div style={{ ...box, transform: `translateY(${size * 0.35 * (1 - e)}px)`, opacity: e }}>{a}</div>
      </>
    ) : <div style={box}>{a}</div>;
  };
  return (
    <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
      <div style={{ position: 'absolute', left: w / 2 - 63 * k, top: 11 * k, width: 126 * k, height: 37 * k, borderRadius: 19 * k, background: '#0b0a09' }} />
      {roll(date, prev?.date, 19 * k, 600, 74 * k, 0)}
      {roll(time, prev?.time, 100 * k, 700, 98 * k, -2 * k)}
      {[0, 1].map((s) => (
        <div key={s} style={{ position: 'absolute', top: h - 98 * k, left: s ? w - 96 * k : 46 * k, width: 50 * k, height: 50 * k, borderRadius: '50%',
          background: 'rgba(30,26,22,0.42)', backdropFilter: 'blur(6px)' }} />
      ))}
      <div style={{ position: 'absolute', left: w / 2 - 70 * k, top: h - 13 * k, width: 140 * k, height: 5 * k, borderRadius: 3 * k, background: 'rgba(255,255,255,0.9)' }} />
    </div>
  );
};

const ScreenK: React.FC<KP> = ({ P, t }) => {
  const [x0, y0, x1, y1] = P.box, bw = x1 - x0, bh = y1 - y0, m = 22;
  const tap = P.p.tap as number[] | undefined;    // [t, x, y] — x, y доли экрана
  const cam = camAt(P.cam, t);
  const tr = tap ? clamp01((t - tap[0]) / 0.5) : 0;
  const lock = P.p.lock as { times?: string[]; dates?: string[] } | undefined;
  const S = P.srcs?.length ? P.srcs : [P.src!];
  const step = P.p.step ?? 0.6, fade = 0.25;
  const idx = Math.max(0, Math.min(S.length - 1, Math.floor(t / step)));
  const u = idx > 0 ? clamp01((t - idx * step) / fade) : 1;
  const L = (k: number) => ({ time: lock?.times?.[k] ?? lock?.times?.[0] ?? '9:41', date: lock?.dates?.[k] ?? lock?.dates?.[0] ?? '' });
  return (
    <>
      <div style={{ position: 'absolute', left: x0, top: y0, width: bw, height: bh, borderRadius: 64, background: 'linear-gradient(160deg, #3a332d 0%, #1f1b18 45%, #2b2520 100%)', boxShadow: frameShadow(0.4),
        transform: `translateY(${6 * Math.sin(t * 2.1)}px) rotate(${0.4 * Math.sin(t * 1.3)}deg)` }}>
        {idx > 0 && u < 1 ? <Pic im={S[idx - 1]} box={[m, m, bw - m, bh - m]} cam={cam} t={t} radius={46} /> : null}
        <Pic im={S[idx]} box={[m, m, bw - m, bh - m]} cam={cam} t={t} radius={46} style={{ opacity: u }} />
        {lock ? (
          <div style={{ position: 'absolute', left: m, top: m, width: bw - 2 * m, height: bh - 2 * m, borderRadius: 46, overflow: 'hidden' }}>
            <LockUI w={bw - 2 * m} h={bh - 2 * m} {...L(idx)} prev={idx > 0 ? L(idx - 1) : undefined} u={u} />
          </div>
        ) : null}
        {tap && t >= tap[0] && tr < 1 ? (
          <div style={{ position: 'absolute', left: m + tap[1] * (bw - 2 * m) - 70, top: m + tap[2] * (bh - 2 * m) - 70, width: 140, height: 140, borderRadius: '50%',
            border: `6px solid ${P.accent}`, transform: `scale(${lerp(0.4, 1.6, OUT(tr))})`, opacity: 1 - tr }} />
        ) : null}
      </div>
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Набор: строка-поле, текст печатается по букве (0,05 с), курсор мигает, в конце — нажатие (поле «вдавливается»). */
const TypeK: React.FC<KP> = ({ P, t }) => {
  const s = String(P.p.typed ?? '');
  const per = P.p.per ?? 0.05, t0 = P.p.type_at ?? 0.12;
  const n = Math.max(0, Math.min(s.length, Math.floor((t - t0) / per) + 1));
  const [x0, y0, x1, y1] = P.p.field ?? [150, 860, 930, 1000];
  const pin = OUT(clamp01(t / 0.25));
  const enter = t0 + s.length * per + 0.12;
  const press = t > enter ? Math.sin(clamp01((t - enter) / 0.18) * Math.PI) : 0;
  const fs = P.p.size ?? 84;
  const acc = !!P.p.typed_accent;
  return (
    <>
      <div style={{ position: 'absolute', left: x0, top: y0, width: x1 - x0, height: y1 - y0, borderRadius: (y1 - y0) / 2, background: BRAND.paper2,
        boxShadow: frameShadow(1 - pin), transform: `translateY(${lerp(30, 0, pin)}px) scale(${lerp(0.94, 1, pin) * (1 - 0.03 * press)})`, opacity: clamp01(t / 0.08),
        display: 'flex', alignItems: 'center', padding: `0 ${(y1 - y0) * 0.45}px`, boxSizing: 'border-box', border: `3px solid ${BRAND.ink}` }}>
        <span style={{ font: `700 ${fs}px/1 ${SERIF}`, color: acc ? P.accent : BRAND.ink, whiteSpace: 'nowrap' }}>{s.slice(0, n)}</span>
        <span style={{ display: 'inline-block', width: 6, height: fs * 0.95, marginLeft: 6, background: P.accent, opacity: Math.floor(t * 3.4) % 2 ? 0.15 : 1 }} />
      </div>
      {P.p.underline ? <Underline x0={x0 + 40} x1={x1 - 40} y={y1 + 34} t={t} at={enter} color={P.accent} /> : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Картинка в строке: кружок фото встаёт во фразу на место слова [] — высота 1,3 строки, входит каплей вместе со своим словом. */
const InlineK: React.FC<KP> = ({ P, t }) => {
  const sz = (P.text?.size ?? 64) * 1.3 * 1.25;
  const w = P.text?.words.find((q) => q.img);
  const u = w ? t - w.at : 0;
  const sc = u <= 0 ? 0 : u < 0.11 ? 1.12 * OUT(u / 0.11) : u < 0.18 ? lerp(1.12, 0.96, (u - 0.11) / 0.07) : u < 0.25 ? lerp(0.96, 1, (u - 0.18) / 0.07) : 1;
  const pin = P.p.ipin ?? [0.5, 0.5, 2];
  const node = P.isrc ? (
    <span style={{ display: 'inline-block', width: sz, height: sz, borderRadius: '50%', overflow: 'hidden', verticalAlign: 'middle', position: 'relative', transform: `scale(${sc})`, boxShadow: `0 0 0 5px ${BRAND.paper2}, ${frameShadow(0.3)}` }}>
      <Pic im={P.isrc} box={[0, 0, sz, sz]} cam={{ cx: pin[0], cy: pin[1], z: pin[2] * (1 + 0.06 * clamp01(t / P.dur)) }} />
    </span>
  ) : null;
  return <Words P={P} t={t} inline={node} />;
};

/** Год листается: разряды катятся как счётчик (меняются только разные), с размытием по вертикали; шаг 0,4–0,6 с. */
const CountK: React.FC<KP> = ({ P, t }) => {
  const seq: string[] = (P.p.years ?? ['1938']).map(String);
  const per = P.p.per ?? 0.45, t0 = P.p.count_at ?? 0.05;
  const sz = P.p.size ?? TYPE.count.size;
  const [x0, y0, x1, y1] = P.p.box_year ?? P.p.box ?? [123, 820, 827, 1180];
  const k = Math.max(0, Math.min(seq.length - 1, Math.floor((t - t0) / per)));
  const u = clamp01((t - t0 - k * per) / 0.22);
  const prev = seq[Math.max(0, k - (k > 0 && u < 1 ? 1 : 0))], cur = seq[k];
  const len = Math.max(...seq.map((s) => s.length));
  const pin = OUT(clamp01(t / 0.2));
  // v3d (18.11 22:33, отзыв Нарека: «экран с годом на красивом фоне — нравится»): карточка года — рисунок в паспарту над годом
  // ("src" + "box"), год крупно под рисунком, на бумаге (текст не поверх картинки)
  return (
    <>
      {P.src ? <FramedPic P={P} t={t} /> : null}
      <AccentBar x0={x0 + 20} x1={x1 - 20} y={(y0 + y1) / 2 + sz * 0.52} h={14} t={t} at={0.1} color={P.accent} />
      <div style={{ position: 'absolute', left: x0, top: y0, width: x1 - x0, height: y1 - y0, display: 'flex', alignItems: 'center', justifyContent: 'center',
        transform: `scale(${lerp(1.12, 1, pin) * (1 + 0.03 * clamp01(t / P.dur))})`, opacity: clamp01(t / 0.06) }}>
        {Array.from({ length: len }, (_, d) => {
          const a = prev[d] ?? '', b = cur[d] ?? '';
          const roll = k > 0 && a !== b && u < 1;
          const e = OUT(u);
          const bl = roll ? 7 * Math.sin(Math.PI * e) : 0;   // разряд «смазан», пока катится
          const cell = (s: string, y: number, o: number) => (
            <span style={{ position: 'absolute', left: 0, right: 0, textAlign: 'center', transform: `translateY(${y}px) scaleY(${1 + 0.18 * bl / 7})`, opacity: o, filter: bl > 0.3 ? `blur(${bl}px)` : undefined }}>{s}</span>
          );
          return (
            <span key={d} data-noaudit="1" style={{ position: 'relative', display: 'inline-block', width: sz * 0.62, height: sz * 1.1, overflow: 'hidden', font: `${TYPE.count.weight} ${sz}px/1.1 ${SERIF}`, color: d >= len - 2 ? P.accent : BRAND.ink, textShadow: inkShadow(1.5) }}>
              {roll ? <>{cell(a, -sz * 1.1 * e, 1 - e)}{cell(b, sz * 1.1 * (1 - e), e)}</> : cell(b, 0, 1)}
            </span>
          );
        })}
      </div>
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Разрез: рисунок/вырезка режется по линии y; части разъезжаются (0,3 с на 60–120 px), у каждой своя подпись; съезд 0,2 с. */
const SplitK: React.FC<KP> = ({ P, t }) => {
  const cy = P.p.cut_y ?? 0.5;
  const { g } = splitAt(P, t);   // 29.11: разъезд — одна мягкая кривая на весь план (plans.mjs splitAt), без рывка 0,3 с
  const [x0, y0, x1, y1] = P.box;
  const yCut = y0 + (y1 - y0) * cy;
  const cam = camAt(P.cam, t);
  // 18.11: каждая половина — своя карточка в паспарту с тенью (картинка внутри стоит как в целом кадре)
  const mt = matOf(P);
  const part = (top: boolean) => {
    const boxPart: [number, number, number, number] = top ? [x0, y0, x1, yCut - 6] : [x0, yCut + 6, x1, y1];
    const ibPart = innerOf(boxPart, mt);
    const im = top ? P.src! : (P.src2 ?? P.src!);
    return (
      <div style={{ position: 'absolute', inset: 0, transform: `translateY(${top ? -g : g}px)` }}>
        <Mat box={boxPart} mat={mt} lift={0.2}>
          <Pic im={im} box={ibPart} cam={!top && P.p.cam2 ? camAt(P.p.cam2, t) : cam} />
          {top && P.cut ? <Pic nomo im={P.cut} box={ibPart} cam={cam} style={{ filter: `drop-shadow(0 16px 22px ${sh(0.35)})` }} /> : null}
        </Mat>
      </div>
    );
  };
  const labs: string[] = P.p.labels ?? [];
  return (
    <>
      {part(true)}{part(false)}
      {/* 25.11 (лист r6: красные «մարմին» / «գլուխ» лежали на фото): подписи частей — фишки в щели между карточками = splitChips в plans.mjs */}
      {labs.map((s, k) => {
        const c = splitChip(P, t, k);
        if (!c) return null;
        return (
          <div key={`c${k}`} style={{ position: 'absolute', left: k ? undefined : c[0], right: k ? W - c[2] : undefined, top: c[1], height: c[3] - c[1], boxSizing: 'border-box', display: 'flex', alignItems: 'center',
            background: BRAND.paper2, borderRadius: 10, padding: '0 18px', font: `700 ${CHIP_FONT}px/1 ${SANS}`, color: k ? P.accent : BRAND.ink, boxShadow: frameShadow(0.2), border: `1.5px solid ${BRAND.ink}`,
            opacity: clamp01((t - splitChipAt(P, k)) / 0.15), whiteSpace: 'nowrap' }}>{s}</div>
        );
      })}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** До/после шторкой, быстро: ручка проходит за 0,6 с, держит 0,8 с. Слева от ручки — src2 (наш рисунок), справа — src (фото). */
const CompareK: React.FC<KP> = ({ P, t }) => {
  const at = P.p.wipe_at ?? 0.1, d = P.p.wipe ?? 0.6;
  const hx = lerp(P.p.from ?? 0.04, P.p.to ?? 0.96, IOS(clamp01((t - at) / d)));
  const ib = innerOf(P.box, matOf(P));
  const [x0, y0, x1, y1] = ib;
  const up = P.p.axis === 'up';   // 26.11 (формат 08 «ты стоишь здесь»): шторка снизу вверх — прошлое встаёт от земли
  const X = x0 + (x1 - x0) * hx, Y = y1 - (y1 - y0) * hx;
  const cam = camAt(P.cam, t);
  const [bx0, by0, bx1, by1] = P.box;
  const lab_in = !!P.p.labels_in;   // 28.11: под рамкой подпись ушла бы ниже безопасного кадра — лежит на верхних углах рамки (низ рамки может быть ниже безопасного кадра)
  return (
    <>
      <Mat box={P.box} mat={matOf(P)}>
        <Pic im={P.src!} box={ib} cam={cam} />
        <Pic im={P.src2!} box={ib} cam={cam} clip={up ? `inset(${Y - y0}px 0 0 0)` : `inset(0 ${x1 - X}px 0 0)`} />
        {up ? <div data-wipe="y" style={{ position: 'absolute', left: x0, top: Y - 4, width: x1 - x0, height: 8, background: BRAND.paper2, boxShadow: `0 0 16px ${sh(0.4)}` }} />
          : <div data-wipe="x" style={{ position: 'absolute', left: X - 4, top: y0, width: 8, height: y1 - y0, background: BRAND.paper2, boxShadow: `0 0 16px ${sh(0.4)}` }} />}
      </Mat>
      <div style={{ position: 'absolute', left: up ? (x0 + x1) / 2 - 40 : X - 40, top: up ? Y - 40 : (y0 + y1) / 2 - 40, width: 80, height: 80, borderRadius: '50%', background: BRAND.paper2, boxShadow: frameShadow(0.3),
        display: 'flex', alignItems: 'center', justifyContent: 'center', font: `900 38px/1 ${SANS}`, color: BRAND.ink, transform: up ? 'rotate(90deg)' : undefined }}>‹ ›</div>
      {P.p.labels ? (
        <>
          <div style={{ position: 'absolute', left: bx0 + (lab_in ? matOf(P) + 14 : 20), top: lab_in ? by0 + matOf(P) + 14 : by1 + 14, background: BRAND.paper2, borderRadius: 10, padding: '6px 18px', font: `700 28px/1 ${SANS}`, color: BRAND.ink, boxShadow: frameShadow(0.2), border: `1.5px solid ${BRAND.ink}` }}>
            {P.p.labels[0]}
          </div>
          <div style={{ position: 'absolute', right: 1080 - bx1 + (lab_in ? matOf(P) + 14 : 20), top: lab_in ? by0 + matOf(P) + 14 : by1 + 14, background: BRAND.paper2, borderRadius: 10, padding: '6px 18px', font: `700 28px/1 ${SANS}`, color: BRAND.ink, boxShadow: frameShadow(0.2), border: `1.5px solid ${BRAND.ink}` }}>
            {P.p.labels[1]}
          </div>
        </>
      ) : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Лупа над деталью рисунка: вход каплей 0,25 с, ×2. */
const LoupeK: React.FC<KP> = ({ P, t }) => {
  const [fx, fy] = P.p.point ?? [0.5, 0.4];   // точка детали в долях картинки (не "at": это время начала плана)
  const mag = P.p.mag ?? 2, d = P.p.size ?? 330, at = P.p.loupe_at ?? 0.12;
  const cam = camAt(P.cam, t);
  const [x0, y0, x1, y1] = innerOf(P.box, matOf(P)), bw = x1 - x0, bh = y1 - y0;   // картинка лежит во внутреннем окне рамки
  const im = P.src!;
  const s0 = Math.max(bw / im.w, bh / im.h);
  const dw = im.w * s0 * cam.z, dh = im.h * s0 * cam.z;
  const left = Math.min(0, Math.max(bw - dw, bw / 2 - cam.cx * dw)), top = Math.min(0, Math.max(bh - dh, bh / 2 - cam.cy * dh));
  const X = x0 + left + fx * dw, Y = y0 + top + fy * dh;
  const u = t - at;
  const sc = u <= 0 ? 0 : u < 0.11 ? 1.12 * OUT(u / 0.11) : u < 0.18 ? lerp(1.12, 0.96, (u - 0.11) / 0.07) : u < 0.25 ? lerp(0.96, 1, (u - 0.18) / 0.07) : 1 + 0.015 * Math.sin(u * 3.2);
  const isAcc = !!P.p.accent;
  return (
    <>
      <FramedPic P={P} t={t} />
      {u > 0 ? (
        <div style={{ position: 'absolute', left: X - d / 2, top: Y - d / 2, width: d, height: d, borderRadius: '50%', overflow: 'hidden', transform: `scale(${sc})`,
          boxShadow: `0 0 0 ${d * 0.035}px ${isAcc ? P.accent : BRAND.paper2}, 0 0 0 ${d * 0.05}px ${sh(0.55)}, ${frameShadow(0.6)}` }}>
          <Img src={url(im)} style={{ position: 'absolute', left: d / 2 - fx * dw * mag, top: d / 2 - fy * dh * mag, width: dw * mag, height: dh * mag, maxWidth: 'none', filter: lookOf(im.look) }} />
        </div>
      ) : null}
      {P.p.loupe_chip && u > 0.25 ? (
        // 25.11 (лист r6: «пустой круг на пустом месте не читается»): бумажная фишка у нижнего края лупы — что это за место
        <div style={{ position: 'absolute', left: X - d * 0.5, top: Y + d * 0.5 - 6, transform: 'rotate(-3deg)', background: BRAND.paper2, borderRadius: 10, padding: '8px 20px',
          font: `700 40px/1 ${SANS}`, color: P.accent, boxShadow: frameShadow(0.3), border: `2px solid ${BRAND.ink}`, opacity: clamp01((u - 0.25) / 0.15), whiteSpace: 'nowrap' }}>
          {P.p.loupe_chip}
        </div>
      ) : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** Орбита: 3–6 маленьких кружков-фото едут по кругу (оборот 4–6 с), входят каплей по очереди; колец-линий нет. */
const OrbitK: React.FC<KP> = ({ P, t }) => {
  const S = (P.srcs ?? []).slice(0, 6);
  const [cx, cy] = P.p.center ?? [540, 1000];
  const R = P.p.radius ?? 300, per = P.p.period ?? 5, d = P.p.size ?? 190;
  return (
    <>
      {S.map((im, k) => {
        const u = t - k * 0.09;
        if (u < 0) return null;
        const sc = u < 0.11 ? 1.12 * OUT(u / 0.11) : u < 0.18 ? lerp(1.12, 0.96, (u - 0.11) / 0.07) : u < 0.25 ? lerp(0.96, 1, (u - 0.18) / 0.07) : 1;
        const a = (2 * Math.PI * k) / S.length + (2 * Math.PI * t) / per;
        const x = cx + R * Math.cos(a), y = cy + R * 0.78 * Math.sin(a);
        return (
          <div key={k} style={{ position: 'absolute', left: x - d / 2, top: y - d / 2, width: d, height: d, borderRadius: '50%', overflow: 'hidden', transform: `scale(${sc})`, boxShadow: `0 0 0 6px ${BRAND.paper2}, ${frameShadow(0.3)}`, zIndex: Math.round(y) }}>
            <Pic im={im} box={[0, 0, d, d]} cam={{ cx: 0.5, cy: 0.45, z: 1.15 }} />
          </div>
        );
      })}
      {P.cut ? <div style={{ position: 'absolute', inset: 0, zIndex: Math.round(cy) }}><Mat box={P.box} mat={matOf(P)}><Pic nomo im={P.cut} box={innerOf(P.box, matOf(P))} cam={{ cx: 0.5, cy: 0.5, z: 1 + 0.04 * clamp01(t / P.dur) }} /></Mat></div> : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

/** 27.11: первые кадры, не похожие друг на друга (openings.json; закон — tools/build_video.py). Вид — P.p.open:
 *  photo-full — архивное фото на весь экран, вопрос на бумажной плашке у края (tpos);
 *  clipping — газетная вырезка: серая, рваный край, наклон, шапка "head" набрана кодом;
 *  map — карта, камера (cam) наезжает на точку, булавка и круг-пульс кодом;
 *  hands — фото ложится на стол, руки (cut — PNG с прозрачностью, рисунок Gemini) вводят и убирают его;
 *  comment — наклейка с комментарием зрителя над фото в рамке (формат 09 «ответ на комментарий», 01.12). */
const TORN = 'polygon(0% 2%, 6% 0%, 14% 1.5%, 23% 0%, 33% 1.2%, 44% 0%, 55% 1.6%, 66% 0%, 77% 1.3%, 88% 0%, 100% 1.5%, 99% 14%, 100% 27%, 98.8% 41%, 100% 55%, 99% 69%, 100% 83%, 98.6% 100%, 90% 98.6%, 79% 100%, 68% 98.8%, 57% 100%, 46% 98.5%, 35% 100%, 24% 98.7%, 12% 100%, 0% 98.8%, 1.2% 85%, 0% 71%, 1% 57%, 0% 43%, 1.2% 29%, 0% 15%)';
const Plate: React.FC<KP> = ({ P, t }) => {
  const b = P.text!.box, u = OUT(clamp01((t - 0.02) / 0.3));
  const pad = 26;
  return (
    <div style={{ position: 'absolute', left: b[0] - pad, top: b[1] - pad + (1 - u) * -40, width: b[2] - b[0] + 2 * pad, height: b[3] - b[1] + 2 * pad, opacity: u,
      borderRadius: 16, background: PAPER_MAT, boxShadow: frameShadow(0.5), border: `1.5px solid ${BRAND.ink}` }} />
  );
};
const OpenK: React.FC<KP> = ({ P, t }) => {
  const kind = String(P.p.open);
  const cam = camAt(P.cam, t);
  // 01.12 (формат 09 «ответ»): фото места в рамке (сетка зон), над ним — наклейка с комментарием зрителя (Words, stickerOf)
  if (kind === 'comment') return <><FramedPic P={P} t={t} />{P.text ? <Words P={P} t={t} /> : null}</>;
  if (kind === 'photo-full') {
    return (
      <>
        {P.src ? <Pic im={P.src} box={[0, 0, W, H]} cam={cam} t={t} /> : null}
        <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(180deg, rgba(20,14,8,0.28) 0%, rgba(20,14,8,0) 30%, rgba(20,14,8,0) 70%, rgba(20,14,8,0.28) 100%)' }} />
        {P.text ? <><Plate P={P} t={t} /><Words P={P} t={t} /></> : null}
      </>
    );
  }
  if (kind === 'clipping') {
    const b = P.box, e = OUT(clamp01(t / 0.35));
    const rot = lerp(-6, -2.4, e) + 0.4 * Math.sin(t * 1.2);
    const head = String(P.p.head ?? '');
    const hh = head ? 74 : 0;
    return (
      <>
        <div data-enter={t < MOTION_CHECK.enter ? '1' : undefined} style={{ position: 'absolute', left: b[0], top: b[1], width: b[2] - b[0], height: b[3] - b[1], transform: `translateY(${lerp(120, 0, e)}px) rotate(${rot}deg)`, opacity: clamp01(t / 0.12),
          filter: `drop-shadow(0 22px 26px ${sh(0.42)})` }}>
          <div style={{ position: 'absolute', inset: 0, clipPath: TORN, background: '#E8DFC8', overflow: 'hidden' }}>
            {head ? <div style={{ position: 'absolute', left: 0, right: 0, top: 0, height: hh, borderBottom: `3px double ${BRAND.ink}`, display: 'flex', alignItems: 'center', justifyContent: 'center',
              font: `700 34px/1 ${SERIF}`, letterSpacing: 4, color: BRAND.ink, textTransform: 'uppercase' }}>{head}</div> : null}
            {P.src ? <Pic im={{ ...P.src, look: { gray: 1, sepia: 0.35, ...(P.src.look ?? {}) } }} box={[14, hh + 14, b[2] - b[0] - 14, b[3] - b[1] - 14]} cam={cam} t={t} style={{ mixBlendMode: 'multiply' }} /> : null}
            <div style={{ position: 'absolute', inset: 0, boxShadow: 'inset 0 0 70px rgba(90,60,20,0.35)' }} />
          </div>
        </div>
        {P.text ? <Words P={P} t={t} /> : null}
      </>
    );
  }
  if (kind === 'map') {
    const b = P.box, ib = innerOf(b, matOf(P));
    const cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2 + (P.p.pin_dy ?? 0);
    const pin = OUT(clamp01((t - P.dur * 0.45) / 0.3)), ring = ((t - P.dur * 0.45) % 1.1) / 1.1;
    return (
      <>
        <Mat box={b} mat={matOf(P)}>
          {P.src ? <Pic im={P.src} box={ib} cam={cam} t={t} /> : null}
          {t > P.dur * 0.45 ? (
            <>
              <div style={{ position: 'absolute', left: cx - 70, top: cy - 70, width: 140, height: 140, borderRadius: '50%', border: `6px solid ${P.accent}`, opacity: (1 - ring) * 0.9, transform: `scale(${lerp(0.3, 1.5, ring)})` }} />
              <div style={{ position: 'absolute', left: cx - 22, top: cy - 22 - lerp(80, 0, pin), width: 44, height: 44, borderRadius: '50% 50% 50% 0', background: P.accent, transform: 'rotate(-45deg)', opacity: pin, boxShadow: frameShadow(0.3) }}>
                <div style={{ position: 'absolute', left: 14, top: 14, width: 16, height: 16, borderRadius: '50%', background: BRAND.paper2 }} />
              </div>
            </>
          ) : null}
        </Mat>
        {P.text ? <Words P={P} t={t} /> : null}
      </>
    );
  }
  // hands: фото на столе (рамка), руки (P.cut) заходят снизу, кладут и уходят
  const b = P.box, e = OUT(clamp01(t / 0.45)), away = IN(clamp01((t - 0.9) / 0.5));
  return (
    <>
      <div data-enter={t < MOTION_CHECK.enter ? '1' : undefined} style={{ position: 'absolute', inset: 0, transform: `translateY(${lerp(260, 0, e)}px) rotate(${lerp(4, -1.2, e)}deg)`, transformOrigin: '50% 60%', opacity: clamp01(t / 0.1) }}>
        <Mat box={b} mat={matOf(P)} lift={0.6}>{P.src ? <Pic im={P.src} box={innerOf(b, matOf(P))} cam={cam} t={t} /> : null}</Mat>
      </div>
      {P.cut ? <Pic nomo im={P.cut} box={[0, 0, W, H]} cam={{ cx: 0.5, cy: 0.5, z: 1 }} fit="cover" style={{ transform: `translateY(${lerp(H * 0.45, 0, e) + H * 0.6 * away}px)`, opacity: 1 - away * 0.4 }} /> : null}
      {P.text ? <Words P={P} t={t} /> : null}
    </>
  );
};

const KEYS: Record<string, React.FC<KP>> = {
  slam: SlamK, gather: GatherK, ticker: TickerK, cutout: CutoutK, iris: IrisK, push: PushK, match: MatchK, panels: PanelsK,
  stack: StackK, tilt3d: Tilt3dK, screen: ScreenK, type: TypeK, inline: InlineK, count: CountK, split: SplitK,
  compare: CompareK, loupe: LoupeK, orbit: OrbitK, open: OpenK,
};

/** 26.11: фишка-подпись под рамкой (любой приём, "chip"): бумага, тушь, входит каплей 0,25 с. Место — frameChip (plans.mjs). */
const FrameChip: React.FC<KP> = ({ P, t }) => {
  const r = frameChip(P, t);
  if (!r) return null;
  const u = t - (P.p.chip_at ?? 0.35);
  const sc = u < 0.11 ? 1.1 * OUT(u / 0.11) : u < 0.18 ? lerp(1.1, 0.97, (u - 0.11) / 0.07) : u < 0.25 ? lerp(0.97, 1, (u - 0.18) / 0.07) : 1;
  return (
    <div style={{ position: 'absolute', left: r[0], top: r[1], height: r[3] - r[1], transform: `scale(${sc})`, transformOrigin: '20% 50%', background: BRAND.paper2, borderRadius: 10,
      padding: '0 22px', display: 'flex', alignItems: 'center', font: `700 ${FRAME_CHIP_FONT}px/1 ${SANS}`, color: BRAND.ink, boxShadow: frameShadow(0.25), border: `1.5px solid ${BRAND.ink}`, whiteSpace: 'nowrap' }}>
      {P.p.chip}
    </div>
  );
};

/** 29.11 (zagadka-01): знак музея «Չկա» — аватар канала (content/brand/avatar-1080.png), плитка со скруглением и мягкой тенью;
 *  "logo": "repo:…", "logo_box": [x0, y0, x1, y1] (квадрат), "logo_at" — когда садится (капля, звук — plans.mjs). Это знак, а не картинка-экспонат. */
const Logo: React.FC<KP> = ({ P, t }) => {
  const im = P.p.logo as PImg | undefined;
  if (!im?.path) return null;
  const [x0, y0, x1, y1] = (P.p.logo_box as number[]) ?? [390, 1130, 690, 1430];
  const d = drop(t - (P.p.logo_at ?? 0.5));
  if (d.o <= 0) return null;
  return (
    <div style={{ position: 'absolute', left: x0, top: y0, width: x1 - x0, height: y1 - y0, borderRadius: 34, overflow: 'hidden', opacity: d.o,
      transform: `translateY(${d.y}px) scale(${d.sx}, ${d.sy})`, boxShadow: frameShadow(t < 0.6 ? 1 - t / 0.6 : 0) }}>
      <Img src={staticFile(im.path)} style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
    </div>
  );
};

/** Декор плана: уголки вокруг картинки, мелкая подпись (год, место), номер, пылинки — входят лесенкой. */
const TEXT_ONLY = new Set(['slam', 'gather', 'type', 'count', 'inline', 'orbit']);
const Decor: React.FC<KP> = ({ P, t }) => {
  const dark = P.bleed && !TEXT_ONLY.has(P.key);   // светлый декор — только поверх картинки под обрез; на бумаге — тушь
  return (
  <>
    {P.decor.particles ? <Particles t={t + P.at} seed={P.i + 1} color={dark ? BRAND.paper2 : BRAND.ink} /> : null}
    {P.decor.corners ? <Corners box={P.decor.corners} t={t} r={FRAME_R} gap={FAULT === 'corner' ? CORNER_GAP + 14 : CORNER_GAP} color={dark ? BRAND.paper2 : BRAND.ink} /> : null}
    {P.decor.label ? <Label x={150} y={300} text={P.decor.label} t={t} delay={0.08} color={dark ? BRAND.paper2 : BRAND.ink2} /> : null}
    {P.decor.num ? <Label x={930} y={300} text={P.decor.num} t={t} delay={0.14} color={dark ? BRAND.paper2 : BRAND.ink2} align="right" /> : null}
    <FrameChip P={P} t={t} />
    <Logo P={P} t={t} />
  </>
  );
};

/** Лента огромного слова за планом: тушь 13 %, едет линейно весь план (реф 2) — фон, не главный текст. */
const Lane: React.FC<KP> = ({ P, t }) => {
  const L = P.lane!;
  const x0 = L.dir < 0 ? 40 : -1700;
  return (
    <div data-noaudit="1" style={{ position: 'absolute', left: x0, top: L.y - L.size * 0.55, whiteSpace: 'nowrap', font: `${TYPE.big.weight} ${L.size}px/1.1 ${SANS}`, color: BRAND.ink, opacity: L.o,
      transform: `translateX(${L.dir * L.speed * t}px)` }}>{`${L.word}   ${L.word}   ${L.word}`}</div>
  );
};

/** Один план во времени t (секунды от его начала): вход (маска / сдвиг), тело приёма, уход (пролёт / сплющивание). */
const Body: React.FC<KP> = ({ P, t }) => {
  const K = KEYS[P.key];
  let tf = '', o = 1, blur = 0, clip: string | undefined;
  const ti = P.tin, to = P.tout;
  if (t < ti.dur && ti.type !== 'cut') {
    const e = ti.type === 'iris' ? OUT(clamp01(t / ti.dur)) : OUT(clamp01(t / ti.dur));
    if (ti.type === 'iris') clip = `circle(${lerp(0, 2250, e)}px at ${ti.cx ?? 540}px ${ti.cy ?? 960}px)`;
    else if (ti.type === 'slide') { const dx = ti.dir === 'right' ? -W : ti.dir === 'up' ? 0 : W, dy = ti.dir === 'up' ? H : 0; tf += `translate(${dx * (1 - e)}px, ${dy * (1 - e)}px) `; blur += 14 * (1 - e); }
    else if (ti.type === 'zoomin') { tf += `scale(${lerp(1.35, 1, e)}) `; blur += 10 * (1 - e); }
    else if (ti.type === 'fade') o *= clamp01(t / ti.dur);
    else if (ti.type === 'wipe') clip = `inset(0 ${(1 - e) * 100}% 0 0)`;
  }
  const te = P.dur - to.dur;
  if (to.type !== 'cut' && t > te) {
    const q = IN(clamp01((t - te) / to.dur));
    if (to.type === 'zoom') { tf = `translate(${to.cx ?? 540}px, ${to.cy ?? 960}px) scale(${lerp(1, P.p.out_zoom ?? 3, q)}) translate(${-(to.cx ?? 540)}px, ${-(to.cy ?? 960)}px) ` + tf; blur += 8 * q; }
    else if (to.type === 'squash') { tf = `translate(540px, 960px) scale(1, ${lerp(1, 0.7, q)}) translate(-540px, -960px) ` + tf; blur += 10 * q; o *= 1 - q; }
    else if (to.type === 'slide') { const dx = to.dir === 'right' ? W : to.dir === 'up' ? 0 : -W, dy = to.dir === 'up' ? -H : 0; tf = `translate(${dx * q}px, ${dy * q}px) ` + tf; blur += 12 * q; }
  }
  if (t > P.dur && to.type === 'zoom') return null;
  // всё поле плана плывёт: 30 px вверх, масштаб 1 → 1,04; "float": false — стоит.
  // 18.11 v3c (отзыв на v3b: «проезд влево-вправо почти в каждом кадре»): вбок поле больше не плывёт — FLOAT в plans.mjs (dx 0), числа те же
  const u = clamp01(t / Math.max(0.3, P.dur)), fl = P.p.float === false ? 0 : 1;
  const z0 = P.bleed ? 1.06 : 1;   // картинка под обрез: запас масштаба, чтобы сдвиг не открыл край бумаги
  const base = fl ? `translate(540px, 960px) translate(0px, ${-30 * u}px) scale(${z0 + 0.04 * u}) translate(-540px, -960px)` : '';
  return (
    <div data-body="1" data-plan={P.id} data-trans={tf || clip || o < 1 ? '1' : undefined} style={{ position: 'absolute', inset: 0, transform: tf || undefined, transformOrigin: '0 0', opacity: o, filter: blur > 0.3 ? `blur(${blur}px)` : undefined, clipPath: clip, overflow: 'hidden' }}>
      {P.lane ? <Lane P={P} t={t} /> : null}
      <div style={{ position: 'absolute', inset: 0, transform: base || undefined, transformOrigin: '0 0' }}>
        {K ? <K P={P} t={t} /> : null}
        <Decor P={P} t={t} />
      </div>
    </div>
  );
};

/** Размытие движения на пролётах: план рисуется N раз в моменты внутри кадра (затвор 360°) с прозрачностью 1/(k+1) — честное среднее. */
export const PlanView: React.FC<{ P: PlanP; T: number; fps: number }> = ({ P, T, fps }) => {
  const t = T - P.at;
  if (t < 0 || T > P.vis) return null;
  FAULT = P.frame_fault;
  MFAULT = P.motion_fault;
  const on = P.blur.some(([a, b]) => t >= a && t <= b);
  if (!on) return <Body P={P} t={t} />;
  const N = 6, span = 1 / fps;
  return (
    <>
      {Array.from({ length: N }, (_, k) => (
        <div key={k} data-fly="1" style={{ position: 'absolute', inset: 0, opacity: 1 / (k + 1) }}>
          <Body P={P} t={t - span + (span * k) / (N - 1)} />
        </div>
      ))}
    </>
  );
};
