#!/usr/bin/env node
// Скачать эталонный ролик (Pinterest / TikTok / Instagram) через рабочий Chrome «C» (CDP 9222) — фоном, без кражи фокуса.
//   node tools/ref_fetch.mjs <папка-выхода> <id> <ссылка> [<id> <ссылка> ...]
// Что делает: открывает страницу фоновой вкладкой (bg_chrome), ловит в сети адреса видео (.mp4 / .m3u8 / video/*),
//   плюс адреса из DOM (<video src>, JSON страницы Pinterest «video_list»), берёт самый крупный mp4 (или HLS через _bin/ffmpeg)
//   и сохраняет <папка>/<id>.mp4. Не вышло — снимки <video> каждые 0,5 с в <папка>/<id>-frames/ (запасной путь «кадры со страницы»).
// Правила §8: пауза 3–8 с между страницами, капча/«подтвердите, что вы человек» → стоп по площадке (строка в _private/narek.md),
//   никаких входов и ввода; свои вкладки закрываются (bgFinish → заставка).
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { connectCDP } from './cdp_connect.mjs';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const FF = path.join(ROOT, '_bin/ffmpeg');
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pause = () => sleep(3000 + Math.random() * 5000);
function pw() { for (const b of ['content/remotion', '_private/mcp-browser']) { try { return createRequire(path.join(ROOT, b, 'package.json'))('playwright-core'); } catch {} } console.error('нет playwright-core'); process.exit(2); }

export function site(url) { return /pinterest\./.test(url) ? 'pinterest' : /tiktok\./.test(url) ? 'tiktok' : /instagram\./.test(url) ? 'instagram' : 'other'; }
// статика площадки (заставка-логотип TikTok, анимации интерфейса) — не ролик
export const STATIC = /ttwstatic|tiktokcdn\.com\/obj\/|\/static\/|logo|\/ies\/|webapp-static|sf-static/i;
export const CAPTCHA = /captcha|verify you are human|подтвердите, что вы человек|unusual traffic|security check|slide to verify|drag the slider/i;

