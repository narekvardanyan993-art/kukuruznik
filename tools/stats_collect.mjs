#!/usr/bin/env node
// Сборщик цифр наших роликов без ИИ: TikTok Studio, YouTube Studio, Meta Business Suite (Instagram + Facebook «Չկա Museum»).
// Рабочий Chrome «C» (CDP 127.0.0.1:9222, уже залогинен). ТОЛЬКО ЧТЕНИЕ: переходы по адресам и чтение текста/DOM.
// Никаких кликов, входа/выхода, настроек, публикаций, удалений, рекламы. Снимок — только при ошибке (страница не прочиталась).
//
//   node tools/stats_collect.mjs                       # все ролики с r12, все площадки
//   node tools/stats_collect.mjs --from r12 --platforms tiktok,youtube,meta
//   node tools/stats_collect.mjs --probe               # + сырой текст страниц в report/stats/raw-*.txt
//
// Запись: _private/content-stats.md (блок между STATS:BEGIN/END; строки журнала video_log.py выше не трогаем) и _private/content-stats.json.
// Ролик находится по началу первой строки подписи (30 знаков) из content/out/<файл>-caption.txt — как в publish_social.mjs;
// не нашёлся — по дате выхода, если на эту дату на площадке ровно один неопознанный ролик.
// Журнал роликов даёт rN → файл и дату выхода. Meta: Instagram Reels и Facebook идут одной строкой (кросспостинг), цифры общие.
// Код выхода: 0 — всё прочитано; 1 — площадка не прочиталась; 2 — ошибка запуска/подключения.
// Запуск раз в день — report/stats/launchd.txt.

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs'; // подключение с повтором и настоящей причиной ошибки

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const die = (m, c = 2) => { console.error('ОШИБКА: ' + m); process.exit(c); };
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
function loadPlaywright() {
  for (const base of ['content/remotion', '_private/mcp-browser']) {
    try { return createRequire(path.join(ROOT, base, 'package.json'))('playwright-core'); } catch {}
  }
  die('нет playwright-core ни в content/remotion/node_modules, ни в _private/mcp-browser/node_modules');
}

// ---------- аргументы ----------
const argv = process.argv.slice(2);
const opt = { from: 'r12', platforms: 'tiktok,youtube,meta' };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--probe') opt.probe = true;
  else if (a.startsWith('--')) opt[a.slice(2)] = argv[++i];
  else die('непонятный аргумент ' + a);
}
const fm = /^r(\d+)$/.exec(opt.from);
if (!fm) die('--from в виде r12');
const FROM = +fm[1];
const PLATFORMS = opt.platforms.split(',').map(s => s.trim()).filter(Boolean);
for (const p of PLATFORMS) if (!['tiktok', 'youtube', 'meta'].includes(p)) die('неизвестная площадка ' + p);
const STATS_MD = path.join(ROOT, '_private/content-stats.md');
const STATS_JSON = path.join(ROOT, '_private/content-stats.json');
const RAW = path.join(ROOT, 'report/stats');
fs.mkdirSync(RAW, { recursive: true });
const today = new Date().toLocaleDateString('sv-SE');

// ---------- ролики: журнал + подписи ----------
function loadVideos() {
  const by = new Map();
  for (const line of fs.readFileSync(STATS_MD, 'utf8').split('\n')) {
    const c = line.split(' · ');
    if (c.length < 4 || !/^\d{4}-\d\d-\d\d$/.test(c[0])) continue;
    const m = /^r(\d+)( публикация)?$/.exec(c[1]);
    if (!m || +m[1] < FROM) continue;
    const n = +m[1];
    const v = by.get(n) || { n, id: 'r' + n };
    if (m[2]) { v.published = c[0]; const yt = /youtube\.com\/shorts\/([\w-]+)/.exec(c[3] || ''); if (yt) v.ytId = yt[1]; }
    else { v.file = c[2]; v.date = c[0]; }
    by.set(n, v);
  }
  const out = [];
  for (const v of [...by.values()].sort((a, b) => a.n - b.n)) {
    if (!v.file) continue;
    const cap = path.join(ROOT, 'content/out', v.file + '-caption.txt');
    if (!fs.existsSync(cap)) { log(`${v.id}: нет подписи ${path.relative(ROOT, cap)} — не ролик для площадок, пропуск`); continue; }
    v.key = fs.readFileSync(cap, 'utf8').replace(/\r/g, '').split('\n')[0].trim().slice(0, 30);
    v.release = v.published || v.date;
    out.push(v);
  }
  return out;
}

