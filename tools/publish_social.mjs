#!/usr/bin/env node
// Выкладка готового ролика в соцсети музея через рабочий Chrome «G» (CDP 127.0.0.1:9222). Памятка — docs/BROWSER-C.md.
//
//   node tools/publish_social.mjs --video content/out/g-r14.mp4 --cover content/out/g-r14-cover.jpg \
//        --caption content/out/g-r14-caption.txt --at "2026-12-06 20:00" --platforms tiktok,youtube --go
//   node tools/publish_social.mjs ... --platforms meta --dry-run          # до последней кнопки, ничего не нажимает
//   node tools/publish_social.mjs ... --platforms meta --go --now         # Meta (Instagram Reels + Facebook) сразу
//
// Площадки: tiktok (TikTok Studio), youtube (YouTube Studio, Shorts), meta (Meta Business Suite → Reels: IG + FB «Չկա Museum»).
// --at — время Asia/Yerevan; TikTok и YouTube только по расписанию (--now для них запрещён).
// --title — заголовок YouTube (по умолчанию первое предложение подписи + #shorts).
// Перед каждой площадкой — проверка «такого ролика ещё нет» по началу первой строки подписи; есть — площадка пропускается.
// Скрин только в конце площадки: report/publish/<сегодня>/<площадка>-final.png (ошибка — <площадка>-error.png).
// --dry-run на YouTube останавливается ДО выбора файла: Studio сохраняет черновик сразу после загрузки (не плодим дубли).
// Пароли, входы, настройки аккаунтов — не трогаем; разлогинило — стоп с ошибкой.
// Закреплённый комментарий со ссылкой на сайт (разрешение Нарека 08.12, шаблон один — tools/pin_comment.mjs): шаг --pin-comment включён по умолчанию
//   (--no-pin-comment выключает; --slug <здание> — страница chka.am/<slug>, иначе chka.am). После --go ролик записывается в report/pin-comment/pending.md;
//   когда ролик вышел: node tools/publish_social.mjs pin-pending [--dry-run]; по всем вышедшим: pin-backfill (подробности в шапке pin_comment.mjs).
// Код выхода: 0 — всё сделано; 1 — хоть одна площадка упала; 2 — ошибка аргументов/подключения; 3 — дубль (площадка пропущена).

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs';
import { whenFromLines } from './tiktok_list.mjs'; // время строки ролика в списке TikTok Studio (тест — test_stats_hook.mjs)

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
function loadPlaywright() {
  for (const base of ['content/remotion', '_private/mcp-browser']) {
    try { return createRequire(path.join(ROOT, base, 'package.json'))('playwright-core'); } catch {}
  }
  die('нет playwright-core ни в content/remotion/node_modules, ни в _private/mcp-browser/node_modules');
}

if (['pin-pending', 'pin-backfill'].includes(process.argv[2])) { await (await import('./pin_comment.mjs')).main(process.argv.slice(2)); process.exit(0); }
function die(msg, code = 2) { console.error('ОШИБКА: ' + msg); process.exit(code); }
function log(...a) { console.log(new Date().toTimeString().slice(0, 8), ...a); }

// ---------- аргументы ----------
const argv = process.argv.slice(2);
const opt = { platforms: 'tiktok,youtube,meta' };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (['--dry-run', '--go', '--now', '--keep-open', '--no-pin-comment'].includes(a)) opt[a.slice(2)] = true;
  else if (a.startsWith('--')) opt[a.slice(2)] = argv[++i];
  else die('непонятный аргумент ' + a);
}
if (!!opt['dry-run'] === !!opt.go) die('нужен ровно один из ключей --dry-run или --go');
for (const k of ['video', 'cover', 'caption']) {
  if (!opt[k]) die(`нет --${k}`);
  opt[k] = path.resolve(ROOT, opt[k]);
  if (!fs.existsSync(opt[k])) die(`нет файла ${opt[k]}`);
}
if (/sheet|check|tiktok|zoom|still/i.test(path.basename(opt.cover))) die('это лист проверки, не обложка: ' + opt.cover);
const PLATFORMS = opt.platforms.split(',').map(s => s.trim()).filter(Boolean);
for (const p of PLATFORMS) if (!['tiktok', 'youtube', 'meta'].includes(p)) die('неизвестная площадка ' + p);
if (opt.now && PLATFORMS.some(p => p !== 'meta')) die('--now только для meta; TikTok и YouTube — по расписанию');

