// A16 раскладка «Кинетика» (kinetic, эскиз B10-3): слово голоса — главный герой кадра, огромное, вытянутое по высоте;
// настоящая картинка видна ВНУТРИ букв (HTML-картинка, обрезанная SVG-маской из букв — clip-path, ничего не дорисовано).
// Новое слово — вход из глубины 0,92 → 1 (v5 16.12; удар 1,12 → 1 выносил буквы за зону); буквы могут падать по одной (drop), число — бежать счётчиком (count);
// финал — камера влетает в букву, и буква раскрывается в полный кадр картинки. Под словом — мягкая многослойная тень букв,
// за словом — та же картинка, сильно размытая и светлая (поле не пустое). Звук на каждом слове/падении/счётчике/влёте — tools/layouts.py.
//
// props: {
//   words: [{ text, at, src? | fill?: "accent"|"ink", focus?, over? (строка над словом), drop? (с от at: буквы падают), count?: [от, до] }],
//   final?: { at, word, src, focus?, letter? (номер буквы, в которую влетаем; по умолчанию 1), text? (строка поверх раскрытой картинки) },
//   box?: [x0, y0, x1, y1]  — место слова (по умолчанию 110, 390, 840, 1120: зона TikTok левее кнопок и над субтитрами kit)
//   v4 Конд (15.12, приёмы эталонов Нарека report/refs/narek-README.md):
//   tone?: "dark" — смена полярности (приём 2): угольная стена, светлая тушь, охра вместо акцента;
//   grid?: true, index?: "A | B | C" — чертёжная сетка и мелкий индекс (приём 1); gobo?: true — свет окна на стене (приём 5);
//   слово: note? — третья гарнитура (засечный курсив) под словом, чуть наезжает (приём 3 «3 шрифта»); over проявляется из размытия
//   слева направо (приём 6); snap?: true — вход рывком 0,18 с: наклон 6° → 0, масштаб 0,94 → 1 (v5; было 1,08), размытие 5 → 0 (приём 8);
//   countDur? — счётчик бежит столько секунд (по умолчанию 0,55); bokeh? — огромный размытый повтор слова у нижнего края (Z+1, приём 5)
// }
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { measure, FitBlock } from '../kit/fit';
import { camEase } from '../kit/looks/spec';
import { SPProps, useLayoutFonts, W, H, ACC, INK, LIGHT_INK, SANS, SERIF, Photo, Wall, Grid, Gobo, DARK_ACC, ZONE, enter, ramp, smooth } from './common';

type Word = { text: string; at: number; src?: string; fill?: 'accent' | 'ink'; focus?: [number, number]; over?: string; drop?: number; count?: [number, number];
  note?: string; snap?: boolean; countDur?: number; bokeh?: string };
type Final = { at: number; word: string; src: string; focus?: [number, number]; letter?: number; text?: string };

const CAP = 0.74;   // высота заглавной армянской буквы Noto Sans Armenian Black — доля кегля

const geom = (text: string, box: number[]) => {
  const [x0, y0, x1, y1] = box;
  const bw = x1 - x0, bh = y1 - y0;
  const w100 = Math.max(1, measure(text, SANS, 900, 100));
  const fs = Math.min(bw * 0.98 / w100 * 100, bh / CAP);
  const sy = Math.max(1, Math.min(2.0, (bh * 0.92) / (CAP * fs)));
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const chars = Array.from(text);
  const tw = measure(text, SANS, 900, fs);
  const left = cx - tw / 2, base = cy + CAP * fs / 2;
  const xs = chars.map((_, i) => left + measure(chars.slice(0, i).join(''), SANS, 900, fs));
  const ws = chars.map((ch) => measure(ch, SANS, 900, fs));
  return { fs, sy, cx, cy, chars, xs, ws, base, tw };
};

