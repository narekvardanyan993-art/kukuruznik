// Уборка рабочего Chrome 9222 (зовёт chrome_guard.sh, когда ни одна задача не идёт; Нарек 09.12):
//  1) вкладки соцсетей с роликами (tiktok / instagram / youtube / facebook) — ЗАКРЫТЬ (/json/close), не переводить на about:blank;
//  2) лишние about:blank и заставки — закрыть; остаётся одна ЗАСТАВКА «Музей сегодня» (file://…/idle/index.html, её собирает tools/idle_board.py)
//     и только если других вкладок нет: последняя вкладка — заставка, а не about:blank (Нарек 11.12).
// Окно не закрываем и не активируем: если закрытие оставило бы окно без вкладок — заранее заводим заставку (фоном, /json/new).
// Печатает число закрытых вкладок.
const BASE = 'http://127.0.0.1:9222';
const IDLE = 'file:///Users/narekvardanyan/chka-helper/idle/index.html'; // заставка музея вместо пустой вкладки (Нарек 10.12)
const BAD = /^https?:\/\/([^/]*\.)?(tiktok\.com|instagram\.com|youtube\.com|youtu\.be|facebook\.com)\//i;
let n = 0;
const get = (p) => fetch(BASE + p, { signal: AbortSignal.timeout(4000) });
try {
  const pages = () => get('/json/list').then((r) => r.json()).then((l) => l.filter((t) => t.type === 'page'));
  const list = await pages();
  const close = async (t) => { await get('/json/close/' + t.id).catch(() => {}); n++; };
  const social = list.filter((t) => BAD.test(t.url || ''));
  const isBlank = (t) => (t.url || '') === 'about:blank' || (t.url || '') === IDLE;
  const blanks = list.filter(isBlank).sort((a, b) => (b.url === IDLE) - (a.url === IDLE)); // заставка первой — её и оставляем
  const others = list.length - social.length - blanks.length; // чужие вкладки (сервисы) — не трогаем
  if (!others && !blanks.some((t) => t.url === IDLE) && (blanks.length || social.length)) { // нет заставки — заводим, пустые about:blank закроются ниже
    await fetch(BASE + '/json/new?' + IDLE, { method: 'PUT', signal: AbortSignal.timeout(4000) }).catch(() => {});
    const fresh = (await pages()).filter(isBlank);
    blanks.splice(0, blanks.length, ...fresh.sort((a, b) => (b.url === IDLE) - (a.url === IDLE)));
  }
  for (const t of social) await close(t);
  const keep = others ? 0 : 1; // есть другие вкладки — пустые не нужны; иначе одна пустая
  for (const t of blanks.slice(keep)) await close(t);
} catch { /* 9222 молчит — убирать нечего */ }
console.log(n);
