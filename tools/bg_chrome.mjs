// Фоновая работа в рабочем Chrome «C» (порт 9222): фокус у Нарека не отнимаем никогда (он играет в полноэкранную игру).
// bgCtx(browser) → контекст, у которого newPage() открывает вкладку через CDP Target.createTarget {background:true}
//   в уже открытом окне (без нового окна, без активации приложения) и включает эмуляцию фокуса (Emulation.setFocusEmulationEnabled),
//   чтобы сайты считали вкладку активной и видимой (загрузка файла, таймеры) без настоящего фокуса.
// bgFinish(browser) → закрывает свои вкладки; в окне остаётся одна заставка «Музей сегодня» (IDLE_URL), не about:blank. bringToFront / page.focus / window.focus — запрещены.
// frontApp() → имя frontmost-приложения (osascript) — для замера «до/после».
import { spawnSync } from 'node:child_process';
export const IDLE_URL = 'file:///Users/narekvardanyan/chka-helper/idle/index.html'; // заставка музея вместо about:blank
const isIdle = (u) => u === 'about:blank' || u === IDLE_URL;

const OWN = new WeakMap(); // ctx → Set<Page>

export function bgCtx(browser) {
  const ctx = browser.contexts()[0];
  if (ctx.__bg) return ctx;
  ctx.__bg = true;
  const own = new Set(); OWN.set(ctx, own);
  const sess = browser.newBrowserCDPSession();
  async function create(url = 'about:blank') {
    const s = await sess;
    const before = new Set(ctx.pages());
    const got = ctx.waitForEvent('page', { timeout: 15000, predicate: (p) => !before.has(p) });
    await s.send('Target.createTarget', { url, background: true });
    return got;
  }
  ctx.newPage = async () => {
    if (!ctx.pages().length) await create(); // якорь: закрытие своей вкладки не должно закрыть окно
    const page = await create();
    own.add(page);
    page.on('close', () => own.delete(page));
    try {
      const c = await ctx.newCDPSession(page);
      await c.send('Emulation.setFocusEmulationEnabled', { enabled: true });
    } catch { /* вкладка без эмуляции всё равно в фоне */ }
    page.bringToFront = async () => {}; // защита: чужой код фокус не заберёт
    return page;
  };
  ctx.__create = create;
  return ctx;
}

export async function bgFinish(browser) {
  const ctx = browser.contexts()[0];
  if (!ctx) return;
  try {
    if (!ctx.__create) { await browser.close().catch(() => {}); return; }
    const own = OWN.get(ctx) || new Set();
    const foreign = ctx.pages().filter((p) => !own.has(p));
    if (!foreign.some((p) => p.url() === IDLE_URL) && !foreign.some((p) => !isIdle(p.url()))) await ctx.__create(IDLE_URL); // заставки нет и других вкладок нет — заводим
    for (const p of [...own]) await p.close({ runBeforeUnload: false }).catch(() => {});
    // лишние пустые: есть вкладки не-blank — пустые не нужны; иначе остаётся ровно одна — заставка
    const rest = ctx.pages().filter((p) => !p.isClosed());
    const real = rest.filter((p) => !isIdle(p.url()));
    const blanks = rest.filter((p) => isIdle(p.url())).sort((a, b) => (b.url() === IDLE_URL) - (a.url() === IDLE_URL));
    for (const p of blanks.slice(real.length ? 0 : 1)) await p.close({ runBeforeUnload: false }).catch(() => {});
  } catch { /* уборка не должна ронять работу */ }
  await browser.close().catch(() => {}); // по CDP это только отключение, Chrome остаётся
}

export function frontApp() {
  // lsappinfo не требует прав «Автоматизации» (osascript/System Events без них виснет на -1712)
  const f = spawnSync('lsappinfo', ['front'], { encoding: 'utf8', timeout: 5000 }).stdout?.trim();
  if (f && !/NULL/.test(f)) {
    const n = spawnSync('lsappinfo', ['info', '-only', 'name', f], { encoding: 'utf8', timeout: 5000 }).stdout || '';
    const m = n.match(/"LSDisplayName"="([^"]*)"/) || n.match(/=\s*"?([^"\n]+)"?/);
    if (m) return m[1].trim();
  }
  const r = spawnSync('osascript', ['-e', 'tell application "System Events" to get name of first application process whose frontmost is true'], { encoding: 'utf8', timeout: 8000 });
  return (r.stdout || r.stderr || '').trim() || '?';
}
