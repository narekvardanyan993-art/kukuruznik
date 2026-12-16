// kit (M2): покадровая проверка текста номеров V2 и слоя kit (принцип src/parts/Audit.tsx, 28.11, — для V2).
// В каждом кадре, где буква видна (прозрачность ≥ 0,08): (1) не выходит за свою рамку data-plate (значение — внутренний отступ, px);
// (2) не выходит за безопасный кадр TikTok V2: x 110–970, y 270–1440, а на высотах 820–1440 — не правее 840 (кнопки);
// (3) блок не уместился (data-fit-fail); (4) строки текста двух разных плашек налезают друг на друга (субтитр на «год · место»). Включается props.audit (content/remotion/v2/text_audit.mjs); в обычном рендере не стоит.
// Конд v5 (16.12): меряется только ВИДИМАЯ часть строки (кадр ∩ обрезки предков): буквы за кадром до влёта невидимы — не ошибка;
// строки одной группы data-text-group (число счётчика и его подпись) — один текст, между собой не сравниваются. Геометрия — auditgeom.mjs.
import React, { useLayoutEffect } from 'react';
import { useCurrentFrame } from 'remotion';
// @ts-ignore — чистый ES-модуль без типов (общий с node-тестом test/test_kitaudit.mjs)
import { visibleRect, sameText, overlapPx } from './auditgeom.mjs';

export const ZONE_V2 = { x0: 110, x1: 970, y0: 270, y1: 1440, btnY: 820, btnX: 840 };
const TOL = 1.5;
type Hit = { k: 'plate' | 'zone' | 'buttons' | 'fit' | 'overlap'; s: string; over: number; r: number[] };

const opacityOf = (el: Element) => {
  let o = 1;
  for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1');
  return o;
};

// Конд v5 (16.12): обрезки предков (overflow не visible) — видимая часть строки = кадр ∩ эти рамки (auditgeom.visibleRect)
const clipsOf = (el: Element): number[][] => {
  const out: number[][] = [];
  for (let e: Element | null = el.parentElement; e && e !== document.body; e = e.parentElement) {
    const cs = getComputedStyle(e);
    if (cs.overflow !== 'visible' || cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
      const c = e.getBoundingClientRect();
      out.push([c.left, c.top, c.right, c.bottom]);
    }
  }
  return out;
};

export const kitAuditHits = (): Hit[] => {
  const hits: Hit[] = [];
  const rects: { p: Element | null; g: string | null; s: string; b: number[] }[] = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const rg = document.createRange();
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const s = (n.textContent ?? '').trim();
    const el = n.parentElement;
    if (!s || !el || el.closest('[data-noaudit]') || /^(SCRIPT|STYLE)$/.test(el.tagName)) continue;
    if (opacityOf(el) < 0.08) continue;
    rg.selectNodeContents(n);
    // по строкам (getClientRects): перенос даёт несколько прямоугольников, каждый проверяется
    const clips = clipsOf(el);
    const grp = el.closest('[data-text-group]')?.getAttribute('data-text-group') || null;
    for (const b of Array.from(rg.getClientRects())) {
      if (b.width < 1 || b.height < 1) continue;
      const full = [b.left, b.top, b.right, b.bottom];
      // невидимая строка (за кадром до влёта, срезана обрезкой предка) — не текст на экране: не меряется
      const r = visibleRect(full, clips);
      if (!r) continue;
      const short = s.slice(0, 28);
      const plate = el.closest('[data-plate]');
      rects.push({ p: plate, g: grp, s: short, b: r });
      if (plate) {
        // рамка своей плашки — по полной строке (обрезанная плашкой буква — тоже брак), если строка видна хоть частью
        const r = full;
        const pad = parseFloat(plate.getAttribute('data-plate') || '0') || 0;
        const c = plate.getBoundingClientRect();
        const o = Math.max(c.left + pad - r[0], r[2] - (c.right - pad), c.top + pad - r[1] - b.height * 0.25, r[3] - (c.bottom - pad) - b.height * 0.25);
        if (o > TOL) hits.push({ k: 'plate', s: short, over: +o.toFixed(1), r: r.map(Math.round) });
      }
      if (!el.closest('[data-zone-free]')) {
        const z = ZONE_V2;
        const o = Math.max(z.x0 - r[0], r[2] - z.x1, z.y0 - r[1], r[3] - z.y1);
        if (o > TOL) hits.push({ k: 'zone', s: short, over: +o.toFixed(1), r: r.map(Math.round) });
        if (r[3] > z.btnY && r[1] < z.y1 && r[2] - z.btnX > TOL) hits.push({ k: 'buttons', s: short, over: +(r[2] - z.btnX).toFixed(1), r: r.map(Math.round) });
      }
    }
  }
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i], c = rects[j];
    if (sameText(a, c)) continue;   // одна плашка или одна группа data-text-group (число счётчика + подпись) — один текст
    const o = overlapPx(a.b, c.b);
    if (o > 0) hits.push({ k: 'overlap', s: `${a.s} × ${c.s}`.slice(0, 40), over: +o.toFixed(1), r: a.b.map(Math.round) });
  }
  for (const f of Array.from(document.querySelectorAll('[data-fit-fail]'))) {
    if (opacityOf(f) < 0.08) continue;
    const b = f.getBoundingClientRect();
    hits.push({ k: 'fit', s: (f.getAttribute('data-fit-fail') || '').slice(0, 28), over: 0, r: [b.left, b.top, b.right, b.bottom].map(Math.round) });
  }
  return hits;
};

export const KitAudit: React.FC = () => {
  const frame = useCurrentFrame();
  useLayoutEffect(() => {
    const hits = kitAuditHits();
    console.log('KITAUDIT ' + JSON.stringify({ f: frame, hits }));
  }, [frame]);
  return null;
};

// обёртка для Root: номер или слой kit + проверка, если props.audit
export const withKitAudit = <P extends object>(C: React.FC<P>): React.FC<P & { audit?: boolean }> => (p) => (
  <>
    <C {...p} />
    {p.audit ? <KitAudit /> : null}
  </>
);
