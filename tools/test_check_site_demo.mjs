#!/usr/bin/env node
// Самопроверка отключения демо-наклона приветствия (DEMO_OFF_SRC из tools/check_site_settle.mjs).
// Модель движка: viewer.js присваивает window.__demoTilt, а onHide приветствия зовёт его, если он есть; демо потом двигает «наклон»
// по реальному таймеру — момент старта зависит от скорости машины. Требование: с DEMO_OFF_SRC демо не стартует никогда
// (ни до, ни после присвоения движком), без него — стартует (контрольный красный случай: тест ловит исходную ошибку).
// Запуск: node tools/test_check_site_demo.mjs
import vm from 'vm';
import { DEMO_OFF_SRC } from './check_site_settle.mjs';
let bad = 0;
const rec = (n, ok, x = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${n}${!ok && x ? ' — ' + x : ''}`); };

function run({ off, hideBeforeAssign = false }) {
  const g = vm.createContext({}); g.window = g; g.started = 0;
  if (off) vm.runInContext(DEMO_OFF_SRC, g);
  vm.runInContext('function onHide() { if (window.__demoTilt) window.__demoTilt(); }', g);   // как в page.html: onHide приветствия
  if (hideBeforeAssign) vm.runInContext('onHide()', g);
  vm.runInContext('window.__demoTilt = function () { started++; };', g);                       // как в viewer.js
  vm.runInContext('onHide()', g);
  return g.started;
}
rec('контроль: без отключения демо стартует (тест ловит исходную ошибку)', run({ off: false }) === 1);
rec('с отключением демо не стартует', run({ off: true }) === 0);
rec('с отключением: onHide до присвоения движком — тоже без демо', run({ off: true, hideBeforeAssign: true }) === 0);
{ const g = vm.createContext({}); g.window = g; vm.runInContext(DEMO_OFF_SRC, g);
  rec('с отключением __demoTilt остаётся неопределённым (проверка `if (window.__demoTilt)` ложна)', vm.runInContext('typeof window.__demoTilt', g) === 'undefined'); }
console.log(bad ? `FAIL: ${bad}` : 'всё зелёное'); process.exit(bad ? 1 : 0);
