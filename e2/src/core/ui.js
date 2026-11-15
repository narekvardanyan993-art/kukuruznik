// core/ui.js — интерфейс страницы: нижний ряд (‹ меню ›), ПАНЕЛЬ (время суток, погода, «до и после», открытка), ПЛАШКА с названием и подписью кадра,
// стрелки кадров и доступ для проверок window.__e2. Точки, надписи и открытка — эффекты fx/hotspots.js, fx/inscriptions.js, fx/postcard.js.
// Панель (docs/STANOK.md §5.4): содержимое видно и нажимается сразу после тапа (CSS ≤ 220 мс), закрытие быстрее открытия; во время шоу кнопка меню = «стоп».
// Плашка (§5.5): при входе на кадр 3 с, гаснет за 300 мс, остаётся бирка (дата кадра); тап по бирке — снова на 3 с; место — верх или низ, где не лежит изюминка.
// Красные случаи гейтов: ?break=tod — кнопки времени суток ничего не делают; ?break=bar-cover — кнопки поверх героя; ?break=plate-cover — плашка на героя;
// ?break=panel-slow — панель открывается 1,2 с (G12).
E2.UI = {
  init: function (cfg, fx) {
    // ---------- язык подписей ----------
    var L = E2.lang(), TX = {
      day: { hy: 'Ցերեկ', ru: 'День', en: 'Day' }, sunset: { hy: 'Մայրամուտ', ru: 'Закат', en: 'Sunset' }, night: { hy: 'Գիշեր', ru: 'Ночь', en: 'Night' },
      snow: { hy: 'Ձյուն', ru: 'Снег', en: 'Snow' }, rain: { hy: 'Անձրև', ru: 'Дождь', en: 'Rain' }, show: { hy: 'Առաջ և հետո', ru: 'До и после', en: 'Before & after' },
      menu: { hy: 'Ընտրացանկ', ru: 'Меню', en: 'Menu' }, stop: { hy: 'Կանգնեցնել', ru: 'Остановить', en: 'Stop' },
      prev: { hy: 'Նախորդ կադր', ru: 'Предыдущий кадр', en: 'Previous frame' }, next: { hy: 'Հաջորդ կադր', ru: 'Следующий кадр', en: 'Next frame' }
    };
    function tx(k) { return TX[k][L] || TX[k].en; }
    function $(id) { return document.getElementById(id); }
    function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
    each('[data-tod]', function (b) { b.textContent = tx(b.getAttribute('data-tod')); });
    each('[data-wx]', function (b) { b.textContent = tx(b.getAttribute('data-wx')); });
    each('[data-show]', function (b) { b.textContent = tx('show'); });
    each('[data-go]', function (b) { b.setAttribute('aria-label', tx(+b.getAttribute('data-go') < 0 ? 'prev' : 'next')); });
    var menu = $('menuBtn'), panel = $('panel'), scrim = $('panelScrim'), show0 = fx.filter(function (e) { return e.name === 'show'; })[0];
    menu.setAttribute('aria-label', tx('menu'));
    // ---------- панель ----------
    var cardBtn = $('cardBtn');
    if (cardBtn) $('pnCard').appendChild(cardBtn);        // кнопка открытки создана эффектом postcard — переезжает в панель
    if (E2.brk('panel-slow')) panel.style.transitionDuration = '1200ms';
    function panelOn() { return document.body.classList.contains('panel-open'); }
    function setPanel(on, instant) {
      if (instant) document.documentElement.classList.add('no-anim');   // только проверки (__e2.panel(on, true)): без CSS-переходов
      on = !!on; if (on === panelOn()) return on;
      document.body.classList.toggle('panel-open', on);
      menu.setAttribute('aria-expanded', on ? 'true' : 'false');
      return on;
    }
    menu.addEventListener('click', function () { if (show0 && show0.run) { show0.stop(); return; } setPanel(!panelOn()); });
    scrim.addEventListener('click', function () { setPanel(false); });
    if (cardBtn) cardBtn.addEventListener('click', function () { setPanel(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setPanel(false); });
    // ---------- плашка ----------
    var plate = $('plate'), tag = $('plateTag'), plateFr = -1, plateUntil = 0, plateOn = false;
    function meta() { var t = cfg.meta && cfg.meta.title; var s = t ? (t[L] || t.en || '') : ''; return s.split('|')[0].trim(); }
    function cap(i) { var c = cfg.frames[i] && cfg.frames[i].caption; return c ? (c[L] || c.en || '') : ''; }
    function tagText(i) { var d = cap(i).split(' · ')[0].trim(); return d || ((i + 1) + ' / ' + cfg.frames.length); }
    function heroBoxes() {     // где на экране изюминки кадра (CSS px): по фигуре, иначе по прямоугольнику ролика
      var a = E2.fxGet('actors'), f = E2.Frames.get(E2.Stage.frame()), out = [];
      if (!a || !a.debug || !f) return out;
      var d = E2.safe('plate.heroes', function () { return a.debug(f); });
      ((d && d.actors) || []).forEach(function (A) {
        var r = A.figure || A.rect; if (!r) return;
        var p = E2.Stage.project(r[0], r[1], 0.5), q = E2.Stage.project(r[2], r[3], 0.5);
        out.push([Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])]);
      });
      return out;
    }
    function overlap(r, boxes) { var s = 0; boxes.forEach(function (b) { var w = Math.min(r.right, b[2]) - Math.max(r.left, b[0]), h = Math.min(r.bottom, b[3]) - Math.max(r.top, b[1]); if (w > 0 && h > 0) s += w * h; }); return s; }
    function place(el, base) {   // верх или низ — где изюминок меньше (при равенстве — верх)
      var boxes = heroBoxes(), best = null;
      el.style.top = ''; el.style.bottom = '';
      if (E2.brk('plate-cover') && boxes.length) { el.className = base + ' pos-top'; el.style.top = Math.max(0, boxes[0][1]) + 'px'; return; }   // красный случай G7
      ['top', 'bottom'].forEach(function (pos) {
        el.className = base + ' pos-' + pos;
        var o = overlap(el.getBoundingClientRect(), boxes);
        if (!best || o < best[0]) best = [o, pos];
      });
      el.className = base + ' pos-' + best[1];
    }
    function busy() {
      var pop = $('hsPopup');
      return !!((pop && pop.classList.contains('show')) || document.body.classList.contains('card-open') || (show0 && show0.run) || panelOn());
    }
    function showPlate(fr) {
      $('plateT').textContent = meta(); $('plateC').textContent = cap(fr);
      plate.querySelector('span').style.display = cap(fr) ? '' : 'none';
      place(plate, '');
      plateOn = true; plateUntil = E2.Clock.now() + 3000;
    }
    function tick() {
      var st = document.documentElement.getAttribute('data-e2'), ready = st === 'first' || st === 'all', fr = E2.Stage.frame(), fading = E2.Stage.fading();
      if (ready && !fading) {
        if (fr !== plateFr) { plateFr = fr; tag.textContent = tagText(fr); showPlate(fr); }
        if (plateOn && E2.Clock.now() >= plateUntil) plateOn = false;
      } else if (fading) plateOn = false;
      var hide = !ready || fading || busy(), pOn = plateOn && !hide, tOn = ready && !plateOn && !hide;
      if (pOn !== plate.classList.contains('on')) plate.classList.toggle('on', pOn);
      if (tOn !== tag.classList.contains('on')) { if (tOn) { place(tag, ''); tag.classList.add('on'); } else tag.classList.remove('on'); }
      var sh = !!(show0 && show0.run);
      document.body.classList.toggle('show-on', sh);
      if (sh && panelOn()) setPanel(false);
      menu.setAttribute('aria-label', tx(sh ? 'stop' : 'menu'));
      E2.Clock.after(100, tick);
    }
    tag.addEventListener('click', function () { if (plateFr < 0) return; tag.classList.remove('on'); showPlate(E2.Stage.frame()); });
    E2.Clock.after(100, tick);
    var tod = fx.filter(function (e) { return e.name === 'tod'; })[0];
    function setTod(name) {
      if (!tod || E2.brk('tod') || !tod.set(name, { cfg: cfg })) return false;
      Array.prototype.forEach.call(document.querySelectorAll('[data-tod]'), function (b) { b.classList.toggle('on', b.getAttribute('data-tod') === name); });
      return true;
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-tod]'), function (b) { b.addEventListener('click', function () { setTod(b.getAttribute('data-tod')); }); });
    var wx = fx.filter(function (e) { return e.name === 'weather'; })[0];
    function setWx(name) {      // 'snow' | 'rain' | 'none'; повторное нажатие той же кнопки — выключить
      if (!wx || !wx.set(name)) return false;
      Array.prototype.forEach.call(document.querySelectorAll('[data-wx]'), function (b) { b.classList.toggle('on', b.getAttribute('data-wx') === name); });
      return true;
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-wx]'), function (b) {
      if (!wx) { b.style.display = 'none'; return; }
      b.addEventListener('click', function () { var n = b.getAttribute('data-wx'); setWx(wx.state.kind === n ? 'none' : n); });
    });
    if (E2.brk('bar-cover')) { var bar = document.getElementById('bar'); if (bar) bar.style.bottom = '17%'; }   // красный случай G7: кнопки поверх героя (как плашка поверх старика 09.11)
    var show = fx.filter(function (e) { return e.name === 'show'; })[0];
    Array.prototype.forEach.call(document.querySelectorAll('[data-show]'), function (b) {     // «Шоу»: запуск; повторное нажатие — остановить
      if (!show) { b.style.display = 'none'; return; }
      b.addEventListener('click', function () { if (show.run) show.stop(); else if (show.start(E2.Stage.frame())) setPanel(false); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-go]'), function (b) { b.addEventListener('click', function () { E2.Stage.go(E2.Stage.frame() + (+b.getAttribute('data-go'))); }); });
    document.addEventListener('keydown', function (e) { if (e.key === 'ArrowRight') E2.Stage.go(E2.Stage.frame() + 1); if (e.key === 'ArrowLeft') E2.Stage.go(E2.Stage.frame() - 1); });
    window.__e2 = {
      version: cfg.engine.version,
      advance: function (ms, step) { return E2.Clock.advance(ms, step); },   // только ?vt=1
      now: function () { return E2.Clock.now(); }, redraw: function () { return E2.Clock.redraw(); },
      setWx: setWx, setTod: setTod, panel: function (on, instant) { return setPanel(on, instant); },   // проверки: открыть/закрыть панель (instant — без CSS-переходов)
      ui: function () { var r = function (e) { var b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };   // что видно: панель, плашка, бирка (G7, G12)
        return { panel: panelOn(), plate: plate.classList.contains('on'), tag: tag.classList.contains('on'), frame: plateFr, plateRect: r(plate), tagRect: r(tag), plateText: plate.textContent,
          pos: (plate.className.match(/pos-(\w+)/) || [])[1] || null, tagPos: (tag.className.match(/pos-(\w+)/) || [])[1] || null }; },
      tod: function () { return tod ? { name: tod.state.name, p: tod.state.p, busy: tod.busy() } : null; },
      go: function (i) { return E2.Stage.go(i); }, tilt: function (x, y) { E2.Stage.tilt(x, y); },
      state: function () { return E2.Stage.state(); }, shaders: function () { return E2.Stage.shaders(); },
      pixels: function () { return E2.Stage.pixels(); }, errors: function () { return E2.errors.slice(); },
      loaded: function (i) { var f = E2.Frames.get(i); return !!f; },
      prepCfg: function () { return JSON.parse(JSON.stringify(E2.Frames.prepCfg())); },
      fx: function (name) { var e = E2.fxGet(name); return e && e.debug ? JSON.parse(JSON.stringify(e.debug(E2.Frames.get(E2.Stage.frame())))) : null; },
      project: function (u, v, d) { return E2.Stage.project(u, v, d); },
      off: function (name, on) { E2.offNow[name] = !!on; return true; }, still: function (on) { return E2.Stage.still(on); },
      pending: function () { var n = 0; fx.forEach(function (e) { if (e.pendingNow) n += e.pendingNow(); }); return n; },   // ролики, которые ещё не встали на свой кадр (проверки ждут 0)
      show: function (i, sec) {   // проверки: шоу кадра i, стоп-кадр на секунде sec (null — идёт по часам); i = -1 — остановить
        if (!show) return false;
        if (i < 0) { show.run = null; return true; }
        if (!show.run && !show.start(i)) return false;
        return show.freeze(sec === undefined ? null : sec);
      },
      spots: function () { return E2.Spots ? E2.Spots.state() : null; },   // точки текущего кадра и открытая карточка (П5)
      insc: function () { return E2.Insc ? E2.Insc.state() : null; },       // личная ссылка ?n=: какая надпись, открыта ли
      openSpot: function (key) { return E2.Spots ? E2.Spots.open(key) : false; },
      skyT: function (s) { var e = E2.fxGet('sky'); if (e) e.state.pin = (s === null || s === undefined) ? null : +s; return !!e; }   // время неба, с (null — снова по часам): паритет с e1.62
    };
  }
};
