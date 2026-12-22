#!/usr/bin/env node
// Сборщик комментариев под нашими роликами/постами без ИИ: TikTok Studio, YouTube Studio, Meta Business Suite (Instagram + Facebook «Չկա Museum»).
// Рабочий Chrome «C» (CDP 127.0.0.1:9222, уже залогинен). Пароли не вводим, вход потерян — ошибка площадки.
//
//   node tools/comments_collect.mjs [collect] [--days 14] [--platforms tiktok,youtube,instagram,facebook] [--probe]
//       Режим по умолчанию. ТОЛЬКО ЧТЕНИЕ: переходы по адресам, прокрутка, раскрытие «Просмотреть N ответов», чтение текста.
//       Ни ответов, ни лайков, ни удаления/скрытия, ни блокировок. Пишет только НОВЫЕ (ещё не виденные) комментарии
//       в _private/comments/ГГГГ-ММ-ДД.md (второй запуск за день — дополнение в тот же файл) и учёт в _private/comments/seen.json.
//   node tools/comments_collect.mjs like [<файл-ответов>...] [--ids id1,id2] [--dry-run]
//       Лайк от имени музея: комментариям из файлов ответов (по #c=…) и по --ids (эмодзи/стикеры/благодарности). Только лайк, больше ничего. Уже лайкнутое пропускает (seen.likes); список — _private/comments/likes-log.md.
//   node tools/comments_collect.mjs stickers [--ids id1,id2] [--dry-run]
//       ТОЛЬКО ЧТЕНИЕ: вырезка картинки самого комментария-стикера/GIF (элемент комментария, не вся страница) → report/comments/stickers/<id>.png.
//       Без --ids — стикеры/GIF/эмодзи-без-текста из seen.json, на которые мы не ответили и которые не лайкнуты. Ничего не лайкает и не пишет. Лист — tools/comments_stickers_sheet.py.
//   node tools/comments_collect.mjs reply <файл-ответов> [--dry-run]
//       Публикует ответы ТОЛЬКО из файла (кладёт советник после «да» Нарека). Строка файла: <ссылка на комментарий> → <текст ответа>
//       («->» или табуляция вместо стрелки тоже можно; # — комментарий). Ссылка — из поля «Ссылка» файла комментариев.
//       Нет файла / нет строк — ничего не отвечает. Дубль не отправляется: проверка по seen.json (replies и отметка «отвечено», снятая со страницы при сборе). --dry-run — только найти комментарий и поле ответа, ничего не писать.
// Код выхода: 0 — всё прочитано/сделано; 1 — площадка не прочиталась или ответ не ушёл; 2 — ошибка запуска/подключения.
// Запуск раз в день 09:40 — report/comments/launchd.txt.

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import { spawnSync } from 'child_process';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs'; // подключение с повтором и настоящей причиной ошибки

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const DIR = path.join(ROOT, '_private/comments');
const SEEN = path.join(DIR, 'seen.json');
const RAW = path.join(ROOT, 'report/comments');
const CHK = path.join(ROOT, 'report/reply-check');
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
const mode = ['collect', 'reply', 'like', 'verify', 'peek', 'delwrong', 'stickers'].includes(argv[0]) ? argv.shift() : 'collect';
const opt = { days: '14', platforms: 'tiktok,youtube,instagram,facebook' };
let replyFile = null;
const likeFiles = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--probe') opt.probe = true;
  else if (a === '--dry-run') opt.dry = true;
  else if (a === '--force') opt.force = true;
  else if (a.startsWith('--')) opt[a.slice(2)] = argv[++i];
  else if (mode === 'reply' && !replyFile) replyFile = a;
  else if (mode === 'like') likeFiles.push(a);
  else die('непонятный аргумент ' + a);
}
const DAYS = +opt.days;
if (!(DAYS > 0)) die('--days — число дней');
const PLATFORMS = opt.platforms.split(',').map(s => s.trim()).filter(Boolean);
for (const p of PLATFORMS) if (!['tiktok', 'youtube', 'instagram', 'facebook'].includes(p)) die('неизвестная площадка ' + p);
fs.mkdirSync(DIR, { recursive: true });
fs.mkdirSync(RAW, { recursive: true });
fs.mkdirSync(CHK, { recursive: true });

// ---------- общее ----------
const norm = s => (s || '').replace(/[\u00a0\u202f\u200b\u200e\u200f\ufeff]/g, ' ').replace(/\s+/g, ' ').trim();
const lines = t => t.split('\n').map(norm).filter(Boolean);
const OWN = /^(chka[._]?am|չկա museum|chka\.am museum)$/i;
const now = new Date();
const MONTHS = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
const UNIT = [[/^сек/, 1e3], [/^мин/, 6e4], [/^ч/, 36e5], [/^(дн|дня|дней|день)/, 864e5], [/^нед/, 7 * 864e5], [/^мес/, 30 * 864e5], [/^(г\.|год|лет|года)/, 365 * 864e5]];
/** «9 ч назад», «3 дн. назад», «1 нед.», «6 дней назад», «23 ч.», «8 декабрь 2026 г. в 02:24» → Date | null */
function when(s) {
  s = norm(s);
  const a = /(\d{1,2})\s+([а-я]{3,})\.?\s+(20\d\d)(?:\s*г\.)?(?:\s+в\s+(\d{1,2}):(\d\d))?/i.exec(s);
  if (a) { const mo = MONTHS.findIndex(x => a[2].toLowerCase().startsWith(x)); if (mo >= 0) return new Date(+a[3], mo, +a[1], +(a[4] || 12), +(a[5] || 0)); }
  const b = /(\d+)\s*([а-я.]+)/i.exec(s);
  if (b) { const u = UNIT.find(([re]) => re.test(b[2])); if (u) return new Date(now.getTime() - +b[1] * u[1]); }
  if (/только что|сейчас|now/i.test(s)) return new Date(now);
  if (/вчера/i.test(s)) return new Date(now.getTime() - 864e5);
  return null;
}
const ymd = d => d.toLocaleDateString('sv-SE');
const inWindow = d => !d || d.getTime() >= now.getTime() - DAYS * 864e5;
const mkid = (c) => crypto.createHash('sha1').update([c.platform, norm(c.video).slice(0, 40), c.author, norm(c.text)].join('|')).digest('hex').slice(0, 10);
const readSeen = () => fs.existsSync(SEEN) ? JSON.parse(fs.readFileSync(SEEN, 'utf8')) : { items: {}, replies: {} };
const writeSeen = s => fs.writeFileSync(SEEN, JSON.stringify(s, null, 1) + '\n');
const EMPTY = '(без текста: стикер/гиф/эмодзи)';
const isOwnPinned = c => !c.author || /^Ամբողջ պատմությունը/.test(norm(c.text));

async function connect() {
  spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' }); // сторож 9222
  const { chromium } = loadPlaywright();
  try { return await connectCDP(chromium); }
  catch (e) { die(e.message + ' (touch ~/chka-helper/inbox/agent-chrome и повторить)'); }
}
const body = page => page.evaluate(() => document.body.innerText);
async function newPage(ctx) { const p = await ctx.newPage(); await p.setViewportSize({ width: 1400, height: 1000 }).catch(() => {}); return p; }
async function scrollMore(page, x, y, n = 1, dy = 1000) { await page.mouse.move(x, y); for (let i = 0; i < n; i++) { await page.mouse.wheel(0, dy); await page.waitForTimeout(1200); } }
// Раскрыть ответы (только чтение): кликаем «Просмотреть N ответ…» / «Показать ещё …» пока они есть
async function expand(page, re, max = 25) {
  for (let i = 0; i < max; i++) {
    let hit = null;
    for (const b of await page.getByText(re).all()) if (await b.isVisible().catch(() => false)) { hit = b; break; }
    if (!hit) break;
    await hit.click({ timeout: 3000 }).catch(() => {});
    await page.waitForTimeout(900);
  }
}
const mkc = (platform, video, author, text, w, whenText, link, replied, extra = {}) =>
  ({ platform, video: norm(video).slice(0, 90), author, text: norm(text) || EMPTY, when: w ? w.toISOString() : null, whenText, link, replied, ...extra });

