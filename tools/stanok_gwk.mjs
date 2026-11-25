// stanok_gwk — браузер для гейтов станка: Chrome (puppeteer-core, как было) или WebKit (Playwright — движок Safari, телефон iPhone 15).
// Зачем (24.11): гейты G16/G17/G19 гонялись только в Chrome, а Нарек смотрит на iPhone (Safari/WebKit) — «в check зелёное, на iPhone нет».
//   --engine webkit   — WebKit с телефоном iPhone 15 (userAgent Safari iOS, сенсор, isMobile), кадр 390×844 ×1 (как у Chrome-прогона);
//   --engine chrome   — (по умолчанию) прежний headless Chrome со swiftshader.
// launchBrowser(opt, name) отдаёт объект с тем же видом, что и puppeteer: newPage() → page.evaluate(fn, ...args) (любое число аргументов),
// page.setViewport({width,height}), page.on('pageerror'|'response'), page.goto, page.close; browser.close().
// WebKit ставится один раз: node node_modules/playwright-core/cli.js install webkit (≈ 75 МБ, ~/Library/Caches/ms-playwright).
import puppeteer from 'puppeteer-core';
import { guard } from './stanok_guard.mjs';

const CHROME_ARGS = (opt) => ['--use-angle=' + (opt.angle || 'swiftshader'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox', '--hide-scrollbars', '--disable-features=CanvasNoise'];
// Safari на iPhone 15 (iOS 18): строка как у Playwright-устройства «iPhone 15», без привязки к версии Playwright
const IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';

export function engineOf(opt) { return (opt.engine || 'chrome').toLowerCase(); }

function wrapPage(p) {
  // Playwright: evaluate принимает ОДИН аргумент — несколько упаковываются в массив и разворачиваются на странице
  const evaluate = (fn, ...args) => {
    if (typeof fn === 'string') return p.evaluate(fn);
    if (args.length <= 1) return p.evaluate(fn, args[0]);
    return p.evaluate(({ src, a }) => (0, eval)('(' + src + ')')(...a), { src: fn.toString(), a: args });
  };
  return {
    raw: p,
    evaluate,
    on: (ev, cb) => p.on(ev, cb),
    goto: (url, o = {}) => p.goto(url, { waitUntil: o.waitUntil === 'networkidle0' ? 'networkidle' : (o.waitUntil || 'load'), timeout: o.timeout }),
    setViewport: (v) => p.setViewportSize({ width: v.width, height: v.height }),
    screenshot: (o) => p.screenshot(o),
    close: () => p.context().close()
  };
}

export async function launchBrowser(opt, name) {
  if (engineOf(opt) !== 'webkit') {
    const b = await puppeteer.launch({ executablePath: opt.chrome, headless: 'new', protocolTimeout: 900000, args: CHROME_ARGS(opt) });
    guard(b, name);
    return b;
  }
  const { webkit } = await import('playwright-core');
  const b = await webkit.launch({ headless: true });
  guard(null, name);          // дедлайн и сигналы — как у Chrome; сам WebKit Playwright гасит при выходе node
  return {
    engine: 'webkit',
    version: () => b.version(),
    newPage: async (o = {}) => {
      const ctx = await b.newContext({ userAgent: IPHONE_UA, viewport: { width: o.width || 390, height: o.height || 844 }, deviceScaleFactor: 1,
        isMobile: o.isMobile !== false, hasTouch: o.isMobile !== false, serviceWorkers: 'block' });
      return wrapPage(await ctx.newPage());
    },
    close: () => b.close()
  };
}
