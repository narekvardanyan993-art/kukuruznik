/* Имя живёт только в ссылке после «#» (на сервер браузер эту часть не шлёт). Файл отдельный и первый: встроенный скрипт браузер подписал бы полным адресом. Читаем её здесь, ДО счётчика, и сразу убираем из адреса:
   ни счётчик, ни запись визитов имени не увидят. Перезагрузка страницы не теряет открытку — она лежит в history.state. */
window.NY = (function () {
  var h = location.hash.slice(1), st = null, d = document.documentElement, L = ['hy', 'ru', 'en'], l;
  try { st = history.state && history.state.ny; } catch (e) {}
  if (h) { st = h; try { history.replaceState({ ny: h }, '', location.pathname + location.search); } catch (e) {} }
  // браузер ещё раз хранит полный адрес в замерах загрузки (performance) — счётчику отдаём его тоже без хвоста
  try {
    var E = PerformanceEntry.prototype, g = Object.getOwnPropertyDescriptor(E, 'name').get, cut = function (s) { return String(s).split('#')[0]; };
    Object.defineProperty(E, 'name', { configurable: true, enumerable: true, get: function () { return cut(g.call(this)); } });
    [E, window.PerformanceResourceTiming && PerformanceResourceTiming.prototype, window.PerformanceNavigationTiming && PerformanceNavigationTiming.prototype].forEach(function (P) {
      if (!P || !Object.prototype.hasOwnProperty.call(P, 'toJSON')) return; var j = P.toJSON; P.toJSON = function () { var o = j.call(this); if (o && o.name) o.name = cut(o.name); return o; };
    });
  } catch (e) {}
  var c = null, m = /^k([\w-]{2,400})1$/.exec(st || '');
  if (m) try {
    var bin = atob(m[1].replace(/-/g, '+').replace(/_/g, '/')), u = new Uint8Array(bin.length), i;
    for (i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    var p = new TextDecoder('utf-8', { fatal: true }).decode(u).split('\n');
    if ('abcf'.indexOf(p[0][0]) >= 0 && p[1]) c = { s: p[0][0] === 'c' ? 'b' : p[0][0], l: L[+p[0][1]] || 'hy', to: p[1], from: p[2] || '' };
  } catch (e) {}
  l = (location.search.match(/[?&]lang=(hy|ru|en)/) || [])[1];
  try { l = l || localStorage.getItem('chka-lang'); } catch (e) {}
  if (L.indexOf(l) < 0) l = c ? c.l : 'hy';
  d.lang = l; d.className = c ? 'get' : 'send';
  return { card: c, lang: l, langs: L };
})();
