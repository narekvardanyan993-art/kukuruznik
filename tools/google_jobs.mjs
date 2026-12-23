#!/usr/bin/env node
// «Поставил и пошёл дальше» для Google-сервисов в рабочем Chrome «C» (CDP 9222).
//   node tools/google_jobs.mjs submit <gemini|task|flow|notebook> <#N|N|auto> <файл-запроса> [--expect мин]
//        [--want text|image|video] [--out путь] [--notebook id|ссылка] [--model lite|omni] [--tag id-строки-бэклога]
//        [--image файл[,файл]] — flow: кадр в «Первый»/«Последний»; gemini/task: картинка-вложение в чат (09.12)
//        [--model «пункт меню»] [--tool «пункт меню»] — gemini: модель и инструмент (09.12: картинки — --tool «^Создание изображений»; Nano Banana по имени в веб-Gemini не выбирается)
//        flow --want image [--image файл] [--model «Nano Banana 3»] [--aspect 9:16] — картинка Nano Banana 3 во Flow (0 бонусов; 09.12)
//   node tools/google_jobs.mjs collect [--all]   БЕЗ ИИ: забрать готовое у заданий, у которых подошло время
//   node tools/google_jobs.mjs status
// Задания — _private/google-jobs.json (вне git, там адреса чатов/проектов), результаты по умолчанию — report/google-pool/async/.
// Правило: submit → своя работа дальше → collect. Ждать у окна нельзя. Снимков экрана нет: страница читается текстом/DOM.
// Не входит в аккаунты, пароли не трогает, #1 (never) не выдаёт. Вызывается и как `google_pool.mjs submit|collect|status`.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const POOL = path.join(ROOT, '_private/google-pool.json');
const LEDGER = path.join(ROOT, '_private/google-pool-ledger.json');
const JOBS = path.join(ROOT, '_private/google-jobs.json');
const ASYNC_DIR = path.join(ROOT, 'report/google-pool/async');
const CDP = process.env.CDP || 'http://127.0.0.1:9222';
if (!process.env.CDP) spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' }); // сторож 9222 (08.12)

