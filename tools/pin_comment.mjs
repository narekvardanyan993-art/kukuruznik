#!/usr/bin/env node
// Закреплённый комментарий со ссылкой под роликами музея. Подключается из tools/publish_social.mjs:
//   node tools/publish_social.mjs pin-pending  [--dry-run]            # ролики из report/pin-comment/pending.md, время выхода прошло
//   node tools/publish_social.mjs pin-backfill [--dry-run] [--only tiktok,youtube,instagram,facebook] [--limit N]
//                                                                    # все вышедшие ролики из report/pin-comment/videos.tsv, по убыванию просмотров
// Разрешение Нарека 08.12 («конечно да», 20:04 и 20:14): ТОЛЬКО этот текст, без вариаций кроме страницы здания.
// Ничего другого: ни ответов людям, ни лайков, ни удаления чужих комментариев, ни настроек, ни входов.
// Дубль не пишем: проверка по done.md и по тексту комментариев на самой странице ролика.
//
// videos.tsv (табуляция, # — комментарий):  просмотры  площадка  ссылка-на-ролик  slug-здания|-  метка
// pending.md (дописывает publish_social при --go и включённом --pin-comment):  площадка | ключ-подписи | slug|- | ГГГГ-ММ-ДД ЧЧ:ММ (Yerevan)
// done.md — что уже закреплено; повторный прогон пропускает сделанное.
// Код выхода: 0 — всё сделано/пропущено как дубль; 1 — часть упала; 2 — ошибка запуска/подключения.

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs';
import { loadAll, scanPage } from './pin_scan.mjs';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const DIR = path.join(ROOT, 'report/pin-comment');
const SHOTS = path.join(ROOT, 'report/pin');
const DONE = path.join(DIR, 'done.md');
const PENDING = path.join(DIR, 'pending.md');
const VIDEOS = path.join(DIR, 'videos.tsv');
export const MARK = 'Ամբողջ պատմությունը և կենդանի նկարը';

export const commentText = slug => `${MARK}՝ ${slug && slug !== '-' ? `chka.am/${slug}` : 'chka.am'} 🏛\nՉկա, բայց կա`;

const die = (m, c = 2) => { console.error('ОШИБКА: ' + m); process.exit(c); };
const log = (...a) => console.log(new Date().toTimeString().slice(0, 8), ...a);
const norm = s => (s || '').replace(/\s+/g, ' ').trim();
const now = () => new Date().toLocaleString('sv-SE').slice(0, 16);

// ---------- учёт ----------
function readLines(f) { return fs.existsSync(f) ? fs.readFileSync(f, 'utf8').split('\n') : []; }
function doneSet() {
  const s = new Set();
  for (const l of readLines(DONE)) { const m = /^- (\S+) (\S+) \|.*\| (DONE|COMMENTED|DUP) \|/.exec(l); if (m) s.add(`${m[1]} ${m[2]}`); }
  return s;
}
function markDone(platform, url, slug, status) {
  fs.mkdirSync(DIR, { recursive: true });
  if (!fs.existsSync(DONE)) fs.writeFileSync(DONE, '# Закреплённые комментарии (пишет tools/pin_comment.mjs)\n# DONE — написан и закреплён · COMMENTED — написан, закрепления на площадке нет · DUP — уже был\n');
  fs.appendFileSync(DONE, `- ${platform} ${url} | ${slug} | ${status} | ${now()}\n`);
}
/** Вызывает publish_social после --go: запомнить ролик, чтобы pin-pending поставил комментарий после выхода. */
export function queuePending(platform, key, slug, whenYerevan) {
  fs.mkdirSync(DIR, { recursive: true });
  for (const p of platform === 'meta' ? ['instagram', 'facebook'] : [platform]) fs.appendFileSync(PENDING, `${p} | ${key} | ${slug || '-'} | ${whenYerevan}\n`);
}