// буквы слова в координатах кадра; растяжка по высоте вокруг центра, удар-пружина (s), падение букв (drop)
// v4 Конд (15.12): преобразование — у каждой буквы, без обёртки <g>: внутри <clipPath> группа по стандарту SVG не допускается,
// и Chrome молча не резал картинку буквами (в буквах было пусто — картинки не было видно)
const Letters: React.FC<{ g: ReturnType<typeof geom>; s: number; fill: string; tl: number; drop?: number; z?: number; fx?: number; fy?: number }> = ({ g, s, fill, tl, drop, z = 1, fx = 0, fy = 0 }) => {
  const outer = `translate(${fx} ${fy}) scale(${z}) translate(${-fx} ${-fy}) translate(${g.cx} ${g.cy}) scale(${s} ${s * g.sy}) translate(${-g.cx} ${-g.cy})`;
  return (
    <>
      {g.chars.map((ch, i) => {
        const td = drop === undefined ? -1 : tl - (drop + i * 0.07);
        const tr = td > 0 ? ` translate(0 ${(2400 * td * td).toFixed(1)}) rotate(${(td * 60 * (i % 2 ? 1 : -1)).toFixed(2)} ${g.xs[i] + g.ws[i] / 2} ${g.base})` : '';
        return <text key={i} x={g.xs[i]} y={g.base} transform={outer + tr} fill={fill} fontFamily={SANS} fontWeight={900} fontSize={g.fs}>{ch}</text>;
      })}
    </>
  );
};