const SERVICES = ['gemini', 'task', 'flow', 'notebook'];
const EXPECT = { gemini: 2, task: 30, flow: 6, notebook: 2 }; // минут; картинка Gemini — 3
const RECHECK_MIN = { gemini: 1, task: 5, flow: 2, notebook: 1 }; // на сколько переносить, если не готово
const GIVE_UP_X = 4; // сдаёмся, когда прошло expect*4 (минимум +10 мин)
const LIMIT_RE = /(достигли|исчерпа\w+|превышен\w*|превысили)\s+(лимит|квот)|лимит\w*\s+(запрос|использован|исчерпан)|you('| ha)ve (reached|hit)[^.\n]{0,40}limit|quota|rate limit|too many requests|try again (later|tomorrow)|слишком много запросов/i;
const STOP_RE = /^(останов|stop|arrêter|прервать)/i;

const now = () => Date.now();
const iso = (t) => new Date(t).toISOString();
const today = () => new Date(Date.now() + 4 * 3600e3).toISOString().slice(0, 10);
const mask = (a) => a.slice(0, 2) + '***';
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const pool = () => readJson(POOL, []);
const loadJobs = () => readJson(JOBS, { seq: 0, jobs: [] });
const saveJobs = (j) => fs.writeFileSync(JOBS, JSON.stringify(j, null, 1));
const num = (a) => (String(a).startsWith('#') ? String(a) : '#' + a);
const rel = (p) => path.relative(ROOT, p);

function ledgerLimit(n) { const l = readJson(LEDGER, { days: {} }); return !!l.days?.[today()]?.gemini?.[n]?.limit; }
function markLimit(n, note) {
  const l = readJson(LEDGER, { days: {} });
  const d = (l.days[today()] ||= { flow: {}, gemini: {} });
  const e = ((d.gemini ||= {})[n] ||= {});
  e.limit = true; (e.notes ||= []).push('limit (async) ' + note);
  fs.writeFileSync(LEDGER, JSON.stringify(l, null, 1));
}

// auto: не #1, не с пометкой «лимит» сегодня, не упавший по лимиту сегодня; меньше всего ждущих заданий
function pickAuto(service, jobs) {
  const busy = {}; const limited = new Set();
  for (const j of jobs.jobs) {
    if (j.status === 'waiting') busy[j.account] = (busy[j.account] || 0) + 1;
    if (j.status === 'limit' && j.finishedAt && j.finishedAt.slice(0, 10) === new Date().toISOString().slice(0, 10)) limited.add(j.account);
  }
  const cand = pool().filter((p) => p.role !== 'never').filter((p) => !ledgerLimit(p.num) && !limited.has(p.num));
  if (service === 'flow') { // Flow готов не у всех: берём тех, у кого уже был рабочий Flow (кредиты в учёте), иначе — по порядку
    const l = readJson(LEDGER, { days: {} }); const f = l.days?.[today()]?.flow || {};
    const ok = cand.filter((p) => (f[p.num]?.credits ?? 0) > 0 && !f[p.num]?.blocked);
    if (ok.length) cand.splice(0, cand.length, ...ok);
  }
  cand.sort((a, b) => (busy[a.num] || 0) - (busy[b.num] || 0));
  return cand[0] || null;
}

async function withBrowser(fn) {
  const browser = await connectCDP(chromium, CDP);
  const ctx = bgCtx(browser);
  const page = await ctx.newPage(); // своя вкладка (фоновая), чужие не трогаем
  try { return await fn(page); } finally { await page.close().catch(() => {}); await bgFinish(browser); }
}

const body = (page) => page.evaluate(() => document.body.innerText);
const loggedOut = (page) => /accounts\.google\.com|signin|ServiceLogin/i.test(page.url());
const SORRY = /google\.com\/sorry/i; // капча «подозрительный трафик» на весь IP: не решаем, сразу стоп
const noCaptcha = (page) => { if (SORRY.test(page.url())) throw new Error('CAPTCHA: google.com/sorry (подозрительный трафик с IP) — стоп, ждать'); };

// ---------- Gemini (чат и «Задача») ----------
async function geminiOpen(page, n) {
  await page.goto(`https://gemini.google.com/u/${n}/app`, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(1500); noCaptcha(page);
  await page.locator('.ql-editor, [contenteditable="true"]').first().waitFor({ timeout: 25000 });
}
// Модель/инструмент Gemini по видимому тексту пункта меню (язык интерфейса у аккаунтов разный — регулярка без учёта регистра).
async function geminiPick(page, opener, want, what) {
  await page.waitForFunction((src) => { const op = new RegExp(src, 'i'); return [...document.querySelectorAll('button,[role="button"]')].some((e) => e.offsetParent && (op.test(e.getAttribute('aria-label') || '') || op.test((e.innerText || '').trim()))); }, opener, { timeout: 15000 }).catch(() => {}); // кнопки дорисовываются после поля ввода
  const ok = await page.evaluate(async ({ opener, want }) => {
    const w = (ms) => new Promise((r) => setTimeout(r, ms));
    const op = new RegExp(opener, 'i'); const re = new RegExp(want, 'i');
    const vis = (e) => !!e.offsetParent;
    const b = [...document.querySelectorAll('button,[role="button"]')].filter(vis).find((e) => op.test(e.getAttribute('aria-label') || '') || op.test((e.innerText || '').trim()));
    if (!b) return 'нет кнопки';
    b.click(); await w(1200);
    const SEL = '[role="menuitem"],[role="menuitemradio"],[role="option"],mat-option,gem-menu-item,button';
    let items = [...document.querySelectorAll(SEL)].filter(vis);
    let it = items.find((e) => re.test((e.innerText || '').replace(/\s+/g, ' ').trim()));
    if (!it) { // 09.12: «Создание изображений» — во вложенном «Другие варианты»
      const sub = items.find((e) => /^(Другие варианты|More options|Другие инструменты|More tools)$/i.test((e.innerText || '').trim()));
      if (sub) { sub.click(); await w(1000); items = [...document.querySelectorAll(SEL)].filter(vis); it = items.find((e) => re.test((e.innerText || '').replace(/\s+/g, ' ').trim())); }
    }
    if (!it) { const seen = items.map((e) => (e.innerText || '').replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 25).join(' | '); document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); return 'нет пункта; видно: ' + seen; }
    it.click(); await w(1000); return 'ok';
  }, { opener, want });
  if (ok !== 'ok') throw new Error(`Gemini: ${what} «${want}» — ${ok}`);
}
// Только с начала подписи: в боковой панели есть чаты вида «ПоискИнструментов: дополнительные параметры» — их не брать (09.12)
const GEMINI_MODEL_BTN = '^(Выбор режима|Choose mode|Select mode|Mode|Режим|Выбор модели|Model)|^(Быстрая|Fast|Thinking|Думающая|Pro|Flash|Авто|Auto)$';
const GEMINI_TOOLS_BTN = '^(Загрузка и инструменты|Upload and tools|Инструменты|Tools|Outils)$';

// Вложение-картинка в чат Gemini (09.12): «+» → «Загрузить файлы» с перехватом окна выбора файла (окно ОС не открывается);
// если в DOM уже есть input[type=file] — файл ставится прямо в него. Ждём превью вложения и конец загрузки — иначе Enter уходит без картинки.
async function geminiAttach(page, files) {
  const before = await page.evaluate(() => document.querySelectorAll('uploader-file-preview, .file-preview-container img, [data-test-id*="file-preview"], .attachment-preview img').length);
  let done = false;
  // 09.12: кнопка у поля ввода — «Загрузка и инструменты» (меню: Загрузить файлы · Google Диск · Другие варианты · Другие инструменты)
  const opener = page.locator('button[aria-label*="Загрузка и инструменты" i], button[aria-label*="Upload and tools" i], button[aria-label*="загрузки файлов" i], button[aria-label*="upload file" i], button[aria-label*="Добавить файлы" i], button[aria-label*="Add files" i], button[aria-label*="téléverser" i], button[aria-label*="importer" i]').first();
  if (await opener.count()) {
    await opener.click();
    await page.waitForTimeout(900);
    const item = page.locator('[data-test-id="local-images-files-uploader-button"], [role="menuitem"], gem-menu-item').filter({ hasText: /^\s*(Загрузить файлы|Upload files|Importer des fichiers|Файлы|Files)\b/i }).first();
    if (await item.count()) {
      const [fc] = await Promise.all([page.waitForEvent('filechooser', { timeout: 15000 }), item.click()]);
      await fc.setFiles(files); done = true;
    }
  }
  if (!done) { // скрытая кнопка загрузки картинки (есть в DOM всегда) — тоже через перехват окна выбора
    const hid = page.locator('[data-test-id="hidden-local-image-upload-button"]').first();
    if (await hid.count()) {
      const fc = await Promise.all([page.waitForEvent('filechooser', { timeout: 15000 }), hid.click({ force: true })]).then((r) => r[0]).catch(() => null);
      if (fc) { await fc.setFiles(files); done = true; }
    }
  }
  if (!done) {
    const inp = page.locator('input[type="file"]');
    if (!(await inp.count())) throw new Error('Gemini: нет кнопки загрузки файлов и input[type=file] — вложение не прикрепить');
    await inp.first().setInputFiles(files); done = true;
  }
  const t0 = now(); let st = null;
  while (now() - t0 < 60000) { // превью появилось и не крутится
    st = await page.evaluate((n0) => {
      const prev = document.querySelectorAll('uploader-file-preview, .file-preview-container img, [data-test-id*="file-preview"], .attachment-preview img');
      const busy = !!document.querySelector('uploader-file-preview [role="progressbar"], uploader-file-preview mat-spinner, .file-preview-container [role="progressbar"]');
      return { n: prev.length, grew: prev.length > n0, busy };
    }, before);
    if (st.grew && !st.busy) break;
    await page.waitForTimeout(800);
  }
  if (!st?.grew) throw new Error('Gemini: превью вложения не появилось за 60 с');
  if (st.busy) throw new Error('Gemini: вложение грузится дольше 60 с');
  await page.waitForTimeout(1500);
}

async function geminiSubmit(page, job, text) {
  await geminiOpen(page, job.authuser);
  if (job.model) await geminiPick(page, GEMINI_MODEL_BTN, job.model, 'модель'); // --model «текст пункта» (напр. «Nano Banana 3»)
  if (job.tool) await geminiPick(page, GEMINI_TOOLS_BTN, job.tool, 'инструмент'); // --tool «Создать изображение»
  if (job.image) await geminiAttach(page, String(job.image).split(',').map((f) => path.resolve(ROOT, f.trim()))); // --image файл[,файл]
  if (job.service === 'task') { // переключатель «Чат | Задача» под полем ввода
    const on = await page.evaluate(() => {
      const b = [...document.querySelectorAll('button,[role="tab"],[role="radio"]')].find((e) => /^(Задача|Task)$/i.test(e.innerText.trim()));
      if (b) b.click(); return !!b;
    });
    if (!on) throw new Error('нет переключателя «Задача» (на этом аккаунте её может не быть)');
    await page.waitForTimeout(800);
  }
  const box = page.locator('.ql-editor, [contenteditable="true"]').first();
  await box.click(); await box.fill(text); await page.waitForTimeout(500);
  await page.keyboard.press('Enter');
  const t0 = now(); // pushState без навигации: waitForURL тут виснет → опрос адреса
  while (now() - t0 < 30000 && !/\/app\/[0-9a-f]{8,}/i.test(page.url())) await page.waitForTimeout(500);
  if (!/\/app\/[0-9a-f]{8,}/i.test(page.url())) throw new Error('запрос не ушёл (адрес чата не появился)');
  if (job.image) { // картинка ушла вместе с запросом: в последнем сообщении пользователя есть изображение
    let sentImg = false;
    for (let k = 0; k < 20 && !sentImg; k++) { sentImg = await page.evaluate(() => { const q = [...document.querySelectorAll('user-query')].pop(); return !!q && !!q.querySelector('img'); }); if (!sentImg) await page.waitForTimeout(500); }
    if (!sentImg) throw new Error('Gemini: запрос ушёл без вложения (в сообщении нет картинки)');
  }
  await page.waitForTimeout(1500); // дать запросу уйти до закрытия вкладки
  job.url = page.url();
  job.note = 'отправлено';
}
async function geminiRead(page, job) {
  await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.locator('model-response, .ql-editor').first().waitFor({ timeout: 25000 }).catch(() => {});
  await page.waitForTimeout(2500);
  const st = await page.evaluate((stopSrc) => {
    const stopRe = new RegExp(stopSrc, 'i');
    const stop = [...document.querySelectorAll('button[aria-label]')].some((b) => stopRe.test(b.getAttribute('aria-label').trim()) && b.offsetParent);
    const rs = [...document.querySelectorAll('model-response')];
    const last = rs[rs.length - 1];
    if (!last) return { stop, text: '', imgs: [] };
    const mc = last.querySelector('message-content') || last;
    const imgs = [...last.querySelectorAll('img')].filter((i) => i.naturalWidth >= 256).map((i, k) => { i.setAttribute('data-gj', String(k)); return i.currentSrc || i.src; });
    return { stop, text: mc.innerText.trim(), imgs, actions: !!last.querySelector('[aria-label*="Копировать"], [aria-label*="Copy"], [aria-label*="Хороший"], [aria-label*="Good"]') };
  }, STOP_RE.source.replace('^', '^'));
  if (st.stop) return { state: 'pending', why: 'ещё пишет' };
  if (!st.text && !st.imgs.length) return LIMIT_RE.test(await body(page)) ? { state: 'limit' } : { state: 'pending', why: 'ответа пока нет' };
  if (job.service === 'task') { // «Задача» долго работает: ждём, пока текст перестанет меняться между проверками
    if (job.lastLen !== st.text.length) { job.lastLen = st.text.length; return { state: 'pending', why: 'задача ещё меняет ответ' }; }
  }
  if (job.want === 'image') {
    if (!st.imgs.length) return LIMIT_RE.test(st.text) ? { state: 'limit' } : { state: 'pending', why: 'картинки пока нет' };
    // полный размер — только кнопкой «Скачать изображение в полном размере» (lessons §3); превью <img> — запасной путь.
    // Несколько картинок в ответе (слои) — все: первая в основной файл, остальные — _2, _3 … (09.12)
    const resp = page.locator('model-response').last();
    const bufs = []; const how = [];
    for (let i = 0; i < st.imgs.length; i++) {
      let buf = null;
      try {
        const im = resp.locator(`img[data-gj="${i}"]`);
        await im.hover({ timeout: 5000 }).catch(() => {});
        const box = im.locator('xpath=ancestor::*[.//button[contains(@aria-label,"азмер") or contains(@aria-label,"ize") or contains(@aria-label,"качать") or contains(@aria-label,"ownload")]][1]');
        const dl = box.locator('button[aria-label*="полном размере" i], button[aria-label*="full size" i], button[aria-label*="Скачать" i], button[aria-label*="Download" i]').first();
        if (await dl.count()) {
          const [d] = await Promise.all([page.waitForEvent('download', { timeout: 60000 }), dl.click({ force: true })]);
          const tmp = await d.path();
          if (tmp && fs.existsSync(tmp)) { const b = fs.readFileSync(tmp); if (b.length > 20000) { buf = b; how.push('кнопка'); } }
        }
      } catch (e) { job.dlNote = 'кнопка скачивания: ' + String(e.message).split('\n')[0].slice(0, 120); }
      if (!buf) {
        const data = await page.evaluate(async (src) => {
          try { const r = await fetch(src); const b = await r.blob(); return await new Promise((res) => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(b); }); } catch { return null; }
        }, st.imgs[i]);
        if (data) { buf = Buffer.from(data.split(',')[1], 'base64'); how.push('превью'); }
      }
      if (!buf) { // blob: из ответа Gemini — fetch падает; та же картинка через canvas (naturalWidth × naturalHeight, PNG без потерь)
        const data = await page.evaluate((k) => { try { const im = document.querySelector(`model-response:last-of-type img[data-gj="${k}"]`) || [...document.querySelectorAll('img[data-gj]')].filter((x) => x.getAttribute('data-gj') === String(k)).pop(); const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext('2d').drawImage(im, 0, 0); return c.toDataURL('image/png'); } catch { return null; } }, i);
        if (data && data.length > 1000) { buf = Buffer.from(data.split(',')[1], 'base64'); how.push('превью (canvas)'); }
      }
      if (!buf && /^https?:/.test(st.imgs[i])) { // 09.12: fetch из страницы падает «Failed to fetch» (CORS) — тот же адрес запросом контекста (те же cookie)
        const r = await page.context().request.get(st.imgs[i]).catch(() => null);
        if (r && r.ok()) { buf = await r.body(); how.push('превью'); }
      }
      if (!buf) throw new Error('картинка в ответе есть, но не скачалась ни кнопкой, ни превью');
      bufs.push(buf);
    }
    const ext = (b) => (b[0] === 0x89 ? 'png' : b[0] === 0x52 ? 'webp' : 'jpg');
    return { state: 'done', buffer: bufs[0], ext: ext(bufs[0]), extra: bufs.slice(1).map((b) => ({ buffer: b, ext: ext(b) })),
      text: st.text + '\n[картинок: ' + bufs.length + '; ' + how.join(', ') + (how.includes('превью') ? ' (превью — не полный размер' + (job.dlNote ? '; ' + job.dlNote : '') + ')' : '') + ']' };
  }
  if (LIMIT_RE.test(st.text) && st.text.length < 400) return { state: 'limit', text: st.text };
  return { state: 'done', text: st.text };
}