let AT = null; // {y,mo,d,h,mi}
if (opt.at) {
  const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})$/.exec(opt.at);
  if (!m) die('--at в виде "ГГГГ-ММ-ДД ЧЧ:ММ"');
  AT = { y: +m[1], mo: +m[2], d: +m[3], h: +m[4], mi: +m[5] };
  if (AT.mi % 5) die('минуты --at кратны 5 (так умеет TikTok)');
  const atUtc = Date.UTC(AT.y, AT.mo - 1, AT.d, AT.h - 4, AT.mi); // Asia/Yerevan = UTC+4 круглый год
  const ahead = (atUtc - Date.now()) / 60000;
  if (ahead < 20) die(`--at ${opt.at} слишком близко или в прошлом (${Math.round(ahead)} мин; площадкам нужно ≥ 20)`);
  if (ahead > 9 * 24 * 60) die('--at дальше 9 дней — TikTok так не планирует');
} else if (!opt.now || PLATFORMS.some(p => p !== 'meta')) die('нужен --at "ГГГГ-ММ-ДД ЧЧ:ММ" (Asia/Yerevan)');
if (-new Date().getTimezoneOffset() !== 240) die('часы Мака не в Asia/Yerevan (UTC+4) — площадки берут местное время браузера');

const CAPTION = fs.readFileSync(opt.caption, 'utf8').replace(/\r/g, '').replace(/\s+$/, '');
const FIRST = CAPTION.split('\n')[0].trim();
const KEY = FIRST.slice(0, 30);                       // по нему ищем дубль
const firstSentence = (FIRST.match(/^.*?[։:.?!՞]\s/) || [FIRST])[0].trim();
const TITLE = (opt.title || `${firstSentence} #shorts`).slice(0, 100);
const today = new Date().toLocaleDateString('sv-SE');  // ГГГГ-ММ-ДД
const OUT = path.join(ROOT, 'report/publish', today);
fs.mkdirSync(OUT, { recursive: true });
const MODE = opt.go ? 'GO' : 'DRY-RUN';