const WordView: React.FC<{ w: Word; id: string; tl: number; fps: number; box: number[]; z?: number; letter?: number; dark?: boolean }> = ({ w, id, tl, fps, box, z = 1, letter, dark }) => {
  let text = w.text;
  if (w.count) text = String(Math.round(w.count[0] + (w.count[1] - w.count[0]) * camEase(ramp(tl, 0, w.countDur ?? 0.55))));
  const g = geom(w.count ? String(Math.max(Math.abs(w.count[0]), Math.abs(w.count[1]))) : text, box);
  // счётчик: кегль — по самому длинному числу (кегль не прыгает), буквы — текущего числа
  const tch: string[] = Array.from(text);
  const tl0 = g.cx - measure(text, SANS, 900, g.fs) / 2;
  const gg = w.count ? { ...g, chars: tch, xs: tch.map((_c, i) => tl0 + measure(tch.slice(0, i).join(''), SANS, 900, g.fs)),
    ws: tch.map((c) => measure(c, SANS, 900, g.fs)) } : g;
  // v5 Конд (16.12): вход «из глубины» 0,92 → 1 вместо удара 1,12 → 1 — на ударе буквы выходили за зону TikTok и под кнопки (аудит v4/v5, 0–0,2 с)
  const s = w.count ? 1 : 0.92 + 0.08 * Math.min(1, enter(tl, 0, fps, 0, 0.55));
  const li = Math.max(0, Math.min(gg.chars.length - 1, letter ?? 1));
  const fx = gg.xs[li] + gg.ws[li] * 0.5, fy = gg.cy;
  const falling = w.drop !== undefined && tl > w.drop;
  const free = falling || z > 1.01;      // падающие буквы и влёт в букву — уже не текст для чтения: аудит зоны их не меряет
  const fill = w.fill === 'accent' ? (dark ? DARK_ACC : ACC) : w.fill === 'ink' ? (dark ? LIGHT_INK : INK) : null;
  // приём 6/8: слово выходит из размытия; snap — рывок 0,18 с (наклон, масштаб, размытие), без отскока
  const sn = w.snap ? smooth(ramp(tl, 0, 0.18)) : 1;
  // счётчик не размывается: он с кадра 0 — кадр-постер и обложка должны быть резкими
  const bl = w.count ? 0 : (w.snap ? (1 - sn) * 5 : 0) + (1 - smooth(ramp(tl, 0, 0.16))) * 7;
  const wrap: React.CSSProperties = { position: 'absolute', left: 0, top: 0, width: W, height: H, transformOrigin: `${g.cx}px ${g.cy}px`,
    transform: w.snap && sn < 1 ? `rotate(${(6 * (1 - sn)).toFixed(2)}deg) scale(${(1 - 0.06 * (1 - sn)).toFixed(4)})` : undefined,
    filter: bl > 0.05 && !free ? `blur(${bl.toFixed(2)}px)` : undefined };
  const overA = smooth(ramp(tl, 0.06, 0.3));
  const noteA = smooth(ramp(tl, 0.32, 0.3));
  // v4 Конд (15.12): проверка букв по их настоящей геометрии (кегль, растяжка sy, удар s, рывок snap), а не по em-рамке строки:
  // у огромного растянутого слова em-рамка на сотни px больше видимых букв, и покадровый аудит ловил «вне зоны» там, где букв нет.
  // Буквы вне зоны TikTok / под кнопками / на строке over или note → data-fit-fail (аудит: красная сборка)
  const kk = s * (w.snap ? 1 - 0.06 * (1 - sn) : 1);
  const gw = measure(text, SANS, 900, gg.fs) * kk, top = gg.cy + (gg.base - CAP * gg.fs - gg.cy) * gg.sy * kk, bot = gg.cy + (gg.base + 0.22 * gg.fs - gg.cy) * gg.sy * kk;
  const gx0 = gg.cx - gw / 2, gx1 = gg.cx + gw / 2;
  const OVER_Y = box[1] - 150, OVER_H = 82;
  const bad = free ? '' : [gx0 < ZONE.x0 - 1.5 || gx1 > ZONE.x1 + 1.5 || top < ZONE.y0 - 1.5 || bot > ZONE.y1 + 1.5 ? 'вне зоны TikTok' : '',
    bot > ZONE.btnY && gx1 > ZONE.btnX + 1.5 ? 'под кнопками' : '',
    w.over && overA >= 0.08 && top < OVER_Y + OVER_H ? 'налезает на over' : '',
    w.note && noteA >= 0.08 && bot > box[3] - 6 + 8 ? 'налезает на note' : ''].filter(Boolean).join(', ');
  return (
    <div style={wrap}>
      {bad ? <div data-fit-fail={`буквы «${text.slice(0, 12)}»: ${bad}`} style={{ position: 'absolute', left: gx0, top, width: gw, height: bot - top }} /> : null}
      {/* тень букв: контактная + длинная мягкая (те же слои, что у отпечатков «Галереи») */}
      {/* буквы меряет проверка выше по глифам (data-fit-fail), em-рамку SVG-текста аудит не берёт; копия букв в clipPath — тем более */}
      <svg width={W} height={H} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }} data-noaudit="">
        <defs>
          <filter id={`${id}-sh`} x="-20%" y="-20%" width="140%" height="160%">
            <feDropShadow dx={0} dy={2} stdDeviation={2} floodColor="rgb(40,30,20)" floodOpacity={0.3} />
            <feDropShadow dx={0} dy={18} stdDeviation={16} floodColor="rgb(40,30,20)" floodOpacity={0.2} />
            <feDropShadow dx={0} dy={60} stdDeviation={44} floodColor="rgb(40,30,20)" floodOpacity={0.22} />
          </filter>
          <clipPath id={`${id}-clip`} clipPathUnits="userSpaceOnUse">
            <Letters g={gg} s={s} fill="#fff" tl={tl} drop={w.drop} z={z} fx={fx} fy={fy} />
          </clipPath>
        </defs>
        <g filter={`url(#${id}-sh)`}>
          <Letters g={gg} s={s} fill={fill || 'rgb(232,228,220)'} tl={tl} drop={w.drop} z={z} fx={fx} fy={fy} />
        </g>
      </svg>
      {!fill && w.src ? (
        <div data-noaudit="" style={{ position: 'absolute', left: 0, top: 0, width: W, height: H, clipPath: `url(#${id}-clip)` }}>
          <Photo src={w.src} focus={w.focus} grade="contrast(1.06) saturate(0.95)" />
        </div>
      ) : null}
      {w.over && !free ? (
        <FitBlock text={w.over} x={box[0]} y={box[1] - 100} w={box[2] - box[0]} family={SANS} size={60} weight={500} color={dark ? LIGHT_INK : INK} maxLines={1}
          style={{ opacity: overA, filter: overA < 1 ? `blur(${((1 - overA) * 6).toFixed(2)}px)` : undefined,
            clipPath: overA < 1 ? `inset(0 ${((1 - overA) * 100).toFixed(1)}% 0 0)` : undefined }} />
      ) : null}
      {w.note && !free ? (
        <FitBlock text={w.note} x={box[0]} y={box[3] - 6} w={box[2] - box[0]} family={SERIF} size={66} weight={500} color={dark ? DARK_ACC : ACC} maxLines={1}
          style={{ fontStyle: 'italic', opacity: noteA, transform: `translateY(${((1 - noteA) * 14).toFixed(1)}px)`,
            filter: noteA < 1 ? `blur(${((1 - noteA) * 5).toFixed(2)}px)` : undefined }} />
      ) : null}
    </div>
  );
};