// ---------- NotebookLM («Gemini Notebook») ----------
const nbUrl = (job) => `https://notebook.google.com/notebook/${job.notebook}?authuser=${job.authuser}`;
const nbCount = (page) => page.evaluate(() => document.querySelectorAll('chat-message').length);
async function nbOpen(page, job) {
  await page.goto(nbUrl(job), { waitUntil: 'domcontentloaded', timeout: 45000 });
  noCaptcha(page);
  await page.locator('chat-panel').first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3500);
  if (/accessrequest/.test(page.url())) throw new Error('блокнот не открывается под этим аккаунтом (нет доступа)');
}
async function nbSubmit(page, job, text) {
  await nbOpen(page, job);
  job.baseline = await nbCount(page);
  const box = page.locator('chat-panel query-box textarea, query-box textarea').last();
  await box.click(); await box.fill(text); await page.waitForTimeout(400);
  await page.keyboard.press('Enter');
  const t0 = now();
  while (now() - t0 < 25000) { if ((await nbCount(page)) > job.baseline) break; await page.waitForTimeout(700); }
  if ((await nbCount(page)) <= job.baseline) throw new Error('вопрос не ушёл (число сообщений не выросло)');
  job.url = nbUrl(job); job.note = 'отправлено';
}
async function nbRead(page, job) {
  await nbOpen(page, job);
  const st = await page.evaluate(() => {
    const ms = [...document.querySelectorAll('chat-message')];
    const last = ms[ms.length - 1];
    return { n: ms.length, text: last ? last.innerText.trim() : '', done: !!last?.querySelector('[aria-label*="Копировать ответ"], [aria-label*="Copy"]'), thinking: !!last?.querySelector('thinking-chain-view') && !last?.querySelector('[aria-label*="Копировать ответ"]') };
  });
  if (st.n < (job.baseline ?? 0) + 2 || !st.done) return LIMIT_RE.test(st.text) ? { state: 'limit', text: st.text } : { state: 'pending', why: 'блокнот ещё отвечает' };
  // чистка интерфейсного мусора: «Thoughts/expand_more/more_horiz», номера сносок отдельной строкой → [n] в тексте
  const text = st.text.split('\n').filter((l) => !/^\s*(Thoughts|Мысли|expand_more|more_horiz|content_copy|thumb_\w+|keep|bookmark\w*)\s*$/.test(l)).join('\n')
    .replace(/\s*\n(\d{1,3})\n/g, ' [$1] ').replace(/\] \./g, '].').replace(/\n{3,}/g, '\n\n').trim();
  return { state: 'done', text };
}