// ---------- помощники ----------
const norm = s => (s || '').replace(/\s+/g, ' ').trim();
async function need(loc, what, timeout = 20000) {
  try { await loc.first().waitFor({ state: 'visible', timeout }); return loc.first(); }
  catch { throw new Error(`не нашёл кнопку «${what}»`); }
}
async function click(loc, what, timeout) { const el = await need(loc, what, timeout); await el.click(); return el; }
async function bodyText(page) { return page.evaluate(() => document.body.innerText); }
async function waitText(page, re, what, timeout = 600000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (re.test(await bodyText(page))) return;
    await page.waitForTimeout(1500);
  }
  throw new Error(`не дождался «${what}» за ${Math.round(timeout / 1000)} с`);
}
async function loggedOutCheck(page, re) {
  const u = page.url();
  if (re.test(u)) throw new Error(`похоже, вход потерян (${u}) — пароли не вводим, нужен Нарек`);
}
// Многострочный текст в contenteditable: стереть, вставить построчно (вставка, не посимвольный ввод — без всплывающих подсказок)
async function putText(page, box, text) {
  await box.click();
  await page.keyboard.press('ControlOrMeta+A');
  await page.keyboard.press('Backspace');
  const lines = text.split('\n');
  for (let i = 0; i < lines.length; i++) {
    if (lines[i]) await page.keyboard.insertText(lines[i]);
    if (i < lines.length - 1) await page.keyboard.press('Shift+Enter');
  }
  await page.waitForTimeout(500);
  const got = norm(await box.innerText());
  if (!got.startsWith(norm(text).slice(0, 40))) throw new Error(`текст не встал: «${got.slice(0, 60)}…»`);
  if (/^g-r\d/.test(got)) throw new Error('в поле осталось имя файла g-r…');
  return got;
}
const RU_MONTHS_GEN = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
const RU_MONTHS_SHORT = ['янв', 'февр', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сент', 'окт', 'нояб', 'дек'];
const EN_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const hhmm = () => `${String(AT.h).padStart(2, '0')}:${String(AT.mi).padStart(2, '0')}`;

// ---------- TikTok ----------
async function tiktok(page) {
  // Список подгружается не сразу (запланированные — сверху, через несколько секунд): ждём строки с длительностью
  if (await listHas(page, 'https://www.tiktok.com/tiktokstudio/content', /\d\d:\d\d\n/, /\/login/)) return 'DUP';

  await page.goto('https://www.tiktok.com/tiktokstudio/upload', { waitUntil: 'domcontentloaded' });
  await loggedOutCheck(page, /\/login/);
  const input = page.locator('input[type=file][accept*="video"]');
  await input.first().waitFor({ state: 'attached', timeout: 30000 }).catch(() => { throw new Error('не нашёл кнопку «Выбрать видео»'); });
  // Старая незаконченная загрузка («Продолжить редактирование?») — сбросить; это не опубликованный пост
  const reset = page.getByRole('button', { name: /^(Сброс|Discard)$/ });
  if (await reset.first().isVisible().catch(() => false)) {
    log('tiktok: сбрасываю старую незаконченную загрузку');
    await reset.first().click();
    const dlg = page.getByRole('dialog').filter({ hasText: /Удалить эту публикацию|Discard this post/ });
    if (await dlg.first().isVisible({ timeout: 3000 }).catch(() => false)) await dlg.getByRole('button', { name: /^(Удалить|Discard)$/ }).click();
    await page.waitForTimeout(1500);
  }
  await input.first().setInputFiles(opt.video);
  log('tiktok: видео выбрано, жду загрузку');
  await waitText(page, /Загружено|Uploaded/, 'Загружено', 300000);

  // Подпись
  const box = await need(page.locator('div[contenteditable=true]'), 'Описание');
  await putText(page, box, CAPTION);
  log('tiktok: подпись вставлена');

  // Обложка — файл, до расписания
  await click(page.getByText(/^(Изменить обложку|Edit cover)$/), 'Изменить обложку');
  const img = page.locator('input[type=file][accept*="image"]');
  await img.first().waitFor({ state: 'attached', timeout: 15000 }).catch(() => { throw new Error('не нашёл кнопку «Загрузить обложку»'); });
  await img.first().setInputFiles(opt.cover);
  await page.waitForTimeout(4000);
  const save = page.getByRole('button', { name: /^(Сохранить|Save|Confirm|Подтвердить)$/ });
  await click(save, 'Сохранить (обложка)');
  await page.getByText(/^(Изменить обложку|Edit cover)$/).first().waitFor({ state: 'visible', timeout: 30000 });
  await page.waitForTimeout(1500);
  log('tiktok: обложка из файла сохранена');

  // Расписание
  // сам <input type=radio> перекрыт рисунком — жмём его обёртку с надписью
  await click(page.getByRole('radio', { name: /^(Запланировать|Schedule)$/ }).locator('xpath=..'), 'Запланировать (радио)');
  if (!(await page.getByRole('radio', { name: /^(Запланировать|Schedule)$/ }).first().isChecked())) throw new Error('не включилось «Запланировать»');
  await page.waitForTimeout(800);
  const tz = await page.evaluate(() => [...document.querySelectorAll('input')].map(i => i.value).join(' | ') + ' ' + document.body.innerText);
  if (!/GMT\+0?4\b/.test(tz)) throw new Error('часовой пояс TikTok не GMT+4');
  await click(page.getByRole('combobox', { name: 'Select date' }), 'Select date');
  const dayRe = new RegExp(`(\\b${AT.d} ${RU_MONTHS_GEN[AT.mo - 1]} ${AT.y}|${EN_MONTHS[AT.mo - 1]} ${AT.d}\\b.*${AT.y})`);
  for (let k = 0; k < 2; k++) {
    if (await page.getByRole('button', { name: dayRe }).first().isVisible().catch(() => false)) break;
    await click(page.getByRole('button', { name: 'Next month' }), 'Next month');
  }
  await click(page.getByRole('button', { name: dayRe }), `день ${AT.d}`);
  await page.waitForTimeout(500);
  await click(page.getByRole('combobox', { name: 'Select time' }), 'Select time');
  await click(page.getByRole('option', { name: `Hours ${String(AT.h).padStart(2, '0')}` }), `час ${AT.h}`);
  await click(page.getByRole('option', { name: `Minutes ${String(AT.mi).padStart(2, '0')}` }), `минуты ${AT.mi}`);
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
  const dateTxt = norm(await page.getByRole('combobox', { name: 'Select date' }).innerText());
  const timeTxt = norm(await page.getByRole('combobox', { name: 'Select time' }).innerText());
  log(`tiktok: дата «${dateTxt}», время «${timeTxt}»`);
  if (timeTxt !== hhmm()) throw new Error(`время не встало: ${timeTxt}`);
  if (!new RegExp(`\\b${AT.d}\\b`).test(dateTxt) || !dateTxt.includes(String(AT.y))) throw new Error(`дата не встала: ${dateTxt}`);

  const last = page.getByRole('button', { name: /^(Запланировать|Schedule)$/ });
  await need(last, 'Запланировать (кнопка)');
  if (!opt.go) { await page.screenshot({ path: path.join(OUT, 'tiktok-final.png') }); return `DRY-RUN: дошёл до «Запланировать» (${dateTxt} ${timeTxt})`; }
  await waitEnabled(last.first(), 'Запланировать (кнопка)');
  await last.first().click();
  // возможное подтверждение («проверка ещё идёт» и т.п.)
  await page.waitForTimeout(3000);
  const conf = page.getByRole('dialog').getByRole('button', { name: /^(Запланировать|Schedule|Продолжить|Continue|Опубликовать|Post now)$/ });
  if (await conf.first().isVisible().catch(() => false)) {
    log('tiktok: подтверждение: ' + norm(await page.getByRole('dialog').first().innerText()).slice(0, 160));
    await conf.first().click();
  }
  await page.waitForURL(/tiktokstudio\/content/, { timeout: 120000 }).catch(() => { throw new Error('после «Запланировать» не открылся список контента'); });
  let ok = false;
  for (let k = 0; k < 4 && !ok; k++) {           // новый ролик появляется в списке с задержкой
    ok = await listHas(page, null, /\d\d:\d\d\n/, /\/login/, 30000);
    if (!ok) await page.reload({ waitUntil: 'domcontentloaded' });
  }
  if (!ok) { await page.screenshot({ path: path.join(OUT, 'tiktok-final.png') }); throw new Error('в списке контента нет нового ролика (проверить руками, не перезапускать — будет дубль)'); }
  // Строка нового ролика в списке дорисовывается с задержкой: сначала подпись, время — позже. Ждём, пока в строке ПОЯВИТСЯ время, и только потом
  // сверяем (раньше читали сразу и ловили ложную «в списке время не …»; границы строки — до длительности следующего ролика, чтобы не взять время соседа).
  let when = '';
  for (let k = 0; k < 30 && !when; k++) {
    when = await tiktokRowWhen(page);
    if (!when) await page.waitForTimeout(1500);
  }
  await page.screenshot({ path: path.join(OUT, 'tiktok-final.png') });
  if (!when) throw new Error('в списке у нового ролика не появилось время за 45 с (проверить руками, не перезапускать — будет дубль)');
  if (!when.includes(hhmm())) throw new Error(`в списке время не ${hhmm()}: «${when}» — проверить руками`);
  return `запланирован: ${when}`;
}
async function tiktokRowWhen(page) {
  return whenFromLines((await bodyText(page)).split('\n').map(norm).filter(Boolean), KEY);
}
// Есть ли ролик (KEY) в списке площадки; url=null — текущая страница. Ждёт, пока список подгрузится (readyRe) и устоится.
async function listHas(page, url, readyRe, loginRe, timeout = 45000) {
  if (url) await page.goto(url, { waitUntil: 'domcontentloaded' });
  if (loginRe) await loggedOutCheck(page, loginRe);
  const t0 = Date.now();
  let ready = 0;
  while (Date.now() - t0 < timeout) {
    const t = await bodyText(page);
    if (t.includes(KEY)) return true;
    if (readyRe.test(t) && ++ready >= 4) return false; // список есть ~6 с, нашего нет
    await page.waitForTimeout(1500);
  }
  if (!url) return false;
  throw new Error('список контента не загрузился — дубль проверить нельзя');
}
async function waitEnabled(loc, what, timeout = 600000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const dis = await loc.evaluate(e => e.disabled || e.getAttribute('aria-disabled') === 'true' || e.getAttribute('data-disabled') === 'true');
    if (!dis) return;
    await new Promise(r => setTimeout(r, 2000));
  }
  throw new Error(`кнопка «${what}» так и не стала активной`);
}

