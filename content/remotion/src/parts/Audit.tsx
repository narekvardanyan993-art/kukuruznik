// Покадровая проверка текста (пункт 1 починки монтажа, 28.11): в КАЖДОМ кадре анимации (появление, удержание, исчезание)
// ни одна буква не вылезает за плашку, за рамку-обрезку (overflow: hidden) и за безопасный кадр TikTok.
// Включается только флагом `audit` в props (content/remotion/audit_text.mjs, build.mjs гонит её перед рендером) — в обычном рендере компонент не стоит.
// Меряется настоящий DOM браузера (getBoundingClientRect текстового узла уже с transform: масштаб, сдвиг, поворот), а не геометрия-копия.
// Разметка шаблона: data-plate — плашка текста; data-body — поле плана (обрезка кадром — не нарушение); data-trans — план в переходе
// (въезжает/уезжает целиком: безопасный кадр не проверяется, плашка и обрезка — проверяются); data-noaudit — декор (лента-слово, ролики цифр).
import React, { useLayoutEffect } from 'react';
import { CORNER_GAP } from './brand';

export type AuditZone = { crop: [number, number]; top: number; bottom: number; rail: { x: number; y0: number; y1: number }; pad: number };
export const AUDIT_PAD = 6;        // текст внутри плашки не ближе 6 px к её краю (внутренний отступ плашки 14 / 34 px — запас большой)
export const AUDIT_TOL = 1.5;      // допуск округления

type Hit = { k: 'plate' | 'clip' | 'zone' | 'frame-mat' | 'frame-radius' | 'frame-gap' | 'corner'; s: string; over: number; r: number[] };