// ---------- разбор ----------
const norm = s => (s || '').replace(/[\u00a0\u202f\u200b]/g, ' ').replace(/\s+/g, ' ').trim();
// «1 234», «1,902», «59K», «1,2 тыс.», «1.2M» → число
function num(s) {
  const t = norm(s);
  const m = /^([\d\s.,]+?)\s*(тыс\.?|K|К|млн\.?|M|М)?$/i.exec(t);
  if (!m || !/\d/.test(m[1])) return null;
  const d = m[1].replace(/\s/g, '');
  if (!m[2]) return +d.replace(/[.,](?=\d{3}(\D|$))/g, '').replace(',', '.');
  return Math.round(+d.replace(',', '.') * (/^(тыс|K|К)/i.test(m[2]) ? 1e3 : 1e6));
}
const isNum = l => /^[\d\s.,]+(тыс\.?|K|К|млн\.?|M|М)?$/i.test(norm(l)) && /\d/.test(l);
const isDur = l => /^\d{1,2}:\d\d$/.test(l);
const MONTHS = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
// «8 дек, 20:00» / «8 декабрь 2026 г. 19:59» / «8 дек. 2026 г.» → 'ММ-ДД'
function mmdd(s) {
  const m = /(\d{1,2})\s+([а-я]{3,})/i.exec(s || '');
  if (!m) return null;
  const i = MONTHS.findIndex(x => m[2].toLowerCase().startsWith(x));
  return i < 0 ? null : String(i + 1).padStart(2, '0') + '-' + String(+m[1]).padStart(2, '0');
}
async function bodyText(page) { return page.evaluate(() => document.body.innerText); }
// Блоки списка по тексту страницы: «длительность, подпись, …, дата, значения» — без привязки к вёрстке
function blocksByDuration(text) {
  const lines = text.split('\n').map(norm).filter(Boolean);
  const idx = lines.map((l, i) => isDur(l) ? i : -1).filter(i => i >= 0);
  return idx.map((s, k) => ({ lines: lines.slice(s + 1, k + 1 < idx.length ? idx[k + 1] : lines.length), head: lines.slice(0, idx[0]) }));
}
// Список подгружается порциями: читаем и прокручиваем, пока не появятся все ролики или текст не перестанет расти
async function scrollUntil(page, vids) {
  let last = 0, still = 0;
  for (let i = 0; i < 40 && still < 4; i++) {
    await page.waitForTimeout(1500);
    const t = norm(await bodyText(page));
    still = t.length === last ? still + 1 : 0; last = t.length;
    if (vids.every(v => t.includes(norm(v.key)))) break;
    await page.mouse.wheel(0, 2500);
  }
}
// по началу подписи; не нашлось — по дате выхода, если на эту дату на площадке ровно один неопознанный ролик
function matchBlocks(blocks, vids) {
  const out = {}, used = new Set();
  for (const v of vids) {
    const i = blocks.findIndex((b, j) => !used.has(j) && norm(b.caption).includes(norm(v.key)));
    if (i >= 0) { used.add(i); out[v.id] = blocks[i]; }
  }
  for (const v of vids) {
    if (out[v.id]) continue;
    const [, mo, dd] = v.release.split('-');
    const d = mo + '-' + dd;
    const cand = blocks.map((b, j) => [b, j]).filter(([b, j]) => !used.has(j) && mmdd(b.when) === d);
    const claim = vids.filter(x => !out[x.id] && x.release === v.release);
    if (cand.length === 1 && claim.length === 1) { used.add(cand[0][1]); out[v.id] = { ...cand[0][0], note: 'найден по дате (подпись другая)' }; }
  }
  return out;
}

// ---------- TikTok ----------
// Список контента: длительность · подпись · [Закреплено] · дата · «Все» · просмотры · лайки · комментарии
async function tiktok(page, vids) {
  await page.goto('https://www.tiktok.com/tiktokstudio/content', { waitUntil: 'domcontentloaded' });
  if (/\/login/.test(page.url())) throw new Error('вход в TikTok потерян — пароли не вводим');
  await scrollUntil(page, vids);
  const text = await bodyText(page);
  if (opt.probe) fs.writeFileSync(path.join(RAW, 'raw-tiktok.txt'), text);
  const blocks = blocksByDuration(text).map(b => {
    const di = b.lines.findIndex(l => /^\d{1,2} [а-я]{3,}\.?,? \d\d:\d\d/i.test(l));
    if (di < 0) return null;
    const raw = b.lines.slice(di + 1).filter(isNum);
    return { caption: b.lines[0], when: b.lines[di], views: num(raw[0]), likes: num(raw[1]), comments: num(raw[2]), note: /[KК]$/i.test(raw[0] || '') ? 'просмотры округлены площадкой' : undefined };
  }).filter(Boolean);
  if (!blocks.length) throw new Error('список TikTok не прочитался');
  return matchBlocks(blocks, vids);
}