// ---------- YouTube ----------
async function youtube(page) {
  await page.goto('https://studio.youtube.com/', { waitUntil: 'domcontentloaded' });
  await page.waitForURL(/studio\.youtube\.com\/channel\/UC/, { timeout: 60000 }).catch(() => {});
  await loggedOutCheck(page, /accounts\.google\.com/);
  const ch = (page.url().match(/channel\/(UC[\w-]+)/) || [])[1];
  if (!ch) throw new Error('не открылся канал в YouTube Studio');
  for (const tab of ['short', 'upload']) {
    if (await listHas(page, `https://studio.youtube.com/channel/${ch}/videos/${tab}`, /Дата|Date|ничего нет|Nothing/, /accounts\.google\.com/)) return 'DUP';
  }
  await click(page.getByRole('button', { name: /^(Создать|Create)$/ }), 'Создать');
  await click(page.getByRole('menuitem', { name: /Добавить видео|Загрузить видео|Upload videos/ }), 'Загрузить видео');
  const input = page.locator('input[type=file]');
  await input.first().waitFor({ state: 'attached', timeout: 20000 }).catch(() => { throw new Error('не нашёл кнопку «Выбрать файлы»'); });
  if (!opt.go) return 'DRY-RUN: дошёл до выбора файла (дальше Studio сразу сохраняет черновик — не грузим)';
  await input.first().setInputFiles(opt.video);
  log('youtube: видео выбрано');

  const title = await need(page.locator('#title-textarea #textbox'), 'Название', 60000);
  await putText(page, title, TITLE);
  const desc = await need(page.locator('#description-textarea #textbox'), 'Описание');
  await putText(page, desc, CAPTION);
  log('youtube: название и описание вставлены');
  // Свой значок требует подтверждения телефона (настройка аккаунта) — не трогаем; обложка = первый кадр ролика
  await click(page.getByRole('radio', { name: /не для детей|not made for kids/i }), 'Нет, это видео не для детей');
  for (let i = 0; i < 3; i++) { await click(page.getByRole('button', { name: /^(Далее|Next)$/ }), 'Далее'); await page.waitForTimeout(1500); }

  await click(page.getByText(/^(Запланировать публикацию|Schedule)$/), 'Запланировать публикацию');
  await page.waitForTimeout(1000);
  // дата: сегодня по умолчанию; иначе вводим в поле календаря
  const dateBtn = await need(page.locator('#datepicker-trigger'), 'дата');
  const dateNow = norm(await dateBtn.innerText());
  const wantDateRu = `${AT.d} ${RU_MONTHS_SHORT[AT.mo - 1]}`;
  if (!dateNow.includes(wantDateRu) && !dateNow.includes(`${EN_MONTHS[AT.mo - 1].slice(0, 3)} ${AT.d}`)) {
    await dateBtn.click();
    const di = await need(page.locator('ytcp-date-picker input'), 'поле даты');
    await di.fill(/[а-я]/i.test(dateNow) ? `${AT.d} ${RU_MONTHS_SHORT[AT.mo - 1]}. ${AT.y} г.` : `${EN_MONTHS[AT.mo - 1].slice(0, 3)} ${AT.d}, ${AT.y}`);
    await di.press('Enter');
    await page.waitForTimeout(800);
  }
  const ti = await need(page.locator('#time-of-day-container input'), 'время');
  await ti.click();
  await ti.fill(hhmm());
  await ti.press('Enter');
  await page.waitForTimeout(800);
  const dateTxt = norm(await page.locator('#datepicker-trigger').innerText());
  const timeTxt = await ti.inputValue();
  log(`youtube: дата «${dateTxt}», время «${timeTxt}»`);
  if (timeTxt.trim() !== hhmm()) throw new Error(`время не встало: ${timeTxt}`);
  if (!dateTxt.includes(wantDateRu) && !dateTxt.includes(`${EN_MONTHS[AT.mo - 1].slice(0, 3)} ${AT.d}`)) throw new Error(`дата не встала: ${dateTxt}`);
  if (/GMT|UTC/.test(await bodyText(page)) && !/GMT\+0?4|UTC\+0?4|Ереван|Yerevan/.test(await bodyText(page))) throw new Error('часовой пояс YouTube не +4');

  // Дождаться конца загрузки: закрыть вкладку раньше — загрузка оборвётся
  await waitText(page, /Проверка завершена|Checks complete|Загрузка завершена|Upload complete|Обработка в (SD|HD)|Processing/, 'загрузка завершена', 600000);
  const done = page.locator('#done-button');
  await need(done, 'Запланировать');
  await waitEnabled(done.first(), 'Запланировать');
  await done.first().click();
  await waitText(page, /запланировано|scheduled|Опубликовано|published/i, 'видео запланировано', 120000);
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(OUT, 'youtube-final.png') });
  const link = await page.locator('a[href*="youtu"]').evaluateAll(as => as.map(a => a.href).find(h => /shorts\/|youtu\.be\//.test(h))).catch(() => null);
  return `запланирован ${opt.at}${link ? ' · ' + link : ''} · обложка = первый кадр (свой значок просит телефон)`;
}

// ---------- Meta (Instagram Reels + Facebook) ----------
async function chooseFile(page, btn, what, file) {
  const el = await need(btn, what);
  const [fc] = await Promise.all([
    page.waitForEvent('filechooser', { timeout: 15000 }).catch(() => { throw new Error(`«${what}» не открыла выбор файла`); }),
    el.click(),
  ]);
  await fc.setFiles(file, { timeout: 300000 }); // видео ~26 МБ по CDP дольше 30 с
}
async function metaCover(page) {
  await click(page.getByRole('button', { name: /^(Загрузить изображение|Upload image)$/ }), 'Загрузить изображение');
  await chooseFile(page, page.getByRole('link', { name: /^(Загрузить изображение|Upload image)$/ }), 'Загрузить изображение (ссылка)', opt.cover);
  await page.waitForTimeout(4000);
  // после загрузки ссылка «Загрузить изображение» меняется на «Изменить изображение» и появляется превью
  const ok = await page.getByRole('link', { name: /^(Изменить изображение|Change image)$/ }).first().isVisible({ timeout: 15000 }).catch(() => false);
  if (!ok) throw new Error('обложка Meta не встала (нет «Изменить изображение» в «Миниатюра»)');
}
async function meta(page) {
  // Планирование в Business Suite не записано (Instagram по правилу музея выходит «сейчас» по будильнику g-pending)
  if (!opt.now) throw new Error('meta только с --now (расписание Meta в скрипте не записано)');
  for (const u of ['https://business.facebook.com/latest/posts/published_posts', 'https://business.facebook.com/latest/posts/scheduled_posts']) {
    if (await listHas(page, u, /\d:\d\d\n|Нет запланированных|No scheduled|Нет публикаций|No posts/, /\/login|loginpage/)) return 'DUP';
  }
  await page.goto('https://business.facebook.com/latest/reels_composer', { waitUntil: 'domcontentloaded' });
  await loggedOutCheck(page, /\/login|loginpage/);
  await need(page.getByText(/Где опубликовать|Post to|Share to/), 'Где опубликовать', 40000);
  await page.waitForTimeout(1500);
  if (!/Չկա Museum (и|and) chka_am/.test(await bodyText(page))) throw new Error('в «Где опубликовать» не «Չկա Museum и chka_am» — выбор аккаунтов не меняем, стоп');
  // input[type=file] появляется только по нажатию — ловим окно выбора файла
  await chooseFile(page, page.getByRole('button', { name: /^(Добавить видео|Add video)$/ }), 'Добавить видео', opt.video);
  log('meta: видео выбрано');
  const box = await need(page.locator('div[contenteditable=true][role=textbox]'), 'Текст', 60000);
  await putText(page, box, CAPTION);
  log('meta: текст вставлен');
  // Обложка — блок «Миниатюра» на шаге «Создание»
  await metaCover(page);
  log('meta: обложка из файла');
  // «Далее» есть и у стрелки ленты миниатюр — нужна последняя, внизу формы
  const next = page.getByRole('button', { name: /^(Далее|Next)$/ }).last();
  for (const step of ['Редактировать', 'Поделиться']) {
    await need(next, 'Далее');
    await waitEnabled(next, 'Далее', 300000);
    await next.click();
    await page.waitForTimeout(3000);
    log('meta: шаг ' + step);
  }
  // Шаг «Поделиться»
  const last = page.getByRole('button', { name: opt.now ? /^(Поделиться|Share)$/ : /^(Запланировать|Schedule)$/ });
  await need(last, opt.now ? 'Поделиться' : 'Запланировать');
  if (!opt.go) { await page.screenshot({ path: path.join(OUT, 'meta-final.png') }); return `DRY-RUN: дошёл до «${opt.now ? 'Поделиться' : 'Запланировать'}», не нажал`; }
  // first() — это переключатель «Поделиться/Запланировать» вверху формы (уже выбран, ничего не публикует); кнопка внизу — последняя
  await waitEnabled(last.last(), 'Поделиться', 600000);
  await last.last().click();
  await page.waitForTimeout(15000);
  await page.screenshot({ path: path.join(OUT, 'meta-final.png') });
  return opt.now ? 'опубликован сейчас' : `запланирован ${opt.at}`;
}

// ---------- запуск ----------
const RUN = { tiktok, youtube, meta };
const { chromium } = loadPlaywright();
let browser;
(await import('child_process')).spawnSync('bash', [path.join(path.dirname(new URL(import.meta.url).pathname), 'chrome_guard.sh')], { stdio: 'inherit' }); // сторож 9222 (08.12)
try { browser = await connectCDP(chromium); }
catch (e) { die(e.message + ' (touch ~/chka-helper/inbox/agent-chrome и повторить)'); }
const ctx = bgCtx(browser);
log(`${MODE} · ${PLATFORMS.join(', ')} · ${opt.now ? 'сейчас' : opt.at + ' Asia/Yerevan'} · ключ дубля «${KEY}»`);
let code = 0;
const results = [];
for (const p of PLATFORMS) {
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1280, height: 900 }).catch(() => {});
  let keep = false;
  try {
    const r = await RUN[p](page);
    if (r === 'DUP') { results.push(`${p}: ПРОПУСК — ролик «${KEY}…» уже есть на площадке`); if (code === 0) code = 3; }
    else results.push(`${p}: ${r}`);
  } catch (e) {
    code = 1;
    await page.screenshot({ path: path.join(OUT, `${p}-error.png`) }).catch(() => {});
    results.push(`${p}: ОШИБКА — ${e.message.split('\n')[0]} (скрин ${path.relative(ROOT, path.join(OUT, p + '-error.png'))})`);
    keep = opt.go; // при --go вкладку оставить — довести руками и не потерять загрузку
  }
  if (!keep && !opt['keep-open']) await page.close({ runBeforeUnload: false }).catch(() => {});
}
if (opt.go && !opt['no-pin-comment']) { // шаг --pin-comment: комментарий ставит pin-pending, когда ролик вышел
  const { queuePending } = await import('./pin_comment.mjs');
  const when = opt.now ? new Date().toLocaleString('sv-SE').slice(0, 16) : opt.at;
  for (const p of PLATFORMS) if (!results.find(r => r.startsWith(p + ': ОШИБКА') || r.startsWith(p + ': ПРОПУСК'))) queuePending(p, KEY, opt.slug || '-', when);
}
console.log('\nИТОГ ' + MODE);
for (const r of results) console.log('- ' + r);
console.log('скрины: ' + path.relative(ROOT, OUT));
if (!opt.go || !results.some(r => r.includes('ОШИБКА'))) await bgFinish(browser); // при --go с ошибкой вкладку оставляем — довести руками
process.exit(code);
