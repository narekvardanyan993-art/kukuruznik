// kit (M2): покадровая проверка текста номеров V2 и слоя kit (принцип src/parts/Audit.tsx, 28.11, — для V2).
// В каждом кадре, где буква видна (прозрачность ≥ 0,08): (1) не выходит за свою рамку data-plate (значение — внутренний отступ, px);
// (2) не выходит за безопасный кадр TikTok V2: x 110–970, y 270–1440, а на высотах 820–1440 — не правее 840 (кнопки);
// (3) блок не уместился (data-fit-fail); (4) строки текста двух разных плашек налезают друг на друга (субтитр на «год · место»). Включается props.audit (content/remotion/v2/text_audit.mjs); в обычном рендере не стоит.
import React, { useLayoutEffect } from 'react';
import { useCurrentFrame } from 'remotion';

export const ZONE_V2 = { x0: 110, x1: 970, y0: 270, y1: 1440, btnY: 820, btnX: 840 };
const TOL = 1.5;
type Hit = { k: 'plate' | 'zone' | 'buttons' | 'fit' | 'overlap'; s: string; over: number; r: number[] };

const opacityOf = (el: Element) => {
  let o = 1;
  for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1');
  return o;
};

export const kitAuditHits = (): Hit[] => {
  const hits: Hit[] = [];
  const rects: { p: Element | null; s: string; b: DOMRect }[] = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const rg = document.createRange();
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const s = (n.textContent ?? '').trim();
    const el = n.parentElement;
    if (!s || !el || el.closest('[data-noaudit]') || /^(SCRIPT|STYLE)$/.test(el.tagName)) continue;
    if (opacityOf(el) < 0.08) continue;
    rg.selectNodeContents(n);
    // по строкам (getClientRects): перенос даёт несколько прямоугольников, каждый проверяется
    for (const b of Array.from(rg.getClientRects())) {
      if (b.width < 1 || b.height < 1) continue;
      const r = [b.left, b.top, b.right, b.bottom];
      const short = s.slice(0, 28);
      const plate = el.closest('[data-plate]');
      rects.push({ p: plate, s: short, b });
      if (plate) {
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
    if (a.p === c.p) continue;
    const ox = Math.min(a.b.right, c.b.right) - Math.max(a.b.left, c.b.left), oy = Math.min(a.b.bottom, c.b.bottom) - Math.max(a.b.top, c.b.top);
    if (ox > 2 && oy > 2) hits.push({ k: 'overlap', s: `${a.s} × ${c.s}`.slice(0, 40), over: +Math.min(ox, oy).toFixed(1), r: [a.b.left, a.b.top, a.b.right, a.b.bottom].map(Math.round) });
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
