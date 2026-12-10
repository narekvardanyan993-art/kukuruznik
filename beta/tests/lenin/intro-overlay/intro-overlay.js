/* chka.am — приветствие «время идёт назад к году здания» отдельным слоем поверх страницы (прототип, Нарек 09.12 14:37). Для Кукурузника и Ленина на
   замороженном engine-k: движок не трогается ни байтом, слой ложится сверху и уходит сам. На живое и в сборку живых страниц НЕ подключено — ждёт «да» Нарека.
   Подключение (одна строка в <head> страницы здания, путь — от страницы):
     <script src="../assets/intro-overlay/intro-overlay.js" data-building="kukuruznik" defer></script>      (lenin — data-building="lenin")
   Рядом лежат intro-overlay.css и рисунки часов Gemini (clock-dial.webp, clock-hour.webp, clock-minute.webp; геометрия — clock.json; режет tools/stanok_intro.mjs --mode assets).
   Как в e2.0.89: старинные часы идут НАЗАД, годы катятся от 2026 к году здания и встают, подпись года, название, «Добро пожаловать» на языке посетителя,
   мелко chka.am; потом бумага тает — под ней сама страница (уход не ждёт её загрузки: под слоем — своя загрузка engine-k) (карандаша нет: у engine-k нет геометрии сцены для совмещения). ≈ 4,8 с; касание — сразу к странице.
   Один раз за визит — та же метка, что у e2 (localStorage chka-visit, 30 мин): внутри визита слой не показывается вовсе.
   Проверки и ролики: ?introrec=1 — всё на паузе, window.__chkaIntro.seek(мс); ?introfirst=1 — показать, даже если визит идёт. */
