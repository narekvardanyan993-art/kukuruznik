// Текст Google Docs через рабочий Chrome «C» (CDP 9222, вход Google уже есть) — без паролей и без чтения cookies.
//   node tools/gdoc_text.mjs <ID> <out.md> [<ID> <out.md> …]
// Путь: фоновая вкладка на документ (фокус не отнимаем, bg_chrome.mjs) → экспорт export?format=txt запросом контекста
// браузера (те же права, что у вкладки); не вышло → текст страницы mobilebasic. Пауза 3–8 с между документами (CLAUDE.md §8).
// В конце свои вкладки закрываются (bgFinish), остаётся заставка. Выход: 0 — все взяты, 3 — часть не взята, 2 — нет Chrome.
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs';
import { connectCDP } from './cdp_connect.mjs';

const args = process.argv.slice(2);
if (!args.length || args.length % 2) { console.error('usage: gdoc_text.mjs <ID> <out> [<ID> <out> …]'); process.exit(1); }
const pairs = [];
for (let i = 0; i < args.length; i += 2) pairs.push([args[i], args[i + 1]]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pause = () => sleep(3000 + Math.floor(Math.random() * 5000));

let browser;
try { browser = await connectCDP(chromium); } catch (e) { console.error(String(e.message)); process.exit(2); }
const ctx = bgCtx(browser);
let bad = 0;
try {
  const page = await ctx.newPage();
  for (const [id, out] of pairs) {
    if (!/^[\w-]{20,}$/.test(id)) { console.error(`bad id ${id}`); bad++; continue; }
    let text = '', how = '';
    try {
      await page.goto(`https://docs.google.com/document/d/${id}/edit`, { waitUntil: 'domcontentloaded', timeout: 45000 });
      await sleep(2000);
      const r = await ctx.request.get(`https://docs.google.com/document/d/${id}/export?format=txt`, { timeout: 45000 });
      const body = await r.text();
      if (r.ok() && !/^\s*<!DOCTYPE html|<html/i.test(body.slice(0, 200))) { text = body; how = 'export'; }
    } catch (e) { console.error(`${id}: export ${String(e.message).split('\n')[0]}`); }
    if (!text) {
      try {
        await page.goto(`https://docs.google.com/document/d/${id}/mobilebasic`, { waitUntil: 'domcontentloaded', timeout: 45000 });
        await sleep(1500);
        text = await page.evaluate(() => (document.querySelector('.doc-content') || document.body).innerText);
        how = 'mobilebasic';
      } catch (e) { console.error(`${id}: mobilebasic ${String(e.message).split('\n')[0]}`); }
    }
    text = (text || '').replace(/^﻿/, '').replace(/\r\n/g, '\n');
    if (text.trim().length < 200 || /Sign in|Войти в аккаунт|Request access|Запросить доступ/.test(text.slice(0, 400))) {
      console.error(`${id}: нет текста (${text.trim().length} симв.)`); bad++;
    } else {
      fs.mkdirSync(path.dirname(out), { recursive: true });
      fs.writeFileSync(out, text);
      console.log(`${id} → ${out} (${how}, ${text.length} симв.)`);
    }
    await pause();
  }
} finally { await bgFinish(browser); }
process.exit(bad ? 3 : 0);
