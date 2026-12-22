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
// НАЧАЛО РОЛИКА (с 18.12): «3 с %» = «3-секундные просмотры» / «Просмотры» убран — это не доля людей (в «Просмотрах» повторы и обе площадки, см. tools/stats_hook.mjs
// и docs/BROWSER-C.md). Вместо него вторая фаза читает страницу каждого ролика: TikTok — удержание на 3-й секунде и среднее время, YouTube — продолжили /
// не стали смотреть, Meta — среднее время и просмотры отдельно по Instagram и Facebook (доли пропусков там нет → «нет данных»).
//   --hook new (по умолчанию: вышли ≤ 14 дней назад) | all | none | r12,r14,...   Пишет report/market/hook-metrics.md. Паузы 3–8 с, одна вкладка.
// Единственные «клики» — переключение вкладок Instagram/Facebook на странице статистики Meta; ничего не меняется.
// Код выхода: 0 — всё прочитано; 1 — площадка не прочиталась; 2 — ошибка запуска/подключения.
// Запуск раз в день — report/stats/launchd.txt.

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs'; // подключение с повтором и настоящей причиной ошибки
import { hookTikTok, hookYoutube, hookMeta, mmss, pause } from './stats_hook.mjs';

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
const opt = { from: 'r12', platforms: 'tiktok,youtube,meta', hook: 'new' };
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
  // Ролики вне журнала (студийные g-*-studio и любые следующие: их строит студия, build_video.py в журнал их не пишет) —
  // находим сами: подпись content/out/<файл>-caption.txt + дата выхода из журнала публикаций (_private/meta-done.tsv, meta-due.tsv: «дата<TAB>файл»).
  // Не надо ничего вписывать руками: выложили ролик → он в журнале публикаций → попал в сбор. id = имя файла.
  const known = new Set(out.map(v => v.file)), first = out[0]?.release || '0000-00-00', top = out.reduce((m, v) => Math.max(m, v.n), 0);
  const ledger = new Map();
  for (const f of ['meta-due.tsv', 'meta-done.tsv']) {
    const p = path.join(ROOT, '_private', f);
    if (!fs.existsSync(p)) continue;
    for (const l of fs.readFileSync(p, 'utf8').split('\n')) {
      const [d, name] = l.trim().split(/\t+/);
      if (/^\d{4}-\d\d-\d\d$/.test(d || '') && name) ledger.set(name, d);
    }
  }
  for (const [name, d] of [...ledger].sort((a, b) => a[1].localeCompare(b[1]))) {
    const cap = path.join(ROOT, 'content/out', name + '-caption.txt');
    if (known.has(name) || d < first || d > today || !fs.existsSync(cap)) continue;
    out.push({ n: top + 1 + out.length, id: name, file: name, date: d, release: d, key: fs.readFileSync(cap, 'utf8').replace(/\r/g, '').split('\n')[0].trim().slice(0, 30), auto: true });
    log(`${name}: нет в журнале роликов — взят из журнала публикаций (${d})`);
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
function tiktokBlocks(text) {
  return blocksByDuration(text).map(b => {
    const di = b.lines.findIndex(l => /^\d{1,2} [а-я]{3,}\.?,? \d\d:\d\d/i.test(l));
    if (di < 0) return null;
    const raw = b.lines.slice(di + 1).filter(isNum);
    return { caption: b.lines[0], when: b.lines[di], views: num(raw[0]), likes: num(raw[1]), comments: num(raw[2]), note: /[KК]$/i.test(raw[0] || '') ? 'просмотры округлены площадкой' : undefined };
  }).filter(Boolean);
}
async function tiktok(page, vids) {
  await page.goto('https://www.tiktok.com/tiktokstudio/content', { waitUntil: 'domcontentloaded' });
  if (/\/login/.test(page.url())) throw new Error('вход в TikTok потерян — пароли не вводим');
  // Список TikTok подгружается порциями и «виртуализирован» (верхние строки уходят из DOM) — читаем после каждого шага прокрутки и копим строки.
  // Мышь над списком: колесо крутит то, что под ней (в углу — боковое меню, и список дальше первой порции не грузился: r14–r24 «не найден»).
  await page.mouse.move(700, 500);
  const seen = new Map(), texts = [], links = new Map(); // links: подпись (40 знаков) → id ролика; читаем на каждом шаге, пока строки ещё в DOM
  let still = 0;
  for (let i = 0; i < 60 && still < 4; i++) {
    await page.waitForTimeout(1500);
    const text = await bodyText(page);
    texts.push(text);
    // ссылка на ролик у каждой строки списка → id для страницы статистики
    for (const l of await page.evaluate(() => [...document.querySelectorAll('a[href*="/video/"]')].map(a => {
      let n = a;
      for (let i = 0; i < 10 && n.parentElement && n.parentElement.querySelectorAll('a[href*="/video/"]').length === 1; i++) n = n.parentElement;
      return { id: (a.href.match(/\/video\/(\d+)/) || [])[1], text: n.innerText };
    }))) if (l.id) links.set(norm(l.text), l.id);
    const before = seen.size;
    for (const b of tiktokBlocks(text)) {
      const k = norm(b.caption).slice(0, 60) + '|' + b.when;
      if (!(seen.has(k) && seen.get(k).views != null && b.views == null)) seen.set(k, b); // обрезанную прокруткой строку не ставим поверх целой
    }
    still = seen.size === before ? still + 1 : 0;
    if (vids.every(v => [...seen.values()].some(b => norm(b.caption).includes(norm(v.key))))) break;
    await page.mouse.wheel(0, 900);
  }
  if (opt.probe) fs.writeFileSync(path.join(RAW, 'raw-tiktok.txt'), texts.join('\n=====\n'));
  const blocks = [...seen.values()];
  if (!blocks.length) throw new Error('список TikTok не прочитался');
  for (const b of blocks) b.vid = [...links].find(([t]) => t.includes(norm(b.caption).slice(0, 40)))?.[1];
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
// Meta: строки списка подгружаются дольше, чем «текст не растёт 6 с» — ждём по числу строк (чекбоксы), мышь над списком (колесо крутит то, что под ней)
async function scrollRows(page, vids, sel) {
  let last = -1, still = 0;
  await page.mouse.move(700, 500);
  for (let i = 0; i < 50 && still < 7; i++) {
    await page.waitForTimeout(2200);
    const n = await page.locator(sel).count();
    still = n === last ? still + 1 : 0; last = n;
    const t = norm(await bodyText(page));
    if (vids.every(v => t.includes(norm(v.key)))) break;
    await page.mouse.wheel(0, 1500);
  }
}
let META_BASE = null;
async function meta(page, vids) {
  await page.goto('https://business.facebook.com/latest/posts/published_posts', { waitUntil: 'domcontentloaded' });
  if (/\/login|loginpage/.test(page.url())) throw new Error('вход в Meta потерян — пароли не вводим');
  await scrollRows(page, vids, '[aria-label^="Выберите товар с ID"]');
  const text = await bodyText(page);
  if (opt.probe) fs.writeFileSync(path.join(RAW, 'raw-meta-published_posts.txt'), text);
  const bl = blocksByDuration(text);
  if (!bl.length) throw new Error('список Meta не прочитался');
  // id публикаций — у чекбокса строки («Выберите товар с ID …»); строка находится по подписи, одинаковые подписи — по порядку (один и тот же текст у IG-only и FB-only)
  const domRows = await page.evaluate(() => [...document.querySelectorAll('[aria-label^="Выберите товар с ID"]')].map(c => {
    let n = c;
    for (let i = 0; i < 12 && n.parentElement; i++) { n = n.parentElement; if (n.querySelectorAll('[aria-label^="Выберите товар с ID"]').length === 1 && n.innerText.length > 60) break; }
    return { id: c.getAttribute('aria-label').replace(/\D+/g, ''), text: n.innerText };
  }));
  const ckey = l => norm(l).slice(0, 40);
  const queues = new Map();
  for (const r of domRows) { const t = r.text.split('\n').map(norm).filter(l => l && !isDur(l))[0] || ''; const k = ckey(t); (queues.get(k) || queues.set(k, []).get(k)).push(r.id); }
  const taken = new Map();
  const q = new URL(page.url()).searchParams;
  if (q.get('asset_id') && q.get('business_id')) META_BASE = `asset_id=${q.get('asset_id')}&business_id=${q.get('business_id')}`;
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
    const ck = ckey(b.lines[0]);
    const nth = taken.get(ck) || 0; taken.set(ck, nth + 1);
    r.cid = (queues.get(ck) || [])[nth];
    // r.views3 («3-секундные просмотры») — метрика Facebook без повторов; делить на «Просмотры» нельзя, процента из неё нет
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

// ---------- фаза 2: страница каждого ролика — начало (удержание, пролистали, среднее время) ----------
const hookSel = v => opt.hook === 'all' || (opt.hook === 'new' ? (Date.now() - new Date(v.release)) / 864e5 <= 14 : opt.hook.split(',').includes(v.id));
const hooks = {};
if (opt.hook !== 'none') {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 1400 }).catch(() => {});
  for (const p of PLATFORMS) {
    hooks[p] = {};
    for (const v of vids) {
      const x = data[p]?.[v.id];
      if (!x || !hookSel(v)) continue;
      try {
        await pause(page);                                        // §8: пауза 3–8 с между переходами
        if (p === 'tiktok') { if (!x.vid) throw new Error('в списке нет ссылки на ролик'); hooks[p][v.id] = await hookTikTok(page, x.vid); }
        else if (p === 'youtube') { if (!x.ytId) throw new Error('нет id ролика на YouTube'); hooks[p][v.id] = await hookYoutube(page, x.ytId); }
        else { if (!x.cid || !META_BASE) throw new Error('нет id публикации Meta'); hooks[p][v.id] = await hookMeta(page, META_BASE, x.cid); }
        log(`${p} ${v.id}: начало прочитано`);
      } catch (e) {
        hooks[p][v.id] = { error: e.message.split('\n')[0] };
        errors.push(`${p} ${v.id} (начало): ${hooks[p][v.id].error}`);
        await page.screenshot({ path: path.join(RAW, `${p}-${v.id}-hook-error.png`) }).catch(() => {});
        log(`${p} ${v.id}: ОШИБКА начала — ${hooks[p][v.id].error}`);
      }
    }
  }
  await page.close({ runBeforeUnload: false }).catch(() => {});
}
await bgFinish(browser);

// Что площадка показывает про начало. Чего нет — «нет данных»; сами ничего не считаем.
const NO = 'нет данных';
const sec = x => (x == null ? NO : mmss(x));
const pc = x => (x == null ? NO : `${String(x).replace('.', ',')} %`);
function hookText(p, h) {
  if (!h) return null;
  if (h.error) return `${NO} (${h.error})`;
  if (p === 'tiktok') return `на 3 с осталось ${pc(h.ret3)}; среднее ${sec(h.avgSec)}; досмотрели ${pc(h.finish)}`;
  if (p === 'youtube') return `продолжили ${pc(h.stay)}, пролистали ${pc(h.swiped)}; среднее ${h.avg || NO}`;
  return `среднее IG ${sec(h.ig?.avgSec)}, FB ${sec(h.fb?.avgSec)}; % оставшихся — ${NO} (доли пропусков в Meta нет)`;
}
// Строки таблицы начала: по площадке отдельно (у Meta — Instagram и Facebook раздельно)
function hookLines(r, h, x) {
  if (!h) return [];
  const bad = h.error ? `${NO} (${h.error})` : null;
  if (r.platform === 'tiktok') return [[r.id, 'TikTok', bad || pc(h.ret3), 'осталось на 3-й секунде', bad ? NO : sec(h.avgSec), x.views ?? NO]];
  if (r.platform === 'youtube') return [[r.id, 'YouTube', bad || pc(h.stay), 'продолжили смотреть (не пролистали; момент решает YouTube)', bad ? NO : (h.avg || NO), x.views ?? NO]];
  return [
    [r.id, 'Instagram', NO, 'доля пропусков — только в приложении Instagram', bad ? NO : sec(h.ig?.avgSec), bad ? NO : (h.igViews ?? NO)],
    [r.id, 'Facebook', NO, 'в Meta нет доли пропусков/удержания на 3 с', bad ? NO : sec(h.fb?.avgSec), bad ? NO : (h.fbViews ?? NO)],
  ];
}

// ---------- запись ----------
const rowsOut = [];
for (const v of vids) {
  for (const p of PLATFORMS) {
    if (!data[p]) continue;                        // площадка не прочиталась — в «Не прочитано»
    const x = data[p][v.id];
    const plat = x?.platform || (p === 'meta' ? 'instagram+facebook' : p);
    rowsOut.push(x
      ? { id: v.id, release: v.release, platform: plat, onPlatform: x.when || null, views: x.views ?? null, likes: x.likes ?? null, comments: x.comments ?? null, shares: x.shares ?? null, saves: x.saves ?? null, hook: hooks[p]?.[v.id] ?? null, hookText: hookText(p, hooks[p]?.[v.id]), views3: x.views3 ?? null, note: x.note || null }
      : { id: v.id, release: v.release, platform: plat, missing: true });
  }
}
fs.writeFileSync(STATS_JSON, JSON.stringify({ collected: new Date().toISOString(), errors, rows: rowsOut }, null, 2) + '\n');
const f = x => x == null ? '—' : String(x);
const table = ['| ролик | дата выхода | площадка | на площадке | просмотры | лайки | комментарии | репосты | начало ролика (настоящие поля площадки) | примечание |', '|---|---|---|---|---|---|---|---|---|---|']
  .concat(rowsOut.map(r => r.missing
    ? `| ${r.id} | ${r.release} | ${r.platform} | не найден | | | | | | на странице нет ролика с этой подписью |`
    : `| ${r.id} | ${r.release} | ${r.platform} | ${f(r.onPlatform)} | ${f(r.views)} | ${f(r.likes)} | ${f(r.comments)} | ${f(r.shares)} | ${f(r.hookText)} | ${r.note || ''} |`));
// report/market/hook-metrics.md — начало роликов: площадка, % оставшихся, среднее время, просмотры (только то, что показала площадка)
if (opt.hook !== 'none') {
  const lines = [];
  for (const r of rowsOut) if (!r.missing && r.hook) lines.push(...hookLines(r, r.hook, { views: r.views }));
  if (lines.length) {
    const hm = ['# Начало роликов — что показывают сами площадки', '',
      `Снято ${today} ${new Date().toTimeString().slice(0, 5)} (tools/stats_collect.mjs --hook ${opt.hook}). «Нет данных» — площадка этого не показывает; сами не считаем.`,
      'Процент «3-секундные просмотры / просмотры» из Meta НЕ используется: в «Просмотрах» повторы и обе площадки кросспоста (docs/BROWSER-C.md).', '',
      '| ролик | площадка | % оставшихся | что это | среднее время | просмотры |', '|---|---|---|---|---|---|']
      .concat(lines.map(l => '| ' + l.join(' | ') + ' |'));
    const dir = path.join(ROOT, 'report/market');
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'hook-metrics.md'), hm.join('\n') + '\n');
  }
}
const BEGIN = '<!-- STATS:BEGIN -->', END = '<!-- STATS:END -->';
const block = `${BEGIN}\n## Цифры по площадкам (tools/stats_collect.mjs, снято ${today} ${new Date().toTimeString().slice(0, 5)}; машинная копия — content-stats.json)\n\n${table.join('\n')}\n${errors.length ? '\nНе прочитано: ' + errors.join('; ') + '\n' : ''}${END}\n`;
let md = fs.readFileSync(STATS_MD, 'utf8');
const re = new RegExp(`\\n?${BEGIN}[\\s\\S]*?${END}\\n?`);
md = re.test(md) ? md.replace(re, '\n' + block) : md.replace(/\s*$/, '\n\n') + block;
fs.writeFileSync(STATS_MD, md);
console.log(table.join('\n'));
process.exit(errors.length ? 1 : 0);