// ---------- YouTube ----------
// Таблица Shorts: … | видимость | дата | статус | просмотры | комментарии (отметок «нравится» в таблице нет)
async function youtube(page, vids) {
  await page.goto('https://studio.youtube.com/', { waitUntil: 'domcontentloaded' });
  await page.waitForURL(/studio\.youtube\.com\/channel\/UC/, { timeout: 60000 }).catch(() => {});
  if (/accounts\.google\.com/.test(page.url())) throw new Error('вход в YouTube потерян — пароли не вводим');
  const ch = (page.url().match(/channel\/(UC[\w-]+)/) || [])[1];
  if (!ch) throw new Error('не открылся канал в YouTube Studio');
  const blocks = [];
  for (const tab of ['short', 'upload']) {
    await page.goto(`https://studio.youtube.com/channel/${ch}/videos/${tab}`, { waitUntil: 'domcontentloaded' });
    await page.locator('ytcp-video-row').first().waitFor({ state: 'attached', timeout: 45000 }).catch(() => {});
    await page.waitForTimeout(4000);
    for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 3000); await page.waitForTimeout(800); }
    const rows = await page.evaluate(() => [...document.querySelectorAll('ytcp-video-row')].map(r => ({
      id: (((r.querySelector('a[href*="/video/"]') || {}).href || '').match(/\/video\/([\w-]{11})/) || [])[1] || '',
      cells: r.innerText.split('\n').map(s => s.trim()).filter(Boolean),
    })));
    if (opt.probe) fs.writeFileSync(path.join(RAW, `raw-youtube-${tab}.txt`), rows.map(r => r.id + ' ' + r.cells.join(' | ')).join('\n'));
    for (const r of rows) {
      const di = r.cells.findIndex(l => /^\d{1,2} [а-я]{3,}\.? 20\d\d/i.test(l) || /^[A-Z][a-z]{2} \d{1,2}, 20\d\d/.test(l));
      if (di < 0) continue;
      const cap = r.cells.slice(1, di).join(' ');
      if (blocks.some(b => b.caption === cap && b.when === r.cells[di])) continue;
      const tail = r.cells.slice(di + 1).filter(isNum).map(num);
      blocks.push({ ytId: r.id, caption: cap, when: r.cells[di], views: tail[0], comments: tail[1] });
    }
  }
  if (!blocks.length) throw new Error('таблица YouTube не прочиталась');
  const out = matchBlocks(blocks, vids);
  return out;
}

// ---------- Meta (Instagram Reels + Facebook, кросспостинг одной строкой) ----------
const META_COLS = [['reach', /^охват/i], ['views', /^просмотры/i], ['viewers', /^зрители/i], ['followers', /подписчик/i], ['interactions', /^взаимодействия/i], ['likes', /нравится|реакции/i], ['comments', /^комментарии/i], ['shares', /^репосты/i], ['saves', /^сохранения/i], ['clicks', /^клики/i], ['watch', /^время просмотра/i], ['avg', /^среднее время/i], ['views3', /^3-секунд/i], ['revenue', /доход/i]];
async function meta(page, vids) {
  await page.goto('https://business.facebook.com/latest/posts/published_posts', { waitUntil: 'domcontentloaded' });
  if (/\/login|loginpage/.test(page.url())) throw new Error('вход в Meta потерян — пароли не вводим');
  await scrollUntil(page, vids);
  const text = await bodyText(page);
  if (opt.probe) fs.writeFileSync(path.join(RAW, 'raw-meta-published_posts.txt'), text);
  const bl = blocksByDuration(text);
  if (!bl.length) throw new Error('список Meta не прочитался');
  // Подписи колонок — между «Статус» и первой длительностью; значения идут после даты в том же порядке
  const hs = bl[0].head.lastIndexOf('Статус');
  const keys = bl[0].head.slice(hs + 1).map(h => (META_COLS.find(([, re]) => re.test(h)) || [])[0]);
  if (hs < 0 || !keys.includes('views')) throw new Error('не нашёл заголовки колонок Meta («Статус … Просмотры»)');
  const blocks = bl.map(b => {
    const di = b.lines.findIndex(l => /\d{4} г\.\s*\d{1,2}:\d\d/.test(l));
    if (di < 0) return null;
    const joined = b.lines.join(' ');
    const r = { caption: b.lines[0], when: b.lines[di], platform: /кросспостинг/i.test(joined) ? 'instagram+facebook' : /instagram/i.test(joined) ? 'instagram' : 'facebook' };
    const vals = b.lines.slice(di + 1, di + 1 + keys.length);
    keys.forEach((k, i) => { if (k && vals[i] != null) r[k] = ['watch', 'avg', 'revenue'].includes(k) ? vals[i] : (isNum(vals[i]) ? num(vals[i]) : null); });
    if (r.views && r.views3 != null) r.retention = `3 с: ${Math.round(100 * r.views3 / r.views)} %` + (r.avg ? `, среднее ${r.avg}` : '');
    return r;
  }).filter(Boolean);
  return matchBlocks(blocks, vids);
}