// выбор лучшего адреса: mp4 с наибольшим разрешением в имени (720p > 540p …), иначе первый m3u8
export function pickVideo(urls) {
  const uniq = [...new Set(urls)].filter((u) => /^https?:/.test(u) && !STATIC.test(u));
  const res = (u) => { const m = /(\d{3,4})[pP]|_(\d{3,4})x|\/(\d{3,4})p\//.exec(u); return m ? +(m[1] || m[2] || m[3]) : 0; };
  const mp4 = uniq.filter((u) => /\.mp4(\?|$)|mime_type=video_mp4|\/video\/tos\//.test(u)).sort((a, b) => res(b) - res(a));
  if (mp4.length) return { kind: 'mp4', url: mp4[0] };
  const hls = uniq.filter((u) => /\.m3u8(\?|$)/.test(u));
  if (hls.length) return { kind: 'hls', url: hls.sort((a, b) => res(b) - res(a))[0] };
  return null;
}

async function grabFrames(page, dir) {
  fs.mkdirSync(dir, { recursive: true });
  const v = await page.$('video');
  if (!v) return 0;
  let n = 0;
  await page.evaluate(() => { const x = document.querySelector('video'); if (x) { x.muted = true; x.currentTime = 0; x.play().catch(() => {}); } });
  for (let i = 0; i < 80; i++) {
    const t = await page.evaluate(() => { const x = document.querySelector('video'); return x ? [x.currentTime, x.duration] : [0, 0]; });
    await v.screenshot({ path: path.join(dir, `f${String(i).padStart(3, '0')}.png`) }).catch(() => {});
    n++;
    if (t[1] && t[0] >= t[1] - 0.3) break;
    await sleep(500);
  }
  return n;
}

async function fetchOne(ctx, page, id, url, outDir) {
  const seen = [];
  const onResp = (r) => {
    const u = r.url(); const ct = (r.headers()['content-type'] || '');
    if (/video\/|mpegurl/.test(ct) || /\.(mp4|m3u8)(\?|$)/.test(u)) seen.push(u);
  };
  page.on('response', onResp);
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await sleep(6000);
  await page.evaluate(() => { const x = document.querySelector('video'); if (x) { x.muted = true; x.play().catch(() => {}); } }).catch(() => {});
  await sleep(4000);
  const text = (await page.evaluate(() => document.body?.innerText?.slice(0, 3000) || '').catch(() => '')) + ' ' + page.url();
  if (CAPTCHA.test(text)) return { captcha: true };
  const dom = await page.evaluate(() => {
    const out = [];
    // главный плеер страницы — самый крупный видимый <video> (лента «похожих» мельче или за экраном)
    const area = (v) => { const r = v.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight ? r.width * r.height : 0; };
    const vids = [...document.querySelectorAll('video')].sort((a, b) => area(b) - area(a));
    for (const v of vids) { const u = v.currentSrc || v.src; if (u && !u.startsWith('blob:')) out.push(u); }
    document.querySelectorAll('video source').forEach((v) => { if (v.src && !v.src.startsWith('blob:')) out.push(v.src); });
    const html = document.documentElement.innerHTML;
    for (const m of html.matchAll(/https?:\\?\/\\?\/[^"'\s<>]+?\.(?:mp4|m3u8)[^"'\s<>]*/g)) out.push(m[0].replace(/\\\//g, '/').replace(/\\u0026/g, '&'));
    return out;
  }).catch(() => []);
  page.off('response', onResp);
  // для сверки «тот ли ролик»: заголовок и обложка страницы (og:image) рядом с роликом
  const meta = await page.evaluate(() => ({ title: document.title, og: document.querySelector('meta[property="og:image"]')?.content || '', desc: document.querySelector('meta[property="og:description"],meta[name="description"]')?.content || '' })).catch(() => ({}));
  fs.writeFileSync(path.join(outDir, `${id}-page.json`), JSON.stringify({ url, ...meta }, null, 1));
  if (meta.og) { const r = await ctx.request.get(meta.og, { timeout: 30000 }).catch(() => null); if (r?.ok()) fs.writeFileSync(path.join(outDir, `${id}-og.jpg`), await r.body()); }
  fs.writeFileSync(path.join(outDir, `${id}-urls.txt`), [...new Set([...dom, ...seen])].join('\n') + '\n');
  const best = pickVideo([...dom, ...seen]); // сначала то, что играет в <video> (длинный ролик), потом сеть
  const out = path.join(outDir, `${id}.mp4`);
  if (best?.kind === 'hls') {
    const r = spawnSync(FF, ['-y', '-loglevel', 'error', '-headers', `Referer: ${url}\r\n`, '-i', best.url, '-c', 'copy', out], { encoding: 'utf8', timeout: 180000 });
    if (r.status === 0 && fs.existsSync(out) && fs.statSync(out).size > 50000) return { ok: out, via: 'hls' };
  } else if (best?.kind === 'mp4') {
    const r = await ctx.request.get(best.url, { headers: { Referer: new URL(url).origin + '/' }, timeout: 120000 }).catch((e) => ({ err: e }));
    if (r && !r.err && r.ok()) {
      const buf = await r.body();
      if (buf.length > 50000) { fs.writeFileSync(out, buf); return { ok: out, via: 'mp4' }; }
    }
  }
  const n = await grabFrames(page, path.join(outDir, `${id}-frames`));
  return { frames: n, tried: best?.url || 'нет адреса видео' };
}

async function main() {
  const [outDir, ...rest] = process.argv.slice(2);
  if (!outDir || rest.length < 2 || rest.length % 2) { console.error('node tools/ref_fetch.mjs <папка> <id> <ссылка> [...]'); process.exit(2); }
  fs.mkdirSync(outDir, { recursive: true });
  const { chromium } = pw();
  const browser = await connectCDP(chromium);
  const ctx = bgCtx(browser);
  const stopped = new Set(); let bad = 0;
  try {
    for (let i = 0; i < rest.length; i += 2) {
      const id = rest[i], url = rest[i + 1], s = site(url);
      if (stopped.has(s)) { log(id, 'пропуск: капча на', s); bad++; continue; }
      const page = await ctx.newPage();
      try {
        const r = await fetchOne(ctx, page, id, url, outDir);
        if (r.captcha) {
          stopped.add(s); bad++;
          fs.appendFileSync(path.join(ROOT, '_private/narek.md'), `\n- ${new Date().toISOString()} ref_fetch: капча на ${s} (${id}) — стоп по площадке, повтор не раньше чем через 6 ч\n`);
          log(id, 'КАПЧА на', s, '— стоп по площадке');
        } else if (r.ok) log(id, 'OK', r.via, r.ok);
        else { bad++; log(id, 'видео не скачалось, кадров со страницы:', r.frames, '| адрес:', String(r.tried).slice(0, 120)); }
      } catch (e) { bad++; log(id, 'ОШИБКА', String(e.message).split('\n')[0]); }
      await page.close().catch(() => {});
      if (i + 2 < rest.length) await pause();
    }
  } finally { await bgFinish(browser); }
  process.exit(bad ? 1 : 0);
}
if (import.meta.url === `file://${process.argv[1]}`) main();