// ---------- браузер ----------
function loadPlaywright() {
  for (const base of ['content/remotion', '_private/mcp-browser']) {
    try { return createRequire(path.join(ROOT, base, 'package.json'))('playwright-core'); } catch {}
  }
  die('нет playwright-core');
}
const body = page => page.evaluate(() => document.body.innerText);
async function shot(page, platform, slug, tag) {
  fs.mkdirSync(SHOTS, { recursive: true });
  const f = path.join(SHOTS, `${platform}-${slug === '-' ? 'home' : slug}-${tag}.png`);
  await page.screenshot({ path: f }).catch(() => {});
  return path.relative(ROOT, f);
}
async function first(loc, what, timeout = 20000) {
  try { await loc.first().waitFor({ state: 'visible', timeout }); return loc.first(); }
  catch { throw new Error(`не нашёл «${what}»`); }
}
function loggedOut(page, re) { if (re.test(page.url())) throw new Error(`вход потерян (${page.url()}) — пароли не вводим`); }
async function typeInto(page, box, text, single = false) {
  // вводим и ПРОВЕРЯЕМ, что в поле весь шаблон (TikTok однажды проглотил первую строку) — иначе очищаем и пробуем снова, до 3 раз; неполный текст не отправляем
  // single — весь текст одним insertText с \n (TikTok/Draft.js: Shift+Enter между вставками ломает поле); иначе строки через Shift+Enter
  const lines = text.split('\n');
  for (let k = 0; k < 3; k++) {
    await box.click({ force: true, timeout: 8000 }).catch(() => box.focus());
    await page.waitForTimeout(800);
    if (k) { await page.keyboard.press('Meta+A'); await page.keyboard.press('Backspace'); await page.waitForTimeout(500); }
    if (single) await page.keyboard.insertText(text);
    else for (let i = 0; i < lines.length; i++) {
      await page.keyboard.insertText(lines[i]);
      if (i < lines.length - 1) await page.keyboard.press('Shift+Enter');
    }
    await page.waitForTimeout(600);
    const got = norm(await box.innerText().catch(() => ''));
    const bare = x => norm(x.replace(/[\p{Extended_Pictographic}\uFE0F\u200d]/gu, '')); // эмодзи в поле бывает картинкой без текста — сверяем без него
    if (lines.every(l => bare(got).includes(bare(l)))) return;
  }
  throw new Error('шаблон не вставился в поле полностью — не отправляю');
}
// Правило 10.12: шаблон — ОДИН комментарий верхнего уровня под видео. Писать только в общее поле под видео (не в поле ответа чужого комментария),
// после отправки — проверить: на странице ровно одна копия и она верхнего уровня. Иначе — ошибка с halt: больше ничего не пишем.
class Halt extends Error { constructor(m) { super(m); this.halt = true; } }
const GENERAL = /^(Комментировать как|Comment as|Комментарий от имени|Добавьте комментарий|Add a comment|Оставьте комментарий|Добавить комментарий|Add comment|Написать комментарий|Write a comment)/i;
const REPLYLIKE = /Ответ|Repl(y|ying)|^@/i;
async function guardGeneral(box, what) { // поле должно быть общим: по подписи/плейсхолдеру, не «Ответить …»
  const label = norm(await box.evaluate(e => [e.getAttribute('aria-label'), e.getAttribute('placeholder'), e.closest('[data-e2e="comment-input"]')?.innerText, e.innerText].filter(Boolean).join(' | ')).catch(() => ''));
  if (REPLYLIKE.test(label) || !GENERAL.test(label.split(' | ').find(x => GENERAL.test(norm(x))) || '')) throw new Error(`${what}: поле не похоже на общее поле комментария («${label.slice(0, 80)}») — стоп`);
}
async function copies(page, platform, rounds) { await loadAll(page, platform, rounds); return (await scanPage(page, MARK)).hits; }
/** До записи: есть ли уже наш шаблон. Ровно один верхнего уровня → 'DUP'; нет → null; что-то странное → ошибка (ничего не пишем). */
async function precheck(page, platform) {
  const hits = await copies(page, platform, 6);
  if (!hits.length) return null;
  if (hits.length === 1 && hits[0].level === 'TOP') return 'DUP';
  throw new Error(`под видео уже ${hits.length} копий шаблона (${hits.map(h => h.level).join('/')}) — не пишу, нужна чистка (tools/pin_cleanup.mjs scan)`);
}
/** После записи: ровно одна копия и верхнего уровня; иначе Halt. */
async function verifyOne(page, platform) {
  const hits = await copies(page, platform, 6);
  if (hits.length !== 1) throw new Halt(`после отправки копий шаблона ${hits.length}, нужна 1 — СТОП, больше не пишу`);
  if (hits[0].level !== 'TOP') throw new Halt(`комментарий лёг ответом под чужим («${(hits[0].parent || '?').slice(0, 50)}») — СТОП, больше не пишу`);
}
async function scrollLoad(page, times = 4) { for (let i = 0; i < times; i++) { await page.mouse.wheel(0, 900); await page.waitForTimeout(900); } }

