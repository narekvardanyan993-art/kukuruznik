// Проверка assets/chka-count.js без браузера: метка ?me / ?me=0, webdriver, чужой хост, токен. Запуск: node tools/test_chka_count.mjs
import fs from 'node:fs'; import vm from 'node:vm';
const code = fs.readFileSync(new URL('../assets/chka-count.js', import.meta.url), 'utf8');
let bad = 0; const ok = (c, t) => { console.log((c ? 'OK    ' : 'ОШИБКА ') + t); if (!c) bad++; };
function run({ search = '', host = 'chka.am', wd = false, store = {}, tok = 'a'.repeat(32), lang = 'ru', brokenStore = false }) {
  const added = [], notes = [];
  const body = { appendChild: (e) => notes.push(e.textContent) };
  const ls = brokenStore ? { getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); }, removeItem() { throw new Error('x'); } }
    : { getItem: (k) => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: (k) => { delete store[k]; } };
  const el = () => { const a = {}; return { style: {}, setAttribute: (k, v) => { a[k] = v; }, getAttribute: (k) => a[k], remove() {} }; };
  const sandbox = { location: { search, hostname: host }, navigator: { webdriver: wd }, localStorage: ls, setTimeout: () => 0,
    document: { currentScript: { getAttribute: (k) => (k === 'data-token' && tok ? tok : null) }, body, documentElement: { getAttribute: () => lang },
      createElement: () => { const e = el(); e.textContent = ''; return e; }, head: { appendChild: (e) => added.push(e) }, addEventListener() {} } };
  vm.runInNewContext(code, sandbox);
  return { loaded: added.length, store, notes, src: added[0] && added[0].src, cfg: added[0] && added[0].getAttribute('data-cf-beacon') };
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
process.exit(bad ? 1 : 0);
