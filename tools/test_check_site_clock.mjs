#!/usr/bin/env node
// Самопроверка фиксации часов суток страницы (clockSrc из tools/check_site_settle.mjs).
// Модель: clockHour() движка = new Date().getHours(); копии A и B снимаются в разное время → на границе часа набор роликов-актёров другой.
// Требования: с подменой getHours() не зависит от настоящего времени; без подмены — зависит (контрольный красный случай); Date с аргументами и Date.now не тронуты.
// Запуск: node tools/test_check_site_clock.mjs
import vm from 'vm';
import { clockSrc } from './check_site_settle.mjs';
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };
// «Настоящие» часы: Date, у которой new Date() без аргументов даёт заданное время (имитация запуска в разные часы).
function realAt(iso) { const T = new Date(iso).getTime(); return class extends Date { constructor(...a) { if (a.length) super(...a); else super(T); } static now() { return T; } }; }
function make({ at, fix, hour }) {
  const g = vm.createContext({}); g.window = g; g.Date = realAt(at);
  if (fix) vm.runInContext(clockSrc(hour), g);
  return g;
}
const hr = (g) => vm.runInContext('new Date().getHours()', g);
const h1 = hr(make({ at: '2026-11-18T09:59:00', fix: false })), h2 = hr(make({ at: '2026-11-18T10:01:00', fix: false }));
rec('контроль: без подмены час зависит от настоящего времени (тест ловит исходную ошибку)', h1 !== h2, `${h1} ${h2}`);
const f1 = hr(make({ at: '2026-11-18T09:59:00', fix: true })), f2 = hr(make({ at: '2026-11-18T10:01:00', fix: true }));
rec('с подменой час один и тот же в 09:59 и 10:01 (= 12)', f1 === f2 && f1 === 12, `${f1} ${f2}`);
rec('час задаётся параметром', hr(make({ at: '2026-11-18T09:59:00', fix: true, hour: 21 })) === 21);
{ const g = make({ at: '2026-11-18T09:59:00', fix: true });
  rec('Date с аргументами работает как раньше', vm.runInContext('new Date(2020, 0, 2, 3).getHours() === 3 && new Date(0).getTime() === 0', g));
  rec('Date.now остаётся функцией, не заморожен подменой', vm.runInContext('typeof Date.now() === "number"', g));
  rec('instanceof Date работает, дата сегодняшняя', vm.runInContext('new Date() instanceof Date && new Date().getFullYear() === 2026', g));
  rec('минуты зафиксированы (кэш clockHour не «едет»)', vm.runInContext('new Date().getMinutes() === 0', g)); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