(function () {
  var me = document.currentScript, q = location.search;
  if (!me || !document.body || !document.body.animate) { if (me && !document.body) document.addEventListener('DOMContentLoaded', function () { run(me); }); return; }
  run(me);
  function run(me) {
    if (!document.body.animate || document.getElementById('chkaIntro')) return;
    var BASE = me.src.replace(/[^/]*$/, ''), ID = me.getAttribute('data-building') || '';
    var DATA = {     // год — по источникам здания; подпись — что это за год
      kukuruznik: { year: 1979, label: { hy: 'կառուցվել է', ru: 'построен', en: 'built' }, name: { hy: 'Կուկուռուզնիկ', ru: 'Кукурузник', en: 'Kukuruznik' } },
      lenin: { year: 1940, label: { hy: 'բացվել է', ru: 'открыт', en: 'unveiled' }, name: { hy: 'Լենինի արձանը', ru: 'Памятник Ленину', en: 'Lenin Monument' } }
    };
    var B = window.CHKA_INTRO || DATA[ID]; if (!B) return;
    var REC = /[?&]introrec=1(&|$)/.test(q), VK = 'chka-visit', VISIT = 30 * 60 * 1000, last = 0, RM = false;
    try { last = +localStorage.getItem(VK) || 0; } catch (e) { last = 0; }
    var inVisit = last && Date.now() - last >= 0 && Date.now() - last < VISIT;
    function mark() { try { localStorage.setItem(VK, String(Date.now())); } catch (e) { /* без памяти */ } }
    if (!REC) { mark(); setInterval(function () { if (document.visibilityState !== 'hidden') mark(); }, 60000); addEventListener('pagehide', mark); document.addEventListener('visibilitychange', mark); }
    if (inVisit && !REC && !/[?&]introfirst=1(&|$)/.test(q)) return;     // внутри визита — без приветствия
    try { RM = matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { /* старый браузер */ }
    var lang = (function () {     // тот же порядок, что E2_langPick (docs/ANIMATION.md «Язык посетителя»)
      var ok = function (v) { return ['hy', 'ru', 'en'].indexOf(v) >= 0; }, m = /[?&]lang=(hy|ru|en)(&|$)/.exec(q), v = null, i, ls;
      if (m) return m[1];
      try { v = localStorage.getItem('chka-lang'); } catch (e) { v = null; }
      if (ok(v)) return v;
      if (/[?&](utm_source|src)=(tiktok|instagram|facebook|youtube|pinterest)(&|$)/.test(q)) return 'hy';
      try { if (Intl.DateTimeFormat().resolvedOptions().timeZone === 'Asia/Yerevan') return 'hy'; } catch (e) { /* без Intl */ }
      ls = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || ''];
      for (i = 0; i < ls.length; i++) { v = String(ls[i] || '').slice(0, 2).toLowerCase(); if (ok(v)) return v; }
      return 'hy';
    })();
    var pick = function (o) { return typeof o === 'string' ? o : (o && (o[lang] || o.hy || o.ru || o.en)) || ''; };
    var W = { hy: 'Բարի գալուստ', ru: 'Добро пожаловать', en: 'Welcome' }, TODAY = { hy: 'այսօր', ru: 'сегодня', en: 'today' };
    var Y0 = REC ? 2026 : Math.max(2026, new Date().getFullYear()), YEAR = Math.round(+B.year);
    var STOPS = (Y0 - YEAR > 8 ? [Y0, YEAR + Math.round((Y0 - YEAR) * 0.42), YEAR + Math.round((Y0 - YEAR) * 0.12), YEAR] : [Y0, YEAR]).map(String);
    var OUT = 'cubic-bezier(0.16, 1, 0.3, 1)', SOFT = 'cubic-bezier(0.45, 0, 0.25, 1)', SPIN = 'cubic-bezier(0.12, 0.7, 0.16, 1)', SETTLE = 'cubic-bezier(0.22, 0.8, 0.24, 1)';
    var ACT = RM ? 1900 : 3300, LEAVE = RM ? 900 : 1500, MOVE = !RM;
    var GEO = { hour: { w: 0.07045, h: 0.35227, ox: 0.03478, oy: 0.31925 }, minute: { w: 0.06136, h: 0.45455, ox: 0.03082, oy: 0.42332 } };     // clock.json
    var css = document.createElement('link'); css.rel = 'stylesheet'; css.href = BASE + 'intro-overlay.css'; document.head.appendChild(css);
    var root = document.createElement('div'), acts = [], leaves = [], state = 'wait', T = {}, wait = [];
    root.id = 'chkaIntro'; root.setAttribute('aria-hidden', 'true'); root.style.opacity = '0';     // до стиля — не мигать голым текстом
    function el(tag, cls, par, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; (par || root).appendChild(e); return e; }
    function A(e, kf, t, d, ease, list) {
      var a = e.animate(kf, { delay: Math.round(t || 0), duration: Math.max(1, Math.round(d)), easing: ease || OUT, fill: list === leaves ? 'forwards' : 'both' });
      (list || acts).push(a); a.pause(); return a;
    }
    el('div', 'bg'); var g = el('div', 'glow'), mid = el('div', 'mid'), k = el('div', 'clk', mid), ft = el('div', 'ft', null, 'chka.am'), d = new Date(), i;
    var m0 = d.getMinutes() * 6 + d.getSeconds() * 0.1, h0 = (d.getHours() % 12) * 30 + m0 / 12;
    if (REC) { m0 = 60; h0 = 305; }
    el('i', 'csh', k); var brs = el('i', 'brs', k), dial = el('img', 'dial', k), shn = el('i', 'shn', k), hs = el('div', 'hw sh', k), hw = el('div', 'hw', k), gls = el('i', 'gls', k);
    dial.alt = ''; dial.src = BASE + 'clock-dial.webp'; wait.push(dial);
    var hand = function (par, n) {
      var G = GEO[n], e = el('img', n, par), s = e.style; e.alt = ''; e.src = BASE + 'clock-' + n + '.webp'; wait.push(e);
      s.left = (50 - G.ox * 100) + '%'; s.top = (50 - G.oy * 100) + '%'; s.width = (G.w * 100) + '%'; s.height = (G.h * 100) + '%';
      s.transformOrigin = (G.ox / G.w * 100) + '% ' + (G.oy / G.h * 100) + '%'; return e;
    };
    var hands = [[hand(hs, 'hour'), h0, -120], [hand(hs, 'minute'), m0, -1440], [hand(hw, 'hour'), h0, -120], [hand(hw, 'minute'), m0, -1440]];
    var cap = el('div', 'cap', mid), cap0 = el('b', '', cap, TODAY[lang]), cap1 = el('b', '', cap, pick(B.label)), yr = el('div', 'yr', mid);
    var rule = el('div', 'rule', mid), nm = el('div', 'nm', mid, pick(B.name)), hi = el('div', 'hi', mid, W[lang]);
    var H = 1.36, SEG = STOPS.length === 4 ? [[260, 560], [860, 520], [1420, 760]] : [[400, 1500]], pos = [], cols = [], TOT, kk, j;
    for (i = 0; i < 4; i++) {
      var col = el('div', 'col', yr), s = [STOPS[0][i]], p = [0];
      for (kk = 1; kk < STOPS.length; kk++) { var a0 = +s[s.length - 1], b0 = +STOPS[kk][i], n0 = (a0 - b0 + 10) % 10; for (j = 1; j <= n0; j++) s.push(String((a0 - j + 10) % 10)); p.push(s.length - 1); }
      s.forEach(function (dg) { el('span', '', col, dg); }); cols.push(col); pos.push(p);
    }
    TOT = SEG[SEG.length - 1][0] + SEG[SEG.length - 1][1] + 3 * 45 + 1;
    A(g, [{ opacity: 0, transform: 'scale(0.9)' }, { opacity: 1, transform: 'scale(1)' }], 0, MOVE ? 1600 : 500, SOFT);
    A(k, [{ opacity: 0, transform: 'scale(0.96)' }, { opacity: 1, transform: 'scale(1)' }], 0, MOVE ? 640 : 500, OUT);
    A(gls, [{ opacity: 0 }, { opacity: 1 }], 120, 600, SOFT);
    A(brs, [{ opacity: 0 }, { opacity: 1, offset: 0.45 }, { opacity: 0.5 }], 200, MOVE ? 2400 : 500, SOFT);
    A(shn, [{ opacity: 0, transform: 'rotate(-30deg)' }, { opacity: 1, transform: 'rotate(-6deg)', offset: 0.3 }, { opacity: 0.8, transform: 'rotate(24deg)' }], 0, MOVE ? 3200 : 1, SOFT);
    hands.forEach(function (h) {
      if (MOVE) A(h[0], [{ transform: 'rotate(' + h[1] + 'deg)' }, { transform: 'rotate(' + (h[1] + h[2]) + 'deg)' }], 80, 1980, SPIN);
      else h[0].style.transform = 'rotate(' + (h[1] + h[2]) + 'deg)';
    });
    A(yr, [{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'translateY(0)' }], 0, 460, OUT);
    cols.forEach(function (col, ci) {
      var fin = 'translateY(' + (-pos[ci][STOPS.length - 1] * H) + 'em)';
      if (!MOVE) { col.style.transform = fin; return; }
      var kf = [{ transform: 'translateY(0)', offset: 0, easing: 'linear' }], dl = (3 - ci) * 45;
      SEG.forEach(function (sg, kx) {
        kf.push({ transform: 'translateY(' + (-pos[ci][kx] * H) + 'em)', offset: (sg[0] + dl) / TOT, easing: kx === SEG.length - 1 ? SETTLE : SOFT });
        kf.push({ transform: 'translateY(' + (-pos[ci][kx + 1] * H) + 'em)', offset: Math.min(1, (sg[0] + dl + sg[1]) / TOT), easing: 'linear' });
      });
      kf.push({ transform: fin, offset: 1 });
      A(col, kf, 0, TOT, 'linear');
    });
    if (MOVE) A(cap0, [{ opacity: 0 }, { opacity: 1, offset: 0.3 }, { opacity: 1, offset: 0.72 }, { opacity: 0 }], 100, 800, SOFT);
    A(cap1, [{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'translateY(0)' }], MOVE ? 2140 : 0, MOVE ? 520 : 500, SOFT);
    A(rule, [{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], MOVE ? 120 : 0, MOVE ? 640 : 1, OUT);
    A(nm, [{ opacity: 0, transform: 'translateY(8px)', filter: 'blur(4px)' }, { opacity: 1, transform: 'translateY(0)', filter: 'blur(0px)' }], MOVE ? 2180 : 0, MOVE ? 640 : 500, OUT);
    A(hi, [{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'translateY(0)' }], MOVE ? 2420 : 100, 560, SOFT);
    A(ft, [{ opacity: 0 }, { opacity: 1 }], MOVE ? 2520 : 100, 640, SOFT);
    // уход: надписи и часы тают, следом бумага — под ней сама страница
    function leave(delay, LV) {
      [g, mid, ft].forEach(function (e) { A(e, [{ opacity: 1 }, { opacity: 0 }], delay, Math.round(LV * 0.42), SOFT, leaves); });
      return A(root, [{ opacity: 1 }, { opacity: 1, offset: 0.14 }, { opacity: 0 }], delay, LV, SOFT, leaves);
    }
    function gone() { if (root.parentNode) root.parentNode.removeChild(root); state = 'gone'; T.gone = Math.round(performance.now()); }
    var fin = null;
    function go(k, at, now) {     // уход: бумага тает, под ней страница (со своей загрузкой, если ещё грузится); at — миг старта по часам документа
      if (state === 'leave' || state === 'gone') return;
      leaves.forEach(function (a) { a.cancel(); }); leaves.length = 0;
      state = 'leave'; T.leave = Math.round(performance.now()); if (at == null || now) root.style.pointerEvents = 'none';     // запланированный уход — касание ещё работает
      T.lv = k ? Math.round(LEAVE * k) : LEAVE; var me = fin = leave(0, T.lv), end = function () { if (fin === me) gone(); };     // отменённый касанием уход узел не снимает
      if (now) at = (document.timeline && document.timeline.currentTime) || performance.now();     // касание: старт по часам документа — занятый кадр (страница под слоем грузится) уход не сдвигает
      leaves.forEach(function (a) { a.play(); if (at != null) { try { a.startTime = at; } catch (e) { /* без startTime — сразу */ } } });
      me.ready.then(function () { if (fin === me) T.start = Math.round(me.startTime); }); me.finished.then(end, end);     // start + lv — видимый конец (по часам анимаций)
    }
    document.body.appendChild(root);
    css.onload = function () { root.style.opacity = ''; };
    setTimeout(function () { root.style.opacity = ''; }, 300);
    var start = function () {
      if (state !== 'wait') return;
      root.style.opacity = ''; state = 'act'; T.go = Math.round(performance.now());
      if (REC) { state = 'rec'; leave(ACT, LEAVE); return; }
      acts.forEach(function (a) { a.play(); });
      // уход ставится сразу, на конец действия по часам анимаций: пока страница под слоем грузит движок, главный поток занят, и уход по таймеру опаздывал на 0,7 с
      var at = ((document.timeline && document.timeline.currentTime) || performance.now()) + ACT;
      go(0, at); state = 'act';
    };
    Promise.race([Promise.all(wait.map(function (e) { return e.decode ? e.decode().catch(function () {}) : Promise.resolve(); })),
      new Promise(function (r) { setTimeout(r, REC ? 20000 : 900); })]).then(start);
    root.addEventListener('pointerdown', function (e) {     // касание — сразу к странице
      e.preventDefault(); T.skip = Math.round(performance.now());
      if (state === 'act' || state === 'wait') { acts.forEach(function (a) { a.finish(); }); state = 'hold'; go(0.3, null, true); }
      else if (state === 'leave' && fin) leaves.forEach(function (a) { a.updatePlaybackRate ? a.updatePlaybackRate(2.5) : (a.playbackRate = 2.5); });
    }, { passive: false });
    window.__chkaIntro = { lang: lang, year: YEAR, stops: STOPS, state: function () { return state; }, ready: function () { return state === 'rec'; },
      total: function () { return ACT + LEAVE; }, act: function () { return ACT; }, t: T,
      seek: function (ms) { acts.concat(leaves).forEach(function (a) { a.pause(); a.currentTime = ms; }); } };
  }
})();
