#!/usr/bin/env node
// Тест геометрии покадровой проверки текста kit/раскладок (src/kit/auditgeom.mjs; Конд v5, 16.12):
// ложные красные v4 не возвращаются, настоящие ошибки по-прежнему ловятся (проверка не ослаблена).
//   node content/remotion/test_kitaudit.mjs   → код 0 — всё зелёное
import assert from 'node:assert/strict';
import { visibleRect, sameText, auditKey, overlapPx, intersect } from './src/kit/auditgeom.mjs';

let n = 0;
const t = (name, fn) => { fn(); n++; console.log('ok', name); };

// 1. буквы за кадром до влёта (v4: «1», «6», «8», «7» на x ≈ 10⁶ px) — невидимы
t('буква за кадром до влёта невидима', () => {
  assert.equal(visibleRect([1000080, 400, 1000200, 700]), null);
  assert.equal(visibleRect([-900, 400, -700, 700]), null);
});

// 2. срезана обрезкой предка (лента цифр счётчика вне окна overflow: hidden) — невидима
t('строка под обрезкой предка невидима', () => {
  assert.equal(visibleRect([200, 100, 400, 200], [[0, 300, 1080, 900]]), null);
});

// 3. видимая часть буквы, вылезшая из зоны TikTok, остаётся видимой — проверка зоны её поймает (не ослаблено)
t('частично видимая буква меряется своей видимой частью', () => {
  const v = visibleRect([-50, 400, 100, 700]);
  assert.deepEqual(v, [0, 400, 100, 700]);
  assert.ok(110 - v[0] > 1.5);           // x0 зоны 110: вылет 110 px — красное, как раньше
  const w = visibleRect([900, 1000, 1200, 1100]);
  assert.deepEqual(w, [900, 1000, 1080, 1100]);
  assert.ok(w[2] - 970 > 1.5);            // x1 зоны 970 — красное
});

// 4. число счётчика и его подпись — один текст (data-text-group); разные плашки — по-прежнему сравниваются
t('счётчик и подпись одной группы не сравниваются', () => {
  assert.equal(sameText({ p: 'A', g: 'count' }, { p: 'B', g: 'count' }), true);
  assert.equal(sameText({ p: 'A', g: null }, { p: 'B', g: null }), false);
  assert.equal(sameText({ p: 'A', g: 'x' }, { p: 'B', g: 'y' }), false);
  assert.equal(sameText({ p: 'A', g: null }, { p: 'A', g: null }), true);
});

// 5. настоящее наложение (субтитр на подписи фото, v4 план 6: 17 px) ловится; касание ≤ 2 px — нет
t('наложение разных текстов ловится', () => {
  assert.equal(overlapPx([110, 1200, 600, 1280], [300, 1263, 800, 1330]), 17);
  assert.equal(overlapPx([110, 1200, 600, 1280], [600, 1200, 800, 1280]), 0);
  assert.equal(overlapPx([110, 1200, 600, 1280], [300, 1279, 800, 1330]), 0);
});

// 6. кадры одного счётчика — одна запись отчёта; разные слова — разные
t('ключ отчёта: счётчик одной записью', () => {
  assert.equal(auditKey('overlap', '1915 × 7'), auditKey('overlap', '1915 × 12'));
  assert.equal(auditKey('zone', '1687'), auditKey('zone', '2026'));
  assert.notEqual(auditKey('zone', 'Կոնդ'), auditKey('zone', 'Տուն'));
});

t('пересечение', () => {
  assert.deepEqual(intersect([0, 0, 10, 10], [5, 5, 20, 20]), [5, 5, 10, 10]);
  assert.equal(intersect([0, 0, 10, 10], [10.5, 0, 20, 10]), null);
});

console.log(`test_kitaudit: ${n} зелёных`);