// ---------- Flow (ролик Veo) ----------
async function flowSubmit(page, job, text) {
  await page.goto(`https://labs.google/fx/tools/flow?authuser=${job.authuser}`, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(4000);
  noCaptcha(page);
  if (loggedOut(page)) throw new Error('Flow: нужен вход в аккаунт');
  // «Новый проект»: ярлык зависит от языка → ищем кнопку по тексту/иконке add
  const newProject = () => page.evaluate(() => {
    const b = [...document.querySelectorAll('button,a')].find((e) => /новый проект|new project|nouveau projet/i.test(e.innerText || e.getAttribute('aria-label') || ''));
    if (b) b.click(); return !!b;
  });
  let created = await newProject();
  if (!created) { // 23.12: новая главная flow.google.com — приветствие «Skip», кнопка «Новый проект» только на вкладке «Проекты»
    await page.getByRole('button', { name: /^(Skip|Пропустить)$/ }).first().click({ timeout: 3000 }).catch(() => {});
    await page.waitForTimeout(1500);
    await page.getByText(/^(Проекты|Projects)$/).first().click({ timeout: 8000 }).catch(() => {});
    await page.waitForTimeout(4000);
    created = await newProject();
  }
  if (!created) throw new Error('Flow: нет кнопки «Новый проект» (окно согласия / первый вход?)');
  await page.waitForURL(/\/project\//, { timeout: 30000 });
  await page.waitForTimeout(2500);
  for (let k = 0; k < 6; k++) { // панель агента: подождать, закрыть, выключить «Агент Flow» → обычный композер с «Триггер настроек»
    await page.waitForTimeout(2000);
    if (await page.getByRole('button', { name: 'Триггер настроек' }).count()) break;
    const ag = page.getByRole('button', { name: 'Агент Flow' });
    if (await ag.count() && (await ag.first().getAttribute('aria-pressed')) === 'true') { await ag.first().click(); continue; }
    const cl = page.getByRole('button', { name: 'Закрыть', exact: true }); if (await cl.count()) await cl.first().click();
  }
  const chips = () => page.evaluate(() => document.querySelectorAll('button.empty-chip').length);
  if (job.want === 'image') return flowImageSubmit(page, job, text);
  const tap = (src) => page.evaluate((s) => { const r = new RegExp(s, 'i'); const b = [...document.querySelectorAll('button,[role=menuitem],[role=option],[role=tab],[role=radio]')].filter((e) => e.offsetParent).find((e) => r.test(e.getAttribute('aria-label') || '') || r.test((e.innerText || '').replace(/\s+/g, ' ').trim())); if (b) b.click(); return !!b; }, src);
  if (job.image) { // кадр-вход: первый = последний = вырезка (загрузка → «Добавить в запрос»)
    const base = path.basename(job.image);
    // 10.12: Flow помнит последний режим проекта; после картинок Nano Banana 3 (j083–j087) композер открывается в «Изображении»
    // без слотов «Первый/Последний». Сначала — «Видео» в настройках, потом режим «Кадры», если он есть отдельным пунктом.
    if (!(await chips())) {
      if (await tap('^Триггер настроек$')) {
        await page.waitForTimeout(900);
        await tap('^(videocam )?Видео$|^(videocam )?Video$'); await page.waitForTimeout(900);
        if (!(await chips())) { await tap('^(\\S+ )?Кадры( в видео)?$|^(\\S+ )?Frames( to video)?$'); await page.waitForTimeout(900); }
        await page.keyboard.press('Escape'); await page.waitForTimeout(900);
      }
    }
    for (const slot of ['Первый', 'Последний']) {
      await page.evaluate((n) => {
        const b = [...document.querySelectorAll('button.empty-chip')].find((e) => (e.innerText || '').trim() === n);
        if (!b) throw new Error('нет слота ' + n + '; слоты: ' + [...document.querySelectorAll('button.empty-chip')].map((e) => (e.innerText || '').trim()).join(' | ') + '; кнопки: ' + [...document.querySelectorAll('button')].filter((e) => e.offsetParent).map((e) => (e.getAttribute('aria-label') || (e.innerText || '').replace(/\s+/g, ' ').trim()).slice(0, 40)).join(' | ').slice(0, 900));
        b.click();
      }, slot);
      await page.getByText('Выберите кадр').first().waitFor({ timeout: 15000 });
      if (slot === 'Первый') {
        const [fc] = await Promise.all([page.waitForEvent('filechooser', { timeout: 15000 }), page.getByRole('button', { name: 'Загрузить' }).click({ force: true })]);
        await fc.setFiles(path.resolve(job.image));
        await page.waitForTimeout(3000);
        if (/Права на использование этого изображения/.test(await page.evaluate(() => document.body.innerText))) { // 10.12: как у картинок — согласие без Нарека не принимаем
          await page.getByRole('button', { name: 'Отмена' }).first().click().catch(() => {});
          throw new Error('Flow: окно «Права на использование изображения» (первая загрузка на аккаунте) — согласие без Нарека не принимаем; взять аккаунт, где оно уже принято');
        }
      }
      if (slot === 'Первый') await page.getByText(base).first().waitFor({ timeout: 40000 }); await page.waitForTimeout(1500); // файл загружен и виден в списке
      await page.waitForTimeout(3000);
      { const ab = page.getByRole('button', { name: 'Добавить в запрос' }); await ab.hover({ force: true }); await ab.click({ timeout: 15000 }); }
      await page.getByText('Выберите кадр').first().waitFor({ state: 'hidden', timeout: 15000 }).catch(async (e) => { await page.screenshot({ path: 'report/veo-L/err-pick-' + job.id + '-' + slot + '.png' }); throw e; }); await page.waitForTimeout(1200);
    }
    if (await chips()) { await page.screenshot({ path: 'report/veo-L/err-slots-' + job.id + '.png' }); throw new Error('Flow: кадры не встали в слоты'); }
  }
  // модель: Veo 3.1 - Lite (Fast/Quality устарели 08.12); режим «Кадры», 16:9, 8 с, x1 — по умолчанию
  await page.evaluate(async (model) => {
    const w = (ms) => new Promise((r) => setTimeout(r, ms));
    [...document.querySelectorAll('button')].find((b) => /Триггер настроек/.test(b.getAttribute('aria-label') || '') || /\d+p\s*·/.test(b.innerText)).click(); await w(900);
    [...document.querySelectorAll('button')].find((b) => /семейство моделей/.test(b.getAttribute('aria-label') || '')).click(); await w(900);
    const mi = [...document.querySelectorAll('[role=menuitem]')].find((m) => new RegExp(model).test(m.innerText)); if (!mi) throw new Error('нет модели ' + model); mi.click(); await w(900);
  }, job.model || 'Veo 3.1 - Lite');
  // 10.12: Flow помнит соотношение сторон проекта (после картинок 9:16) — ролик j094 вышел 720×1280, кадр обрезан и дорисован.
  // Видео — всегда явно: по умолчанию 16:9 (--aspect 9:16 — «весь кадр по пикселям»). В панели видео формат — кнопки «crop_16_9 16:9» /
  // «crop_9_16 9:16» (выпадашки «Соотношение сторон» нет, j101); после — проверка по подписи «Триггер настроек» (… crop_16_9 x1).
  {
    const asp = job.aspect || '16:9', key = 'crop_' + asp.replace(':', '_');
    const trig = () => page.evaluate(() => { const b = [...document.querySelectorAll('button')].find((e) => e.offsetParent && /Триггер настроек/.test(e.getAttribute('aria-label') || '')); return b ? (b.innerText || '').replace(/\s+/g, ' ') : ''; });
    if (!(await trig()).includes(key)) {
      const item = () => tap('^' + key + ' ' + asp.replace(':', '\\s*:\\s*') + '$');
      if (!(await item())) { await tap('Триггер настроек'); await page.waitForTimeout(1200); if (!(await item())) throw new Error('Flow (видео): нет кнопки ' + asp + ' в панели'); }
      await page.waitForTimeout(900);
      if (!(await trig()).includes(key)) throw new Error('Flow (видео): соотношение не встало (' + (await trig()).slice(0, 60) + ', нужно ' + asp + ')');
    }
  }
  await page.keyboard.press('Escape'); await page.waitForTimeout(800);
  // 10.12: окно «Что нового» (журнал изменений Flow) делает остальную страницу aria-hidden — поля «не видно». Это не согласие и не настройки: «Начать».
  if (await page.locator('[role=dialog]').filter({ hasText: /Что нового|What's new/i }).count()) {
    await page.locator('[role=dialog] button').filter({ hasText: /^\s*(Начать|Get started)\s*$/ }).first().click().catch(() => {});
    await page.waitForTimeout(1200);
  }
  const box = page.getByRole('textbox', { name: /что вы хотите создать|what do you want to create/i }).first();
  if (!(await box.count())) { // 10.12: на #3/#5/#6 поля нет — что видно вместо него (текстом)
    const seen = await page.evaluate(() => [...document.querySelectorAll('button,[role=textbox],textarea,[contenteditable=true],[role=dialog]')].filter((e) => e.offsetParent).map((e) => e.tagName + ' ' + (e.getAttribute('role') || '') + ' ' + (e.getAttribute('aria-label') || '') + ' :: ' + (e.innerText || e.getAttribute('placeholder') || '').replace(/\s+/g, ' ').trim().slice(0, 80)).join('\n'));
    fs.mkdirSync(path.join(ROOT, 'report/veo-L'), { recursive: true });
    fs.writeFileSync(path.join(ROOT, 'report/veo-L', 'flow-nobox-' + job.id + '.txt'), page.url() + '\n' + seen + '\n\n' + (await page.evaluate(() => document.body.innerText)).slice(0, 3000));
    throw new Error('Flow: нет поля запроса — что видно: report/veo-L/flow-nobox-' + job.id + '.txt');
  }
  await box.click({ force: true }); await box.fill(text); await page.waitForTimeout(1500);
  const sent = await page.evaluate(() => { const b = [...document.querySelectorAll('button')].find((e) => /arrow_forward/.test(e.innerText) && !e.disabled); if (b) b.click(); return !!b; });
  if (!sent) throw new Error('Flow: кнопка отправки неактивна');
  await page.waitForTimeout(5000);
  if (!(await chips())) throw new Error('Flow: композер не очистился — генерация не стартовала');
  job.url = page.url(); // 10.12: адрес проекта — до проверки старта (j096/j102/j106 стартовали, а адрес потерялся)
  // 10.12: плитка в Flow теперь без процентов: «play_circle» + текст запроса над композером. Старт = проценты ИЛИ плитка со своим запросом.
  const started = async () => page.evaluate((head) => { const t = document.body.innerText; return /\d{1,3}\s?%/.test(t) || (t.includes(head) && /play_circle/.test(t)); }, text.slice(0, 60));
  for (let k = 0; k < 6 && !(await started()); k++) await page.waitForTimeout(2500);
  if (!(await started())) {
    const body = await page.evaluate(() => document.body.innerText);
    fs.mkdirSync(path.join(ROOT, 'report/veo-L'), { recursive: true });
    fs.writeFileSync(path.join(ROOT, 'report/veo-L', 'flow-nostart-' + job.id + '.txt'), body); // 10.12: причина (бонусы, ошибка, очередь) — текстом, без скринов
    const why = (body.match(/[^\n]*(бонус|кредит|лимит|ошибк|не удалось|недоступ|попробуйте)[^\n]*/i) || [''])[0].slice(0, 160);
    throw new Error('Flow: нет плитки с процентами — генерация не стартовала' + (why ? ' («' + why + '»)' : '') + '; текст — report/veo-L/flow-nostart-' + job.id + '.txt');
  }
  job.url = page.url(); job.note = 'отправлено';
}
// ---------- Flow: картинка Nano Banana 3 (09.12; 0 бонусов, «true transparency») ----------
// submit flow N запрос --want image [--image файл] [--model «Nano Banana 3»] [--aspect 9:16|16:9|1:1]
const flowSeen = (page) => page.evaluate(() => [...document.querySelectorAll('img')].filter((i) => i.naturalWidth >= 256).map((i) => i.currentSrc || i.src));
const flowButtons = (page) => page.evaluate(() => [...document.querySelectorAll('button')].filter((e) => e.offsetParent).map((e) => (e.getAttribute('aria-label') || (e.innerText || '').replace(/\s+/g, ' ').trim()).slice(0, 40)).filter(Boolean).slice(-25).join(' | '));
async function flowImageSubmit(page, job, text) {
  const clickBtn = async (re, what) => {
    const ok = await page.evaluate((src) => { const r = new RegExp(src, 'i'); const b = [...document.querySelectorAll('button,[role=menuitem],[role=option]')].filter((e) => e.offsetParent).find((e) => r.test(e.getAttribute('aria-label') || '') || r.test((e.innerText || '').replace(/\s+/g, ' ').trim())); if (b) b.click(); return !!b; }, re);
    if (!ok) throw new Error(`Flow (картинка): нет «${what}»; видно: ${await flowButtons(page)}`);
    await page.waitForTimeout(900);
  };
  await clickBtn('^Триггер настроек$', 'Триггер настроек');
  await clickBtn('^image Изображение$|^Изображение$|^image Image$', 'Изображение');
  const panelOpen = () => page.evaluate(() => [...document.querySelectorAll('button')].some((e) => e.offsetParent && /^Выбрать семейство моделей/.test(e.getAttribute('aria-label') || '')));
  const reopen = async () => { if (!(await panelOpen())) await clickBtn('^Триггер настроек$', 'Триггер настроек'); }; // выбор в меню закрывает панель
  if (job.aspect) { await clickBtn('^Соотношение сторон', 'Соотношение сторон'); await clickBtn('^(crop_\\S+\\s+)?' + job.aspect.replace(':', '\\s*:\\s*') + '(\\s|$)', job.aspect); await reopen(); } // пункты вида «9:16 Истории»
  await clickBtn('^Выбрать семейство моделей', 'семейство моделей');
  await clickBtn(job.model || 'Nano Banana 3', job.model || 'Nano Banana 3');
  await reopen();
  if (!/бонусах:\s*0\b/.test(await page.evaluate(() => document.body.innerText))) throw new Error('Flow (картинка): генерация не бесплатная (нет «Стоимость генерации в бонусах: 0») — не тратим');
  await page.keyboard.press('Escape'); await page.waitForTimeout(800);
  if (job.image) {
    const base = path.basename(job.image);
    await clickBtn('^Добавить ингредиенты в окно запроса$', 'Добавить ингредиенты');
    const up = page.locator('button').filter({ hasText: /^\s*(upload\s*)?Загрузить\s*$/ }).first();
    const [fc] = await Promise.all([page.waitForEvent('filechooser', { timeout: 15000 }), up.click({ force: true })]);
    await fc.setFiles(path.resolve(ROOT, job.image));
    await page.waitForTimeout(3000);
    if (/Права на использование этого изображения/.test(await page.evaluate(() => document.body.innerText))) {
      await page.getByRole('button', { name: 'Отмена' }).first().click().catch(() => {});
      throw new Error('Flow: окно «Права на использование изображения» (первая загрузка на аккаунте) — согласие без Нарека не принимаем; взять аккаунт, где загрузки уже были');
    }
    await page.getByText(base).first().waitFor({ timeout: 40000 });
    await page.waitForTimeout(1500);
    await page.getByText(base).first().click({ force: true }); await page.waitForTimeout(1200);
    const ab = page.getByRole('button', { name: 'Добавить в запрос' });
    if (await ab.count()) { await ab.first().hover({ force: true }); await ab.first().click({ timeout: 15000 }); await page.waitForTimeout(1200); }
    await page.keyboard.press('Escape'); await page.waitForTimeout(800);
  }
  job.seen = await flowSeen(page); // картинки, что уже были на странице (вход, прошлые) — результат = новые
  const box = page.getByRole('textbox', { name: /что вы хотите создать|what do you want to create/i }).first();
  await box.click({ force: true }); await box.fill(text); await page.waitForTimeout(1500);
  const go = page.getByRole('button', { name: 'Начать генерацию' }).first(); // JS-клик по «arrow_forward» попадал не в ту кнопку (09.12)
  if (!(await go.count()) || await go.isDisabled()) throw new Error('Flow (картинка): кнопка «Начать генерацию» неактивна');
  await go.click();
  job.url = page.url();
  let started = false;
  for (let k = 0; k < 10 && !started; k++) { // до 25 с: проценты на плитке или новая картинка
    await page.waitForTimeout(2500);
    started = /\d{1,3}\s?%/.test(await page.evaluate(() => document.body.innerText)) || (await flowSeen(page)).length > job.seen.length;
  }
  if (!started) {
    fs.mkdirSync(ASYNC_DIR, { recursive: true }); await page.screenshot({ path: path.join(ASYNC_DIR, 'err-flow-image-' + job.id + '.png') }).catch(() => {});
    throw new Error('Flow (картинка): ни процентов, ни новой картинки — генерация не стартовала; видно: ' + (await flowButtons(page)));
  }
  job.note = 'отправлено';
}
async function flowImageRead(page, job) {
  await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(6000);
  const busy = await page.evaluate(() => /(^|\s)\d{1,3}\s?%/m.test(document.body.innerText));
  const fresh = (await flowSeen(page)).filter((s) => !(job.seen || []).includes(s));
  if (busy && !fresh.length) return { state: 'pending', why: 'картинка рисуется' };
  if (!fresh.length) return LIMIT_RE.test(await body(page)) ? { state: 'limit' } : { state: 'pending', why: 'новой картинки пока нет' };
  const bufs = []; const sizes = [];
  const grab = (u) => page.evaluate(async (u) => { const r = await fetch(u); const bl = await r.blob(); return await new Promise((res) => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(bl); }); }, u);
  for (const src of fresh.slice(0, 8)) {
    // плитка проекта — превью 288 px; полный размер — на странице плитки (клик по ней): самое большое <img>
    let best = src;
    try {
      if (!page.url().startsWith(job.url)) { await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: 45000 }); await page.waitForTimeout(5000); }
      await page.locator(`img[src="${src}"]`).first().click({ timeout: 10000 });
      await page.waitForTimeout(6000);
      const big = await page.evaluate(() => [...document.querySelectorAll('img')].filter((i) => i.naturalWidth >= 256).sort((a, b) => b.naturalWidth - a.naturalWidth).map((i) => [i.currentSrc || i.src, i.naturalWidth, i.naturalHeight])[0]);
      if (big) { best = big[0]; sizes.push(big[1] + '×' + big[2]); }
    } catch (e) { sizes.push('превью (' + String(e.message).split('\n')[0].slice(0, 60) + ')'); }
    const data = await grab(best);
    bufs.push(Buffer.from(data.split(',')[1], 'base64'));
    await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: 45000 }); await page.waitForTimeout(4000);
  }
  const ext = (b) => (b[0] === 0x89 ? 'png' : b[0] === 0x52 ? 'webp' : 'jpg');
  return { state: 'done', buffer: bufs[0], ext: ext(bufs[0]), extra: bufs.slice(1).map((b) => ({ buffer: b, ext: ext(b) })), text: `[Flow ${job.model || 'Nano Banana 3'}: новых картинок ${bufs.length}; размер: ${sizes.join(', ')}]` };
}

