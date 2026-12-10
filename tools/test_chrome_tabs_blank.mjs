// Тест уборки: заводит 2 пустые + заставку + вкладку tiktok, гоняет chrome_tabs_blank.mjs, ждёт итог: ровно 1 вкладка = заставка.
import { spawnSync } from 'node:child_process';
const IDLE = 'file:///Users/narekvardanyan/chka-helper/idle/index.html';
const B = 'http://127.0.0.1:9222';
const pages = async () => (await (await fetch(B + '/json/list')).json()).filter((t) => t.type === 'page');
for (const u of ['about:blank', 'about:blank', IDLE, 'https://www.tiktok.com/']) await fetch(B + '/json/new?' + u, { method: 'PUT' });
await new Promise((r) => setTimeout(r, 1500));
const SOCIAL = /tiktok\.com/;
const foreign = (await pages()).filter((t) => t.url !== 'about:blank' && t.url !== IDLE && !SOCIAL.test(t.url)).length; // чужие вкладки не трогаем
const before = (await pages()).length;
const r = spawnSync('node', [new URL('./chrome_tabs_blank.mjs', import.meta.url).pathname], { encoding: 'utf8' });
await new Promise((r) => setTimeout(r, 1000));
const after = await pages();
console.log('до', before, 'закрыто', r.stdout.trim(), 'после', after.length, after.map((t) => t.url));
// чужих нет → ровно 1 вкладка = заставка; чужие есть → остались только они, ни пустых, ни заставки
process.exit(foreign ? (after.length === foreign && !after.some((t) => t.url === IDLE || t.url === 'about:blank') ? 0 : 1) : (after.length === 1 && after[0].url === IDLE ? 0 : 1));
