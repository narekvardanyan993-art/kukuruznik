#!/usr/bin/env node
// Карусель Google-аккаунтов в рабочем Chrome «C» (CDP 9222). Адреса — только в _private/google-pool.json.
//   node tools/google_pool.mjs list [--no-probe] [--only=#N] [--verbose]   номер, маска, роль, кредиты Flow сегодня
//   node tools/google_pool.mjs pick flow|gemini     номер аккаунта (#N) с остатком; never не выдаёт
//   node tools/google_pool.mjs spend flow|gemini N [кредиты] [заметка]   записать трату в учёт
//   node tools/google_pool.mjs submit|collect|status …   отправить и уйти / забрать готовое / сводка (tools/google_jobs.mjs)
// Не входит и не выходит из аккаунтов, пароли не трогает; капча/логин → аккаунт пропущен (status).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { bgCtx, bgFinish } from './bg_chrome.mjs'; // фоновые вкладки, фокус не отнимаем
import { connectCDP } from './cdp_connect.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const POOL = path.join(ROOT, '_private/google-pool.json');
const LEDGER = path.join(ROOT, '_private/google-pool-ledger.json');
const CDP = process.env.CDP || 'http://127.0.0.1:9222';

const pool = () => JSON.parse(fs.readFileSync(POOL, 'utf8'));
const usable = (p) => p.role !== 'never';
const mask = (a) => a.slice(0, 2) + '***';
// «день» Flow — по бонусам, они обновляются в 19:29 (Ереван); для учёта берём календарную дату по Еревану.
const today = () => new Date(Date.now() + 4 * 3600e3).toISOString().slice(0, 10);

function ledger() {
  try { return JSON.parse(fs.readFileSync(LEDGER, 'utf8')); } catch { return { days: {} }; }
}
function saveLedger(l) { fs.writeFileSync(LEDGER, JSON.stringify(l, null, 1)); }
function day(l) { return (l.days[today()] ||= { flow: {}, gemini: {} }); }

async function withPage(fn) {
  if (!process.env.CDP) (await import('node:child_process')).spawnSync('bash', [path.join(ROOT, 'tools/chrome_guard.sh')], { stdio: 'inherit' }); // сторож 9222 (08.12)
  const browser = await connectCDP(chromium, CDP);
  const ctx = bgCtx(browser);
  const page = await ctx.newPage(); // своя вкладка (фоновая), чужие не трогаем
  try { return await fn(page); } finally { await page.close().catch(() => {}); await bgFinish(browser); }
}

