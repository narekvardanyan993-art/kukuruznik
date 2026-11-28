// Покадровая проверка текста (пункт 1 починки монтажа, 28.11): в КАЖДОМ кадре анимации (появление, удержание, исчезание)
// ни одна буква не вылезает за плашку, за рамку-обрезку (overflow: hidden) и за безопасный кадр TikTok.
// Включается только флагом `audit` в props (content/remotion/audit_text.mjs, build.mjs гонит её перед рендером) — в обычном рендере компонент не стоит.
// Меряется настоящий DOM браузера (getBoundingClientRect текстового узла уже с transform: масштаб, сдвиг, поворот), а не геометрия-копия.
// Разметка шаблона: data-plate — плашка текста; data-body — поле плана (обрезка кадром — не нарушение); data-trans — план в переходе
// (въезжает/уезжает целиком: безопасный кадр не проверяется, плашка и обрезка — проверяются); data-noaudit — декор (лента-слово, ролики цифр).
import React, { useLayoutEffect } from 'react';

export type AuditZone = { crop: [number, number]; top: number; bottom: number; rail: { x: number; y0: number; y1: number }; pad: number };
export const AUDIT_PAD = 6;        // текст внутри плашки не ближе 6 px к её краю (внутренний отступ плашки 14 / 34 px — запас большой)
export const AUDIT_TOL = 1.5;      // допуск округления

type Hit = { k: 'plate' | 'clip' | 'zone'; s: string; over: number; r: number[] };

export const TextAudit: React.FC<{ frame: number; zone?: AuditZone }> = ({ frame, zone }) => {
  useLayoutEffect(() => {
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
    if (hits.length) console.log('TXAUDIT ' + JSON.stringify({ f: frame, hits }));
  }, [frame, zone]);
  return null;
};
