// Проверка assets/chka-count.js без браузера: метка ?me / ?me=0, webdriver, чужой хост, токен. Запуск: node tools/test_chka_count.mjs
import fs from 'node:fs'; import vm from 'node:vm';
const code = fs.readFileSync(new URL('../assets/chka-count.js', import.meta.url), 'utf8');
let bad = 0; const ok = (c, t) => { console.log((c ? 'OK    ' : 'ОШИБКА ') + t); if (!c) bad++; };
function run({ search = '', host = 'chka.am', wd = false, store = {}, tok = 'a'.repeat(32), lang = 'ru', brokenStore = false }) {
  const added = [], notes = [], timers = [], handlers = {}, cl = [];
  const body = { appendChild: (e) => notes.push(e.textContent) };
  const ls = brokenStore ? { getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); }, removeItem() { throw new Error('x'); } }
    : { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: (k) => { delete store[k]; } };
  const el = () => { const a = {}; return { style: {}, setAttribute: (k, v) => { a[k] = v; }, getAttribute: (k) => a[k], remove() {} }; };
  const sandbox = { location: { search, hostname: host }, navigator: { webdriver: wd }, localStorage: ls, setTimeout: (f, ms) => timers.push({ f, ms }),
    addEventListener: (t, f) => { (handlers[t] = handlers[t] || []).push(f); }, removeEventListener: (t, f) => { handlers[t] = (handlers[t] || []).filter((x) => x !== f); },
    document: { currentScript: { getAttribute: (k) => (k === 'data-token' && tok ? tok : null) }, body, documentElement: { getAttribute: () => lang }, readyState: 'complete',
      createElement: () => { const e = el(); e.textContent = ''; return e; }, head: { appendChild: (e) => added.push(e) }, addEventListener() {},
      getElementsByTagName: () => [{ parentNode: { insertBefore: (e) => cl.push(e) } }] } };
  sandbox.window = sandbox;
  vm.runInNewContext(code, sandbox);
  const fire = (t) => { for (const f of (handlers[t] || []).slice()) f({}); };   // касание
  const wait = () => timers.forEach((x) => x.f());                               // прошло 5 с
  return { loaded: added.length, store, notes, src: added[0] && added[0].src, cfg: added[0] && added[0].getAttribute('data-cf-beacon'), cl, timers, handlers, fire, wait };
}
let r = run({});
ok(r.loaded === 1 && /cloudflareinsights/.test(r.src) && r.cfg === JSON.stringify({ token: 'a'.repeat(32) }), 'обычный посетитель: счётчик грузится, токен из data-token');
r = run({ search: '?me' });
ok(r.loaded === 0 && r.store.chka_me === '1' && r.notes.length === 1, '?me: метка chka_me=1, счётчика нет, уведомление есть');
r = run({ search: '?x=1&me=1' }); ok(r.loaded === 0 && r.store.chka_me === '1', '?me=1 среди других параметров');
r = run({ store: { chka_me: '1' } }); ok(r.loaded === 0 && r.notes.length === 0, 'метка есть: счётчика нет, уведомления нет');
r = run({ search: '?me=0', store: { chka_me: '1' } }); ok(r.loaded === 1 && !('chka_me' in r.store) && r.notes.length === 1, '?me=0: метка снята, счётчик снова грузится, уведомление есть');
r = run({ store: { chka_owner: '1' } }); ok(r.loaded === 0, 'старая метка chka_owner тоже считается');
r = run({ wd: true }); ok(r.loaded === 0, 'navigator.webdriver: счётчика нет');
r = run({ host: 'localhost' }); ok(r.loaded === 0, 'не chka.am: счётчика нет');
r = run({ host: 'www.chka.am' }); ok(r.loaded === 1, 'www.chka.am: грузится');
r = run({ tok: '' }); ok(r.loaded === 0, 'нет токена: счётчика нет');
r = run({ brokenStore: true }); ok(r.loaded === 1, 'localStorage недоступен: не падает, грузится');
r = run({ brokenStore: true, search: '?me' }); ok(r.loaded === 0, 'localStorage недоступен + ?me: не грузится на этом заходе');
r = run({ search: '?me', lang: 'hy' }); ok(r.notes[0] && /[Ա-֏]/.test(r.notes[0]), 'уведомление на армянском при lang=hy');
r = run({ search: '?media=1' }); ok(r.loaded === 1 && !r.store.chka_me, '?media=1 — не метка');
// Microsoft Clarity: только после 5 с И первого касания; хозяин / webdriver / чужой хост — никогда; без токена Cloudflare Clarity всё равно ставится
r = run({}); ok(r.cl.length === 0 && r.timers.length === 1 && r.timers[0].ms === 5000, 'Clarity: сразу не грузится, таймер на 5 с');
r.wait(); ok(r.cl.length === 0, 'Clarity: 5 с прошло, касания не было — не грузится');
r.fire('touchstart'); ok(r.cl.length === 1 && r.cl[0].src === 'https://www.clarity.ms/tag/zqplmiuvsn' && r.cl[0].async === 1, 'Clarity: 5 с + касание → один тег с ID проекта');
r.fire('pointerdown'); r.wait(); ok(r.cl.length === 1, 'Clarity: повторные касания не грузят второй раз');
r = run({}); r.fire('pointerdown'); ok(r.cl.length === 0, 'Clarity: касание раньше 5 с — ждёт'); r.wait(); ok(r.cl.length === 1, 'Clarity: касание было, потом 5 с → грузится');
r = run({ store: { chka_me: '1' } }); r.wait(); r.fire('touchstart'); ok(r.cl.length === 0 && r.timers.length === 0, 'Clarity: метка хозяина — не грузится и не ждёт');
r = run({ search: '?me' }); r.wait(); r.fire('touchstart'); ok(r.cl.length === 0, 'Clarity: ?me — не грузится');
r = run({ wd: true }); r.wait(); r.fire('touchstart'); ok(r.cl.length === 0, 'Clarity: webdriver — не грузится');
r = run({ host: 'localhost' }); r.wait(); r.fire('touchstart'); ok(r.cl.length === 0, 'Clarity: не chka.am — не грузится');
r = run({ tok: '' }); r.wait(); r.fire('touchstart'); ok(r.cl.length === 1, 'Clarity: не зависит от токена Cloudflare');
process.exit(bad ? 1 : 0);
