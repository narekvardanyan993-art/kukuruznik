#!/usr/bin/env node
// Самопроверка двух потоков Math.random проверки (RANDOM_SRC из tools/check_site_settle.mjs).
// Модель парада: в виртуальных кадрах (внутри __rndAdv) каждый «клуб дыма» берёт jitter из Math.random; между двумя «снимками»
// настоящий таймер/событие страницы тоже зовёт Math.random (разное число раз при разной нагрузке).
// Требование: при одинаковых файлах итог не зависит от того, сколько раз Math.random позвали ВНЕ кадров; изменение самой анимации — меняет итог.
// Запуск: node tools/test_check_site_random.mjs
import vm from 'vm';
import { RANDOM_SRC } from './check_site_settle.mjs';
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };

function makePage() { const g = vm.createContext({}); g.window = g; vm.runInContext(RANDOM_SRC, g); g.rnd = () => vm.runInContext('Math.random()', g); return g; }
// парад: 3 шага по «5 кадров»; между шагами — outside[i] лишних вызовов Math.random «настоящими таймерами»
function run({ outside, perFrame = 1, seed = 777 }) {
  const g = makePage(); g.__seed(seed);
  const jit = [];
  const frames = (n) => g.__rndAdv(() => { for (let i = 0; i < n; i++) for (let k = 0; k < perFrame; k++) jit.push(g.rnd()); });
  for (let step = 0; step < 3; step++) {
    frames(5);
    for (let j = 0; j < outside[step]; j++) g.rnd();   // таймер/событие вне кадров
  }
  return jit.join(',');
}
const base = run({ outside: [0, 0, 0] });
rec('вызовы Math.random вне кадров (0/3/17 раз) не меняют дым парада', run({ outside: [3, 17, 1] }) === base && run({ outside: [0, 40, 0] }) === base);
rec('повтор с тем же зерном и без помех — то же самое', run({ outside: [0, 0, 0] }) === base);
rec('другое зерно — другой дым (зерно работает)', run({ outside: [0, 0, 0], seed: 778 }) !== base);
rec('изменённая анимация (лишний вызов Math.random в кадре) — итог другой (проверка остаётся красной)', run({ outside: [0, 0, 0], perFrame: 2 }) !== base);
// контроль: старая схема (один поток) помехой ломается — тест ловит исходную ошибку
function oneStream(outside) {
  let s = 777; const rnd = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const jit = []; for (let step = 0; step < 3; step++) { for (let i = 0; i < 5; i++) jit.push(rnd()); for (let j = 0; j < outside[step]; j++) rnd(); }
  return jit.join(',');
}
rec('контроль: в старой схеме одного потока помеха меняет дым', oneStream([0, 0, 0]) !== oneStream([3, 17, 1]));
// вложенные вызовы и исключение внутри кадров не должны «залипнуть» во внутреннем потоке
{ const g = makePage(); g.__seed(1); try { g.__rndAdv(() => { g.__rndAdv(() => { throw new Error('x'); }); }); } catch (e) {}
  const g2 = makePage(); g2.__seed(1); const a = g.rnd(); const b = g2.rnd();
  rec('после исключения в кадре поток снова «внешний»', a === b, `${a} ${b}`); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
