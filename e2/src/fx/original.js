// fx/original.js — «Фото» (e2.0.90, Нарек 09.12 20:25): сравнение «фото → рисунок» ползунком ПРЯМО НА КАРТИНКЕ ЗДАНИЯ.
// Кнопка меню (значок-фотоаппарат, подпись при касании «Фото» / «Լուսանկար» / «Photo»; на кадре без снимка погашена — «Фото нет») включает режим:
// меню уходит, от левого края по сцене проходит тонкая светлая линия с ручкой, за ней — архивное фото, по которому сделан рисунок.
// Слева от линии — фото, справа — наш рисунок (как «Разрез» на карточках главной: «фото → рисунок»). Линию водят пальцем туда-сюда (за ручку, за саму линию или протяжкой вбок в любом месте; ← → на ПК).
// Место фото (e2.0.90): фото закрывает всю сцену, как рисунок («cover»), и его ТОЧКА ЦЕНТРА (effects.original.photo.center — место на фото,
// то же, что в середине рисунка; станок: stanok.py original --center) стоит там, где на экране середина рисунка (E2.Stage.project); если так
// остаётся пустой край — фото сдвигается ровно настолько, чтобы его не было. Сцена на это время «на паузе» (E2.Stage.hold): наклон плавно к нулю,
// «дыхание» гаснет, осадки и тучи стоят, ветер замирает (fx/wind.js) — фото и рисунок совпадают без дрожи.
// Выход — бирка меню («Закрыть»), касание вне ручки и линии, смах вниз, Esc, смена кадра. Свайп кадров в режиме выключен (core/ui.js swipeOff) —
// протяжка вбок двигает только линию. Сверху — стеклянная табличка «Фото · 1927». e2.0.91 (Нарек 09.12 21:04): источника на сцене НЕТ — ни ссылки
// на чужой сайт, ни строки автора/архива; источник и автор каждого снимка — только на странице со всеми фотографиями (история здания, cfg.links.history).
// Фото — DOM поверх сцены (документ рядом с рисунком, кодом не рисуется), грузится только по нажатию. Время — только E2.Clock (проверки с ?vt=1).
// Прежние подачи: e2.0.29 шторка-карандаш и фото на бумаге; e2.0.30–0.31 фото вписано в экран по центру, рисунок слева (линия на 60 % — сохранено);
// e2.0.80 кнопка «До и после» со словом (слово больше не используется). Красные случаи G20: ?break=orig-shift — фото сдвинуто на четверть
// экрана (край пустой, точка центра не на месте), ?break=orig-small — фото вдвое меньше сцены.
E2.Orig = (function () {
  var T = {
    title: { hy: 'Լուսանկար', ru: 'Фото', en: 'Photo' }, drawing: { hy: 'նկար', ru: 'рисунок', en: 'drawing' }, photo: { hy: 'լուսանկար', ru: 'фото', en: 'photo' },
    approx: { hy: 'մոտ ', ru: 'около ', en: 'c. ' },
    drag: { hy: 'Տեղաշարժեք գիծը', ru: 'Двигайте линию', en: 'Drag the line' }
  };
  var cfg = null, root = null, side = null, img = null, line = null, knob = null, plate = null, pT = null, pC = null, tagL = null, tagR = null;
  var on = false, fr = -1, cut = 0, target = 0, closing = false, drag = null, g = null, rect = null, t0 = 0, ready = false, OPEN_TO = 0.6, lineX = 0, mid = null;
  var HANDLE_PX = 26, TAP_PX = 10, DOWN_PX = 70;
  function tr(k) { return T[k][E2.lang()] || T[k].en; }
  function el(tag, cls, parent) { var e = document.createElement(tag); if (cls) e.className = cls; parent.appendChild(e); return e; }
  function photo(i) { var f = cfg.frames[i], o = f && f.effects && f.effects.original; return o && o.photo && f.files && f.files.photo ? o.photo : null; }
  function text() {
    var p = photo(fr); if (!p) return;
    pT.textContent = tr('title') + ' · ' + (p.approx ? tr('approx') : '') + p.year;
    pC.textContent = ''; pC.hidden = true;   // e2.0.91: ни автора, ни ссылки-источника — они на странице истории здания
    tagL.textContent = tr('photo'); tagR.textContent = tr('drawing');
    knob.setAttribute('aria-label', tr('drag'));
  }
  function setCut(x) { target = E2.clamp(x, 0, 1); }
  function fromClient(cx) { var r = root.getBoundingClientRect(); return (cx - r.left) / (r.width || 1); }
  function open() {
    var i = E2.Stage.frame(), p = photo(i), sh = E2.fxGet('show');
    if (!p || E2.Stage.fading() || (sh && sh.run)) return false;
    fr = i; on = true; closing = false; ready = false; cut = -0.02; target = OPEN_TO; t0 = E2.Clock.now(); rect = null; mid = null; g = null; drag = null;
    text();
    img.classList.remove('in');
    img.onload = function () { ready = true; img.classList.add('in'); };
    img.onerror = function () { E2.err('original', 'фото не загрузилось: ' + img.src); close(true); };
    var u = new URL(cfg.frames[i].files.photo, location.href).href;
    if (img.src !== u) img.src = u; else if (img.complete && img.naturalWidth) img.onload();
    E2.Stage.hold(true);
    root.hidden = false; document.body.classList.add('orig-on');
    root.style.transform = ''; root.style.opacity = '';
    root.classList.remove('shut', 'gone', 'dragging'); void root.offsetWidth; root.classList.add('open');
    return true;
  }
  function close(now) {
    if (!on) return false;
    if (now) {
      on = false; closing = false; g = null; drag = null;
      root.classList.remove('open', 'gone', 'dragging'); root.hidden = true; root.style.transform = ''; root.style.opacity = '';
      document.body.classList.remove('orig-on'); E2.Stage.hold(false);
      return true;
    }
    if (closing) return true;
    closing = true; target = -0.04; root.classList.add('shut');
    return true;
  }
  // смах вниз: всё уходит вниз и тает (как закрыть карточку на iPhone), сцена снимается с паузы после ухода
  function swipeAway() {
    if (!on || closing) return;
    closing = true; root.classList.add('shut', 'gone');
    root.style.transform = 'translateY(56px)'; root.style.opacity = '0';
    E2.Clock.after(240, function () { if (closing) close(true); });
  }
  // место фото: «cover» сцены, точка центра фото — над серединой рисунка на экране; пустого края нет (сдвиг на минимум)
  function place(S, view) {
    var p = photo(fr), css = view.css(), W = css[0], H = css[1];
    var nw = p.size ? p.size[0] : (img.naturalWidth || 1), nh = p.size ? p.size[1] : (img.naturalHeight || 1);
    var k = Math.max(W / nw, H / nh), pw = nw * k, ph = nh * k;
    if (E2.brk('orig-small')) { pw *= 0.5; ph *= 0.5; }
    var c = p.center || [0.5, 0.5], q = view.project(0.5, 0.5, 0.5);
    mid = [q[0] * W, q[1] * H];
    var x0 = q[0] * W - c[0] * pw, y0 = q[1] * H - c[1] * ph;
    if (!E2.brk('orig-small')) { x0 = E2.clamp(x0, Math.min(0, W - pw), Math.max(0, W - pw)); y0 = E2.clamp(y0, Math.min(0, H - ph), Math.max(0, H - ph)); }
    if (E2.brk('orig-shift')) x0 += W / 4;
    rect = [x0, y0, x0 + pw, y0 + ph];
    img.style.width = pw.toFixed(1) + 'px'; img.style.height = ph.toFixed(1) + 'px';
    img.style.transform = 'translate(' + x0.toFixed(1) + 'px,' + y0.toFixed(1) + 'px)';
    return css;
  }
  function step(S, view) {
    if (!on) return;
    if (E2.Stage.frame() !== fr || E2.Stage.fading()) { close(true); return; }
    var css = place(S, view);
    // линия: открытие — от левого края к 60 % (мягко), дальше — за пальцем (быстро, без рывков); закрытие — уходит влево
    var k = drag !== null ? 0.45 : (E2.Clock.now() - t0 < 1400 && !closing ? 0.07 : 0.16);
    cut += (target - cut) * E2.lerpK(k, S.dt || 16.667);
    if (Math.abs(target - cut) < 0.0005) cut = target;
    if (closing && !root.classList.contains('gone') && cut < 0) { close(true); return; }
    var x = cut * css[0]; lineX = x;
    side.style.clipPath = side.style.webkitClipPath = 'inset(0 ' + Math.max(0, css[0] - x).toFixed(1) + 'px 0 0)';
    line.style.transform = knob.style.transform = 'translateX(' + x.toFixed(1) + 'px)';
    root.classList.toggle('edge-l', cut < 0.2); root.classList.toggle('edge-r', cut > 0.8);
  }
  function init(c) {
    cfg = c;
    if (!cfg.frames.some(function (f, i) { return !!photo(i); })) return;
    var stage = document.getElementById('stage');
    root = el('div', '', stage); root.id = 'orig'; root.hidden = true;
    side = el('div', 'og-side', root); el('div', 'og-paper', side);
    img = el('img', 'og-img', side); img.alt = ''; img.decoding = 'async'; img.draggable = false;
    line = el('div', 'og-line', root);
    knob = el('button', 'og-knob', root); knob.type = 'button';
    knob.innerHTML = '<span class="og-tag og-l"></span><span class="og-dot"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M12.5 10.5 Q9 13.4 6.6 16 Q9 18.7 12.5 21.5 M19.5 10.5 Q23 13.4 25.4 16 Q23 18.7 19.5 21.5"/></svg></span><span class="og-tag og-r"></span>';
    tagL = knob.querySelector('.og-l'); tagR = knob.querySelector('.og-r');
    plate = el('div', 'og-plate', root); pT = el('b', '', plate); pC = el('span', '', plate);
    // касание: за ручку или линию — линия за пальцем; в другом месте — протяжка вбок двигает линию, смах вниз — выход, короткое касание — выход
    root.addEventListener('pointerdown', function (e) {
      if (plate.contains(e.target)) { e.stopPropagation(); return; }
      e.stopPropagation(); e.preventDefault();
      if (!on || closing || g) return;
      var hand = knob.contains(e.target) || Math.abs(e.clientX - root.getBoundingClientRect().left - lineX) <= HANDLE_PX;
      g = { id: e.pointerId, x: e.clientX, y: e.clientY, t: e.timeStamp, hand: hand, mode: hand ? 'drag' : null };
      if (hand) { drag = e.pointerId; root.classList.add('dragging'); setCut(fromClient(e.clientX)); }
      if (root.setPointerCapture) try { root.setPointerCapture(e.pointerId); } catch (err) { /* без захвата жест живёт, пока палец над сценой */ }
    });
    root.addEventListener('pointermove', function (e) {
      e.stopPropagation();
      if (!g || e.pointerId !== g.id || closing) return;
      var dx = e.clientX - g.x, dy = e.clientY - g.y;
      if (g.mode === null) {
        if (Math.abs(dx) > TAP_PX && Math.abs(dx) >= Math.abs(dy)) { g.mode = 'drag'; drag = e.pointerId; root.classList.add('dragging'); }
        else if (dy > TAP_PX && dy > Math.abs(dx) * 1.2) g.mode = 'down';
      }
      if (g.mode === 'drag') setCut(fromClient(e.clientX));
      else if (g.mode === 'down') { var d = Math.max(0, dy); root.style.transform = 'translateY(' + (d * 0.45).toFixed(1) + 'px)'; root.style.opacity = E2.clamp(1 - d / 420, 0.55, 1).toFixed(3); }
    });
    var up = function (e) {
      if (!g || e.pointerId !== g.id) return;
      var s = g, dx = e.clientX - s.x, dy = e.clientY - s.y, dt = Math.max(1, e.timeStamp - s.t);
      g = null; drag = null; root.classList.remove('dragging');
      if (e.type === 'pointercancel') { root.style.transform = ''; root.style.opacity = ''; return; }
      if (s.mode === 'down') {
        if (dy > DOWN_PX || dy / dt > 0.5) swipeAway();
        else { root.style.transform = ''; root.style.opacity = ''; }
      } else if (s.mode === null && !s.hand && Math.abs(dx) <= TAP_PX && Math.abs(dy) <= TAP_PX) close();
    };
    root.addEventListener('pointerup', up); root.addEventListener('pointercancel', up);
    root.addEventListener('click', function (e) { e.stopPropagation(); });
    window.addEventListener('keydown', function (e) {     // раньше стрелок кадров (core/ui.js): пока открыто фото, ← → двигают линию
      if (!on) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.stopPropagation(); e.preventDefault(); setCut(target + (e.key === 'ArrowLeft' ? -0.1 : 0.1)); }
      if (e.key === 'Escape') { e.stopPropagation(); close(); }
    }, true);
  }
  return {
    init: init, step: step, open: open, close: function () { return close(false); },
    on: function () { return on; },
    has: function (i) { return !!cfg && !!photo(i === undefined ? E2.Stage.frame() : i); },
    any: function () { return !!root; },
    relang: function () { if (on) text(); },
    leave: function () { close(true); },
    // проверки (window.__e2.orig): поставить линию сразу (cut 0…1); где фото, линия и ручка; точка центра фото на экране и середина рисунка
    set: function (x) { if (!on) return false; target = cut = E2.clamp(x, 0, 1); return true; },
    state: function () {
      var p = on ? photo(fr) : null, c = p && (p.center || [0.5, 0.5]), sr = root ? root.getBoundingClientRect() : null, m = on ? mid : null;
      return { on: on, frame: fr, cut: +cut.toFixed(4), ready: ready && !!img.naturalWidth, rect: rect, fit: p ? p.fit : null, center: p ? p.center || null : null,
        centerPx: on && rect ? [sr.left + rect[0] + c[0] * (rect[2] - rect[0]), sr.top + rect[1] + c[1] * (rect[3] - rect[1])] : null,
        drawMid: m ? [sr.left + m[0], sr.top + m[1]] : null, held: E2.Stage.hold(), stage: sr ? sr.toJSON() : null,
        links: on ? root.querySelectorAll('a').length : 0, allText: on ? root.textContent : '',   // e2.0.91: на сцене ни ссылки, ни автора (G20 проверяет, что их нет)
        img: on ? img.getBoundingClientRect().toJSON() : null, plate: on ? plate.getBoundingClientRect().toJSON() : null, text: on ? plate.textContent : '',
        line: on ? line.getBoundingClientRect().toJSON() : null, knob: on ? knob.querySelector('.og-dot').getBoundingClientRect().toJSON() : null };
    }
  };
})();
E2.effect({
  name: 'original',
  low: 'on',
  init: function (cfg) { E2.Orig.init(cfg); },
  leave: function () { E2.Orig.leave(); },
  after: function (S, view) { E2.Orig.step(S, view); }
});
