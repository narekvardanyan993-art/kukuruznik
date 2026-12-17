// Номера ролика «Крытый рынок» (сцена content/scenes/g-market.json, 17.12). Всё видимое на снимках — свободные фото Wikimedia Commons
// (work/archive-pool/market.md → public/market/); код только двигает, режет и кладёт поверх типографику и плашки (CLAUDE.md §4, ролики).
// Здание не дорисовано: трещина — разрез того же фото на две части, письмо — бумажная плашка с текстом, без рисунка здания.
import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { SPProps, useSPFonts, clamp01, ease, lerp } from './common';
import { FitBlock } from '../kit/fit';
import { SERIF, SANS, LOOK, RUST } from '../kit/core';

const LIGHT = '#F7F3EA';
const SHADOW_TXT = '0 2px 16px rgba(0,0,0,0.55), 0 1px 3px rgba(0,0,0,0.6)';
const reveal = (t: number, at: number, d = 0.45) => clamp01((t - at) / d);
const Rev: React.FC<{ k: number; children: React.ReactNode; dy?: number }> = ({ k, children, dy = 12 }) => {
  const e = ease(k);
  return <div style={{ opacity: e, filter: e < 1 ? `blur(${((1 - e) * 7).toFixed(2)}px)` : undefined, transform: `translateY(${((1 - e) * dy).toFixed(1)}px)` }}>{children}</div>;
};

// фото cover на весь кадр 1080×1920 с зумом z к точке (u, v)
const Cover: React.FC<{ src: string; w: number; h: number; z: number; u: number; v: number; style?: React.CSSProperties }> = ({ src, w, h, z, u, v, style }) => {
  const s = Math.max(1080 / w, 1920 / h) * z;
  const pw = w * s, ph = h * s;
  let x = 540 - u * pw, y = 960 - v * ph;
  x = Math.min(0, Math.max(1080 - pw, x)); y = Math.min(0, Math.max(1920 - ph, y));
  return <Img src={staticFile(src)} style={{ position: 'absolute', left: x, top: y, width: pw, height: ph, maxWidth: 'none', ...style }} />;
};

