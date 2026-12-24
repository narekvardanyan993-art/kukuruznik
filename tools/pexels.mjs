// Pexels в фоновой вкладке рабочего Chrome (CDP 9222): страницы видео → заголовок, автор, обложка, прямые mp4 (размер из имени).
//   node tools/pexels.mjs <id или ссылка на страницу видео> …      → JSON строкой на видео
// Только чтение публичных страниц; пауза 4 с между страницами (правило браузера). Скачивание — tools/stok.py.
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs';

const args = process.argv.slice(2);
if (!args.length) { console.error('node tools/pexels.mjs <id|url> …'); process.exit(2); }
const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
const ctx = bgCtx(browser);
const page = await ctx.newPage();
try {
  for (const a of args) {
    const id = (a.match(/(\d{5,})\/?$/) || [])[1];
    const url = /^https:/.test(a) ? a : `https://www.pexels.com/video/${id}/`;
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(4500);
    const r = await page.evaluate((id) => {
      const html = document.documentElement.innerHTML;
      const re = new RegExp(`https://videos\\.pexels\\.com/video-files/${id}/[^"'\\\\\\s?]+\\.mp4`, 'g');
      const files = [...new Set(html.match(re) || [])].map(f => {
        const m = f.match(/_(\d+)_(\d+)_(\d+)fps\.mp4$/) || f.match(/(\d+)_(\d+)_(\d+)fps/);
        return { url: f, w: m ? +m[1] : 0, h: m ? +m[2] : 0, fps: m ? +m[3] : 0 };
      }).sort((x, y) => y.w * y.h - x.w * x.h);
      const au = document.querySelector('a[href*="/@"]');
      const og = document.querySelector('meta[property="og:image"]')?.content || '';
      return { title: document.title.replace(/ · Free Stock Video$/, ''), author: au?.textContent?.trim() || '', page: location.href, poster: og, files };
    }, id);
    console.log(JSON.stringify({ id, ...r }));
    await page.waitForTimeout(4000);
  }
} finally {
  await bgFinish(browser);
  await browser.close();
}