// ---------- TikTok ----------
// Комментарий: автор · «·» · время · [текст] · лайки · [Просмотреть N ответ] · Ответить · Удалить · подпись ролика. Ответ: то же, но после «Удалить» — «Скрыть»; у нашего после автора — «Автор».
const TT = 'https://www.tiktok.com/tiktokstudio/comment';
function parseTikTok(text) {
  const L = lines(text);
  const starts = [];
  for (let i = 1; i < L.length - 1; i++) if (L[i] === '·' && /назад|ч$|мин|нед|дн|мес|^\d+ [а-я]{3,}/i.test(L[i + 1])) starts.push(i - 1);
  const out = [];
  starts.forEach((s, k) => {
    const blk = L.slice(s, k + 1 < starts.length ? starts[k + 1] : L.length);
    const own = blk[1] === 'Автор';
    const ti = blk.indexOf('·') + 1; if (ti <= 0) return;
    const author = blk[0] === 'Автор' ? '' : blk[0];
    const ot = blk.findIndex(l => l === 'Ответить'); if (ot < 0) return;
    let ni = ot - 1; if (/^Просмотреть/.test(blk[ni] || '')) ni--;
    const likes = /^\d+$/.test(blk[ni] || '') ? ni : ot;
    const txt = blk.slice(ti + 1, likes).filter(l => l !== 'Автор').join(' ');
    const ud = blk.indexOf('Удалить');
    const tail = ud >= 0 ? blk[ud + 1] : undefined;
    out.push({ author, own, text: txt, whenText: blk[ti], isReply: tail === 'Скрыть', video: tail && tail !== 'Скрыть' ? tail : '', hasReplies: blk.some(l => /^Просмотреть/.test(l)) });
  });
  const res = []; let top = null;
  for (const b of out) {
    if (!b.isReply) { top = b; res.push(b); b.replied = false; }
    else if (b.own && top) top.replied = true;
  }
  return res.filter(b => !b.own);
}
async function readTikTok(page) {
  await page.goto(TT, { waitUntil: 'domcontentloaded' });
  if (/\/login/.test(page.url())) throw new Error('вход в TikTok потерян — пароли не вводим');
  await page.waitForFunction(() => /Все комментарии/.test(document.body.innerText), null, { timeout: 45000 }).catch(() => { throw new Error('страница комментариев TikTok не открылась'); });
  await page.waitForTimeout(3000);
  // Список виртуальный (верхние уходят из DOM при прокрутке): читаем после каждого шага и копим;
  // одинаковые строки одного снимка — разные комментарии (берём максимум по снимкам)
  const acc = new Map(); let still = 0, lastTxt = '';
  for (let i = 0; i < 50 && still < 6; i++) {
    await expand(page, /^Просмотреть\s+\d+\s+ответ/, 3);
    const t = await body(page);
    if (opt.probe) fs.writeFileSync(path.join(RAW, 'raw-tiktok.txt'), t);
    const bl = parseTikTok(t);
    const cnt = new Map(); let grew = false;
    for (const b of bl) {
      const k = [b.author, b.text, b.whenText, b.video.slice(0, 40)].join('|');
      const n = (cnt.get(k) || 0) + 1; cnt.set(k, n);
      const e = acc.get(k);
      if (!e) { acc.set(k, { ...b, n }); grew = true; }
      else { if (n > e.n) { e.n = n; grew = true; } if (b.replied) e.replied = true; }
    }
    lastTxt = t;
    if (opt.probe) log(`tiktok шаг ${i}: в снимке ${bl.length}, всего ${acc.size}, рост ${grew}`);
    const oldest = bl.length ? when(bl[bl.length - 1].whenText) : null;
    if (oldest && !inWindow(oldest)) break;
    still = grew ? 0 : still + 1;
    await scrollMore(page, 800, 600, 1, 1500);
  }
  const empty = /Комментариев пока нет|No comments/i.test(lastTxt);
  if (!acc.size && !empty) throw new Error('комментарии TikTok не прочитались');
  const res = [];
  for (const b of acc.values()) for (let n = 0; n < b.n; n++) res.push(b);
  return res.map(b => mkc('tiktok', b.video, b.author, b.text, when(b.whenText), b.whenText, TT, b.replied));
}

// ---------- YouTube ----------
const YT_FILTER = (engaged) => '?filter=' + encodeURIComponent(JSON.stringify([{ name: 'SORT_BY', value: 'SORT_BY_NEWEST' }].concat(engaged ? [{ name: 'ENGAGED_STATUS', value: ['COMMENT_CATEGORY_ENGAGED'] }] : [{ name: 'ENGAGED_STATUS', value: ['COMMENT_CATEGORY_NOT_ENGAGED'] }])));
async function readYouTube(page) {
  await page.goto('https://studio.youtube.com/', { waitUntil: 'domcontentloaded' });
  await page.waitForURL(/studio\.youtube\.com\/channel\/UC/, { timeout: 60000 }).catch(() => {});
  if (/accounts\.google\.com/.test(page.url())) throw new Error('вход в YouTube потерян — пароли не вводим');
  const ch = (page.url().match(/channel\/(UC[\w-]+)/) || [])[1];
  if (!ch) throw new Error('не открылся канал в YouTube Studio');
  const res = [];
  for (const engaged of [false, true]) {                   // без ответа → потом с ответом: вместе все комментарии
    const url = `https://studio.youtube.com/channel/${ch}/comments/inbox${YT_FILTER(engaged)}`;
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelector('ytcp-comment-thread') || /Ничего не найдено|Нет комментариев/.test(document.body.innerText), null, { timeout: 45000 }).catch(() => { throw new Error('список комментариев YouTube не открылся'); });
    await page.waitForTimeout(2500);
    let last = -1;
    for (let i = 0; i < 25; i++) {
      const n = await page.locator('ytcp-comment-thread').count();
      const th = await page.evaluate(() => [...document.querySelectorAll('ytcp-comment-thread')].slice(-1).map(e => e.innerText.split('\n')[0]));
      const w = th.length ? when((/•\s*(.+)$/.exec(th[0]) || [])[1]) : null;
      if (n === last || (w && !inWindow(w))) break;
      last = n; await scrollMore(page, 800, 600, 1);
    }
    const th = await page.evaluate(() => [...document.querySelectorAll('ytcp-comment-thread')].map(e => ({
      text: e.innerText, lc: ([...e.querySelectorAll('a')].map(a => a.href).find(h => /[?&]lc=/.test(h))) || '' })));
    if (opt.probe) fs.writeFileSync(path.join(RAW, `raw-youtube-${engaged ? 'replied' : 'open'}.txt`), th.map(x => x.lc + '\n' + x.text).join('\n----\n'));
    for (const x of th) {
      const L = x.text.split('\n').map(s => s.trim()).filter(Boolean);
      const m = /^(.+?)\s+•\s+(.+)$/.exec(L[0] || ''); if (!m) continue;
      const oi = L.indexOf('Ответить'); if (oi < 0) continue;
      const cnt = L[oi + 1] || '';
      const video = L.slice(oi + 2).filter(l => !/^\d+$/.test(l)).pop() || '';
      const replied = engaged ? true : !/^Нет ответов/.test(cnt) && /ответ/i.test(cnt);
      res.push(mkc('youtube', video, m[1].trim(), L.slice(1, oi).join(' '), when(m[2]), m[2], x.lc || url, replied));
    }
  }
  return res.filter(c => !OWN.test(c.author.replace(/^@/, '')));
}