async function flowRead(page, job) {
  if (job.want === 'image') return flowImageRead(page, job);
  await page.goto(job.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(5000);
  const st = await page.evaluate(() => ({
    busy: /(^|\s)\d{1,3}\s?%/m.test(document.body.innerText) || !!document.querySelector('[role="progressbar"]'),
    tile: [...document.querySelectorAll('*')].some((e) => e.children.length === 0 && /^play_circle|^play_arrow|^play\b/.test((e.innerText || '').trim())),
    text: document.body.innerText.slice(0, 2000) }));
  if (st.busy) return { state: 'pending', why: 'ролик рендерится' };
  if (!st.tile) return !st.busy && LIMIT_RE.test(st.text) ? { state: 'limit', text: st.text.slice(0, 200) } : { state: 'pending', why: 'видео пока нет' };
  await page.evaluate(() => { const icon = [...document.querySelectorAll('*')].find((e) => e.children.length === 0 && /^play_circle|^play_arrow|^play\b/.test((e.innerText || '').trim())); (icon.closest('[class*=card],[role=button],a,div') || icon).click(); });
  await page.waitForTimeout(7000); // страница редактирования плитки: там <video> с подписанной ссылкой
  const src = await page.evaluate(() => { const v = [...document.querySelectorAll('video')].find((x) => (x.currentSrc || x.src) && x.duration > 1); return v ? (v.currentSrc || v.src) : null; });
  if (!src) return { state: 'pending', why: 'плитка есть, <video> не открылся' };
  const data = await page.evaluate(async (u) => {
    const r = await fetch(u); const bl = await r.blob();
    return await new Promise((res) => { const f = new FileReader(); f.onload = () => res(f.result); f.readAsDataURL(bl); });
  }, src);
  return { state: 'done', buffer: Buffer.from(data.split(',')[1], 'base64'), ext: 'mp4' };
}

const IMPL = {
  gemini: { submit: geminiSubmit, read: geminiRead },
  task: { submit: geminiSubmit, read: geminiRead },
  notebook: { submit: nbSubmit, read: nbRead },
  flow: { submit: flowSubmit, read: flowRead },
};

function argv() {
  const a = process.argv.slice(2); const pos = []; const o = {};
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith('--')) { const k = a[i].slice(2); o[k] = (a[i + 1] && !a[i + 1].startsWith('--')) ? a[++i] : true; } else pos.push(a[i]);
  }
  return { pos, o };
}

