#!/usr/bin/env node
// Ссылки на наши ролики для закреплённого комментария → report/pin-comment/videos.tsv.raw. ТОЛЬКО ЧТЕНИЕ (переходы и чтение DOM).
// Ролики находятся как в tools/stats_collect.mjs: журнал _private/content-stats.md (rN → файл), ключ = первые 30 знаков подписи,
// просмотры — из _private/content-stats.json. Площадки: tiktok, youtube, meta (Instagram Reels + Facebook).
//   node tools/pin_videos_collect.mjs [--ids r12,r14,r17,r22,r23] [--platforms tiktok,youtube,meta]
// Строка: просмотры <tab> площадка <tab> ссылка <tab> slug|- <tab> метка
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'report/pin-comment/videos.tsv.raw');
const SLUG = { r14: 'pogos-petros', r22: 'pogos-petros' }; // у остальных нет своей живой страницы здания → chka.am
const die = m => { console.error('ОШИБКА: ' + m); process.exit(2); };
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const norm = s => (s || '').replace(/[  ​]/g, ' ').replace(/\s+/g, ' ').trim();
const argv = process.argv.slice(2);
const opt = { ids: 'r12,r14,r17,r22,r23', platforms: 'tiktok,youtube,meta' };
for (let i = 0; i < argv.length; i += 2) opt[argv[i].replace(/^--/, '')] = argv[i + 1];
const IDS = opt.ids.split(','), PL = opt.platforms.split(',');
function pw() { for (const b of ['content/remotion', '_private/mcp-browser']) { try { return createRequire(path.join(ROOT, b, 'package.json'))('playwright-core'); } catch {} } die('нет playwright-core'); }

const files = {};
for (const l of fs.readFileSync(path.join(ROOT, '_private/content-stats.md'), 'utf8').split('\n')) {
  const c = l.split(' · '); const m = /^r(\d+)$/.exec(c[1] || '');
  if (m && /^\d{4}-/.test(c[0])) files['r' + m[1]] = c[2];
}
const views = {};
for (const r of JSON.parse(fs.readFileSync(path.join(ROOT, '_private/content-stats.json'), 'utf8')).rows) if (!r.missing) views[r.id + ' ' + (r.platform === 'instagram+facebook' ? 'meta' : r.platform)] = r.views || 0;
const vids = IDS.map(id => {
  const cap = path.join(ROOT, 'content/out', files[id] + '-caption.txt');
  if (!files[id] || !fs.existsSync(cap)) die('нет подписи для ' + id);
  return { id, key: norm(fs.readFileSync(cap, 'utf8').split('\n')[0]).slice(0, 30) };
});

