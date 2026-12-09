#!/usr/bin/env node
// Тренды звуков TikTok для Армении — без ИИ, только чтение публичной страницы TikTok Creative Center
// (ads.tiktok.com/business/creativecenter/inspiration/popular/music) в рабочем Chrome «G» (CDP 127.0.0.1:9222).
//   node tools/trend_sounds.mjs                 # → _private/trends/sounds-ГГГГ-ММ-ДД.md (раз в день; есть файл — пропуск, --force перезаписать)
//   node tools/trend_sounds.mjs --period 7      # окно трендов: 7 | 30 | 120 дней (по умолчанию 7)
//   node tools/trend_sounds.mjs --shot          # скрин страницы → report/trends/<дата>.png
// Ничего не нажимаем кроме смены фильтров страницы (регион, период); не логинимся, не лайкаем, не сохраняем.
// Пометка «подходит»: по названию/исполнителю — эвристика; последнее слово за человеком (слушать звук).
// Код выхода: 0 — файл записан; 2 — нет Chrome / страница не отдала список; 3 — файл за сегодня уже есть.

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
function die(msg, code = 2) { console.error('ОШИБКА: ' + msg); process.exit(code); }
function loadPlaywright() {
  for (const base of ['content/remotion', '_private/mcp-browser']) {
    try { return createRequire(path.join(ROOT, base, 'package.json'))('playwright-core'); } catch {}
  }
  die('нет playwright-core');
}

const argv = process.argv.slice(2);
const opt = { period: '7' };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (['--force', '--shot'].includes(a)) opt[a.slice(2)] = true;
  else if (a.startsWith('--')) opt[a.slice(2)] = argv[++i];
  else die('непонятный аргумент ' + a);
}
const today = new Date().toLocaleDateString('sv-SE');
const OUTDIR = path.join(ROOT, '_private/trends');
const OUT = path.join(OUTDIR, `sounds-${today}.md`);
fs.mkdirSync(OUTDIR, { recursive: true });
if (fs.existsSync(OUT) && !opt.force) { console.log('уже есть ' + OUT); process.exit(3); }

// Настроение по словам. «не для нас» — танцевальное / песня с текстом; «наше» — спокойное, ностальгическое, кинематографичное.
const NOT_US = /remix|sped ?up|slowed|phonk|funk|dance|party|club|twerk|drill|trap|rap|hip.?hop|\bfeat\b|ft\.|challenge|tiktok|speed|bass|edm|house|reggaeton|baila|mashup|тикток|ремикс/i;
const OURS = /piano|instrumental|ambient|cinematic|soundtrack|score|theme|orchestra|strings|violin|duduk|дудук|nostalgi|memor|lullaby|lofi|lo-fi|sad|calm|slow|emotional|epic|trailer|rain|dream|sunset|vintage|retro|old|\bost\b|film|movie/i;
function mood(title, author) {
  const s = `${title} ${author}`;
  if (OURS.test(s) && !NOT_US.test(s)) return 'ПОДХОДИТ (спокойный/кинематографичный по названию — проверить на слух)';
  if (NOT_US.test(s)) return 'не для нас (танцевальный / песня с текстом / ремикс)';
  return 'неясно — по названию не определить; слушать (песня с текстом → не для нас)';
}

const { chromium } = loadPlaywright();
(await import('child_process')).spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' });
let browser;
try { browser = await chromium.connectOverCDP('http://127.0.0.1:9222', { timeout: 15000 }); }
catch { die('нет рабочего Chrome на 9222 (touch ~/chka-helper/inbox/agent-chrome и повторить)'); }
const ctx = bgCtx(browser);
const page = await ctx.newPage();
let rows = [];
try {
  const url = `https://ads.tiktok.com/business/creativecenter/inspiration/popular/music/pc/en?region=AM&period=${opt.period}`;
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  // список подгружается позже: ждём ссылки на звуки
  if (/\/login/.test(page.url())) {
    const d = path.join(ROOT, 'report/trends'); fs.mkdirSync(d, { recursive: true });
    await page.screenshot({ path: path.join(d, `${today}-login-wall.png`) });
    die('Creative Center отдаёт звуки только после входа (редирект на /login); пароли не вводим — нужен рабочий Chrome с уже открытым входом', 2);
  }
  await page.waitForSelector('a[href*="/music/detail/"], [class*="MusicCard"], [class*="musicCard"]', { timeout: 45000 }).catch(() => {});
  await page.waitForTimeout(3000);
  if (opt.shot) {
    const d = path.join(ROOT, 'report/trends'); fs.mkdirSync(d, { recursive: true });
    await page.screenshot({ path: path.join(d, `${today}.png`) });
  }
  rows = await page.evaluate(() => {
    const out = [], seen = new Set();
    for (const a of document.querySelectorAll('a[href*="/music/detail/"], a[href*="/music/"]')) {
      const href = a.href; if (seen.has(href) || !/detail|\d{6,}/.test(href)) continue;
      seen.add(href);
      let card = a; for (let k = 0; k < 4 && card.parentElement && card.innerText.trim().split('\n').length < 3; k++) card = card.parentElement;
      out.push({ href, text: card.innerText.trim().split('\n').map(s => s.trim()).filter(Boolean) });
    }
    return out;
  });
  if (!rows.length) {
    const body = (await page.evaluate(() => document.body.innerText)).slice(0, 400).replace(/\s+/g, ' ');
    if (!opt.shot) { const d = path.join(ROOT, 'report/trends'); fs.mkdirSync(d, { recursive: true }); await page.screenshot({ path: path.join(d, `${today}-empty.png`) }); }
    die('страница не отдала список звуков: ' + body);
  }
} finally { await page.close().catch(() => {}); await bgFinish(browser); }

// text обычно: [№, название, исполнитель, ..., рост/«New», ...]; поля разбираем по виду
const lines = [`# Тренды звуков TikTok — Армения (AM), окно ${opt.period} дн., ${today}`, '',
  'Источник: TikTok Creative Center (публично, без входа). Рост — как отдаёт страница. «Настроение» — эвристика по названию, слушать до выбора.', '',
  '| # | Название | Автор | Рост | Настроение | Ссылка |', '|---|---|---|---|---|---|'];
rows.slice(0, 30).forEach((r, i) => {
  const t = r.text.filter(s => !/^\d{1,2}$/.test(s));
  const title = t[0] || '?', author = t[1] || '';
  const growth = t.find(s => /%|New|Новый|\bup\b/i.test(s)) || '—';
  lines.push(`| ${i + 1} | ${title.replace(/\|/g, '/')} | ${author.replace(/\|/g, '/')} | ${growth} | ${mood(title, author)} | ${r.href} |`);
});
fs.writeFileSync(OUT, lines.join('\n') + '\n');
console.log(`записано ${OUT} (${Math.min(rows.length, 30)} звуков)`);