// ---------- Meta Business Suite (Instagram / Facebook комментарии во «Входящих») ----------
const META_INBOX = 'https://business.facebook.com/latest/inbox/all?asset_id=1522328487622761';
const ROWS = 'div[role="presentation"][class*="_at41"]';
const FB_DATE = /^(?:[а-яё]+, )?\d{1,2} [а-я]+ 20\d\d г\. в \d\d:\d\d$/i;
const REL = /^\d+ (мин|ч|дн|нед|мес)\.?$/;
function parseFacebookPanel(text, post) {
  const L = text.split('\n').map(norm).filter(l => l !== '');
  const res = []; let top = null;
  for (let i = 3; i < L.length; i++) {
    // в первой порции у комментария есть полная дата + «1 нед.», в подгруженных — только «1 нед.» сразу после «·»
    if (L[i - 1] !== '·' || !(FB_DATE.test(L[i]) || REL.test(L[i]))) continue;
    const author = L[i - 2];
    const rel = FB_DATE.test(L[i]) && REL.test(L[i + 1] || '') ? i + 1 : i;
    let j = rel + 1; const txt = [];
    while (j < L.length && !/^(Ответить|Нравится)$/.test(L[j])) txt.push(L[j++]);
    if (OWN.test(author)) { if (top) top.replied = true; continue; }
    top = mkc('facebook', post, author, txt.join(' '), when(L[i]), L[i], '', false);
    res.push(top);
  }
  return res;
}
function parseInstagramPanel(text, post) {
  const L = text.split('\n').map(norm).filter(l => l !== '');
  const res = []; let top = null;
  for (let i = 0; i < L.length - 2; i++) {
    if (!REL.test(L[i + 1]) || L[i + 2] !== 'Ответить') continue;
    const m = /^(\S+)\s?(.*)$/.exec(L[i]); if (!m) continue;
    if (OWN.test(m[1])) { if (top) top.replied = true; continue; }
    top = mkc('instagram', post, m[1], m[2], when(L[i + 1]), L[i + 1], '', false);
    res.push(top);
  }
  return res;
}
async function readMeta(page, kind) {
  const assetId = '1522328487622761';
  const mailboxId = '1522328487622761';
  const url = `https://business.facebook.com/latest/inbox/${kind}?asset_id=${assetId}&mailbox_id=${mailboxId}`;
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  if (/\/login|loginpage/.test(page.url())) throw new Error('вход в Meta потерян — пароли не вводим');
  try {
    await page.locator(ROWS).first().waitFor({ state: 'visible', timeout: 45000 });
  } catch {
    const tabLink = page.locator(`a[href*="/latest/inbox/${kind}"]`).first();
    try {
      await tabLink.waitFor({ state: 'visible', timeout: 5000 });
      await tabLink.click();
      await page.locator(ROWS).first().waitFor({ state: 'visible', timeout: 30000 });
    } catch {
      throw new Error('нет списка комментариев ' + kind + ' во «Входящих»');
    }
  }
  await page.waitForTimeout(6000);
  const n = await page.locator(ROWS).count();
  log(`${kind}: постов в списке — ${n}`);
  const res = [];
  for (let i = 0; i < n; i++) {
    const row = page.locator(ROWS).nth(i);
    const rowText = await row.innerText().catch(() => '');
    const post = lines(rowText)[0] || '';
    if (/еще нет комментариев|ещё нет комментариев/.test(rowText)) continue;
    await row.click().catch(() => {});
    await page.waitForTimeout(3500);
    // Панель комментариев виртуальная и подгружается порциями: крутим мелкими шагами, после каждого читаем и копим
    // (одинаковые строки одного снимка — разные комментарии, берём максимум по снимкам)
    const link = page.url();
    const parse = kind === 'facebook' ? parseFacebookPanel : parseInstagramPanel;
    const acc = new Map(); let stale = 0;
    for (let k = 0; k < 60 && stale < 4; k++) {
      await expand(page, /^(Посмотреть|Показать|Ещё|Еще|Смотреть)(\s+(ещё|еще|больше|другие))?(\s+\d+)?\s*(ответ|комментар)/i, 6);
      const t = await body(page);
      if (opt.probe) fs.writeFileSync(path.join(RAW, `raw-${kind}-${i}.txt`), t);
      const cnt = new Map(); let grew = false;
      for (const c of parse(t, post)) {
        const key = [c.author, c.text, c.whenText].join('|');
        const nn = (cnt.get(key) || 0) + 1; cnt.set(key, nn);
        const e = acc.get(key);
        if (!e) { acc.set(key, { ...c, link, n: nn }); grew = true; }
        else { if (nn > e.n) { e.n = nn; grew = true; } if (c.replied) e.replied = true; }
      }
      stale = grew ? 0 : stale + 1;
      await scrollMore(page, 950, 600, 1, 500);
    }
    if (opt.probe) await page.screenshot({ path: path.join(RAW, `${kind}-${i}.png`) }).catch(() => {});
    for (const c of acc.values()) for (let q = 0; q < c.n; q++) res.push(c);
  }
  return res;
}

// ---------- сбор ----------
const READ = { tiktok: readTikTok, youtube: readYouTube, instagram: p => readMeta(p, 'instagram'), facebook: p => readMeta(p, 'facebook') };
const PNAME = { tiktok: 'TikTok', youtube: 'YouTube', instagram: 'Instagram', facebook: 'Facebook «Չկա Museum»' };

async function collect() {
  const browser = await connect();
  const ctx = bgCtx(browser);
  const seen = readSeen();
  const found = [], errors = [];
  for (const p of PLATFORMS) {
    const page = await newPage(ctx);
    try {
      const got = (await READ[p](page)).filter(c => inWindow(c.when ? new Date(c.when) : null));
      const ord = {};  // одинаковые автор+текст под одним роликом (два «🤝» подряд) — разные комментарии: номер по порядку
      for (const c of got) { const b = mkid(c); ord[b] = (ord[b] || 0) + 1; c.id = ord[b] > 1 ? mkid({ ...c, text: c.text + '#' + ord[b] }) : b; }
      found.push(...got);
      log(`${p}: прочитано ${got.length}`);
    } catch (e) {
      errors.push(`${p}: ${e.message.split('\n')[0]}`);
      await page.screenshot({ path: path.join(RAW, `${p}-error.png`) }).catch(() => {});
      log(`${p}: ОШИБКА — ${e.message.split('\n')[0]}`);
    }
    await page.close({ runBeforeUnload: false }).catch(() => {});
  }
  await bgFinish(browser);
  // новые = ещё не виденные; id внутри прогона уникален (одинаковый текст одного автора под одним видео — один комментарий)
  const fresh = [], dup = new Set();
  const stamp = new Date().toISOString();
  for (const c of found) {
    if (dup.has(c.id)) continue; dup.add(c.id);
    if (isOwnPinned(c)) { c.link = c.link.split('#')[0] + '#c=' + c.id; seen.items[c.id] = { ...(seen.items[c.id] || c), own: true, lastSeen: stamp }; continue; }   // наш закреплённый комментарий — свой, не выводим
    const old = seen.items[c.id];
    if (old) { old.lastSeen = stamp; if (c.replied) old.replied = true; continue; }
    c.link = c.link.split('#')[0] + '#c=' + c.id;
    seen.items[c.id] = { ...c, firstSeen: stamp, lastSeen: stamp };
    fresh.push(c);
  }
  // ответили мы сами через reply — помечено в seen.replies
  for (const c of fresh) if (seen.replies[c.id]) { c.replied = true; seen.items[c.id].replied = true; }
  writeSeen(seen);
  const today = ymd(now), file = path.join(DIR, today + '.md');
  const hm = new Date().toTimeString().slice(0, 5);
  let md = '';
  const head = fs.existsSync(file) ? `\n\n## Дополнение ${hm}\n\n` : `# Комментарии под роликами музея — ${today}\n\nСнято ${today} ${hm} (tools/comments_collect.mjs, только чтение). Здесь только НОВЫЕ комментарии за последние ${DAYS} дн.; учёт виденных — seen.json.\nОтвечать скрипт сам не отвечает: ответы — файлом «ссылка → текст» в \`node tools/comments_collect.mjs reply <файл>\` после «да» Нарека.\n\n`;
  md += head;
  if (!fresh.length) md += 'Новых комментариев нет.\n';
  for (const p of PLATFORMS) {
    const xs = fresh.filter(c => c.platform === p);
    if (!xs.length) continue;
    md +=`## ${PNAME[p]} — новых: ${xs.length}\n\n`;
    for (const c of xs) {
      md += `### ${c.video || '(ролик не определён)'}\n- Автор: ${c.author}\n- Время: ${c.whenText}${c.when ? ' (≈' + ymd(new Date(c.when)) + ')' : ''}\n- Текст: ${c.text}\n- Ссылка: ${c.link}\n- Отвечено: ${c.replied ? 'да' : 'нет'}\n\n`;
    }
  }
  if (errors.length) md += `Не прочитано: ${errors.join('; ')}\n`;
  if (fresh.length || errors.length || !fs.existsSync(file)) fs.appendFileSync(file, md);  // пустое дополнение в тот же день не пишем
  const fn = path.relative(ROOT, file);
  console.log(`\nновых комментариев: ${fresh.length} → ${fn}` + (errors.length ? `\nне прочитано: ${errors.join('; ')}` : ''));
  console.log('по площадкам: ' + PLATFORMS.map(p => `${p} ${fresh.filter(c => c.platform === p).length}`).join(', '));
  process.exit(errors.length ? 1 : 0);
}