function outPath(job, ext, o) {
  if (job.out) { const f = path.isAbsolute(job.out) ? job.out : path.join(ROOT, job.out); return path.extname(f) ? f : f + '.' + ext; } // без расширения — допишем по факту (флот)
  return path.join(ASYNC_DIR, `${job.id}-${job.service}.${ext}`);
}

async function submit(pos, o) {
  const [service, acc, file] = pos;
  if (!SERVICES.includes(service) || !acc || !file) { console.error('submit <gemini|task|flow|notebook> <#N|N|auto> <файл-запроса> [--expect мин] [--want text|image|video] [--out путь] [--notebook id] [--image файл] [--model …] [--tool …]'); process.exit(2); }
  if (o.image) for (const f of String(o.image).split(',')) if (!fs.existsSync(path.resolve(ROOT, f.trim()))) { console.error('нет файла вложения: ' + f); process.exit(2); }
  if (!fs.existsSync(file)) { console.error('нет файла запроса: ' + file); process.exit(2); }
  let text = fs.readFileSync(file, 'utf8').trim();
  const jobs = loadJobs();
  let notebook = o.notebook;
  const m = text.match(/^notebook:\s*(\S+)\s*\n/i); // первая строка файла «notebook: <id|ссылка>» (в запрос не попадает)
  if (m) { notebook ||= m[1]; text = text.slice(m[0].length).trim(); }
  if (service === 'notebook') {
    if (!notebook) { console.error('notebook: нужен --notebook <id|ссылка> или строка «notebook: …» первой в файле'); process.exit(2); }
    notebook = String(notebook).replace(/^.*\/notebook\//, '').replace(/[?#].*$/, '');
    if (acc === 'auto') { console.error('notebook: аккаунт укажи явно — блокнот принадлежит одному аккаунту'); process.exit(2); }
  }
  let p;
  if (acc === 'auto') p = pickAuto(service, jobs);
  else p = pool().find((x) => x.num === num(acc));
  if (!p) { console.error('нет подходящего аккаунта'); process.exit(1); }
  if (p.role === 'never') { console.error('аккаунт ' + p.num + ' — never, не выдаётся'); process.exit(2); }
  const want = o.want || (service === 'flow' ? 'video' : 'text');
  const expect = Number(o.expect) || (want === 'image' && (service === 'gemini' || service === 'flow') ? 3 : EXPECT[service]);
  jobs.seq += 1;
  const id = 'j' + String(jobs.seq).padStart(3, '0');
  const job = { id, service, account: p.num, authuser: p.authuser, want, request: rel(path.resolve(file)), expectMin: expect, submittedAt: iso(now()), readyAt: iso(now() + expect * 60e3), status: 'submitting', attempts: 0, out: o.out ? String(o.out) : null, notebook: notebook || null, image: o.image ? String(o.image) : null, model: o.model || null, tool: o.tool ? String(o.tool) : null, aspect: o.aspect ? String(o.aspect) : null, tag: o.tag ? String(o.tag) : null, url: null, note: '' };
  try {
    await withBrowser((page) => IMPL[service].submit(page, job, text));
    job.status = 'waiting';
  } catch (e) {
    job.status = 'failed'; job.note = 'submit: ' + String(e.message).split('\n').slice(0, 4).join(' | ').slice(0, 400); job.finishedAt = iso(now());
    if (LIMIT_RE.test(e.message)) { job.status = 'limit'; markLimit(p.num, id); }
  }
  jobs.jobs.push(job); saveJobs(jobs);
  console.log(`${id} ${service} ${p.num} ${mask(p.address)} → ${job.status}${job.status === 'waiting' ? ', готово примерно ' + job.readyAt.slice(11, 16) + 'Z' : ' (' + job.note + ')'}`);
  if (job.status !== 'waiting') process.exit(1);
}

async function collect(o) {
  const jobs = loadJobs();
  const due = jobs.jobs.filter((j) => j.status === 'waiting' && (o.all || Date.parse(j.readyAt) <= now()));
  if (!due.length) { console.log('collect: нечего собирать (' + jobs.jobs.filter((j) => j.status === 'waiting').length + ' ждут своего времени)'); return; }
  fs.mkdirSync(ASYNC_DIR, { recursive: true });
  const browser = await connectCDP(chromium, CDP);
  const ctx = bgCtx(browser);
  try {
    for (const job of due) {
      const page = await ctx.newPage();
      job.attempts += 1;
      try {
        const r = await IMPL[job.service].read(page, job);
        if (r.state === 'done') {
          const ext = r.ext || 'txt';
          const f = outPath(job, ext, o);
          fs.mkdirSync(path.dirname(f), { recursive: true });
          fs.writeFileSync(f, r.buffer || r.text + '\n');
          (r.extra || []).forEach((x, i) => { const fx = f.replace(/\.[^.]+$/, '') + '_' + (i + 2) + '.' + x.ext; fs.writeFileSync(fx, x.buffer); });
          if (r.buffer && r.text) fs.writeFileSync(f.replace(/\.[^.]+$/, '.txt'), r.text + '\n');
          job.status = 'done'; job.result = rel(f); job.finishedAt = iso(now()); job.note = '';
        } else if (r.state === 'limit') {
          job.status = 'limit'; job.finishedAt = iso(now()); job.note = 'лимит на ' + job.account + ': ' + (r.text || '').slice(0, 100).replace(/\s+/g, ' ');
          markLimit(job.account, job.id);
        } else {
          const give = Math.max(job.expectMin * GIVE_UP_X, job.expectMin + 10) * 60e3;
          if (now() - Date.parse(job.submittedAt) > give) { job.status = 'failed'; job.finishedAt = iso(now()); job.note = 'не дождались за ' + Math.round(give / 60e3) + ' мин: ' + r.why; } else {
            job.readyAt = iso(now() + RECHECK_MIN[job.service] * 60e3); job.note = r.why;
          }
        }
      } catch (e) {
        const msg = String(e.message).split('\n')[0].slice(0, 160);
        if (job.attempts >= 4) { job.status = 'failed'; job.finishedAt = iso(now()); job.note = 'collect: ' + msg; } else { job.readyAt = iso(now() + 2 * 60e3); job.note = 'сбой чтения (' + job.attempts + '): ' + msg; }
      } finally { await page.close().catch(() => {}); }
      saveJobs(jobs); // после каждого — не терять собранное при обрыве
      console.log(`${job.id} ${job.service} ${job.account}: ${job.status}${job.result ? ' → ' + job.result : ''}${job.status === 'waiting' ? ' (перенесено на ' + job.readyAt.slice(11, 16) + 'Z: ' + job.note + ')' : job.note ? ' (' + job.note + ')' : ''}`);
    }
  } finally { await bgFinish(browser); }
}

function status() {
  const js = loadJobs().jobs;
  const by = (s) => js.filter((j) => j.status === s);
  console.log(`ждут: ${by('waiting').length} | готово: ${by('done').length} | лимит: ${by('limit').length} | упало: ${by('failed').length}`);
  for (const j of js.filter((x) => x.status !== 'done' || !x.reported).slice(-20)) {
    console.log(`  ${j.id} ${j.service} ${j.account} ${j.status}${j.status === 'waiting' ? ' готово ~' + j.readyAt.slice(11, 16) + 'Z' : ''}${j.result ? ' → ' + j.result : ''}${j.note && j.status !== 'done' ? ' | ' + j.note : ''}`);
  }
}

const [cmd, ...restArgs] = process.argv.slice(2);
const { pos, o } = argv();
if (cmd === 'submit') await submit(pos.slice(1), o);
else if (cmd === 'collect') await collect(o);
else if (cmd === 'status') status();
else { console.error('submit <gemini|task|flow|notebook> <#N|N|auto> <файл-запроса> [--expect мин] [--want text|image|video] [--out путь] [--notebook id] | collect [--all] | status'); process.exit(2); }
