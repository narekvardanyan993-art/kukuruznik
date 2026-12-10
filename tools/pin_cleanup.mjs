#!/usr/bin/env node
// Сверка шаблонного комментария под роликами музея (10.12): под каждым видео должен быть ровно один — верхнего уровня. ТОЛЬКО ЧТЕНИЕ.
//   node tools/pin_cleanup.mjs scan  [--only tiktok,youtube,instagram,facebook] [--url <ссылка>]            # только чтение → report/pin-cleanup/scan.json + png
// Удаление лишних копий (ответы под чужими, дубли) — вручную через меню комментария, только текст MARK; чужие комментарии и наши ответы людям не трогать.
// Правила CLAUDE.md §8: bgCtx (фон), паузы 3–8 с, капча — стоп по площадке, свои вкладки закрыть.
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { connectCDP } from './cdp_connect.mjs';
import { MARK as TEMPLATE_MARK } from './pin_comment.mjs';
import { loadAll, scanPage } from './pin_scan.mjs';
const mi = process.argv.indexOf('--mark-test'); // --mark-test <текст> — только самопроверка сканера на известных ответах (scan, чтение)
const MARK = mi > 0 ? process.argv[mi + 1] : TEMPLATE_MARK;

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'report/pin-cleanup');
const { chromium } = createRequire(path.join(ROOT, 'content/remotion/package.json'))('playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const pause = () => sleep(3000 + Math.random() * 5000);
const argv = process.argv.slice(2);
const mode = argv[0];
const o = { only: null, url: null, dry: false };
for (let i = 1; i < argv.length; i++) {
  if (argv[i] === '--only') o.only = argv[++i].split(',');
  else if (argv[i] === '--url') o.url = argv[++i];
  else if (argv[i] === '--dry-run') o.dry = true;
  else if (argv[i] === '--mark-test') i++;
}
const idOf = u => (u.match(/(?:shorts\/|video\/|reel\/)([\w-]+)/) || [])[1];

function jobs() {
  const out = [];
  for (const l of fs.readFileSync(path.join(ROOT, 'report/pin-comment/videos.tsv'), 'utf8').split('\n')) {
    if (!l.trim() || l.startsWith('#')) continue;
    const [, platform, url, slug, label] = l.split('\t'); out.push({ platform, url, slug, label });
  }
  if (o.url && !out.some(j => j.url === o.url)) out.push({ platform: /tiktok/.test(o.url) ? 'tiktok' : /youtu/.test(o.url) ? 'youtube' : /instagram/.test(o.url) ? 'instagram' : 'facebook', url: o.url, slug: '-', label: 'older' });
  return out.filter(j => (!o.only || o.only.includes(j.platform)) && (!o.url || j.url === o.url));
}

async function openVideo(page, j) {
  const yt = j.url.match(/shorts\/([\w-]+)/);
  await page.goto(yt ? `https://www.youtube.com/watch?v=${yt[1]}` : j.url, { waitUntil: 'domcontentloaded' });
  await sleep(7000);
  if (/captcha|challenge|checkpoint/i.test(page.url())) throw new Error('CAPTCHA ' + page.url());
  if (j.platform === 'tiktok') { // значок комментариев — переключатель: считаем уже загруженные, жмём не больше двух раз
    const n = () => page.locator('[data-e2e="comment-level-1"]').count();
    for (let k = 0; k < 2 && !(await n()); k++) { await page.locator('[data-e2e="comment-icon"]').first().click({ timeout: 20000 }).catch(() => {}); await sleep(5000); }
  }
  if (j.platform === 'instagram') await page.locator('[aria-label="Комментировать"], [aria-label="Comment"]').first().click({ timeout: 20000 }).catch(() => {});
  await sleep(3000);
  const body = await page.evaluate(() => document.body.innerText);
  if (/Подтвердите, что вы человек|captcha|Verify it's you/i.test(body.slice(0, 3000))) throw new Error('CAPTCHA на странице');
  if (page.url().includes('/login') || page.url().includes('accounts.google')) throw new Error('вход потерян ' + page.url());
}

async function scanOne(ctx, j) {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 900 }).catch(() => {});
  try {
    await openVideo(page, j);
    await page.screenshot({ path: path.join(OUT, `open-${j.platform}-${idOf(j.url)}.png`) }).catch(() => {});
    await loadAll(page, j.platform);
    const s = await scanPage(page, MARK);
    await page.screenshot({ path: path.join(OUT, `scan-${j.platform}-${idOf(j.url)}.png`) }).catch(() => {});
    return { ...j, ...s };
  } finally { await page.close({ runBeforeUnload: false }).catch(() => {}); }
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  if (-new Date().getTimezoneOffset() !== 240) { console.error('часы Мака не в Asia/Yerevan'); process.exit(2); }
  const browser = await connectCDP(chromium);
  const ctx = bgCtx(browser);
  const res = [], stop = new Set();
  for (const j of jobs()) {
    if (stop.has(j.platform)) { res.push({ ...j, err: 'площадка остановлена (капча/вход)' }); continue; }
    await pause();
    console.log(new Date().toTimeString().slice(0, 8), j.platform, j.label, j.url);
    try {
      const r = await scanOne(ctx, j);
      res.push(r);
      console.log('  base', r.base, r.hits.map(h => `${h.level}${h.pinned ? '*' : ''}@${h.y}`).join(' ') || 'нет');
    } catch (e) {
      console.log('  ERR', e.message.split('\n')[0]);
      res.push({ ...j, err: e.message.split('\n')[0] });
      if (/CAPTCHA|вход/.test(e.message)) stop.add(j.platform);
    }
  }
  fs.writeFileSync(path.join(OUT, `scan-${o.only ? o.only.join('+') : 'all'}.json`), JSON.stringify(res, null, 1));
  await bgFinish(browser);
}
if (mode === 'scan') await main();
else { console.error('команда: scan'); process.exit(2); }
