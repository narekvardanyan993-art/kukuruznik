// Тест уборки: заводит 3 пустые + 1 вкладку tiktok, гоняет chrome_tabs_blank.mjs, ждёт итог «1 about:blank».
import { spawnSync } from 'node:child_process';
const B = 'http://127.0.0.1:9222';
const pages = async () => (await (await fetch(B + '/json/list')).json()).filter((t) => t.type === 'page');
for (const u of ['about:blank', 'about:blank', 'about:blank', 'https://www.tiktok.com/']) await fetch(B + '/json/new?' + u, { method: 'PUT' });
await new Promise((r) => setTimeout(r, 1500));
const before = (await pages()).length;
const r = spawnSync('node', [new URL('./chrome_tabs_blank.mjs', import.meta.url).pathname], { encoding: 'utf8' });
await new Promise((r) => setTimeout(r, 1000));
const after = await pages();
console.log('до', before, 'закрыто', r.stdout.trim(), 'после', after.length, after.map((t) => t.url));
process.exit(after.length === 1 && after[0].url === 'about:blank' ? 0 : 1);