// Очередь не копит сделанное: строки, уже обработанные (DUP/SENT/WRONGPLACE/LIKED/ALREADY), убираем из файла; # и пустые строки остаются.
// Убранное дописываем в <файл>.done.md (ничего не теряем). --dry-run файл не трогает.
function pruneQueue(file, doneIds) {
  if (opt.dry || !file || !fs.existsSync(file) || !doneIds.size) return;
  const keep = [], gone = [];
  for (const raw of fs.readFileSync(file, 'utf8').split('\n')) {
    const l = raw.trim(), id = (/#c=(\w+)/.exec(l) || [])[1];
    if (l && !l.startsWith('#') && id && doneIds.has(id)) gone.push(raw); else keep.push(raw);
  }
  if (!gone.length) return;
  const tmp = file + '.tmp'; fs.writeFileSync(tmp, keep.join('\n')); fs.renameSync(tmp, file);   // атомарно
  fs.appendFileSync(file.replace(/\.txt$/, '') + '.done.md', gone.map(g => `- ${new Date().toISOString()} ${g}`).join('\n') + '\n');
  console.log(`очередь ${path.basename(file)}: убрано сделанного — ${gone.length}`);
}

// ---------- ответы (только из файла) ----------
function parseReplyFile(f) {
  const out = [];
  for (const raw of fs.readFileSync(f, 'utf8').split('\n')) {
    const l = raw.trim();
    if (!l || l.startsWith('#')) continue;
    const m = /^(\S+)\s*(?:→|->|\t)\s*([\s\S]+)$/.exec(l);
    if (!m) { console.error('пропуск строки (нет «ссылка → текст»): ' + l.slice(0, 60)); continue; }
    out.push({ link: m[1], text: m[2].trim() });
  }
  return out;
}
// Карточка комментария на странице: ближайший предок текста, внутри которого есть кнопка «Ответить»
function card(page, c) {
  const key = c.text === EMPTY ? c.author : c.text.slice(0, c.platform === 'facebook' ? 22 : 40);   // FB режет текст по строкам — короткий ключ
  return page.getByText(key, { exact: false }).locator('xpath=ancestor::*[.//*[normalize-space(text())="Ответить"]][1]').filter({ hasText: c.author.replace(/^@/, '') }).first();
}
// Где лежит наш текст относительно родителя: NESTED — ветка под комментарием (отступ вправо и ниже), TOPLEVEL — общий комментарий (тот же левый край), ABSENT — не найден
async function placement(page, c, text) {
  const key = c.text === EMPTY ? c.author : c.text.slice(0, c.platform === 'facebook' ? 22 : 40);
  const box = async l => { const out = []; for (const e of await l.all()) { if (!(await e.isVisible().catch(() => false))) continue; const b = await e.boundingBox(); if (b) out.push(b); } return out; };
  const k = card(page, c);
  if (await k.isVisible().catch(() => false)) {   // раскрываем ветку именно ЭТОЙ карточки (а не первую попавшуюся на странице)
    const kb = await k.boundingBox();
    for (const b of await page.getByText(/^(Просмотреть|Посмотреть|Показать|Смотреть)[^]{0,25}ответ|^\d+ отв/i).all()) {
      if (!(await b.isVisible().catch(() => false))) continue;
      const bb = await b.boundingBox(); if (!bb || !kb || bb.y < kb.y - 4 || bb.y > kb.y + kb.height + 60) continue;
      await b.click({ timeout: 3000 }).catch(() => {}); await page.waitForTimeout(3500); break;
    }
  }
  const mkey = text.split(/\p{Extended_Pictographic}/u)[0].trim().slice(0, 30) || text.slice(0, 30);   // эмодзи в DOM — картинки, до них и ищем
  const mine = await box(page.getByText(mkey, { exact: false }));
  const par = (await box(page.getByText(key, { exact: false }))).filter(b => !mine.some(m => m.x === b.x && m.y === b.y));
  if (!mine.length) return { r: 'ABSENT', mine: 0 };
  if (!par.length) return { r: 'NOPARENT', mine: mine.length };
  const p = par[0];
  const below = mine.filter(m => m.y > p.y).sort((a, b) => a.y - b.y);
  if (below[0] && below[0].x - p.x > 15 && below[0].y - p.y < 500) return { r: 'NESTED', mine: mine.length, dx: Math.round(below[0].x - p.x) };   // ближайшее наше вхождение под родителем — с отступом вправо
  return { r: 'TOPLEVEL', mine: mine.length, dx: Math.round((below[0] || mine[0]).x - p.x) };
}
const EDIT = '[contenteditable="true"]:visible, textarea:visible, input[type="text"]:visible';
const editSig = async page => page.locator(EDIT).evaluateAll(es => es.map((e, i) => { const b = e.getBoundingClientRect(); return [i, Math.round(b.x), Math.round(b.y), e.getAttribute('aria-label') || e.getAttribute('placeholder') || ''].join('|'); }));
// Поле ответа, появившееся ПОСЛЕ клика «Ответить» и лежащее в карточке этого комментария (или сразу под ней); общее поле комментария не берём
async function replyBox(page, c, k, before) {
  const kb = await k.boundingBox();
  const all = page.locator(EDIT);
  const n = await all.count();
  const cand = [];
  for (let i = 0; i < n; i++) {
    const e = all.nth(i), b = await e.boundingBox(); if (!b || !kb) continue;
    const label = (await e.getAttribute('aria-label')) || (await e.getAttribute('placeholder')) || '';
    const inCard = b.y >= kb.y - 4 && b.y <= kb.y + kb.height + 260 && b.x >= kb.x - 4;
    const reply = /^Ответить|Ответ для|Ответить @|Reply|Ответ/i.test(label);
    const fresh = !before.includes([i, Math.round(b.x), Math.round(b.y), label].join('|'));
    const general = /^(Комментировать|Добавьте комментарий|Add a comment|Оставьте комментарий|Комментарий как)/i.test(label);
    if (inCard && !general && (reply || fresh)) cand.push({ e, b, label, reply, dy: Math.round(b.y - kb.y) });
  }
  cand.sort((a, b) => (b.reply - a.reply) || (a.dy - b.dy));
  return cand[0] || null;
}
async function sendReply(page, c, text, dry) {
  const k = card(page, c);
  if (!(await k.isVisible({ timeout: 15000 }).catch(() => false))) return 'NOTFOUND';
  const before = await editSig(page);
  await k.getByText('Ответить', { exact: true }).first().click();
  await page.waitForTimeout(1500);
  const rb = await replyBox(page, c, k, before);
  if (!rb) return 'NOREPLYBOX';
  if (dry) { console.log(`  поле ответа ${c.platform}: «${rb.label}», dy от карточки ${rb.dy}px, в карточке — да`); await page.screenshot({ path: path.join(CHK, `dry-${c.platform}-${c.id}.png`) }).catch(() => {}); await page.keyboard.press('Escape').catch(() => {}); return 'DRY'; }
  await rb.e.click();
  await page.keyboard.insertText(text);
  await page.waitForTimeout(500);
  if (c.platform === 'youtube') {   // в Studio Enter даёт перенос строки — отправка только кнопкой «Ответить» под полем
    let btn = null;
    for (const b of await page.getByRole('button', { name: 'Ответить', exact: true }).all()) {
      const bb = await b.boundingBox().catch(() => null);
      if (bb && bb.y >= rb.b.y + rb.b.height - 4 && bb.y <= rb.b.y + rb.b.height + 120 && (!btn || bb.y < btn.y)) btn = { b, y: bb.y };
    }
    if (!btn) return 'NOREPLYBOX';
    await btn.b.click();
  } else await page.keyboard.press('Enter');
  await page.waitForTimeout(3500);
  const pl = await placement(page, c, text);
  await page.screenshot({ path: path.join(CHK, `sent-${c.platform}-${c.id}.png`) }).catch(() => {});
  return pl.r === 'NESTED' ? 'SENT' : 'WRONGPLACE';
}
async function openFor(page, c) {
  if (c.platform === 'tiktok' && opt.url) {
    await page.goto(opt.url, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(8000);
  } else if (c.platform === 'tiktok') {
    await page.goto(TT, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => /Все комментарии/.test(document.body.innerText), null, { timeout: 45000 });
    await page.waitForTimeout(3000);
    for (let i = 0; i < 12 && !(await card(page, c).isVisible().catch(() => false)); i++) await scrollMore(page, 800, 600, 1);
  } else if (c.platform === 'youtube') {
    const ch = (c.link.match(/channel\/(UC[\w-]+)/) || [])[1] || 'UCJi73JQZuDJ4Rc_QRQoxXHw';
    await page.goto(`https://studio.youtube.com/channel/${ch}/comments/inbox${YT_FILTER(mode === 'verify')}`, { waitUntil: 'domcontentloaded' });
    await page.waitForSelector('ytcp-comment-thread', { timeout: 45000 });
    await page.waitForTimeout(2500);
    for (let i = 0; i < 12 && !(await card(page, c).isVisible().catch(() => false)); i++) await scrollMore(page, 800, 600, 1);
  } else {
    const u = opt.url || c.link.split('#')[0];   // --url: страница самого поста/рилса (если в inbox Business Suite комментарий не находится)
    await page.goto(u, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(9000);
    for (let i = 0; i < (opt.url ? 14 : 4) && !(await card(page, c).isVisible().catch(() => false)); i++) {
      if (opt.url) await expand(page, /^(Смотреть другие комментарии|Посмотреть \d+ ответ.*|Показать ещё.*)$/, 3);
      await scrollMore(page, opt.url ? 1200 : 810, opt.url ? 420 : 600, 1, opt.url ? 700 : 1000);   // у рилса список комментариев справа
    }
  }
}
async function reply() {
  if (!replyFile || !fs.existsSync(replyFile)) { console.log('файла ответов нет — не отвечаю ничего'); process.exit(0); }
  const jobs = parseReplyFile(replyFile);
  if (!jobs.length) { console.log('в файле нет ответов — не отвечаю ничего'); process.exit(0); }
  const seen = readSeen();
  const rows = [], todo = [];
  for (const j of jobs) {
    const id = (/#c=(\w+)/.exec(j.link) || [])[1];
    const c = id ? seen.items[id] : Object.values(seen.items).find(x => x.link === j.link);
    if (!c) { rows.push({ link: j.link, r: 'ERR', msg: 'комментарий не найден в seen.json (ссылка не из файла комментариев)' }); continue; }
    if ((seen.replies[c.id] || c.replied) && !opt.dry && !opt.resend) { rows.push({ link: j.link, r: 'DUP', msg: 'уже отвечено' }); continue; }
    if (todo.some(t => t.c.id === c.id)) { rows.push({ link: j.link, r: 'DUP', msg: 'повтор в файле' }); continue; }
    todo.push({ c, text: j.text, link: j.link });
  }
  if (todo.length) {
    const browser = await connect();
    const ctx = bgCtx(browser);
    for (const t of todo) {
      const page = await newPage(ctx);
      try {
        await openFor(page, t.c);
        const r = await sendReply(page, t.c, t.text, opt.dry);
        rows.push({ link: t.link, r });
        if (r === 'WRONGPLACE') fs.appendFileSync(path.join(DIR, 'replies-log.md'), `- ${new Date().toISOString()} ${t.c.platform} ${t.c.author} ${t.link} | WRONGPLACE (ушёл не веткой — проверить и удалить) | ${t.text.replace(/\n/g, ' ')}\n`);
        if (r === 'WRONGPLACE') { seen.replies[t.c.id] = { at: new Date().toISOString(), text: t.text, status: 'WRONGPLACE' }; writeSeen(seen); }   // 18.12: текст уже ушёл — больше НЕ повторять (было 286 повторов за 6 дней)
        if (r.startsWith('SENT')) {
          seen.replies[t.c.id] = { at: new Date().toISOString(), text: t.text, status: r };
          seen.items[t.c.id].replied = true; writeSeen(seen);
          fs.appendFileSync(path.join(DIR, 'replies-log.md'), `- ${new Date().toISOString()} ${t.c.platform} ${t.c.author} ${t.link} | ${r} | ${t.text.replace(/\n/g, ' ')}\n`);
        }
      } catch (e) {
        rows.push({ link: t.link, r: 'ERR', msg: e.message.split('\n')[0] });
        await page.screenshot({ path: path.join(RAW, `reply-${t.c.platform}-error.png`) }).catch(() => {});
      }
      await page.close({ runBeforeUnload: false }).catch(() => {});
    }
    await bgFinish(browser);
  }
  console.log('\nИТОГ ' + (opt.dry ? 'DRY-RUN' : 'ОТВЕТЫ'));
  for (const x of rows) console.log(`- ${x.link} → ${x.r}${x.msg ? ' · ' + x.msg : ''}`);
  pruneQueue(replyFile, new Set(rows.filter(x => ['DUP', 'WRONGPLACE'].includes(x.r) || x.r.startsWith('SENT')).map(x => (/#c=(\w+)/.exec(x.link) || [])[1]).filter(Boolean)));
  process.exit(rows.some(x => ['ERR', 'NOTFOUND', 'NOREPLYBOX', 'WRONGPLACE'].includes(x.r)) ? 1 : 0);
}

// verify: где лежит каждый наш ответ (из seen.replies + replies-log.md) — веткой или общим
async function verify() {
  const seen = readSeen();
  const jobs = new Map();
  for (const [id, v] of Object.entries(seen.replies)) if (seen.items[id]) jobs.set(id, { c: seen.items[id], text: v.text });
  for (const l of fs.readFileSync(path.join(DIR, 'replies-log.md'), 'utf8').split('\n')) {
    const m = /^- \S+ (\w+) .*#c=(\w+) \| (SENT\??|WRONGPLACE[^|]*) \| (.+)$/.exec(l);
    if (m && seen.items[m[2]] && !jobs.has(m[2])) jobs.set(m[2], { c: seen.items[m[2]], text: m[4] });
  }
  const only = (opt.ids || '').split(',').filter(Boolean);
  const browser = await connect(); const ctx = bgCtx(browser);
  const rows = [];
  for (const [id, j] of jobs) {
    if (only.length && !only.includes(id)) continue;
    if (!PLATFORMS.includes(j.c.platform)) continue;
    const page = await newPage(ctx);
    let pl;
    try { await openFor(page, j.c); pl = await placement(page, j.c, j.text); await page.screenshot({ path: path.join(CHK, `verify-${j.c.platform}-${id}.png`) }).catch(() => {}); }
    catch (e) { pl = { r: 'ERR', msg: e.message.split('\n')[0] }; }
    rows.push({ id, c: j.c, text: j.text, ...pl });
    console.log(`- ${j.c.platform} ${j.c.author} #c=${id} → ${pl.r} (наших вхождений ${pl.mine ?? '-'}, dx ${pl.dx ?? '-'})${pl.msg ? ' · ' + pl.msg : ''}`);
    await page.close({ runBeforeUnload: false }).catch(() => {});
    await new Promise(res => setTimeout(res, 3000 + Math.random() * 5000));
  }
  await bgFinish(browser);
  fs.writeFileSync(path.join(CHK, 'verify.json'), JSON.stringify(rows, null, 1));
}

// ---------- лайки (от имени музея) ----------
// Состояние и кнопка лайка внутри карточки комментария (у каждой площадки своя вёрстка)
async function likeState(page, c, k) {
  return k.evaluate((el, plat) => {
    if (plat === 'tiktok') {
      const b = el.querySelector('button[data-tt="components_MessageCell_Clickable"]');
      if (!b) return null;
      const fill = b.querySelector('[data-icon="HeartFill"]'), bold = b.querySelector('[data-icon="HeartBold"]');
      const on = !bold;
      const sv = bold && bold.querySelector('svg'), pathFill = sv ? (sv.getAttribute('fill') || '') : '';
      return { on: !bold, count: (b.innerText || '').trim(), raw: pathFill };
    }
    if (plat === 'youtube') {
      const b = el.querySelector('ytcp-comment-toggle-button#like-button, ytcp-comment-toggle-button') || el;
      const ib = b.querySelector('ytcp-icon-button[aria-label="Нравится"]') || b.querySelector('ytcp-icon-button');
      if (!ib) return null;
      const inner = ib.querySelector('button');
      const attrs = [ib.getAttribute('aria-pressed'), ib.getAttribute('toggled'), inner && inner.getAttribute('aria-pressed'), b.getAttribute('toggled'), b.getAttribute('aria-pressed')];
      return { on: attrs.some(x => x === 'true' || x === ''), count: (el.querySelector('[aria-label*="отмет"]') || ib).getAttribute('aria-label') || '', raw: JSON.stringify(attrs) + ' ' + getComputedStyle(ib).color };
    }
    const b = el.querySelector('[aria-label="Нравится"], [aria-label="Не нравится"], [aria-label^="Отменить"]');
    if (!b) return null;
    const al = b.getAttribute('aria-label');
    const t = b.querySelector('span') || b;
    return { on: al !== 'Нравится' || /rgb\(8, 102, 255\)|rgb\(24, 119, 242\)/.test(getComputedStyle(t).color), count: '', raw: al + ' ' + getComputedStyle(t).color + ' ' + getComputedStyle(b).color };
  }, c.platform);
}
function likeBtn(k, c) {
  if (c.platform === 'tiktok') return k.locator('button[data-tt="components_MessageCell_Clickable"]').first();
  if (c.platform === 'youtube') return k.locator('ytcp-icon-button[aria-label="Нравится"]').first();
  return k.locator('[aria-label="Нравится"]').first();
}
// TikTok: лайк на публичной странице ролика (--url https://www.tiktok.com/@chka.am/video/ID) — в Studio digg уходит дважды и сервер отвечает пустым телом.
// Комментарий ищется по тексту, а у стикеров без текста — по показываемому имени (--names id=ИМЯ,…: ник в seen.json ≠ имя на странице). Состояние — aria-pressed у [data-key-interaction="comment_like"].
async function likePublic(page, c, dry) {
  const names = Object.fromEntries((opt.names || '').split(',').filter(Boolean).map(x => x.split('=')));
  const pubState = () => page.evaluate(({ txt, nm }) => [...document.querySelectorAll('[data-e2e="comment-level-1"]')].map((e, i) => {
    const root = e.parentElement; const u = root.querySelector('[data-e2e^="comment-username"]');
    const lk = root.querySelector('[data-key-interaction="comment_like"]');
    const ok = txt ? e.innerText.replace(/\s+/g, ' ').trim().startsWith(txt) : (!e.innerText.trim() && u && u.innerText.toLowerCase().startsWith(nm.toLowerCase()));
    return ok && lk ? { i, on: lk.getAttribute('aria-pressed') === 'true' } : null;
  }).filter(Boolean), { txt: c.text === EMPTY ? '' : c.text.slice(0, 25), nm: names[c.id] || c.author });
  await page.locator('[data-e2e="comment-icon"]').first().click({ timeout: 8000 });
  await page.waitForTimeout(3500);
  let st = [];
  for (let i = 0; i < 14; i++) { st = await pubState(); if (st.length) break; await scrollMore(page, 1200, 600, 1, 700); }
  if (!st.length) return 'NOTFOUND';
  const next = st.find(x => !x.on);
  if (!next) return 'ALREADY';
  if (dry) return 'DRY';
  const lk = page.locator('[data-e2e="comment-level-1"]').nth(next.i).locator('xpath=..').locator('[data-key-interaction="comment_like"]').first();
  await lk.scrollIntoViewIfNeeded();
  await lk.click({ timeout: 5000 });
  await page.waitForTimeout(2500);
  const after = (await pubState()).filter(x => x.i === next.i)[0];
  return after && after.on ? 'LIKED' : 'NOTLIKED';
}
async function likeOne(page, c, dry) {
  if (c.platform === 'tiktok' && opt.url) return likePublic(page, c, dry);
  let k = card(page, c);
  if (c.platform !== 'facebook' && c.platform !== 'instagram') {
    const kv = k.filter({ hasText: c.video.slice(0, 20) });   // одинаковые стикеры одного автора под разными роликами
    if (c.video && await kv.isVisible({ timeout: 1500 }).catch(() => false)) k = kv;
  } else {
    // Facebook: ближайший предок текста, где есть кнопка «Нравится» именно этого комментария (не поста)
    const key = c.text === EMPTY ? c.author : c.text.slice(0, 40);
    k = page.getByText(key, { exact: false }).locator('xpath=ancestor::*[.//*[@aria-label="Нравится" or @aria-label="Не нравится"]][1]').first();
  }
  if (!(await k.isVisible({ timeout: 15000 }).catch(() => false))) return 'NOTFOUND';
  if (opt.shot) await k.screenshot({ path: path.join(RAW, `like-${c.id}.png`) }).catch(() => {});
  await page.mouse.move(2, 2);
  const st = await likeState(page, c, k);
  if (opt.debug) { console.log('state', JSON.stringify(st)); console.log('HTML', (await k.evaluate(el => (el.querySelector('button[data-tt="components_MessageCell_Clickable"]') || el).outerHTML)).slice(0, 900)); }
  if (!st) return 'NOBTN';
  if (st.on) return 'ALREADY';
  if (dry) return 'DRY';
  const lb = likeBtn(k, c);
  if (opt.debug) page.on('response', async r => { if (/comment\/digg/.test(r.url())) console.log('DIGG', r.status(), r.request().method(), r.request().postData(), (await r.body().then(b => b.length + ':' + b.toString()).catch(e => 'ERR ' + e.message)).slice(0, 300), r.url().slice(0, 140), JSON.stringify(await r.allHeaders().catch(() => ({}))).slice(0, 400)); });
  if (c.platform === 'tiktok') {   // один настоящий клик мышью по сердцу (locator.click давал двойной digg)
    await lb.scrollIntoViewIfNeeded();
    const bb = await lb.boundingBox();
    await page.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2);
    await page.waitForTimeout(300);
    await page.mouse.down(); await page.mouse.up();
  } else await lb.click({ timeout: 5000 });
  await page.mouse.move(2, 2);
  await page.waitForTimeout(2500);
  if (opt.shot) await k.screenshot({ path: path.join(RAW, `like-${c.id}-after.png`) }).catch(() => {});
  const st2 = await likeState(page, c, k);
  if (opt.debug) console.log('after', JSON.stringify(st2));
  if (c.platform === 'tiktok') {   // проверка по свежей загрузке: лайк должен лежать на сервере
    await openFor(page, c);
    k = card(page, c).filter({ hasText: c.video.slice(0, 20) });
    if (!(await k.isVisible({ timeout: 8000 }).catch(() => false))) k = card(page, c);
    const st3 = await likeState(page, c, k);
    if (opt.debug) console.log('reload', JSON.stringify(st3));
    return st3 && st3.on ? 'LIKED' : 'NOTLIKED';   // сервер TikTok отвечает на digg пустым телом — лайк не лёг
  }
  return st2 && (st2.on || st2.count !== st.count) ? 'LIKED' : 'LIKED?';
}
const ttUrlCache = {};
// публичный URL ролика TikTok по названию (c.video) со страницы профиля
async function ttPublicUrl(ctx, c) {
  const key = (c.video || '').replace(/[«»"]/g, '').trim().slice(0, 30);
  if (!key) throw new Error('нет названия ролика у ' + c.id);
  if (ttUrlCache[key]) return ttUrlCache[key];
  const pg = await newPage(ctx);
  try {
    await pg.goto('https://www.tiktok.com/@chka.am', { waitUntil: 'domcontentloaded' });
    await pg.waitForTimeout(5000);
    const u = await pg.evaluate(k => { const a = [...document.querySelectorAll('a[href*="/video/"]')].find(x => (((x.querySelector('img') || {}).alt || x.innerText || '').replace(/[«»"]/g, '')).includes(k)); return a ? a.href : ''; }, key);
    if (!u) throw new Error('ролик не найден на профиле: ' + key);
    return (ttUrlCache[key] = u);
  } finally { await pg.close({ runBeforeUnload: false }).catch(() => {}); }
}
async function like() {
  const ids = new Set((opt.ids || '').split(',').map(s => s.trim()).filter(Boolean));
  // likes-queue.txt: «ссылка → любой текст» или одна ссылка в строке; берём только #c=ID
  for (const f of likeFiles) if (fs.existsSync(f)) for (const raw of fs.readFileSync(f, 'utf8').split('\n')) {
    const l = raw.trim(); if (!l || l.startsWith('#')) continue;
    const id = (/#c=(\w+)/.exec(l.split(/\s+/)[0]) || [])[1]; if (id) ids.add(id);
  }
  if (!ids.size) { console.log('нечего лайкать'); process.exit(0); }
  const seen = readSeen(); seen.likes ||= {};
  const rows = [], todo = [];
  for (const id of ids) {
    const c = seen.items[id];
    if (!c) rows.push({ id, r: 'ERR', msg: 'нет в seen.json' });
    else if (seen.likes[id] && !opt.force) rows.push({ id, c, r: 'DUP' });
    else if (!PLATFORMS.includes(c.platform)) rows.push({ id, c, r: 'SKIP', msg: 'площадка выключена' });
    else todo.push(c);
  }
  if (todo.length) {
    const browser = await connect(); const ctx = bgCtx(browser);
    for (const c of todo) {
      const page = await newPage(ctx);
      let r;
      const keepUrl = opt.url;
      try {
        if (c.platform === 'tiktok' && !keepUrl) opt.url = await ttPublicUrl(ctx, c);   // Studio-digg не ложится — лайкаем на публичной странице ролика
        await openFor(page, c); r = await likeOne(page, c, opt.dry);
      }
      catch (e) { r = 'ERR'; rows.push({ id: c.id, c, r, msg: e.message.split('\n')[0] }); await page.screenshot({ path: path.join(RAW, `like-${c.platform}-error.png`) }).catch(() => {}); }
      if (r !== 'ERR') rows.push({ id: c.id, c, r });
      if (r.startsWith('LIKED') || r === 'ALREADY') {
        seen.likes[c.id] = { at: new Date().toISOString(), status: r }; writeSeen(seen);
        fs.appendFileSync(path.join(DIR, 'likes-log.md'), `- ${new Date().toISOString()} ${c.platform} ${c.author} #c=${c.id} | ${r} | ${c.text.slice(0, 60).replace(/\n/g, ' ')}\n`);
      }
      opt.url = keepUrl;
      await page.close({ runBeforeUnload: false }).catch(() => {});
      await new Promise(res => setTimeout(res, 3000 + Math.random() * 5000));
    }
    await bgFinish(browser);
  }
  console.log('\nИТОГ ' + (opt.dry ? 'DRY-RUN ЛАЙКОВ' : 'ЛАЙКИ'));
  for (const x of rows) console.log(`- ${x.c ? x.c.platform + ' ' + x.c.author : ''} #c=${x.id} → ${x.r}${x.msg ? ' · ' + x.msg : ''}`);
  const doneL = new Set(rows.filter(x => ['DUP', 'ALREADY'].includes(x.r) || x.r.startsWith('LIKED')).map(x => x.id));
  for (const f of likeFiles) pruneQueue(f, doneL);
  process.exit(rows.some(x => ['ERR', 'NOTFOUND', 'NOBTN'].includes(x.r)) ? 1 : 0);
}

// delwrong --ids ID --text «наш текст»: удалить НАШ ошибочный общий комментарий (тот же текст, лежит не веткой, а на уровне/выше родителя). Только после того, как ветка подтверждена (verify = NESTED). --dry-run — открыть меню и остановиться.
async function delwrong() {
  const seen = readSeen(); const c = seen.items[opt.ids]; if (!c || c.platform !== 'facebook') die('delwrong: нужен --ids <id FB-комментария> и --text');
  const text = opt.text; if (!text) die('delwrong: нужен --text');
  const browser = await connect(); const page = await newPage(bgCtx(browser));
  let res = 'ERR';
  try {
    await openFor(page, c);
    const pl = await placement(page, c, text);
    if (pl.r !== 'NESTED') { res = 'NOT-DELETED (ветка не подтверждена: ' + pl.r + ')'; throw new Error(res); }
    const key = c.text.slice(0, 22), mkey = text.split(/\p{Extended_Pictographic}/u)[0].trim().slice(0, 30) || text.slice(0, 30);
    const boxes = async re => { const o = []; for (const e of await page.getByText(re, { exact: false }).all()) { if (!(await e.isVisible().catch(() => false))) continue; const b = await e.boundingBox(); if (b) o.push({ e, b }); } return o; };
    const par = (await boxes(key))[0]; const mine = await boxes(mkey);
    const wrong = mine.filter(m => m.b.x - par.b.x <= 15);   // не с отступом — общий
    if (wrong.length !== 1) throw new Error('общих кандидатов ' + wrong.length + ' — не трогаю');
    const w = wrong[0]; await w.e.scrollIntoViewIfNeeded(); await page.mouse.move(950, 600); await page.mouse.wheel(0, -260); await page.waitForTimeout(900);
    let wb = await w.e.boundingBox(); await page.mouse.move(wb.x + 60, wb.y + 10); await page.waitForTimeout(800); wb = await w.e.boundingBox();
    // кнопка «…» рядом с комментарием (справа в той же строке карточки)
    let more = null, best = 1e9; const cands = [];
    for (const b of await page.locator('[role="button"][aria-label], div[aria-haspopup]').all()) {
      const bb = await b.boundingBox().catch(() => null); if (!bb || !(await b.isVisible().catch(() => false))) continue;
      const lab = (await b.getAttribute('aria-label')) || '';
      cands.push(lab + '@' + Math.round(bb.x) + ',' + Math.round(bb.y));
      const dy = Math.abs((bb.y + bb.height / 2) - (wb.y + 12));   // «…» именно этого комментария: ближайшая по вертикали к его первой строке; закреплённый и чужие — дальше
      if (/Изменить|Ещё|Ещe|Ред|удал|More|Edit|Действ|Опции/i.test(lab) && bb.x > wb.x && dy < 70 && dy < best) { best = dy; more = b; }
    }
    if (opt.debug) console.log('кандидаты «…»:', cands.join(' | '), 'выбран dy', best);
    if (!more) { await page.screenshot({ path: path.join(CHK, 'del-nomore.png') }); throw new Error('кнопка «…» не найдена (del-nomore.png)'); }
    const mb = await more.boundingBox(); await page.mouse.click(mb.x + mb.width / 2, mb.y + mb.height / 2); await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(CHK, 'del-menu.png') });
    if (opt.dry) { res = 'DRY (меню открыто, del-menu.png)'; await page.keyboard.press('Escape'); }
    else {
      await page.getByText('Удалить', { exact: true }).first().click(); await page.waitForTimeout(1500);
      await page.screenshot({ path: path.join(CHK, 'del-confirm.png') });
      await page.getByRole('button', { name: /^Удалить$/ }).last().click(); await page.waitForTimeout(3500);
      const after = await placement(page, c, text);
      await page.screenshot({ path: path.join(CHK, 'del-after.png') });
      const left = (await boxes(mkey)).filter(m => m.b.x - par.b.x <= 15).length;
      res = left === 0 && after.r === 'NESTED' ? 'DELETED' : 'CHECK (общих осталось ' + left + ', ветка ' + after.r + ')';
      if (res === 'DELETED') fs.appendFileSync(path.join(DIR, 'replies-log.md'), `- ${new Date().toISOString()} facebook ${c.author} #c=${c.id} | УДАЛЁН ошибочный общий комментарий (ветка подтверждена) | ${text}\n`);
    }
  } catch (e) { res = res === 'ERR' ? 'ERR ' + e.message.split('\n')[0] : res; await page.screenshot({ path: path.join(CHK, 'del-error.png') }).catch(() => {}); }
  console.log('delwrong ' + opt.ids + ' → ' + res);
  await page.close({ runBeforeUnload: false }).catch(() => {}); await bgFinish(browser);
}
// peek --url U [--name N]: только чтение — открыть страницу в фоне, раскрыть ответы, скрин + текст в report/reply-check/
async function peek() {
  if (!opt.url) die('peek: нужен --url');
  const browser = await connect(); const page = await newPage(bgCtx(browser));
  await page.goto(opt.url, { waitUntil: 'domcontentloaded' }); await page.waitForTimeout(9000);
  if (opt.cc) { await page.locator('[data-e2e="comment-icon"]').first().click({ timeout: 8000 }).catch(() => {}); await page.waitForTimeout(3500); console.log((await page.evaluate(() => [...document.querySelectorAll('[data-e2e="comment-level-1"]')].map(e => { const u = e.parentElement.querySelector('[data-e2e^="comment-username"]'); return (u ? u.innerText : '?') + ' :: ' + e.innerText.replace(/\s+/g, ' ').slice(0, 40); }))).join('\n')); }
  await expand(page, /^(Смотреть другие комментарии|Посмотреть \d+ ответ.*|Показать ещё.*|Просмотреть \d+ ответ.*)$/, 6);
  const f = path.join(CHK, `peek-${opt.name || 'x'}`);
  for (let i = 0; i < +(opt.scroll || 0); i++) { await scrollMore(page, 950, 850, 1, 500); await expand(page, /^(Смотреть другие комментарии|Посмотреть \d+ ответ.*|Показать ещё.*|Просмотреть \d+ ответ.*)$/, 3); await page.screenshot({ path: `${f}-${i + 1}.png` }).catch(() => {}); }
  await page.screenshot({ path: f + '.png' }).catch(() => {});
  fs.writeFileSync(f + '.txt', await body(page));
  if (opt.hrefs) console.log((await page.evaluate(() => [...document.querySelectorAll('a[href*="/video/"]')].map(a => a.href + ' | ' + (a.innerText || a.querySelector('img')?.alt || '').replace(/\s+/g, ' ').slice(0, 110)))).join('\n'));
  console.log(f + '.png / .txt');
  await page.close({ runBeforeUnload: false }).catch(() => {}); await bgFinish(browser);
}
// stickers: вырезка карточки комментария-стикера. Одинаковые комментарии одного автора под одним роликом различаем по порядку (новее — выше).
const STICK = c => c.text === EMPTY || /^(GIPHY|\(?стикер\)?|GIF)$/i.test(norm(c.text));
async function stickers() {
  const seen = readSeen(), items = Object.values(seen.items || {});
  const want = (opt.ids ? opt.ids.split(',').map(x => x.trim()).filter(Boolean) : items.filter(c => STICK(c) && !c.replied && !(seen.likes || {})[c.id]).map(c => c.id));
  const OUT = path.join(RAW, 'stickers'); fs.mkdirSync(OUT, { recursive: true });
  const todo = want.map(id => seen.items[id]).filter(c => c && PLATFORMS.includes(c.platform));
  const rows = [];
  if (opt.dry) { for (const c of todo) console.log('DRY', c.platform, c.author, '#c=' + c.id); return; }
  const browser = await connect(); const ctx = bgCtx(browser);
  const grp = c => items.filter(x => x.platform === c.platform && x.author === c.author && norm(x.video) === norm(c.video) && STICK(x)).sort((a, b) => (b.when || '').localeCompare(a.when || ''));
  for (const c of todo) {
    const page = await newPage(ctx);
    let r = 'NOTFOUND', n = Math.max(0, grp(c).findIndex(x => x.id === c.id));
    try {
      if (c.platform === 'tiktok') {
        const u = await ttPublicUrl(ctx, c);
        await page.goto(u, { waitUntil: 'domcontentloaded' }); await page.waitForTimeout(8000);
        await page.locator('[data-e2e="comment-icon"]').first().click({ timeout: 8000 }); await page.waitForTimeout(3500);
        const find = () => page.locator('[data-e2e="comment-level-1"]').evaluateAll((es, nm) => es.map((e, i) => { const u = e.parentElement.querySelector('[data-e2e^="comment-username"]'); return !e.innerText.trim() && u && u.innerText.toLowerCase().startsWith(nm.toLowerCase()) ? i : -1; }).filter(i => i >= 0), c.author);
        let idx = []; for (let i = 0; i < 14; i++) { idx = await find(); if (idx.length > n) break; await scrollMore(page, 1200, 600, 1, 700); }
        if (idx.length) { const el = page.locator('[data-e2e="comment-level-1"]').nth(idx[Math.min(n, idx.length - 1)]).locator('xpath=..'); await el.scrollIntoViewIfNeeded(); await page.mouse.move(2, 2); await el.screenshot({ path: path.join(OUT, c.id + '.png') }); r = 'OK'; if (idx.length <= n) r = 'OK?'; }
      } else {
        await openFor(page, c);
        let loc;
        if (c.platform === 'facebook' || c.platform === 'instagram') {
          const key = c.text === EMPTY || STICK(c) ? c.author : c.text.slice(0, 40);
          const anc = 'xpath=ancestor::*[.//*[@aria-label="Нравится" or @aria-label="Не нравится"]][1]';
          loc = page.getByText(key, { exact: false }).locator(anc);
          if (!(await loc.count())) loc = page.locator('img[alt*="' + c.author.replace(/"/g, '') + '"]').locator(anc);   // ник из эмодзи в DOM — картинка с alt
        } else loc = card(page, c);
        const all = []; for (const e of await loc.all()) { if (!(await e.isVisible().catch(() => false))) continue; const b = await e.boundingBox(); if (b && !all.some(a => Math.abs(a.b.y - b.y) < 4 && Math.abs(a.b.x - b.x) < 4)) all.push({ e, b }); }
        all.sort((a, b) => a.b.y - b.b.y);
        for (let i = all.length - 1; i >= 0; i--) if (all[i].b.height > 450 || all[i].b.width > 800) all.splice(i, 1);   // предок-вся-страница не комментарий
        if (all.length) { const pick = all[Math.min(n, all.length - 1)]; await page.mouse.move(2, 2); await pick.e.screenshot({ path: path.join(OUT, c.id + '.png') }); r = all.length > n ? 'OK' : 'OK?'; }
      }
    } catch (e) { r = 'ERR ' + e.message.split('\n')[0]; await page.screenshot({ path: path.join(OUT, `error-${c.platform}.png`) }).catch(() => {}); }
    rows.push({ c, r });
    await page.close({ runBeforeUnload: false }).catch(() => {});
    await new Promise(res => setTimeout(res, 3000 + Math.random() * 5000));
  }
  await bgFinish(browser);
  console.log('\nИТОГ СТИКЕРЫ');
  for (const x of rows) console.log(`- ${x.c.platform} ${x.c.author} #c=${x.c.id} → ${x.r}`);
  process.exit(rows.every(x => x.r.startsWith('OK')) ? 0 : 1);
}
if (mode === 'stickers') await stickers(); else if (mode === 'delwrong') await delwrong(); else if (mode === 'peek') await peek(); else if (mode === 'verify') await verify(); else if (mode === 'reply') await reply(); else if (mode === 'like') await like(); else await collect();
