// core/ui.js — полигон: только самое нужное, чтобы страницу можно было открыть и проверить: кнопки времени суток («День», «Закат»,
// «Ночь»), погоды («Снег», «Дождь»), стрелки кадров и доступ для проверок window.__e2. Точки, надписи и открытка — эффекты fx/hotspots.js,
// fx/inscriptions.js, fx/postcard.js (П5); панель, плашка, язык — П6 (docs/STANOK.md §7). ?break=tod — кнопки времени суток ничего не делают; ?break=bar-cover — кнопки поверх героя (красные случаи гейта G7).
E2.UI = {
  init: function (cfg, fx) {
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
      b.addEventListener('click', function () { if (show.run) show.stop(); else show.start(E2.Stage.frame()); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-go]'), function (b) { b.addEventListener('click', function () { E2.Stage.go(E2.Stage.frame() + (+b.getAttribute('data-go'))); }); });
    document.addEventListener('keydown', function (e) { if (e.key === 'ArrowRight') E2.Stage.go(E2.Stage.frame() + 1); if (e.key === 'ArrowLeft') E2.Stage.go(E2.Stage.frame() - 1); });
    window.__e2 = {
      version: cfg.engine.version,
      advance: function (ms, step) { return E2.Clock.advance(ms, step); },   // только ?vt=1
      now: function () { return E2.Clock.now(); }, redraw: function () { return E2.Clock.redraw(); },
      setWx: setWx, setTod: setTod, tod: function () { return tod ? { name: tod.state.name, p: tod.state.p, busy: tod.busy() } : null; },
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
