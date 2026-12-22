// Тест уборки (chrome_tabs_blank.mjs) на живом Chrome 9222. Итог: ровно 1 вкладка = заставка «Музей сегодня», не about:blank.
//  Сценарий 1: 2 пустые + заставка + tiktok → остаётся одна заставка.
//  Сценарий 2 (если чужих вкладок нет): заставки нет, есть только about:blank → пустая заменяется заставкой.
import { spawnSync } from 'node:child_process';
const IDLE = 'file:///Users/narekvardanyan/chka-helper/idle/index.html';
const B = 'http://127.0.0.1:9222';
import { needUrl } from './testenv.mjs';
await needUrl(B + '/json/version', 'живого Chrome на 9222');
const pages = async () => (await (await fetch(B + '/json/list')).json()).filter((t) => t.type === 'page');
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const clean = () => spawnSync('node', [new URL('./chrome_tabs_blank.mjs', import.meta.url).pathname], { encoding: 'utf8' }).stdout.trim();
for (const u of ['about:blank', 'about:blank', IDLE, 'https://www.tiktok.com/']) await fetch(B + '/json/new?' + u, { method: 'PUT' });
await wait(1500);
const SOCIAL = /tiktok\.com/;
const foreign = (await pages()).filter((t) => t.url !== 'about:blank' && t.url !== IDLE && !SOCIAL.test(t.url)).length; // чужие вкладки не трогаем
const before = (await pages()).length;
const closed = clean();
await wait(1000);
let after = await pages();
console.log('1: до', before, 'закрыто', closed, 'после', after.length, after.map((t) => t.url));
// чужих нет → ровно 1 вкладка = заставка; чужие есть → остались только они, ни пустых, ни заставки
let ok1 = foreign ? after.length === foreign && !after.some((t) => t.url === IDLE || t.url === 'about:blank') : after.length === 1 && after[0].url === IDLE;
let ok2 = true;
if (!foreign) {
  await fetch(B + '/json/new?about:blank', { method: 'PUT' });
  await wait(800);
  for (const t of (await pages()).filter((t) => t.url === IDLE)) await fetch(B + '/json/close/' + t.id);
  await wait(800);
  const mid = (await pages()).map((t) => t.url);
  const c2 = clean();
  await wait(1200);
  after = await pages();
  console.log('2: до', mid, 'закрыто', c2, 'после', after.map((t) => t.url));
  ok2 = after.length === 1 && after[0].url === IDLE;
}
process.exit(ok1 && ok2 ? 0 : 1);
