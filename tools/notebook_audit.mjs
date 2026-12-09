#!/usr/bin/env node
// Аудит блокнотов NotebookLM у аккаунтов пула (CDP 9222). Только чтение: ничего не удаляет, не добавляет, не входит.
//   node tools/notebook_audit.mjs [#N ...]      свои блокноты и заголовки их источников; чужое/подозрительное — флаг ⚠
// Аккаунт #1 (role never) не открывается. Адреса в вывод не идут (только номер).
// Правило (docs/BROWSER-C.md, «Карусель Google»): источники — только из нашего sources.md после проверки заголовка страницы.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const pool = JSON.parse(fs.readFileSync(path.join(ROOT, '_private/google-pool.json'), 'utf8'));
const CDP = process.env.CDP || 'http://127.0.0.1:9222';
const only = process.argv.slice(2).filter((a) => /^#?\d+$/.test(a)).map((a) => a.replace('#', ''));
// заголовок источника похож на спам/казино/парковку домена
const BAD = /casino|казин|adjarabet|ставк|bet\b|betting|слот|slot|poker|покер|domain|домен|parked|for sale|продаётся|hosting|хостинг|buy now|порн|xxx|viagra|crypto|крипт/i;

const browser = await connectCDP(chromium, CDP);
const ctx = bgCtx(browser);
const out = [];
for (const p of pool) {
  const num = String(p.num).replace('#', '');
  if (p.role === 'never') continue;
  if (only.length && !only.includes(num)) continue;
  const page = await ctx.newPage();
  const rec = { num: '#' + num, status: 'ok', notebooks: [] };
  try {
    await page.goto(`https://notebooklm.google.com/?authuser=${p.authuser}`, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(6000);
    if (/accounts\.google\.com|signin/.test(page.url())) { rec.status = 'login'; out.push(rec); continue; }
    // свои блокноты: карточки после заголовка «Недавние блокноты» (рекомендуемые Google — выше)
    const cards = await page.evaluate(() => {
      const all = [...document.querySelectorAll('a[href*="/notebook/"]')];
      return all.map((a) => ({ href: a.href, text: a.innerText.replace(/\n+/g, ' / ') }));
    });
    const txt = await page.evaluate(() => document.body.innerText);
    const i = txt.indexOf('Недавние блокноты');
    const own = i >= 0 ? txt.slice(i) : txt;
    // рекомендуемые Google — карточки до «Недавние блокноты»; свои — все остальные ссылки (у аккаунта без блокнотов
    // Google сам открывает новый пустой блокнот, раздела «Недавние» нет → свои = 0)
    // интерфейс у аккаунтов на разных языках → считаем рекомендуемые по значку «public» (строка текста), не по подписи
    const k = /\/notebook\//.test(page.url()) ? cards.length : txt.split('\n').filter((l) => l.trim() === 'public').length;
    const mine = [...new Map(cards.map((c) => [c.href.replace(/\?.*/, ''), c])).values()].slice(k);
    rec.url = page.url().replace(/\?.*/, '').split('/').slice(-2).join('/');
    for (const c of mine) {
      const np = await ctx.newPage();
      const nb = { href: c.href.replace(/\?.*/, ''), title: '', sources: [] };
      try {
        await np.goto(c.href, { waitUntil: 'domcontentloaded', timeout: 45000 });
        await np.waitForSelector('.source-title', { timeout: 25000 }).catch(() => {});
        await np.waitForTimeout(2500);
        nb.title = await np.evaluate(() => (document.querySelector('.title-input, [class*="notebook-title"], h1')?.innerText || document.title || '').trim().slice(0, 80));
        nb.sources = await np.evaluate(() => [...document.querySelectorAll('.source-title')].map((e) => e.innerText.trim()));
        // свёрнутые группы вида «Чаты из Gemini (71)» — источники внутри не раскрываем, фиксируем заголовок
        nb.groups = await np.evaluate(() => (document.querySelector('.source-panel')?.innerText || '').split('\n').filter((l) => /\(\d+\)\s*$/.test(l.trim())).map((l) => l.trim()));
        nb.sources.push(...nb.groups.map((g) => `[группа] ${g}`));
        nb.discovery =await np.evaluate(() => !!document.querySelector('.source-discovery-container'));
      } catch (e) { nb.error = String(e.message).split('\n')[0].slice(0, 80); } finally { await np.close().catch(() => {}); }
      nb.flag = nb.sources.filter((s) => BAD.test(s));
      rec.notebooks.push(nb);
    }
  } catch (e) { rec.status = 'ошибка: ' + String(e.message).split('\n')[0].slice(0, 80); } finally { await page.close().catch(() => {}); }
  out.push(rec);
}
await bgFinish(browser);
for (const r of out) {
  console.log(`${r.num}: ${r.status}, своих блокнотов: ${r.notebooks.length}`);
  for (const nb of r.notebooks) {
    console.log(`  - «${nb.title}» ${nb.href.split('/').pop().slice(0, 8)}… источников: ${nb.sources.length}${nb.error ? ' ОШИБКА ' + nb.error : ''}`);
    for (const s of nb.sources) console.log(`      ${BAD.test(s) ? '⚠ ' : ''}${s}`);
  }
}
