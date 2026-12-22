#!/usr/bin/env node
// Тест приёмов A22 (src/kit/photomath.mjs + kit/photomoves.tsx): числа из Duet A22.2/A22.3 соблюдены, ничего не размывает фото.
//   node content/remotion/test_photomoves.mjs   → код 0 — зелёное (tsc отдельно: npx tsc --noEmit -p content/remotion)
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spotStrength, ghostOpacity, colorSat, filmJitter, filmScratch, dipOpacity, dipWindow, dipValid, stepTime } from './src/kit/photomath.mjs';
let n = 0; const t = (name, fn) => { fn(); n++; console.log('ok', name); };

t('свет на деталь: до входа 0, на держании = dim 0,55, после снятия 0', () => {
  assert.equal(spotStrength(0.5, 1, 3), 0);
  assert.ok(Math.abs(spotStrength(2, 1, 3) - 0.55) < 1e-9);
  assert.ok(spotStrength(3.5, 1, 3) < 1e-9);
  assert.ok(spotStrength(1.3, 1, 3) > 0 && spotStrength(1.3, 1, 3) < 0.55);
});
t('призрак: пик 0,55, не выше; держится; гаснет', () => {
  let mx = 0; for (let f = 0; f < 240; f++) mx = Math.max(mx, ghostOpacity(f / 30, 1, 1.5));
  assert.ok(Math.abs(mx - 0.55) < 1e-9);
  assert.equal(ghostOpacity(0.9, 1, 1.5), 0);
  assert.ok(ghostOpacity(2.5, 1, 1.5) > 0.54);
  assert.ok(ghostOpacity(5, 1, 1.5) < 1e-9);
});
t('цвет как награда: 0 → 1 за 1 с, монотонно, держится', () => {
  assert.equal(colorSat(0, 5), 0); assert.equal(colorSat(6, 5), 1); assert.equal(colorSat(9, 5), 1);
  let prev = -1; for (let f = 150; f <= 180; f++) { const s = colorSat(f / 30, 5); assert.ok(s >= prev); prev = s; }
});
t('плёнка: дрожание ≤ 1 px по X и ≤ 0,5 px по Y, мерцание ±3 %, детерминированно', () => {
  for (let f = 0; f < 600; f++) { const j = filmJitter(f, 2); assert.ok(Math.abs(j.dx) <= 1 && Math.abs(j.dy) <= 0.5 && Math.abs(j.flicker - 1) <= 0.03 + 1e-9); assert.deepEqual(j, filmJitter(f, 2)); }
});
t('плёнка: царапина раз в 2,5 с на 2 кадра', () => {
  let on = 0; for (let f = 0; f < 750; f++) if (filmScratch(f, 30, 1).on) on++;
  assert.equal(on, 20);        // 10 периодов по 75 кадров × 2 кадра
});
t('чёрное: полный чёрный на окне тишины, потом выход; окно 10–20 кадров', () => {
  assert.equal(dipOpacity(0, 2), 0);
  assert.ok(dipOpacity(2.7, 2) > 0.999);
  assert.ok(dipOpacity(4, 2) < 1e-9);
  const w = dipWindow(2); assert.ok(Math.abs(w.silenceFrom - 2.4) < 1e-9 && Math.abs(w.silenceTo - 2.9) < 1e-9);
  assert.ok(dipValid({ hold: 0.5 }) && !dipValid({ hold: 0.2 }) && !dipValid({ hold: 1.0 }));
});
t('ступени Vox: 12 к/с внутри 30 к/с — время только с сетки 1/12', () => {
  for (let f = 0; f < 90; f++) { const s = stepTime(f / 30); assert.ok(Math.abs(s * 12 - Math.round(s * 12)) < 1e-9 && s <= f / 30 + 1e-9); }
});
t('kit/photomoves.tsx не размывает фото (нет blur в компонентах)', () => {
  const src = fs.readFileSync(new URL('./src/kit/photomoves.tsx', import.meta.url), 'utf8').split('\n').filter((l) => !l.trim().startsWith('//')).join('\n');
  assert.ok(!/blur\(|backdropFilter|feGaussianBlur/.test(src));
});
console.log(`${n} тестов зелёные`);