// ---------- пункт 2 починки монтажа (28.11): рамки и уголки — точно по краю фото, без щелей и чёрных квадратных углов ----------
// Разметка шаблона: data-frame=<поле, px> — внешняя рамка (паспарту), в ней data-frame-in — окно картинки; data-pic — окно Pic, data-img — сама картинка;
// data-corner (+ data-corner-pt: квадрат 1×1 в вершине скобки) — уголки. Рамки с поворотом (наклон, качание руками) не проверяются: у них уголков нет.
//  frame-mat    — поле паспарту одинаково по четырём сторонам (допуск 1,2 px с учётом масштаба плана);
//  frame-radius — скругление окна картинки концентрично рамке: max(3, R − поле) — в углах поле не толще, чем по сторонам;
//  frame-gap    — окно Pic закрывает окно рамки, а картинка закрывает окно Pic: между фото и рамкой нет щели (виден фон #e9dcc0 или бумага);
//  corner       — в покое вершина скобки стоит ровно на CORNER_GAP (12 px) от края рамки по обеим осям, при въезде — не ближе; скобка без рамки — нарушение.
const TOL_F = 1.2, TOL_C = 1.5;
const visible = (el: Element) => { let o = 1; for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1'); return o >= 0.08; };
const rotated = (el: Element) => {
  for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) {
    const cs = getComputedStyle(e);
    if (cs.perspective !== 'none') return true;
    if (cs.transform && cs.transform !== 'none') { const m = new DOMMatrix(cs.transform); if (Math.abs(m.b) > 0.002 || Math.abs(m.c) > 0.002 || !m.is2D) return true; }
  }
  return false;
};
const frameHits = (hits: Hit[]) => {
  const rr = (b: DOMRect) => [b.left, b.top, b.right, b.bottom].map(Math.round);
  for (const f of Array.from(document.querySelectorAll('[data-frame]'))) {
    const inn = f.querySelector('[data-frame-in]');
    if (!inn || f.closest('[data-noaudit]') || !visible(f) || rotated(f)) continue;
    const fb = f.getBoundingClientRect(), ib = inn.getBoundingClientRect();
    if (fb.width < 20 || fb.height < 20) continue;
    const cs = getComputedStyle(f);
    const kx = fb.width / parseFloat(cs.width), ky = fb.height / parseFloat(cs.height);
    const mat = +(f.getAttribute('data-frame') ?? 16);
    const d = Math.max(Math.abs(ib.left - fb.left - mat * kx), Math.abs(ib.top - fb.top - mat * ky), Math.abs(fb.right - ib.right - mat * kx), Math.abs(fb.bottom - ib.bottom - mat * ky));
    if (d > TOL_F) hits.push({ k: 'frame-mat', s: `поле рамки ${mat} px`, over: +d.toFixed(1), r: rr(fb) });
    const ro = parseFloat(getComputedStyle(f.firstElementChild as Element).borderTopLeftRadius), ri = parseFloat(getComputedStyle(inn).borderTopLeftRadius);
    const want = Math.max(3, ro - mat);
    if (Math.abs(ri - want) > 0.6) hits.push({ k: 'frame-radius', s: `скругление ${ro}/${ri} px`, over: +Math.abs(ri - want).toFixed(1), r: rr(fb) });
    for (const p of Array.from(inn.querySelectorAll('[data-pic="cover"]'))) {
      if (!visible(p)) continue;
      const pb = p.getBoundingClientRect();
      if (pb.width < 20 || pb.height < 20) continue;
      const g = Math.max(pb.left - ib.left, pb.top - ib.top, ib.right - pb.right, ib.bottom - pb.bottom);
      if (g > TOL_F && !p.hasAttribute('data-part')) hits.push({ k: 'frame-gap', s: 'окно картинки не закрывает рамку', over: +g.toFixed(1), r: rr(pb) });
      for (const im of Array.from(p.querySelectorAll('[data-img]'))) {
        const mb = im.getBoundingClientRect();
        const g2 = Math.max(mb.left - pb.left, mb.top - pb.top, pb.right - mb.right, pb.bottom - mb.bottom);
        if (g2 > TOL_F) hits.push({ k: 'frame-gap', s: 'картинка не закрывает своё окно', over: +g2.toFixed(1), r: rr(mb) });
      }
    }
  }
  for (const c of Array.from(document.querySelectorAll('[data-corner]'))) {
    // 'tilted' — скобки внутри наклонного 3D-контейнера tilt3d: они наклонены вместе с карточкой, по осям экрана их не сверить (форма — та же Corners)
    if (!visible(c) || c.getAttribute('data-corner') === 'tilted') continue;
    const pt = c.querySelector('[data-corner-pt]');
    if (!pt) continue;
    const pb = pt.getBoundingClientRect(), px = (pb.left + pb.right) / 2, py = (pb.top + pb.bottom) / 2;
    const gap = CORNER_GAP;   // эталон — константа шаблона, а не то, что нарисовано (иначе проверка не поймает сдвинутый уголок)
    const body = c.closest('[data-body]') ?? document.body;
    let best: { d: number; ex: number; ey: number; fb: DOMRect; k: number } | null = null;
    for (const f of Array.from(body.querySelectorAll('[data-frame]'))) {
      if (rotated(f) || !visible(f)) continue;
      const fb = f.getBoundingClientRect();
      const k = fb.width / parseFloat(getComputedStyle(f).width);
      const sx = px < (fb.left + fb.right) / 2 ? -1 : 1, sy = py < (fb.top + fb.bottom) / 2 ? -1 : 1;
      const ex = (sx < 0 ? fb.left : fb.right) + sx * gap * k, ey = (sy < 0 ? fb.top : fb.bottom) + sy * gap * k;
      const d = Math.hypot(px - ex, py - ey);
      if (!best || d < best.d) best = { d, ex, ey, fb, k };
    }
    if (!best) { hits.push({ k: 'corner', s: 'уголок без рамки', over: 0, r: [Math.round(px), Math.round(py), Math.round(px), Math.round(py)] }); continue; }
    const rest = c.getAttribute('data-corner') === 'rest';
    const dx = px - best.ex, dy = py - best.ey;
    const sx = px < (best.fb.left + best.fb.right) / 2 ? -1 : 1, sy = py < (best.fb.top + best.fb.bottom) / 2 ? -1 : 1;
    const o = rest ? Math.max(Math.abs(dx), Math.abs(dy)) : Math.max(-sx * dx, -sy * dy);   // при въезде скобка не ближе рамки (внутрь — нельзя)
    if (o > TOL_C) hits.push({ k: 'corner', s: rest ? `уголок не на ${gap} px от рамки` : 'уголок заехал на рамку', over: +o.toFixed(1), r: rr(best.fb) });
  }
};

