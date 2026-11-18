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
// ---- Демо-наклон приветствия (18.11, закат Кукурузника) ----
// Когда приветствие уходит, движок зовёт window.__demoTilt: РЕАЛЬНЫЙ setTimeout 250 мс → demoStart (наклон ±1 на 1,5 с виртуального времени,
// потом возврат к нулю по экспоненте curX += (0 - curX) * k), и РЕАЛЬНЫЙ setTimeout 2,6 с → подсказка кнопки. Момент старта относительно
// виртуальных часов зависит от скорости машины: демо успевает доиграть до снимка или нет → остаток наклона ~1e-5…1e-3 сдвигает рисунок на доли пикселя,
// и на контрастных краях (башня, точки-подсказки) снимки отличаются на 1–4 из 255 в нескольких пикселях (sunset-f2/f5 Кукурузника).
// Для снимков просмотрщика демо выключаем: __demoTilt остаётся неопределённым (присвоение движка игнорируется), onHide приветствия его не вызывает.
// Приветствие в снимки и так не берётся (удаляется), наклон дальше задаёт только сама проверка.
export const DEMO_OFF_SRC = `(() => { try { Object.defineProperty(window, '__demoTilt', { configurable: true, get() { return undefined; }, set() {} }); } catch (e) {} })();`;
// ---- Показ последнего кадра перед снимком (18.11, parade-mid / walk-1 / закат Кукурузника) ----
// Ставится ДО INIT_SCRIPT (он подменяет requestAnimationFrame). Состояние страницы у двух копий одинаковое (время, зерно, холст деталей и
// точки-подсказки — совпадали хеш в хеш), а снимки WebGL всё равно изредка расходились на 1–4/255 по краям башни: браузер ещё не вывел
// последний нарисованный кадр, и в снимок попадал предыдущий (фаза «дыхания» на 16 мс раньше — сдвиг ~0,01 px). gl.finish() ждёт только GPU.
// Решение: настоящие (не подменённые) requestAnimationFrame — два подряд: после них композитор точно показал последнее состояние холстов.
// Виртуальное время они не двигают. Страница в фоне/зависла — не ждём дольше 2 с (снимок всё равно сверяется строго).
export const PRESENT_SRC = `(() => {
  const nraf = window.requestAnimationFrame.bind(window);
  window.__presented = () => Promise.race([new Promise((r) => nraf(() => nraf(() => r(1)))), new Promise((r) => setTimeout(() => r(0), 2000))]);
})();`;
export const presented = (page) => page.evaluate(() => (window.__presented ? window.__presented() : 1));
// ---- Точки-подсказки: свежая растеризация перед снимком (18.11; те же 128 пикселей у трёх точек Кукурузника в parade-mid и «край точки» на закате) ----
// Состояние точек у двух копий одинаковое (transform и классы совпадали по хешу, кадры/холсты тоже), а края их тени (box-shadow 4px) и ореола
// Chrome растеризует по-разному — в зависимости от того, сколько раз и на каком положении слой точек успел перерастеризоваться по пути
// (коммиты композитора идут в РЕАЛЬНОМ времени, между кусками виртуального). Снимаем историю: прячем контейнер #hotspots, форсируем раскладку,
// возвращаем — слой точек строится заново сразу в итоговом положении; дальше обычное ожидание показа (presented). Состояние страницы не меняется.
export const REFRESH_DOTS_SRC = `(() => { window.__refreshDots = () => { const h = document.getElementById('hotspots'); if (!h) return 0; const d = h.style.display; h.style.display = 'none'; void h.offsetHeight; h.style.display = d; void h.offsetHeight; return h.children.length; }; })();`;
export const refreshDots = (page) => page.evaluate(() => (window.__refreshDots ? window.__refreshDots() : 0));
// ---- Панель ПК: свежая растеризация перед снимком (18.11; панель слева, x 33–35, y 866–877: «острый» угол карточки у нижнего края) ----
// Тот же класс, что у точек: состояние (DOM, стили, прокрутка) у копий одинаковое, а край карточки у среза панели Chrome иногда растеризует иначе
// ВСЕМ прогоном подряд (Ленин A pc: 24 снимка по 31 px, до 72/255; test-1 walk-1: 12 px, до 129/255), потом снова как у всех. Лечение — как у точек:
// прячем #panel, форсируем раскладку, возвращаем; прокрутки (scrollTop/Left) вложенных элементов запоминаем и возвращаем. Состояние страницы не меняется.
export const REFRESH_PANEL_SRC = `(() => { window.__refreshPanel = () => {
  const p = document.getElementById('panel'); if (!p) return 0;
  const sc = []; for (const e of [p, ...p.querySelectorAll('*')]) if (e.scrollTop || e.scrollLeft) sc.push([e, e.scrollTop, e.scrollLeft]);
  const d = p.style.display; p.style.display = 'none'; void p.offsetHeight; p.style.display = d; void p.offsetHeight;
  for (const [e, t, l] of sc) { e.scrollTop = t; e.scrollLeft = l; }
  return 1; }; })();`;
