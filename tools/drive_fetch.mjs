// Файл с Google Диска через рабочий Chrome «C» (CDP 9222, вход Google уже есть) — без паролей, без чтения cookies.
//   node tools/drive_fetch.mjs [--doc] <fileId> <путь> [<fileId> <путь> …]   (--doc — Google Doc как текст)
// Путь Duet → Мак: облако кладёт файл на Диск, Мак забирает его этим скриптом (CLAUDE.md §8: фон, без кражи фокуса).
// Как: запрос контекста браузера (те же права, что у вкладки) к drive.google.com/uc?export=download&id=… ;
//   большой файл → страница «не проверен на вирусы» → берём ссылку подтверждения из неё;
//   несколько входов Google → перебор authuser=0..5; ответ HTML со входом/запросом доступа = не вошли.
// Вкладка не открывается вовсе (только запрос); в конце bgFinish — остаётся заставка. Пауза 3–8 с между файлами.
// Выход: 0 — все взяты; 3 — часть не взята; 4 — Chrome не вошёл в аккаунт с доступом; 2 — нет Chrome; 1 — аргументы.
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { connectCDP } from './cdp_connect.mjs';

const DOC = process.argv.includes('--doc'); // Google Doc → text/plain через docs.google.com/document/d/<id>/export?format=txt
const args = process.argv.slice(2).filter((a) => a !== '--doc');
if (!args.length || args.length % 2) { console.error('usage: drive_fetch.mjs <fileId> <path> [<fileId> <path> …]'); process.exit(1); }
const pairs = [];
for (let i = 0; i < args.length; i += 2) pairs.push([args[i], args[i + 1]]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pause = () => sleep(3000 + Math.floor(Math.random() * 5000));

export function isHtml(buf) {
  const head = buf.subarray(0, 400).toString('utf8').trimStart().toLowerCase();
  return head.startsWith('<!doctype html') || head.startsWith('<html');
}
export function confirmUrl(html, id) {
  // страница «Google Drive can't scan this file for viruses»: форма download-form или ссылка с confirm=
  const form = html.match(/<form[^>]+id="download-form"[^>]+action="([^"]+)"/);
  if (form) {
    const q = [...html.matchAll(/<input[^>]+name="([^"]+)"[^>]+value="([^"]*)"/g)].map(([, k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`);
    return `${form[1].replace(/&amp;/g, '&')}?${q.join('&')}`;
  }
  const a = html.match(/href="(\/uc\?export=download[^"]*confirm=[^"]+)"/);
  if (a) return `https://drive.google.com${a[1].replace(/&amp;/g, '&')}`;
  const c = html.match(/confirm=([0-9A-Za-z_-]+)/);
  if (c) return `https://drive.google.com/uc?export=download&confirm=${c[1]}&id=${id}`;
  return '';
}
const noAccess = (html) => /accounts\.google\.com\/(ServiceLogin|signin)|Request access|Запросить доступ|You need access|Нужен доступ/i.test(html);

async function fetchOne(ctx, id) {
  let sawNoAccess = false;
  for (let u = 0; u <= 5; u++) {
    const base = DOC ? `https://docs.google.com/document/d/${id}/export?format=txt&authuser=${u}` : `https://drive.google.com/uc?export=download&id=${id}&authuser=${u}`;
    let r = await ctx.request.get(base, { timeout: 60000, maxRedirects: 10 });
    let buf = Buffer.from(await r.body());
    if (r.ok() && isHtml(buf)) {
      const html = buf.toString('utf8');
      const next = confirmUrl(html, id);
      if (next) { r = await ctx.request.get(next, { timeout: 120000, maxRedirects: 10 }); buf = Buffer.from(await r.body()); }
      else if (noAccess(html)) sawNoAccess = true;
    } else if (r.status() === 401 || r.status() === 403 || r.status() === 404) sawNoAccess = true;
    if (r.ok() && buf.length && !isHtml(buf)) {
      const cd = r.headers()['content-disposition'] || '';
      return { buf, name: (cd.match(/filename\*?=(?:UTF-8'')?"?([^";]+)/i) || [])[1] || '', authuser: u };
    }
    if (isHtml(buf) && noAccess(buf.toString('utf8'))) sawNoAccess = true;
    await sleep(1500);
  }
  return { noAccess: sawNoAccess };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  let browser;
  try { browser = await connectCDP(chromium); } catch (e) { console.error(String(e.message)); process.exit(2); }
  const ctx = bgCtx(browser);
  let bad = 0, denied = 0;
  try {
    for (const [id, out] of pairs) {
      if (!/^[\w-]{20,}$/.test(id)) { console.error(`bad id ${id}`); bad++; continue; }
      try {
        const got = await fetchOne(ctx, id);
        if (got.buf) {
          fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
          fs.writeFileSync(out, got.buf);
          console.log(`${id} → ${out} (${got.buf.length} байт, authuser=${got.authuser}${got.name ? `, на Диске «${Buffer.from(got.name, 'latin1').toString('utf8')}»` : ''})`);
        } else {
          console.error(`${id}: не взят${got.noAccess ? ' — Chrome не вошёл в аккаунт с доступом к файлу (входить не будем)' : ''}`);
          bad++; if (got.noAccess) denied++;
        }
      } catch (e) { console.error(`${id}: ${String(e.message).split('\n')[0]}`); bad++; }
      if (pairs.length > 1) await pause();
    }
  } finally { await bgFinish(browser); }
  process.exit(denied && denied === bad ? 4 : bad ? 3 : 0);
}