// ---------- пункт 4 починки монтажа (29.11): движение фото — замер каждого кадра, разбор в audit_text.mjs (motionGroups) ----------
// Разметка шаблона: data-mo=<источник> — окно картинки (Pic), в нём data-img — сама картинка; data-plan — план; data-fly — копии плана
// под размытием пролёта; data-trans — план во входе/уходе; data-enter — карточка ещё влетает (стопка, руки, вырезка); data-wipe — ручка шторки.
// Строка: [ключ, окно x0,y0,x1,y1, картинка x0,y0,x1,y1, флаг] — флаг 1 = не мерить (пролёт, переход, влёт, почти прозрачно).
const opac = (el: Element) => { let o = 1; for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1'); return o; };
const motionSample = () => {
  const out: (string | number)[][] = [];
  const r4 = (b: DOMRect) => [b.left, b.top, b.right, b.bottom].map((v) => +v.toFixed(2));
  for (const w of Array.from(document.querySelectorAll('[data-mo]'))) {
    // картинка — невидимый двойник data-img в Pic (в проверке Remotion <Img> не рисуется: imageFormat 'none')
    const im = w.querySelector(':scope > [data-img]');
    if (!im) continue;
    const wb = w.getBoundingClientRect();
    if (wb.width < 300 || wb.height < 200) continue;   // кружки орбиты, мелкие окна — не «фото в рамке»
    const plan = w.closest('[data-plan]')?.getAttribute('data-plan') ?? '?';
    const skip = !!w.closest('[data-fly]') || !!w.closest('[data-trans]') || !!w.closest('[data-enter]') || opac(w) < 0.3 ? 1 : 0;
    out.push([`${plan}|${w.getAttribute('data-mo')}`, ...r4(wb), ...r4(im.getBoundingClientRect()), skip]);
  }
  for (const h of Array.from(document.querySelectorAll('[data-wipe]'))) {
    const plan = h.closest('[data-plan]')?.getAttribute('data-plan') ?? '?';
    const b = h.getBoundingClientRect();
    out.push([`${plan}|wipe-${h.getAttribute('data-wipe')}`, ...r4(b), 0, 0, 0, 0, h.closest('[data-fly]') || h.closest('[data-trans]') ? 1 : 0]);
  }
  return out;
};

// ---------- пункт 7 починки монтажа (29.11): живой фон — замер каждого кадра, разбор в audit_text.mjs (driftGroups) ----------
// Разметка шаблона (Backdrop.tsx): data-bg-part=<k|семья|мотив> — часть фона; в ней data-drift=<k|мотив|точка> — точки мотива.
// Строка: [ключ точки, x, y, прозрачность части] — скорость точки ≤ BACKDROP.driftMax px/с, и в каждый момент хоть одна точка движется.
const driftSample = () => {
  const out: (string | number)[][] = [];
  for (const d of Array.from(document.querySelectorAll('[data-drift]'))) {
    const part = d.closest('[data-bg-part]');
    if (!part) continue;
    const b = d.getBoundingClientRect();
    out.push([d.getAttribute('data-drift') ?? '?', +((b.left + b.right) / 2).toFixed(2), +((b.top + b.bottom) / 2).toFixed(2), +opac(part).toFixed(3)]);
  }
  return out;
};

export const TextAudit: React.FC<{ frame: number; zone?: AuditZone }> = ({ frame, zone }) => {
  useLayoutEffect(() => {
    const mo = motionSample();
    if (mo.length) console.log('TXMOTION ' + JSON.stringify({ f: frame, m: mo }));
    const dr = driftSample();
    if (dr.length) console.log('TXDRIFT ' + JSON.stringify({ f: frame, d: dr }));
    const hits: Hit[] = [];
    const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const rg = document.createRange();
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      const s = (n.textContent ?? '').trim();
      const el = n.parentElement;
      if (!s || !el || el.closest('[data-noaudit]') || /^(SCRIPT|STYLE)$/.test(el.tagName)) continue;
      let op = 1, trans = false, plate: Element | null = null;
      const clips: Element[] = [];
      for (let e: Element | null = el; e && e !== document.body; e = e.parentElement) {
        const cs = getComputedStyle(e);
        op *= parseFloat(cs.opacity || '1');
        if (e.hasAttribute('data-trans')) trans = true;
        if (!plate && e.hasAttribute('data-plate')) plate = e;
        if ((cs.overflow === 'hidden' || cs.overflowX === 'hidden') && !e.hasAttribute('data-body') && e.tagName !== 'HTML' && !e.hasAttribute('data-root')) clips.push(e);
      }
      if (op < 0.08) continue;   // ещё не проявилось / уже растаяло — глазу не видно
      rg.selectNodeContents(n);
      const b = rg.getBoundingClientRect();
      if (b.width < 1 || b.height < 1) continue;
      const r = [b.left, b.top, b.right, b.bottom];
      const short = s.slice(0, 28);
      const over = (c: DOMRect, pad: number) => Math.max(c.left + pad - r[0], r[2] - (c.right - pad), c.top + pad - r[1], r[3] - (c.bottom - pad));
      if (plate) { const o = over(plate.getBoundingClientRect(), AUDIT_PAD); if (o > AUDIT_TOL) hits.push({ k: 'plate', s: short, over: +o.toFixed(1), r: r.map(Math.round) }); }
      for (const c of clips) {
        if (c === plate) continue;
        const o = over(c.getBoundingClientRect(), 0);
        if (o > AUDIT_TOL) { hits.push({ k: 'clip', s: short, over: +o.toFixed(1), r: r.map(Math.round) }); break; }
      }
      if (zone && !trans) {
        const x0 = zone.crop[0] + zone.pad, x1 = zone.crop[1] - zone.pad;
        const o = Math.max(x0 - r[0], r[2] - x1, zone.top - r[1], r[3] - zone.bottom);
        if (o > AUDIT_TOL) hits.push({ k: 'zone', s: short, over: +o.toFixed(1), r: r.map(Math.round) });
      }
    }
    frameHits(hits);
    if (hits.length) console.log('TXAUDIT ' + JSON.stringify({ f: frame, hits }));
  }, [frame, zone]);
  return null;
};