// приём 5 (Z+1): огромный размытый повтор слова у нижнего края кадра, плывёт быстрее сцены — «объектив», а не текст для чтения
const Bokeh: React.FC<{ text: string; t: number; dark?: boolean }> = ({ text, t, dark }) => (
  <div data-noaudit="" style={{ position: 'absolute', left: -200 + t * 46, top: 1480, whiteSpace: 'nowrap', fontFamily: SANS, fontWeight: 900, fontSize: 420,
    color: dark ? 'rgba(217,164,106,0.30)' : 'rgba(142,59,46,0.22)', filter: 'blur(16px)', pointerEvents: 'none' }}>{text}</div>
);

export const Kinetic: React.FC<SPProps> = (P) => {
  useLayoutFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const box: number[] = P.box || [110, 390, 840, 1120];
  const dark = P.tone === 'dark';
  const words: Word[] = (P.words || []).slice().sort((a: Word, b: Word) => a.at - b.at);
  const fin: Final | undefined = P.final;
  const finAt = fin ? Number(fin.at) : 1e9;
  const cur = t >= finAt ? null : [...words].reverse().find((w) => t >= w.at) || words[0];
  const bg = (t >= finAt ? fin?.src : cur?.src) || words.find((w) => w.src)?.src;
  const tl = t - (t >= finAt ? finAt : cur?.at ?? 0);
  // финал: слово с картинкой → влёт в букву (зум до ×26) → картинка во весь кадр
  const z = t >= finAt ? 1 + 25 * Math.pow(camEase(ramp(tl, 0.45, 0.65)), 2) : 1;
  const open = t >= finAt ? smooth(ramp(tl, 0.8, 0.25)) : 0;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <Wall dark={dark} />
      {bg ? <div style={{ position: 'absolute', inset: -60, opacity: dark ? 0.26 : 0.2 }}><Photo src={bg} grade={dark ? 'blur(36px) saturate(0.7) brightness(0.55)' : 'blur(36px) saturate(0.6) brightness(1.15)'} /></div> : null}
      {dark ? null : <AbsoluteFill style={{ background: 'radial-gradient(ellipse 80% 55% at 50% -5%, rgba(255,255,255,0.45), rgba(255,255,255,0) 70%)' }} />}
      {P.gobo ? <Gobo t={t} dark={dark} /> : null}
      {P.grid ? <Grid dark={dark} index={P.index} t={t} cy={(box[1] + box[3]) / 2} /> : null}
      {(() => { // размытый повтор держится и во время влёта в букву, пока картинка не раскрылась
        const bw = t < finAt ? cur : words[words.length - 1];
        return bw?.bokeh && open < 1 ? <Bokeh text={bw.bokeh} t={t - bw.at} dark={dark} /> : null;
      })()}
      {cur ? <WordView key={`w${words.indexOf(cur)}`} w={cur} id={`kw${words.indexOf(cur)}`} tl={tl} fps={fps} box={box} dark={dark} /> : null}
      {fin && t >= finAt ? (
        <>
          <WordView w={{ text: fin.word, at: finAt, src: fin.src, focus: fin.focus }} id="kfin" tl={tl} fps={fps} box={box} z={z} letter={fin.letter ?? 1} dark={dark} />
          {open > 0 ? (
            <div style={{ position: 'absolute', inset: 0, opacity: open }}>
              <Photo src={fin.src} focus={fin.focus} />
              <AbsoluteFill style={{ background: 'linear-gradient(rgba(20,16,12,0.45), rgba(20,16,12,0) 32%)' }} />
            </div>
          ) : null}
          {fin.text && open > 0.6 ? (
            <FitBlock text={fin.text} x={ZONE.x0} y={300} w={730} family={SERIF} size={62} weight={600} color={LIGHT_INK} maxLines={2}
              style={{ opacity: smooth(ramp(tl, 1.0, 0.3)), textShadow: '0 2px 18px rgba(0,0,0,0.55), 0 1px 3px rgba(0,0,0,0.6)' }} />
          ) : null}
        </>
      ) : null}
    </AbsoluteFill>
  );
};