// Каждая площадка: (page, url, text, dry) → 'DONE' | 'COMMENTED' | 'DUP' | 'DRY'. Закрепление — где оно есть.
const PLATFORM = {
  async youtube(page, url, text, dry) {
    const id = (url.match(/(?:shorts\/|v=|youtu\.be\/)([\w-]{11})/) || [])[1];
    if (!id) throw new Error('не вижу id ролика в ссылке');
    await page.goto(`https://www.youtube.com/watch?v=${id}`, { waitUntil: 'domcontentloaded' });
    loggedOut(page, /accounts\.google\.com/);
    await page.waitForSelector('ytd-comments', { state: 'attached', timeout: 30000 });
    await scrollLoad(page, 3);
    const ph = await first(page.locator('ytd-comments-header-renderer #simplebox-placeholder'), 'общее поле комментария под видео', 30000); // не поле ответа в ветке
    if (await precheck(page, 'youtube')) return 'DUP';
    if (dry) return 'DRY';
    await ph.click();
    const edit = await first(page.locator('ytd-comments-header-renderer #contenteditable-root'), 'ввод комментария');
    await typeInto(page, edit, text);
    await (await first(page.locator('ytd-comments-header-renderer #submit-button'), 'Комментировать')).click();
    await page.waitForTimeout(3000);
    await verifyOne(page, 'youtube');
    const th = page.locator('ytd-comment-thread-renderer').filter({ hasText: MARK });
    await first(th, 'наш комментарий в ленте', 20000);
    await th.first().hover();
    await (await first(th.first().locator('#action-menu button, ytd-menu-renderer button'), 'меню комментария')).click();
    await (await first(page.getByRole('menuitem', { name: /Закрепить|Pin/ }), 'Закрепить')).click();
    await page.waitForTimeout(1500);
    if (/Подтвердите личность|Verify (it's|your) /i.test(await body(page))) { // YouTube просит телефон для закрепления — верификацию аккаунта не трогаем
      await page.getByRole('button', { name: /^(Отмена|Cancel)$/ }).first().click().catch(() => {});
      return 'COMMENTED';
    }
    const dlg = page.locator('tp-yt-paper-dialog, yt-confirm-dialog-renderer').getByRole('button', { name: /^(Закрепить|Pin)$/ });
    if (await dlg.first().isVisible({ timeout: 5000 }).catch(() => false)) await dlg.first().click();
    await page.waitForTimeout(2000);
    await first(page.locator('ytd-pinned-comment-badge-renderer'), 'отметка «Закреплено»', 15000);
    return 'DONE';
  },

  async tiktok(page, url, text, dry) {
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    loggedOut(page, /\/login/);
    for (let k = 0; k < 3; k++) { // панель «Комментарии» закрыта, пока не нажмёшь значок; страница может ещё не ожить
      await page.locator('[data-e2e="comment-icon"]').first().click({ timeout: 40000 }).catch(() => {});
      if (await page.locator('[data-e2e="comment-input"], [data-e2e="comment-level-1"]').first().isVisible({ timeout: 6000 }).catch(() => false)) break;
    }
    await page.waitForSelector('[data-e2e="comment-input"], [data-e2e="comment-level-1"]', { timeout: 40000 }).catch(() => { throw new Error('нет блока комментариев (вход/капча?)'); });
    await page.mouse.move(1080, 600); // колесо — только над панелью комментариев, иначе лента перескочит на чужой ролик
    await scrollLoad(page, 2);
    const vid = (url.match(/video\/(\d+)/) || [])[1];
    if (!page.url().includes(vid)) throw new Error('лента ушла на другой ролик — стоп: ' + page.url());
    const tbox = await first(page.locator('[data-e2e="comment-input"] [contenteditable="true"]'), 'поле комментария');
    await guardGeneral(tbox, 'TikTok');
    if (await precheck(page, 'tiktok')) return 'DUP';
    if (dry) return 'DRY';
    await typeInto(page, tbox, text, true);
    await (await first(page.locator('[data-e2e="comment-post"]'), 'Опубликовать комментарий')).click();
    await page.waitForTimeout(3000);
    await verifyOne(page, 'tiktok');
    const c = page.locator('[data-e2e="comment-level-1"]').filter({ hasText: MARK });
    await first(c, 'наш комментарий в ленте', 20000);
    await c.first().scrollIntoViewIfNeeded();
    await c.first().hover();
    await page.waitForTimeout(800);
    // кнопка «⋯» без data-e2e: строка комментария = ближайший предок с «Автор» и «Ответить», кнопка — у её правого верхнего угла
    const box = await c.first().evaluate(e => { let p = e; for (let i = 0; i < 6 && p; i++, p = p.parentElement) { if (/Автор/.test(p.innerText) && /Ответить/.test(p.innerText)) { const r = p.getBoundingClientRect(); return { top: r.top, right: r.right }; } } return null; });
    if (!box) return 'COMMENTED';
    await page.mouse.click(box.right - 8, box.top + 12);
    await page.waitForTimeout(1200);
    const pin = page.getByText(/^(Закрепить|Pin( comment)?)$/).first();
    if (!(await pin.isVisible().catch(() => false))) { await page.keyboard.press('Escape'); return 'COMMENTED'; } // у своих комментариев в меню TikTok только «Удалить» — закрепления нет
    await pin.click();
    const ok = page.getByRole('button', { name: /^(Закрепить|Pin|Подтвердить|Confirm)$/ });
    if (await ok.first().isVisible({ timeout: 3000 }).catch(() => false)) await ok.first().click();
    await page.waitForTimeout(2000);
    if (!/Закреплен|Pinned/i.test(await body(page))) return 'COMMENTED';
    return 'DONE';
  },

  async instagram(page, url, text, dry) {
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    loggedOut(page, /accounts\/login/);
    await page.locator('[aria-label="Комментировать"], [aria-label="Comment"]').first().click({ timeout: 40000 }).catch(() => {}); // панель комментариев справа
    const field = page.locator('input[placeholder*="омментар" i]:visible, input[placeholder*="comment" i]:visible, textarea[aria-label*="омментар" i]:visible, textarea[aria-label*="comment" i]:visible');
    await first(field, 'поле комментария', 30000);
    await page.waitForTimeout(2500);
    if (!page.url().includes((url.match(/reel\/([\w-]+)/) || [])[1])) throw new Error('ушли с нужного ролика — стоп: ' + page.url());
    await guardGeneral(field.first(), 'Instagram');
    const mine = () => page.getByText(MARK).first();
    // закреплён ли наш комментарий: от текста вверх до первой строки с «Ответить», в ней значок «Прикреплено»
    const pinned = () => mine().evaluate(e => { let p = e; for (let i = 0; i < 8 && p; i++, p = p.parentElement) if (p.innerText.includes('Ответить')) return !!p.querySelector('svg[aria-label="Прикреплено"]'); return false; }).catch(() => false);
    const exists = (await mine().count()) > 0;
    if (exists && (await pinned())) return 'DUP';
    if (dry) return exists ? 'DRY-PIN' : 'DRY';
    if (!exists) {
      await field.first().click({ force: true, timeout: 10000 });
      await page.keyboard.insertText(text.replace(/\n/g, ' ')); // в Instagram перенос строки отправляет комментарий — одна строка
      await page.waitForTimeout(800);
      await (await first(page.getByRole('button', { name: /^(Опубликовать|Post)$/ }), 'Опубликовать')).click();
      await page.waitForTimeout(3500);
      await first(mine(), 'наш комментарий в ленте', 20000);
      await verifyOne(page, 'instagram');
    }
    await mine().hover();
    await page.waitForTimeout(1000); // кнопка «⋯» рисуется только при наведении
    // кнопку «⋯» берём строго из строки НАШЕГО комментария: поднимаемся от текста до ближайшего предка с этой кнопкой
    const marked = await mine().evaluate(e => { let p = e; for (let i = 0; i < 8 && p; i++, p = p.parentElement) { const m = p.querySelector('svg[aria-label="Действия с комментарием"]'); if (m) { m.setAttribute('data-pin-target', '1'); return true; } } return false; }).catch(() => false);
    if (!marked) return 'COMMENTED';
    await page.locator('svg[data-pin-target="1"]').first().click({ force: true });
    const pin = page.getByText(/^(Прикрепить комментарий|Закрепить комментарий|Pin comment)$/);
    if (!(await pin.first().waitFor({ state: 'visible', timeout: 6000 }).then(() => true, () => false))) return 'COMMENTED';
    await pin.first().click();
    await page.waitForTimeout(2500);
    const ok = page.getByRole('dialog').getByText(/^(Прикрепить|Закрепить|Pin)$/);
    if (await ok.first().waitFor({ state: 'visible', timeout: 2500 }).then(() => true, () => false)) { await ok.first().click(); await page.waitForTimeout(2000); }
    await page.waitForTimeout(1500);
    return (await pinned()) ? 'DONE' : 'COMMENTED';
  },

  async facebook(page, url, text, dry) {
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    loggedOut(page, /\/login/);
    await page.waitForTimeout(4000);
    const field = page.getByRole('textbox', { name: /^(Комментировать как|Написать комментарий|Оставьте комментарий|Write a comment|Comment as|Комментарий от имени)/ }); // «Ответить …» сюда не попадает
    await first(field, 'поле комментария', 30000);
    await guardGeneral(field.first(), 'Facebook');
    if (await precheck(page, 'facebook')) return 'DUP';
    if (dry) return 'DRY';
    // автор комментария должен быть страница «Չկա Museum», не личный профиль
    const who = (await field.first().getAttribute('aria-label')) || '';
    if (/Narek|Нарек/i.test(who)) throw new Error('комментировал бы личный профиль — стоп: ' + who);
    await typeInto(page, field.first(), text);
    await page.keyboard.press('Enter');
    await page.waitForTimeout(3500);
    await verifyOne(page, 'facebook');
    return 'COMMENTED'; // закрепления у комментариев к Reels на Facebook нет
  },
};

// ---------- поиск ссылки ролика по ключу подписи (для pin-pending) ----------
async function resolveUrl(page, platform, key) {
  const find = async (listUrl, linkSel, ready) => {
    await page.goto(listUrl, { waitUntil: 'domcontentloaded' });
    for (let i = 0; i < 12; i++) {
      const href = await page.evaluate(([sel, k]) => {
        for (const a of document.querySelectorAll(sel)) {
          const row = a.closest('tr, ytcp-video-row, [data-e2e], li, div[role=row]') || a.parentElement;
          if (row && row.innerText.includes(k)) return a.href;
        }
        return null;
      }, [linkSel, key]);
      if (href) return href;
      await page.waitForTimeout(1500);
    }
    return null;
  };
  if (platform === 'tiktok') return find('https://www.tiktok.com/tiktokstudio/content', 'a[href*="/video/"]');
  if (platform === 'youtube') {
    await page.goto('https://studio.youtube.com/', { waitUntil: 'domcontentloaded' });
    await page.waitForURL(/channel\/UC/, { timeout: 60000 }).catch(() => {});
    const ch = (page.url().match(/channel\/(UC[\w-]+)/) || [])[1];
    if (!ch) throw new Error('не открылся канал YouTube Studio');
    const h = await find(`https://studio.youtube.com/channel/${ch}/videos/short`, 'a[href*="/video/"]');
    const id = h && (h.match(/video\/([\w-]{11})/) || [])[1];
    return id ? `https://www.youtube.com/shorts/${id}` : null;
  }
  return null; // Instagram/Facebook: ссылку на вышедший ролик берём из videos.tsv
}

// ---------- запуск ----------
async function connect() {
  (await import('child_process')).spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' });
  const { chromium } = loadPlaywright();
  try { return await connectCDP(chromium); }
  catch (e) { die(e.message + ' (touch ~/chka-helper/inbox/agent-chrome и повторить)'); }
}
async function runOne(ctx, platform, url, slug, dry) {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 900 }).catch(() => {});
  try {
    const r = await PLATFORM[platform](page, url, commentText(slug), dry);
    const f = await shot(page, platform, slug, r.toLowerCase());
    return { r, f };
  } catch (e) {
    const f = await shot(page, platform, slug, 'error');
    return { r: 'ERR', msg: e.message.split('\n')[0], f, halt: !!e.halt };
  } finally { await page.close({ runBeforeUnload: false }).catch(() => {}); }
}
function report(rows, dry) {
  console.log('\nИТОГ ' + (dry ? 'DRY-RUN' : 'GO'));
  for (const x of rows) console.log(`- ${x.platform} ${x.url} → ${x.r}${x.msg ? ' · ' + x.msg : ''}${x.f ? ' · ' + x.f : ''}`);
  process.exit(rows.some(x => x.r === 'ERR') ? 1 : 0);
}

