// Запись экрана живого рисунка e2 покадрово: виртуальное время (?vt=1), скриншоты 1080×1920, склейка в mp4 60 к/с.
//   node tools/record_site.mjs <url> <папка-кадров> [сценарий.json]
// Сценарий: {fps, w, h, dur, hide:css, tilt:[ax,ay,период с], steps:[{t:сек, tod|wx}]}. Меню и кнопки скрываются стилем; рисует только движок.
import { chromium } from '../node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
const [url, outDir, scen] = process.argv.slice(2);
const S = scen ? JSON.parse(fs.readFileSync(scen, 'utf8')) : {};
const fps = S.fps || 60, W = S.w || 1080, H = S.h || 1920, dur = S.dur || 13.5, steps = S.steps || [];
fs.mkdirSync(outDir, { recursive: true });
const b = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true,
  args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: W / 2, height: H / 2 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
p.on('pageerror', e => console.log('PAGEERR', e.message));
await p.goto(url + (url.includes('?') ? '&' : '?') + 'vt=1', { waitUntil: 'load', timeout: 90000 });
await p.waitForFunction(() => window.__e2 && window.__e2.pending() === 0, null, { timeout: 90000 }).catch(() => {});
await p.waitForTimeout(3000);
if (S.hide) await p.addStyleTag({ content: S.hide });
const info = await p.evaluate(() => ({ v: window.__e2.version, ui: window.__e2.ui().panel, errs: window.__e2.errors().length }));
const vis = await p.evaluate(() => ['bar', 'menuBtn', 'menuWrap', 'plate', 'plateTag', 'immExit', 'hotspots', 'orig', 'panelScrim'].filter(id => { const e = document.getElementById(id); return e && e.getBoundingClientRect().width > 0 && getComputedStyle(e).display !== 'none'; })
  .concat(Array.from(document.querySelectorAll('.nav-btn,button')).filter(e => e.getBoundingClientRect().width > 0).map(e => e.id || e.className)));
info.ui_visible = vis;
fs.writeFileSync(`${outDir}/record.json`, JSON.stringify({ url, fps, dur, version: info.v, ui_visible: vis, page_errors: info.errs }));
console.log(JSON.stringify(info));
const N = Math.round(dur * fps), dt = 1000 / fps;
let si = 0;
for (let i = 0; i < N; i++) {
  const t = i / fps;
  while (si < steps.length && steps[si].t <= t) {
    const s = steps[si++];
    await p.evaluate((s) => { const e = window.__e2; if (s.tod) e.setTod(s.tod); if (s.wx) e.setWx(s.wx); if (s.js) (new Function('e', s.js))(e); }, s);
  }
  if (S.tilt) { const [ax, ay, per] = S.tilt, ph = 2 * Math.PI * t / per; await p.evaluate(([x, y]) => window.__e2.tilt(x, y), [ax * Math.sin(ph), ay * Math.sin(ph * 0.7 + 1)]); }
  await p.evaluate((d) => window.__e2.advance(d, 1000 / 60), dt);
  await p.screenshot({ path: `${outDir}/f${String(i).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 93 });
}
console.log('frames', N, 'errors', await p.evaluate(() => window.__e2.errors().length));
await b.close();
