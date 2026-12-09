// Уборка рабочего Chrome 9222: вкладки соцсетей (tiktok / instagram / youtube / facebook) → about:blank, без фокуса и без закрытия окна.
// Вызывает chrome_guard.sh, когда ни одна задача не идёт (ролики крутятся всю ночь — Нарек 09.12). Печатает число переведённых вкладок.
const BASE = 'http://127.0.0.1:9222';
const BAD = /^https?:\/\/([^/]*\.)?(tiktok\.com|instagram\.com|youtube\.com|youtu\.be|facebook\.com)\//i;
let n = 0;
try {
  const list = await (await fetch(BASE + '/json/list', { signal: AbortSignal.timeout(4000) })).json();
  for (const t of list) {
    if (t.type !== 'page' || !BAD.test(t.url || '')) continue;
    await new Promise((res) => {
      const ws = new WebSocket(t.webSocketDebuggerUrl);
      const done = () => { try { ws.close(); } catch {} res(); };
      ws.onopen = () => ws.send(JSON.stringify({ id: 1, method: 'Page.navigate', params: { url: 'about:blank' } }));
      ws.onmessage = () => { n++; done(); };
      ws.onerror = done; setTimeout(done, 5000);
    });
  }
} catch { /* 9222 молчит — убирать нечего */ }
console.log(n);