async function flowCredits(page, n) {
  await page.goto(`https://labs.google/fx/tools/flow?authuser=${n}`, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(3500);
  const url = page.url();
  if (/accounts\.google\.com|signin|captcha|sorry/i.test(url)) return { status: 'login/captcha', credits: null };
  // клик из страницы (обычный click упирается в оверлеи); ярлык зависит от языка аккаунта
  const found = await page.evaluate(() => {
    const b = [...document.querySelectorAll('button,a')].find((e) => /Google/.test(e.getAttribute('aria-label') || '') && /@/.test(e.getAttribute('aria-label') || ''));
    if (b) b.click();
    return !!b;
  });
  if (!found) return { status: 'no-avatar', credits: null };
  await page.waitForTimeout(1800);
  const txt = await page.evaluate(() => document.body.innerText);
  const m = txt.match(/(\d[\d\s,.]*)\s+(?:бонус\S*|кредит\S*|credits?|bonus\S*)/i);
  // окна первого входа (согласие, «Далее» с рассылкой) — не принимаем, аккаунт помечаем
  const gate = await page.evaluate(() => [...document.querySelectorAll('[role="dialog"]')]
    .map((d) => (d.getAttribute('aria-label') || d.querySelector('h1,h2')?.innerText || '').trim())
    .filter((t) => /конфиденциальн|privacy|terms|услов|marketing|рассылк/i.test(t + ' ')).join('|')
    || ([...document.querySelectorAll('[role="dialog"]')].some((d) => /рассылк|marketing/i.test(d.innerText)) ? 'onboarding' : ''));
  return { status: gate ? 'consent-gate' : 'ok', gate, credits: m ? parseInt(m[1].replace(/[\s,.]/g, ''), 10) : null, refresh: (txt.match(/(?:обновляются|обновятся|обновлени|refresh|reset|renew)[^\n]*/i) || [''])[0],
    around: (() => { const ls = txt.split('\n').map((x) => x.trim()).filter(Boolean); const i = ls.findIndex((x) => /бонус|кредит|credit|bonus/i.test(x)); return i < 0 ? '' : ls.slice(Math.max(0, i - 2), i + 4).join(' | ').replace(/[^\s|]+@[^\s|]+/g, '***@***'); })() };
}

async function geminiOk(page, n) {
  await page.goto(`https://gemini.google.com/u/${n}/app`, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(3000);
  if (/accounts\.google\.com|signin/i.test(page.url())) return { status: 'login' };
  const box = await page.locator('[contenteditable="true"], rich-textarea').count();
  return { status: box ? 'ok' : 'no-input' };
}

async function probe(kind, p) {
  return withPage((page) => (kind === 'flow' ? flowCredits(page, p.authuser) : geminiOk(page, p.authuser)));
}

const [cmd, a1, a2, a3, ...rest] = process.argv.slice(2);

if (['submit', 'collect', 'status'].includes(cmd)) { // «поставил и пошёл дальше» — tools/google_jobs.mjs
  const { spawnSync } = await import('node:child_process');
  const r = spawnSync(process.execPath, [path.join(ROOT, 'tools/google_jobs.mjs'), ...process.argv.slice(2)], { stdio: 'inherit' });
  process.exit(r.status ?? 1);
}

if (cmd === 'list') {
  const noProbe = process.argv.includes('--no-probe');
  const verbose = process.argv.includes('--verbose'); // строка меню вокруг кредитов (когда обновятся)
  const only = (process.argv.find((x) => x.startsWith('--only=')) || '').slice(7);
  const l = ledger(); const d = day(l);
  console.log('№   маска  тип      роль   flow_кредитов  потрачено_сегодня(flow/gemini)  статус');
  for (const p of pool()) {
    if (only && p.num !== only) continue;
    let cr = '-', st = '';
    if (!usable(p)) st = 'never';
    else if (noProbe) { cr = d.flow[p.num]?.credits ?? '-'; st = 'кэш'; }
    else {
      try { const r = await probe('flow', p); cr = r.credits ?? '?'; st = r.status; d.flow[p.num] = { ...(d.flow[p.num] || {}), credits: r.credits, seen: new Date().toISOString() }; if (verbose) st += `  [${r.refresh || '-'}] {${r.around || '-'}}`; }
      catch (e) { st = 'ошибка: ' + String(e.message).split('\n')[0].slice(0, 60); }
    }
    const sp = `${d.flow[p.num]?.spent ?? 0}/${d.gemini[p.num]?.spent ?? 0}`;
    console.log(`${p.num.padEnd(4)}${mask(p.address).padEnd(7)}${p.type.padEnd(9)}${p.role.padEnd(7)}${String(cr).padEnd(15)}${sp.padEnd(32)}${st}`);
  }
  saveLedger(l);
} else if (cmd === 'check') {
  // check gemini|notebooklm — открывается ли сервис у каждого аккаунта (без генерации)
  for (const p of pool().filter(usable)) {
    let st;
    try {
      st = a1 === 'notebooklm'
        ? await withPage(async (page) => {
            await page.goto(`https://notebooklm.google.com/?authuser=${p.authuser}`, { waitUntil: 'domcontentloaded', timeout: 45000 });
            await page.waitForTimeout(4000);
            return /accounts\.google\.com/.test(page.url()) ? 'login' : 'ok ' + new URL(page.url()).pathname;
          })
        : (await probe('gemini', p)).status;
    } catch (e) { st = 'ошибка: ' + String(e.message).split('\n')[0].slice(0, 60); }
    console.log(`${p.num} ${mask(p.address)} ${a1}: ${st}`);
  }
} else if (cmd === 'pick') {
  const kind = a1;
  if (!['flow', 'gemini'].includes(kind)) { console.error('pick flow|gemini'); process.exit(2); }
  const l = ledger(); const d = day(l);
  const cand = pool().filter(usable).filter((p) => !(d[kind][p.num]?.blocked));
  let best = null;
  for (const p of cand) {
    let r;
    try { r = await probe(kind, p); } catch { continue; }
    if (r.status !== 'ok') { d[kind][p.num] = { ...(d[kind][p.num] || {}), blocked: r.status }; continue; }
    if (kind === 'flow') {
      d.flow[p.num] = { ...(d.flow[p.num] || {}), credits: r.credits, seen: new Date().toISOString() };
      if (r.credits > 0 && (!best || r.credits > best.credits)) best = { num: p.num, credits: r.credits };
    } else if (!d.gemini[p.num]?.limit) { best = { num: p.num }; break; }
  }
  saveLedger(l);
  if (!best) { console.error('none'); process.exit(1); }
  console.log(best.num + (best.credits != null ? ` (кредитов: ${best.credits})` : ''));
} else if (cmd === 'spend') {
  const kind = a1, num = a2.startsWith('#') ? a2 : '#' + a2, amt = Number(a3 ?? 0) || 0;
  const l = ledger(); const d = day(l);
  const e = (d[kind][num] ||= {});
  e.spent = (e.spent || 0) + amt;
  if (rest.includes('limit')) e.limit = true;
  (e.notes ||= []).push(rest.join(' '));
  saveLedger(l);
  console.log(`${kind} ${num}: сегодня потрачено ${e.spent}`);
} else {
  console.error('list [--no-probe] | pick flow|gemini | spend flow|gemini N [кредиты] [заметка|limit]');
  process.exit(2);
}
