// Ожидание детерминированного состояния подписи кадра (#frameCap, ПК) перед снимком защитной проверки.
// Причина (18.11): при смене языка/кадра движок гасит подпись и возвращает её по РЕАЛЬНОМУ setTimeout 280 мс (capSet, e1.54);
// виртуальное время проверки его не двигает — снимок попадал то до, то после (walk-7-lang-ru: плашка на B есть, на A нет).
// Здесь: крутим виртуальные кадры (чтобы capStep сработал) и ждём, пока (класс on + текст) не стоят неизменно дольше таймера —
// без фиксированного sleep «на глаз»; сравнение снимков не ослаблено. На телефоне #frameCap скрыт (display:none) — выходим сразу.
export const CAP_TIMER_MS = 280;                 // capSet в engine/ и engine-k/ (не правятся)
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