export const refreshPanel = (page) => page.evaluate(() => (window.__refreshPanel ? window.__refreshPanel() : 0));
// ---- Конечные CSS-анимации перед заморозкой (18.11, перо панели ПК: walk-1-after-welcome у test-1 и Ленина) ----
// Прогулка снимает страницу с живыми анимациями, а потом ставит стиль `animation:none` (__freezeAnimations). Анимации интерфейса (перо панели ~1,1 с,
// появление) идут по РЕАЛЬНОМУ времени: если заморозка попала в середину, а у другой копии — после конца, состояние «перо дорисовано» и «перо оборвано»
// отличается (в углу панели точка округлого окончания линии, 12 px с разницей до 129/255). Лечение: перед заморозкой ждём, пока КОНЕЧНЫЕ анимации
// (iterations не бесконечность) закончатся; бесконечные (пульсации) не ждём — их гасит заморозка. Потолок ожидания — maxMs, потом идём дальше (снимок сверяется строго).
export const finiteAnimationsRunning = (page) => page.evaluate(() => document.getAnimations().filter((a) => {
  try { return (a.playState === 'running' || a.pending) && a.effect.getComputedTiming().endTime !== Infinity; } catch (e) { return false; }
}).length);
export async function settleAnimations(page, { maxMs = 8000 } = {}) {
  const t0 = Date.now();
  while (Date.now() - t0 < maxMs) { if ((await finiteAnimationsRunning(page)) === 0) return true; await wait(50); }
  return false;
}
// ---- Часы суток страницы (18.11, собака Погоса / клипы-актёры по часам) ----
// Движок выбирает ролики-актёры «по часам»: clockHour() берёт new Date().getHours() (engine/viewer.js:1116; ?hour= его перекрывает, но в адресах проверки его нет).
// Копии A и B снимаются в РАЗНОЕ время (полный прогон ~45 мин): на границе часа набор подходящих роликов менялся, и у Погоса в day-f1 собака
// то с миской, то лежит (9 снимков; ещё walk у Ленина и кадры test-1). Лечение: new Date() без аргументов = фиксированный момент суток
// (час CLOCK_HOUR_DEFAULT, минуты 0, дата сегодняшняя). Date.now() НЕ трогаем (ждущие циклы страницы и подмена card_check опираются на него),
// Date с аргументами — как есть.
export const CLOCK_HOUR_DEFAULT = 12;
export const clockSrc = (hour = CLOCK_HOUR_DEFAULT) => `(() => {
  const D = Date, d0 = new D(); d0.setHours(${Number(hour)}, 0, 0, 0); const BASE = d0.getTime();
  const FD = function (...a) { if (!new.target) return new D(BASE).toString(); return a.length ? new D(...a) : new D(BASE); };
  FD.prototype = D.prototype; FD.UTC = D.UTC; FD.parse = D.parse; FD.now = D.now;
  window.Date = FD;
})();`;