// печать: входит с лёгким «садится» (1.12 → 1), поворот фиксированный
const Stamp: React.FC<{ text: string; sub?: string; x: number; y: number; w: number; k: number; rot?: number; color?: string }> = ({ text, sub, x, y, w, k, rot = -6, color = RUST }) => {
  const e = ease(k);
  const sc = 1.12 - 0.12 * e;
  return (
    <div data-text-group={`stamp-${text}`} style={{ position: 'absolute', left: x, top: y, width: w, opacity: e, transform: `rotate(${rot}deg) scale(${sc.toFixed(3)})`, transformOrigin: '50% 50%' }}>
      <div style={{ position: 'relative', width: w, height: sub ? 200 : 150, border: `6px solid ${color}`, borderRadius: 14, background: 'rgba(247,243,234,0.92)',
        boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 12px 26px rgba(40,30,20,0.3)' }}>
        <FitBlock text={text} x={24} y={sub ? 18 : 26} w={w - 48} family={SANS} size={84} weight={900} color={color} maxLines={1} align="center" lineHeight={1.05} />
        {sub ? <FitBlock text={sub} x={24} y={120} w={w - 48} family={SERIF} size={52} weight={600} color={color} maxLines={1} align="center" /> : null}
      </div>
    </div>
  );
};

// ---------- 1. «Բայց երբ շուկան գնեց… ներսում սկսեցին ջարդել»: светлый зал рынка (2009) на весь кадр; на «գնեց» ложится печать
// «ՎԱՃԱՌՎԱԾ · 2012»; на «ջարդել» снимок трескается по ломаной линии — две половины того же фото расходятся, между ними темно ----------
const CRACK: [number, number][] = [[560, 0], [520, 260], [600, 470], [500, 720], [590, 960], [480, 1210], [570, 1450], [510, 1700], [560, 1920]];
export const MarketBreak: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const soldAt = Number(P.soldAt ?? 0.6), breakAt = Number(P.breakAt ?? 2.4);
  // А4 (17.12, нейтрально): mode "dim" — без трещины и дрожи: на «վերակառուցում» низ зала с прилавками уходит в тень, светлый свод остаётся
  const dim = P.mode === 'dim';
  const soldText = String(P.soldText ?? 'ՎԱՃԱՌՎԱԾ'), soldSub = String(P.soldSub ?? '2012'), afterText = String(P.afterText ?? 'ջարդում են');
  if (!ok) return <AbsoluteFill style={{ background: '#16130F' }} />;
  const z = 1.0 + 0.05 * ease(t / Math.max(0.8, breakAt));              // подход к залу до трещины, потом стоп
  const br = dim ? 0 : ease(clamp01((t - breakAt) / 0.55));
  const dk = dim ? ease(clamp01((t - breakAt) / 0.9)) : 0;
  const shake = !dim && t > breakAt && t < breakAt + 0.18 ? Math.sin(t * 90) * 4 * (1 - (t - breakAt) / 0.18) : 0;
  const left = 'polygon(0 0, ' + CRACK.map(([x, y]) => `${x}px ${y}px`).join(', ') + ', 0 1920px)';
  const right = 'polygon(1080px 0, ' + CRACK.map(([x, y]) => `${x}px ${y}px`).join(', ') + ', 1080px 1920px)';
  const photo = (clip: string, dx: number, rot: number) => (
    <div style={{ position: 'absolute', inset: 0, clipPath: clip, transform: `translateX(${(dx + shake).toFixed(1)}px) rotate(${rot.toFixed(2)}deg)`, transformOrigin: '50% 100%' }}>
      <Cover src="market/hall2009.jpg" w={1920} h={1439} z={z} u={0.5} v={0.45} />
      <AbsoluteFill style={{ background: 'linear-gradient(rgba(12,10,8,0.55), rgba(12,10,8,0.1) 30%, rgba(12,10,8,0) 55%, rgba(12,10,8,0.35) 100%)' }} />
      {dk > 0 ? <AbsoluteFill style={{ opacity: dk, background: `linear-gradient(rgba(14,12,10,0) 30%, rgba(14,12,10,0.78) 52%, rgba(14,12,10,0.94) 70%)` }} /> : null}
    </div>
  );
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#120F0C' }}>
      {photo(left, -42 * br, -1.2 * br)}
      {photo(right, 42 * br, 1.2 * br)}
      {P.hallText !== '' && <Rev k={reveal(t, 0.05)}>
        <FitBlock text="շուկա · 2009" x={110} y={300} w={560} family={SERIF} size={64} weight={600} color={LIGHT} maxLines={1} align="left"
          style={{ textShadow: SHADOW_TXT, fontStyle: 'italic' }} />
      </Rev>}
      {t >= soldAt && <Stamp text={soldText} sub={soldSub} x={250} y={560} w={580} k={reveal(t, soldAt, 0.4)} />}
      {t >= breakAt && afterText !== '' && (
        <Rev k={reveal(t, breakAt + 0.15, 0.4)}>
          <FitBlock text={afterText} x={110} y={1000} w={dim ? 720 : 520} family={SANS} size={86} weight={900} color={LIGHT} maxLines={1} align="left"
            style={{ textShadow: SHADOW_TXT }} />
        </Rev>
      )}
    </AbsoluteFill>
  );
};

