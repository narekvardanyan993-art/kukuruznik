// testenv — тест без нужной среды пишет «пропущено: нет …» и выходит с кодом 0, а не красным (T12, 22.12).
// Пропуск — не зелёный: строка «пропущено» видна в итоге прогона; на Маке с puppeteer и Chrome тест идёт как раньше.
//   import { needPkg, launchOrSkip, needUrl } from './testenv.mjs';
//   const puppeteer = await needPkg('puppeteer');
//   const browser = await launchOrSkip(puppeteer, { headless: true, args: ['--no-sandbox'] });
export function skip(what) {
  console.log('пропущено: ' + what);
  process.exit(0);
}
export async function needPkg(name) {
  try {
    const m = await import(name);
    return m.default ?? m;
  } catch (e) {
    if (e && (e.code === 'ERR_MODULE_NOT_FOUND' || e.code === 'MODULE_NOT_FOUND')) skip('нет пакета ' + name);
    throw e;
  }
}
export async function launchOrSkip(puppeteer, opts) {
  try {
    return await puppeteer.launch(opts);
  } catch (e) {
    skip('нет Chrome для puppeteer (' + String(e && e.message).split('\n')[0].slice(0, 80) + ')');
  }
}
export async function needUrl(url, what) {
  try {
    await fetch(url, { signal: AbortSignal.timeout(1500) });
  } catch {
    skip('нет ' + (what || url));
  }
}
