// Ожидание детерминированного состояния подписи кадра (#frameCap, ПК) перед снимком защитной проверки.
// Причина (18.11): при смене языка/кадра движок гасит подпись и возвращает её по РЕАЛЬНОМУ setTimeout 280 мс (capSet, e1.54);
// виртуальное время проверки его не двигает — снимок попадал то до, то после (walk-7-lang-ru: плашка на B есть, на A нет).
// Здесь: крутим виртуальные кадры (чтобы capStep сработал) и ждём, пока (класс on + текст) не стоят неизменно дольше таймера —
// без фиксированного sleep «на глаз»; сравнение снимков не ослаблено. На телефоне #frameCap скрыт (display:none) — выходим сразу.
// ---- Math.random проверки: ДВА потока (18.11) ----
// Раньше один поток на всё: любой вызов Math.random из настоящего таймера/события между двумя evaluate (а их у страниц хватает:
// видео-клипы, искры кнопки, подсказки) сдвигал последовательность, из которой кадры берут дым парада, листья порыва и т.п. —
// снимок попадал то в один вариант, то в другой (parade-late у Кукурузника, walk-1 у Погоса). Теперь внутри __advance (виртуальные
// кадры) Math.random идёт из потока A, всё остальное — из потока B; от настоящего времени зависит только B, а на картинку влияет A.
// Код — строкой, чтобы ставить через evaluateOnNewDocument и гонять в тесте (vm). window.__rndAdv(f) — выполнить f «внутри кадров».
export const RANDOM_SRC = `(() => {
  let a = 12345, b = 54321, depth = 0;
  const mix = (s) => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return [s, ((t ^ t >>> 14) >>> 0) / 4294967296]; };
  window.__seed = (n) => { a = n | 0; b = (n ^ 0x5bd1e995) | 0; };
  window.__rndAdv = (f) => { depth++; try { return f(); } finally { depth--; } };
  Math.random = () => { let r; if (depth) { r = mix(a); a = r[0]; } else { r = mix(b); b = r[0]; } return r[1]; };
})();`;
// ---- Картинки-спрайты движка и виртуальное время (18.11) ----
// Движок берёт картинки лениво, из самих кадров (new Image() в leafStep/bldSprite/spImg…), а грузятся они в РЕАЛЬНОМ времени.
// Код вроде «if (!ims.some(Boolean)) return» молча пропускает событие, пока картинки не пришли: гроздь листьев порыва (Погос walk-1)
// появлялась или нет в зависимости от скорости загрузки. Лечение: виртуальное время идёт короткими кусками (CHUNK_MS, кратно 16 мс),
// и между кусками ждём, пока все созданные страницей new Image() догрузятся. Картинка может прийти только на границе куска →
// состояние страницы зависит лишь от номера куска, а не от скорости диска/сети. Число кадров то же: сумма кусков = ceil(ms/16).
export const IMAGES_SRC = `(() => {
  const Orig = window.Image, all = [];
  const Wrapped = function (w, h) { const i = arguments.length ? new Orig(w, h) : new Orig(); all.push(i); return i; };
  Wrapped.prototype = Orig.prototype;
  window.Image = Wrapped;
  // видео-клипы (актёры/синемаграф: document.createElement('video')) тоже грузятся и перематываются в реальном времени —
  // пока клип не готов (readyState < 2) или ещё перематывается, кадр не берёт его в текстуру, а mvBusy() держит снимок
  const vids = [], ce = document.createElement.bind(document);
  document.createElement = function (tag) { const e = ce.apply(null, arguments); if (String(tag).toLowerCase() === 'video') vids.push(e); return e; };
  window.__imgPending = () => {
    let n = 0;
    for (const i of all) if ((i.currentSrc || i.src) && !i.complete) n++;
    for (const v of vids) if (v.getAttribute('src') && !v.error && v.preload !== 'none' && (v.readyState < 2 || v.seeking)) n++;
    return n;
  };
})();`;
export const CHUNK_MS = 96;
export async function advanceSettled(page, ms, { chunk = CHUNK_MS, maxWaitMs = 15000 } = {}) {
  let left = Math.ceil(ms / 16) * 16;
  const drain = async (pend) => {   // картинки, запрошенные до этого куска (в т.ч. при загрузке страницы), должны быть на месте
    const t0 = Date.now();
    while (pend > 0) {
      if (Date.now() - t0 > maxWaitMs) throw new Error(`картинки движка не догрузились за ${maxWaitMs / 1000} с (ждут ${pend})`);
      await wait(20);
      pend = await page.evaluate(() => (window.__imgPending ? window.__imgPending() : 0));
    }
  };
  await drain(await page.evaluate(() => (window.__imgPending ? window.__imgPending() : 0)));
  while (left > 0) {
    const step = Math.min(chunk, left); left -= step;
    await drain(await page.evaluate((m) => { window.__advance(m); return window.__imgPending ? window.__imgPending() : 0; }, step));
  }
}
export const CAP_TIMER_MS = 280;               // capSet в engine/ и engine-k/ (не правятся)
export const CAP_STABLE_MS = CAP_TIMER_MS + 200; // стоим неизменно дольше таймера с запасом
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
// Виртуальные кадры тут НЕ крутим: их число зависит от реального времени и сдвигало бы фазу дыхания/ветра между копиями (проверено 18.11).
export async function settleCaption(page, { maxMs = 6000 } = {}) {
  const read = () => page.evaluate(() => {
    const e = document.getElementById('frameCap'); if (!e || getComputedStyle(e).display === 'none') return null;
    return (e.classList.contains('on') ? '1|' : '0|') + e.textContent;
  });
  if ((await read()) === null) return true;
  const t0 = Date.now(); let last = null, since = Date.now();
  while (Date.now() - t0 < maxMs) {
    const cur = await read();
    if (cur !== last) { last = cur; since = Date.now(); }
    else if (Date.now() - since >= CAP_STABLE_MS) return true;
    await wait(40);
  }
  return false;
}
