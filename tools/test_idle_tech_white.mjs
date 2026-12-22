#!/usr/bin/env node
// Тест белого экрана заставки в настоящем Chrome (B30) — для Мака, где есть puppeteer. В облаке не запускался (браузера там нет).
//   python3 tools/idle_tech.py --out /tmp/idle-white && node tools/test_idle_tech_white.mjs /tmp/idle-white
// 200 раз: атомарно перезаписать data.js (временный файл → rename; каждый пятый раз — сначала недописанный файл без rename, как сбой),
// попросить страницу подгрузить его и на каждом кадре (requestAnimationFrame) проверить, что содержимое на месте и фон не белый.
// Код выхода 0 — белых кадров 0.
import { needPkg, launchOrSkip } from './testenv.mjs';
import fs from 'fs';
import path from 'path';
const puppeteer = await needPkg('puppeteer');
const dir = path.resolve(process.argv[2] || '/tmp/idle-white');
const js = path.join(dir, 'data.js');
const base = fs.readFileSync(js, 'utf8');
const opts = { headless: 'new', args: ['--allow-file-access-from-files', '--disable-background-timer-throttling'] };
if (process.env.CHKA_CHROME) opts.executablePath = process.env.CHKA_CHROME;
const b = await launchOrSkip(puppeteer, opts);
const pg = await b.newPage(); await pg.setViewport({ width: 1440, height: 900 });
await pg.goto('file://' + path.join(dir, 'index.html'), { waitUntil: 'load' });
await pg.evaluate(() => {
  window.__frames = 0; window.__white = 0;
  const b = document.getElementById('board');
  const f = () => { window.__frames++;
    const bg = getComputedStyle(document.body).backgroundColor;
    if (!b.innerHTML || b.innerHTML.length < 200 || !b.textContent.includes('Техработник') || bg === 'rgb(255, 255, 255)') window.__white++;
    requestAnimationFrame(f); };
  requestAnimationFrame(f);
});
const put = (t) => { const tmp = js + '.tmp'; fs.writeFileSync(tmp, t); fs.renameSync(tmp, js); };
for (let i = 0; i < 200; i++) {
  if (i % 5 === 0) { fs.writeFileSync(js, base.slice(0, base.length >> 1)); await pg.evaluate(() => window.__load()); await new Promise(r => setTimeout(r, 30)); }
  put(base.replace(/"built": "[^"]+"/, `"built": "2099-01-01 00:${String(i % 60).padStart(2, '0')}:00"`));
  await pg.evaluate(() => window.__load());
  await new Promise(r => setTimeout(r, 30));
}
const r = await pg.evaluate(() => ({ frames: window.__frames, white: window.__white }));
console.log(JSON.stringify(r));
fs.writeFileSync(js, base);
await b.close();
process.exit(r.white === 0 && r.frames > 100 ? 0 : 1);
