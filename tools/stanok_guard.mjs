// Сторож Chrome для скриптов станка (stanok_g1/g7/g10/g12/px/look/perf.mjs).
// Беда (16.11): puppeteer запускает Chrome отдельной группой процессов (detached), поэтому убитый по таймауту
// stanok.py оставлял живой node и headless Chrome-сироту, а следующий прогон ждал вечно.
// guard(browser):
//   • SIGTERM / SIGINT / SIGHUP → сразу SIGKILL процессу Chrome и выход с кодом 124;
//   • дедлайн STANOK_DEADLINE_S (секунды; ставит stanok.py) → тот же выход с сообщением «ТАЙМАУТ», а не вечное ожидание;
//   • выход node по любой причине → Chrome убит (process.on('exit')).
export function guard(browser, name = 'stanok') {
  const proc = browser && browser.process ? browser.process() : null;
  const killChrome = () => { try { if (proc && proc.exitCode === null && !proc.killed) proc.kill('SIGKILL'); } catch (e) { /* уже нет */ } };
  const die = (why) => { console.log(`${name}: ${why} — Chrome закрыт`); killChrome(); process.exit(124); };
  for (const s of ['SIGTERM', 'SIGINT', 'SIGHUP']) process.on(s, () => die('остановлен сигналом ' + s));
  process.on('exit', killChrome);
  const dl = +process.env.STANOK_DEADLINE_S;
  if (dl > 0) setTimeout(() => die(`ТАЙМАУТ ${dl} с`), dl * 1000).unref();
  return killChrome;
}

// Номера касаний (B31, 19.12): puppeteer даёт каждому касанию новый номер (1, 2, 3 …) на всю жизнь страницы, а Chrome 161+
// принимает номер точки касания только меньше 32 — на 32-м касании гейт падал «TouchPoint id '32' is out of valid range» (G7, облако).
// tap — это касание и сразу отпускание, одновременных касаний в гейтах нет, поэтому номера идут по кругу 1…16. Пороги не трогаются.
export function touchIds(page) {
  const ts = page && page.touchscreen;
  if (ts && typeof ts.idGenerator === 'function') { let i = 0; ts.idGenerator = () => (i++ % 16) + 1; }
  return page;
}