// ---------- 2. «Ութ կազմակերպություն բաց նամակ գրեց։ Չօգնեց։»: на тёмном размытом фасаде (2014, кран за зданием) ложится лист
// «Բաց նամակ»; по одной встают 8 строк подписей, крупный счёт 1 → 8; на «Չօգնեց» лист тускнеет и проседает, печать «ՉՕԳՆԵՑ» ----------
export const MarketLetter: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const letterAt = Number(P.letterAt ?? 0.1), signFrom = Number(P.signFrom ?? 0.5), signDur = Number(P.signDur ?? 1.6), failAt = Number(P.failAt ?? 2.6);
  // А4 (17.12, нейтрально): failAt < 0 — без печати «ՉՕԳՆԵՑ» и без тускнения; title — заголовок листа; forText на forAt — строка «зачем» под листом
  const noFail = failAt < 0;
  const title = String(P.title ?? 'Բաց նամակ'), forText = P.forText ? String(P.forText) : '', forAt = Number(P.forAt ?? 2.2);
  if (!ok) return <AbsoluteFill style={{ background: '#16130F' }} />;
  const n = t < signFrom ? 0 : Math.max(1, Math.min(8, 1 + Math.floor(8 * clamp01((t - signFrom) / signDur))));
  const fail = noFail ? 0 : ease(clamp01((t - failAt) / 0.5));
  const lk = ease(reveal(t, letterAt, 0.5));
  const L = { x: 150, y: 470, w: 680, h: 760 };   // правый край 830 — левее кнопок TikTok (x ≤ 840 на высоте 820–1440)
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#16130F' }}>
      <Cover src="market/crane2014.jpg" w={1920} h={1280} z={1.08 + 0.03 * ease(t / 4)} u={0.45} v={0.4} style={{ filter: 'blur(14px) brightness(0.55) saturate(0.7)' }} />
      <AbsoluteFill style={{ background: 'linear-gradient(rgba(12,10,8,0.5), rgba(12,10,8,0.15) 40%, rgba(12,10,8,0.5) 100%)' }} />
      <div data-text-group="letter-count">
        <Rev k={reveal(t, signFrom, 0.3)}>
          <FitBlock text={String(Math.max(1, n))} x={120} y={300} w={150} family={SANS} size={150} weight={900} color={'#E8B57A'} maxLines={1} align="left" lineHeight={1.0}
            style={{ opacity: n > 0 ? 1 : 0 }} />
          <FitBlock text="կազմակերպություն" x={270} y={344} w={560} family={SERIF} size={60} weight={500} color={LIGHT} maxLines={1} align="left"
            style={{ fontStyle: 'italic', opacity: n > 0 ? 1 : 0 }} />
        </Rev>
      </div>
      <div style={{ position: 'absolute', left: L.x, top: L.y, width: L.w, height: L.h, opacity: lk * (1 - 0.35 * fail),
        transform: `translateY(${((1 - lk) * 40 + fail * 26).toFixed(1)}px) rotate(${(-1.2 + 0.8 * fail).toFixed(2)}deg)`, background: '#FBFAF7',
        filter: fail > 0 ? `grayscale(${(fail * 0.6).toFixed(2)})` : undefined,
        boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 14px 26px rgba(40,30,20,0.25), 0 50px 90px rgba(0,0,0,0.4)' }}>
        <FitBlock text={title} x={56} y={44} w={L.w - 112} family={SERIF} size={78} weight={600} color={LOOK.white} maxLines={1} align="left" />
        <div style={{ position: 'absolute', left: 56, top: 150, width: 90, height: 4, background: LOOK.accent }} />
        {Array.from({ length: 8 }, (_, i) => {
          const at = signFrom + (signDur * i) / 8;
          const k = clamp01((t - at) / 0.18);
          const y = 196 + i * 68;
          return (
            <div key={i} style={{ position: 'absolute', left: 56, top: y, width: L.w - 112, height: 56, opacity: k > 0 ? 1 : 0.18 }}>
              <FitBlock text={String(i + 1)} x={0} y={0} w={64} family={SANS} size={48} weight={700} color={LOOK.white} maxLines={1} align="left" />
              <div style={{ position: 'absolute', left: 74, top: 40, height: 3, width: (L.w - 112 - 74) * (0.45 + 0.4 * ((i * 37) % 10) / 10) * ease(k), background: 'rgba(31,24,19,0.75)', borderRadius: 2 }} />
              <div style={{ position: 'absolute', left: 74, top: 46, height: 1, width: L.w - 112 - 74, background: 'rgba(31,24,19,0.18)' }} />
            </div>
          );
        })}
      </div>
      {!noFail && t >= failAt && <Stamp text="ՉՕԳՆԵՑ" x={260} y={1030} w={480} k={reveal(t, failAt, 0.4)} rot={-8} />}
      {forText && t >= forAt && (
        <Rev k={reveal(t, forAt, 0.4)}>
          <FitBlock text={forText} x={150} y={1262} w={680} family={SERIF} size={62} weight={600} color={'#E8B57A'} maxLines={1} align="left"
            style={{ textShadow: SHADOW_TXT, fontStyle: 'italic' }} />
        </Rev>
      )}
    </AbsoluteFill>
  );
};