export async function main(argv) {
  const cmd = argv[0];
  const o = { dry: false, only: null, limit: Infinity };
  for (let i = 1; i < argv.length; i++) {
    if (argv[i] === '--dry-run') o.dry = true;
    else if (argv[i] === '--go') o.dry = false;
    else if (argv[i] === '--only') o.only = argv[++i].split(',');
    else if (argv[i] === '--limit') o.limit = +argv[++i];
    else die('непонятный аргумент ' + argv[i]);
  }
  if (-new Date().getTimezoneOffset() !== 240) die('часы Мака не в Asia/Yerevan (UTC+4)');
  const done = doneSet();
  const LAST = {};
  const jobs = [];
  if (cmd === 'pin-backfill') {
    if (!fs.existsSync(VIDEOS)) die(`нет списка роликов ${path.relative(ROOT, VIDEOS)} (просмотры, площадка, ссылка, slug, метка — через табуляцию)`);
    for (const l of readLines(VIDEOS)) {
      if (!l.trim() || l.startsWith('#')) continue;
      const [views, platform, url, slug = '-'] = l.split('\t');
      if (!PLATFORM[platform]) { console.error('пропуск строки, площадка?', platform); continue; }
      jobs.push({ views: +String(views).replace(/[^\d.]/g, '') || 0, platform, url, slug: slug || '-' });
    }
    jobs.sort((a, b) => b.views - a.views);
  } else if (cmd === 'pin-pending') {
    const rest = [];
    for (const l of readLines(PENDING)) {
      if (!l.trim() || l.startsWith('#')) { rest.push(l); continue; }
      const [platform, key, slug, when] = l.split('|').map(s => s.trim());
      const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})/.exec(when || '');
      const t = m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4] - 4, +m[5]) : 0;
      if (t > Date.now()) { rest.push(l); console.log('ещё не вышел:', l); continue; }
      jobs.push({ platform, key, slug, line: l, views: 0 });
    }
    o.rest = rest;
  } else die('команда: pin-pending | pin-backfill');
  const todo = jobs.filter(j => (!o.only || o.only.includes(j.platform)) && (o.dry || !(j.url && done.has(`${j.platform} ${j.url}`))));
  log(`${cmd}: ${todo.length} из ${jobs.length} (остальные уже сделаны/отфильтрованы)${o.dry ? ' · DRY-RUN' : ''}`);
  if (!todo.length) report([], o.dry);
  const browser = await connect();
  const ctx = bgCtx(browser);
  const rows = [];
  const kept = [];
  for (const j of todo.slice(0, o.limit)) {
    if (!j.url) {
      const p = await ctx.newPage();
      try { j.url = await resolveUrl(p, j.platform, j.key); } catch (e) { j.err = e.message; } finally { await p.close().catch(() => {}); }
      if (!j.url) { rows.push({ platform: j.platform, url: j.key, r: 'ERR', msg: j.err || 'ссылку на ролик не нашёл (для Instagram/Facebook — дописать в videos.tsv и pin-backfill)' }); kept.push(j.line); continue; }
    }
    // антибот (CLAUDE.md §8): пауза 3–8 с между действиями, на одну площадку — не чаще раза в 12 с
    const wait = Math.max(3000 + Math.random() * 5000, (LAST[j.platform] || 0) + 12000 - Date.now());
    await new Promise(r => setTimeout(r, wait));
    LAST[j.platform] = Date.now();
    log(`${j.platform} ${j.url} (${j.slug})`);
    const x = await runOne(ctx, j.platform, j.url, j.slug, o.dry);
    rows.push({ platform: j.platform, url: j.url, ...x });
    if (x.halt) { for (const r of todo.slice(todo.indexOf(j) + 1, o.limit)) if (r.line) kept.push(r.line); console.error('СТОП: ' + x.msg); break; }
    if (!o.dry && (['DONE', 'DUP'].includes(x.r) || (x.r === 'COMMENTED' && j.platform !== 'instagram'))) markDone(j.platform, j.url, j.slug, x.r);
    else if (j.line) kept.push(j.line);
  }
  if (cmd === 'pin-pending' && !o.dry) fs.writeFileSync(PENDING, [...o.rest, ...kept, ...todo.slice(o.limit).map(j => j.line)].filter(l => l !== undefined).join('\n') + '\n');
  await bgFinish(browser);
  report(rows, o.dry);
}