// ---------- запуск ----------
const vids = loadVideos();
if (!vids.length) die('в журнале нет роликов с ' + opt.from);
log('роликов: ' + vids.map(v => v.id).join(', '));
spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' }); // сторож 9222
const { chromium } = loadPlaywright();
let browser;
try { browser = await connectCDP(chromium); }
catch (e) { die(e.message + ' (touch ~/chka-helper/inbox/agent-chrome и повторить)'); }
const ctx = bgCtx(browser);
const RUN = { tiktok, youtube, meta };
const data = {}, errors = [];
for (const p of PLATFORMS) {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 900 }).catch(() => {});
  try {
    data[p] = await RUN[p](page, vids);
    log(`${p}: найдено ${Object.keys(data[p]).length} из ${vids.length}`);
  } catch (e) {
    errors.push(`${p}: ${e.message.split('\n')[0]}`);
    await page.screenshot({ path: path.join(RAW, `${p}-error.png`) }).catch(() => {});
    log(`${p}: ОШИБКА — ${e.message.split('\n')[0]}`);
  }
  await page.close({ runBeforeUnload: false }).catch(() => {});
}
await bgFinish(browser);

// ---------- запись ----------
const rowsOut = [];
for (const v of vids) {
  for (const p of PLATFORMS) {
    if (!data[p]) continue;                        // площадка не прочиталась — в «Не прочитано»
    const x = data[p][v.id];
    const plat = x?.platform || (p === 'meta' ? 'instagram+facebook' : p);
    rowsOut.push(x
      ? { id: v.id, release: v.release, platform: plat, onPlatform: x.when || null, views: x.views ?? null, likes: x.likes ?? null, comments: x.comments ?? null, shares: x.shares ?? null, saves: x.saves ?? null, retention: x.retention ?? null, note: x.note || null }
      : { id: v.id, release: v.release, platform: plat, missing: true });
  }
}
fs.writeFileSync(STATS_JSON, JSON.stringify({ collected: new Date().toISOString(), errors, rows: rowsOut }, null, 2) + '\n');
const f = x => x == null ? '—' : String(x);
const table = ['| ролик | дата выхода | площадка | на площадке | просмотры | лайки | комментарии | репосты | досмотры / удержание | примечание |', '|---|---|---|---|---|---|---|---|---|---|']
  .concat(rowsOut.map(r => r.missing
    ? `| ${r.id} | ${r.release} | ${r.platform} | не найден | | | | | | на странице нет ролика с этой подписью |`
    : `| ${r.id} | ${r.release} | ${r.platform} | ${f(r.onPlatform)} | ${f(r.views)} | ${f(r.likes)} | ${f(r.comments)} | ${f(r.shares)} | ${f(r.retention)} | ${r.note || ''} |`));
const BEGIN = '<!-- STATS:BEGIN -->', END = '<!-- STATS:END -->';
const block = `${BEGIN}\n## Цифры по площадкам (tools/stats_collect.mjs, снято ${today} ${new Date().toTimeString().slice(0, 5)}; машинная копия — content-stats.json)\n\n${table.join('\n')}\n${errors.length ? '\nНе прочитано: ' + errors.join('; ') + '\n' : ''}${END}\n`;
let md = fs.readFileSync(STATS_MD, 'utf8');
const re = new RegExp(`\\n?${BEGIN}[\\s\\S]*?${END}\\n?`);
md = re.test(md) ? md.replace(re, '\n' + block) : md.replace(/\s*$/, '\n\n') + block;
fs.writeFileSync(STATS_MD, md);
console.log(table.join('\n'));
process.exit(errors.length ? 1 : 0);