// ---------- 3. А4 (17.12) «Ճակատը տեղում է։ Ձեռագիր գները՝ ոչ։»: фасад 2023 на весь кадр (крыша срезана кадром), подпись «ճակատը՝ տեղում»;
// на «գները» въезжает карточка-отпечаток с ценниками от руки (фото 2010, тот же снимок прилавка); на «ոչ» карточка бледнеет: серая, прозрачная,
// размытая, и уходит вниз — «цен от руки больше нет». Ничего не дорисовано: оба снимка — Commons, код двигает, режет и смешивает ----------
const Crop: React.FC<{ src: string; box: [number, number, number, number]; w: number; h: number }> = ({ src, box, w, h }) => {
  const [x0, y0, x1] = box;
  const s = w / (x1 - x0);
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      <Img src={staticFile(src)} style={{ position: 'absolute', left: -x0 * s, top: -y0 * s, width: 1920 * s, maxWidth: 'none' }} />
    </div>
  );
};
export const MarketPrice: React.FC<SPProps> = (P) => {
  const ok = useSPFonts();
  const f = useCurrentFrame();
  const fps = P.fps || 60;
  const t = f / fps;
  const facadeAt = Number(P.facadeAt ?? 0.2), priceAt = Number(P.priceAt ?? 1.8), fadeAt = Number(P.fadeAt ?? 3.0);
  if (!ok) return <AbsoluteFill style={{ background: '#16130F' }} />;
  const z = 1.45 + 0.04 * ease(clamp01(t / Math.max(1, priceAt)));      // медленный подход к арке до карточки, потом стоп; ×1,45 — крыша с фигурами за кадром
  const ck = ease(reveal(t, priceAt, 0.5));
  const fd = ease(clamp01((t - fadeAt) / 0.8));
  const C = { x: 250, y: 580, w: 540, h: 540 };   // карточка 580–1190 (+24 при уходе), строка «գները՝ ոչ» под ней 1300–1410 (зона TikTok)
  return (
    <AbsoluteFill style={{ overflow: 'hidden', background: '#16130F' }}>
      <Cover src="market/facade2023.jpg" w={1920} h={1280} z={z} u={0.5} v={0.9} />
      <AbsoluteFill style={{ background: 'linear-gradient(rgba(12,10,8,0.55), rgba(12,10,8,0.12) 30%, rgba(12,10,8,0) 55%, rgba(12,10,8,0.45) 100%)' }} />
      {P.facadeText !== '' && <Rev k={reveal(t, facadeAt, 0.4)}>
        <FitBlock text={String(P.facadeText ?? 'ճակատը՝ տեղում')} x={110} y={300} w={720} family={SERIF} size={84} weight={600} color={LIGHT} maxLines={1} align="left"
          style={{ textShadow: SHADOW_TXT }} />
      </Rev>}
      {t >= priceAt && (
        <div style={{ position: 'absolute', left: C.x, top: C.y, width: C.w, height: C.h + 70, background: '#FBFAF7', padding: 0,
          opacity: ck * (1 - 0.82 * fd), transform: `translateY(${((1 - ck) * 60 + fd * 24).toFixed(1)}px) rotate(${(-3 + 1.5 * fd).toFixed(2)}deg)`,
          filter: fd > 0 ? `grayscale(${fd.toFixed(2)}) blur(${(fd * 6).toFixed(2)}px)` : undefined,
          boxShadow: '0 1px 2px rgba(40,30,20,0.3), 0 14px 26px rgba(40,30,20,0.25), 0 40px 80px rgba(0,0,0,0.4)' }}>
          <div style={{ position: 'absolute', left: 18, top: 18, width: C.w - 36, height: C.h - 36 }}>
            <Crop src="market/spices2010.jpg" box={[1380, 850, 1740, 1210]} w={C.w - 36} h={C.h - 36} />
          </div>
          <FitBlock text="2010" x={24} y={C.h - 6} w={C.w - 48} family={SERIF} size={44} weight={600} color={LOOK.white} maxLines={1} align="left"
            style={{ fontStyle: 'italic' }} />
        </div>
      )}
      {t >= fadeAt && P.fadeText !== '' && (
        <Rev k={reveal(t, fadeAt + 0.1, 0.4)}>
          <FitBlock text={String(P.fadeText ?? 'գները՝ ոչ')} x={110} y={1300} w={620} family={SANS} size={86} weight={900} color={LIGHT} maxLines={1} align="left"
            style={{ textShadow: SHADOW_TXT }} />
        </Rev>
      )}
    </AbsoluteFill>
  );
};