// href ролика по ключу подписи: от узла с текстом поднимаемся к ближайшему предку, у которого есть ссылка нужного вида
const findHref = (page, key, re) => page.evaluate(([k, src]) => {
  const rx = new RegExp(src); const nk = s => (s || '').replace(/\s+/g, ' ');
  const nodes = [...document.querySelectorAll('body *')].filter(e => !['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName) && e.children.length === 0 && nk(e.textContent).includes(k));
  for (const n of nodes) { let p = n; for (let i = 0; i < 12 && p; i++, p = p.parentElement) { const a = [...p.querySelectorAll('a[href]')].find(a => rx.test(a.href)); if (a) return a.href; } }
  return null;
}, [key, re.source]);
async function scrollFind(page, key, re) {
  for (let i = 0; i < 30; i++) { const h = await findHref(page, key, re); if (h) return h; await page.mouse.wheel(0, 2500); await page.waitForTimeout(1500); }
  return null;
}
const RUN = {
  async tiktok(page) {
    await page.goto('https://www.tiktok.com/tiktokstudio/content', { waitUntil: 'domcontentloaded' });
    if (/\/login/.test(page.url())) throw new Error('вход в TikTok потерян');
    await page.waitForTimeout(5000);
    const o = {}; for (const v of vids) o[v.id] = await scrollFind(page, v.key, /\/video\/\d+/); return o;
  },
  async youtube(page) {
    await page.goto('https://studio.youtube.com/', { waitUntil: 'domcontentloaded' });
    await page.waitForURL(/channel\/UC/, { timeout: 60000 }).catch(() => {});
    const ch = (page.url().match(/channel\/(UC[\w-]+)/) || [])[1]; if (!ch) throw new Error('нет канала YouTube Studio');
    const o = {};
    for (const tab of ['short', 'upload']) {
      await page.goto(`https://studio.youtube.com/channel/${ch}/videos/${tab}`, { waitUntil: 'domcontentloaded' });
      await page.locator('ytcp-video-row').first().waitFor({ state: 'attached', timeout: 45000 }).catch(() => {});
      await page.waitForTimeout(4000);
      for (let i = 0; i < 4; i++) { await page.mouse.wheel(0, 3000); await page.waitForTimeout(800); }
      const rows = await page.evaluate(() => [...document.querySelectorAll('ytcp-video-row')].map(r => ({ id: (((r.querySelector('a[href*="/video/"]') || {}).href || '').match(/\/video\/([\w-]{11})/) || [])[1], t: r.innerText.replace(/\s+/g, ' ') })));
      for (const v of vids) { const r = rows.find(r => r.id && r.t.includes(v.key)); if (r && !o[v.id]) o[v.id] = `https://www.youtube.com/shorts/${r.id}`; }
    }
    return o;
  },
  // Meta: список → строка ролика → страница показателей: там ссылка facebook.com/reel/ID и ссылка на Instagram (через l.facebook.com)
  async meta(page) {
    const o = {};
    for (const v of vids) {
      await page.goto('https://business.facebook.com/latest/posts/published_posts', { waitUntil: 'domcontentloaded' });
      if (/\/login|loginpage/.test(page.url())) throw new Error('вход в Meta потерян');
      await page.waitForTimeout(6000);
      const row = page.locator('tr').filter({ hasText: v.key }).first();
      for (let i = 0; i < 30 && !(await row.count()); i++) { await page.mouse.wheel(0, 2500); await page.waitForTimeout(1500); }
      if (!(await row.count())) continue;
      await row.click({ position: { x: 150, y: 20 } });
      await page.waitForTimeout(5000);
      const hs = await page.evaluate(() => [...document.querySelectorAll('a[href]')].map(a => a.href));
      const fb = hs.find(h => /facebook\.com\/reel\/\d+/.test(h) && !/l\.facebook/.test(h));
      let ig = null;
      for (const h of hs) { const m = /instagram\.com(?:\/[^/]+)?\/(?:reel|p)\/([\w-]+)/.exec(decodeURIComponent(h)); if (m) { ig = `https://www.instagram.com/reel/${m[1]}/`; break; } }
      o[v.id] = { fb: fb && fb.replace(/^https?:\/\/(www\.)?/, 'https://www.'), ig };
    }
    return o;
  },
};
const { chromium } = pw();
let browser; try { browser = await chromium.connectOverCDP('http://127.0.0.1:9222', { timeout: 15000 }); } catch { die('нет Chrome на 9222'); }
const ctx = bgCtx(browser); const res = {}, errs = [];
for (const p of PL) {
  const page = await ctx.newPage(); await page.setViewportSize({ width: 1280, height: 900 }).catch(() => {});
  try { res[p] = await RUN[p](page); log(p, JSON.stringify(res[p])); } catch (e) { errs.push(p + ': ' + e.message.split('\n')[0]); log(p, 'ОШИБКА', e.message.split('\n')[0]); }
  await page.close({ runBeforeUnload: false }).catch(() => {});
}
await bgFinish(browser);
const lines = [];
for (const p of PL) for (const v of vids) {
  const x = res[p]?.[v.id]; if (!x) continue;
  const list = p === 'meta' ? [['instagram', x.ig], ['facebook', x.fb]] : [[p, x]];
  for (const [pl, u] of list) if (u) lines.push([views[v.id + ' ' + p] || 0, pl, u, SLUG[v.id] || '-', v.id].join('\t'));
}
fs.mkdirSync(path.dirname(OUT), { recursive: true }); fs.writeFileSync(OUT, lines.join('\n') + '\n');
console.log(lines.join('\n')); if (errs.length) console.log('ОШИБКИ: ' + errs.join('; '));
