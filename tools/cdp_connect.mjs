// Общее подключение браузерных скриптов к рабочему Chrome «C» (CDP, порт 9222).
//   const browser = await connectCDP(chromium, url?, { tries, timeout });  // кидает Error с настоящей причиной
// Зачем: прежний `catch { die('нет рабочего Chrome') }` глотал причину. 09.12 14:09 причина была не в сети и не в launchd:
//   Chrome (запущенный хелпером) на Browser.setDownloadBehavior отвечает «Browser context management is not supported»,
//   а connectOverCDP шлёт эту команду при подключении. Лечится опцией noDefaults (не трогать настройки скачивания контекста).
// Порядок: обычное подключение (поведение скачивания как раньше) → если Chrome отверг управление контекстом, то noDefaults;
//   прочие сбои (сокет ещё не поднялся) — повтор с паузой. Ошибка наружу содержит текст последней настоящей ошибки.
export async function connectCDP(chromium, url = process.env.CDP || 'http://127.0.0.1:9222', { tries = 3, timeout = 15000, pauseMs = 2000 } = {}) {
  let last;
  for (let i = 1; i <= tries; i++) {
    for (const extra of [{}, { noDefaults: true }]) {
      try { return await chromium.connectOverCDP(url, { timeout, ...extra }); }
      catch (e) {
        last = e;
        // только «контекстами управлять нельзя» ведёт ко второй попытке с noDefaults; иное — сразу к повтору с паузой
        if (extra.noDefaults || !/context management/i.test(String(e?.message))) break;
      }
    }
    if (i < tries) await new Promise((r) => setTimeout(r, pauseMs * i));
  }
  const why = String(last?.message || last).split('\n')[0];
  throw new Error(`нет подключения к Chrome ${url} за ${tries} попытки: ${why}`);
}
