// Поиск видео на Pexels в фоновой вкладке рабочего Chrome (CDP 9222): страница поиска → ссылки на видео, заголовки, обложки.
//   node tools/pexels_search.mjs "<запрос>" ["<запрос>" …] [--max 24] [--posters <папка>]   → JSON строкой на видео {q, id, title, page, poster[, file]}
//   --posters: обложки (images.pexels.com, w=480) сохраняются как <папка>/<id>.jpg — смотреть глазами перед выбором.
// Только чтение публичных страниц; пауза 5 с между страницами (правило браузера). Прямые mp4 — tools/pexels.mjs, скачивание — tools/stok.py.
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const argv = process.argv.slice(2);
let max = 24, posters = '';
const qs = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === '--max') max = +argv[++i] || max;
  else if (argv[i] === '--posters') posters = argv[++i];
  else qs.push(argv[i]);
}
if (!qs.length) { console.error('node tools/pexels_search.mjs "<query>" … [--max N] [--posters <папка для обложек id.jpg>]'); process.exit(2); }
if (posters) mkdirSync(posters, { recursive: true });
const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
const ctx = bgCtx(browser);
const page = await ctx.newPage();
try {
  for (const q of qs) {
    const url = `https://www.pexels.com/search/videos/${encodeURIComponent(q)}/`;
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(5000);
    const t = await page.title();
    if (/just a moment|captcha|attention required/i.test(t)) { console.error(`STOP: проверка/капча на Pexels («${t}») — повтор не раньше чем через 6 ч`); process.exitCode = 3; break; }
    await page.evaluate(() => window.scrollBy(0, 1500));
    await page.waitForTimeout(2500);
    const items = await page.evaluate(() => {
      const out = new Map();
      for (const a of document.querySelectorAll('a[href*="/video/"]')) {
        const href = a.href.split('?')[0];
        const m = href.match(/\/video\/(?:[^/]*-)?(\d{5,})\/?$/);
        if (!m || out.has(m[1])) continue;
        const box = a.closest('article') || a.parentElement;
        const img = box?.querySelector('img[src*="images.pexels.com"], img[srcset]') || a.querySelector('img');
        const vid = box?.querySelector('video');
        const poster = vid?.poster || img?.src || '';
        const title = (a.getAttribute('title') || a.getAttribute('aria-label') || img?.alt || href.replace(/.*\/video\/|-\d+\/?$/g, '').replace(/-/g, ' ')).trim();
        out.set(m[1], { id: m[1], title, page: href, poster });
      }
      return [...out.values()];
    });
    for (const it of items.slice(0, max)) {
      if (posters && it.poster && /^https:\/\/images\.pexels\.com\//.test(it.poster)) {
        try {
          const r = await page.request.get(it.poster.replace(/w=\d+/, 'w=480'), { timeout: 20000 });
          if (r.ok()) { const f = join(posters, `${it.id}.jpg`); writeFileSync(f, await r.body()); it.file = f; }
        } catch { /* обложка не обязательна */ }
      }
      console.log(JSON.stringify({ q, ...it }));
    }
    await page.waitForTimeout(5000);
  }
} finally {
  await bgFinish(browser);
  await browser.close();
}
