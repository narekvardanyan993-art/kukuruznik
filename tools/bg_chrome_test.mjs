// Проверка фоновости: frontmost-приложение до и после открытия/навигации/закрытия вкладки в Chrome 9222. Запуск: node tools/bg_chrome_test.mjs
import { createRequire } from 'module';
import { bgCtx, bgFinish, frontApp } from './bg_chrome.mjs';
const require = createRequire(import.meta.url);
let chromium;
for (const b of ['.', 'content/remotion', '_private/mcp-browser']) { try { ({ chromium } = createRequire(new URL('../' + b + '/', import.meta.url).pathname + 'x.js')('playwright-core')); break; } catch {} }
if (!chromium) ({ chromium } = require('playwright-core'));
const before = frontApp();
const browser = await chromium.connectOverCDP('http://127.0.0.1:9222', { timeout: 15000 });
const ctx = bgCtx(browser);
const tabs0 = ctx.pages().length;
const page = await ctx.newPage();
await page.goto('https://example.com', { waitUntil: 'domcontentloaded', timeout: 30000 });
const vis = await page.evaluate(() => ({ hasFocus: document.hasFocus(), vis: document.visibilityState }));
const mid = frontApp();
await page.close();
await bgFinish(browser);
const after = frontApp();
console.log(JSON.stringify({ before, mid, after, tabs0, vis, kept: before === mid && mid === after }));
