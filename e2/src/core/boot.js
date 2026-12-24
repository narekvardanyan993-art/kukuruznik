// core/boot.js — старт: настройки здания (уже проверенные схемой и с подставленными умолчаниями — tools/stanok.py build) → сцена.
// Честная плашка «страница не загрузилась» (page.html: E2_fail) — вместо пустого экрана, если сцена не поднялась или первый кадр не пришёл (e2.0.28).
function fail(why) { if (window.__wl) window.__wl.hide(); if (window.E2_fail) window.E2_fail(why); }
// e2.0.30: экран загрузки (page.html, window.__wl — компонент e1.62) уходит сам, когда пришёл первый кадр и прошло 3 с; при сбое — сразу, под ним плашка «не загрузилась».
E2.boot = function () {
  var cfg = window.E2_BUILDING, el = document.getElementById('stage');
  if (!cfg || !el) { E2.err('boot', 'нет настроек здания или #stage'); fail('config'); return; }
  var on = cfg.effectsOn, fx = E2.fx.filter(function (e) { return on.indexOf(e.name) >= 0; });
  try {
    fx.forEach(function (e) { if (e.init) e.init(cfg); });
    E2.Stage.init(cfg, fx, el);
    E2.Frames.init(cfg, fx);
    E2.UI.init(cfg, fx);
  } catch (e) { E2.err('boot', e); document.documentElement.setAttribute('data-e2', 'error'); fail('boot'); return; }
  var first = Math.min(Math.max(0, +(E2.query('f') || 0) | 0), cfg.frames.length - 1);
  if (E2.Insc && E2.Insc.first() !== null) first = E2.Insc.first();   // личная ссылка ?n=<id> — сразу кадр надписи
  fx.forEach(function (e) { if (e.early) E2.safe(e.name + '.early', function () { e.early(cfg, first); }); });     // e2.0.110: ролик героя — в сеть, пока готовится кадр
  E2.Frames.loadDay(first).then(function () { document.documentElement.setAttribute('data-e2', 'first'); if (window.E2_ok) window.E2_ok(); if (window.__wl) window.__wl.loaded(); if (first) E2.Stage.go(first, window.__intro ? 1 : 0); },     // e2.0.88: под приветствием кадр ставится сразу — без наезда смены кадра под карандашом
    function () { document.documentElement.setAttribute('data-e2', 'error'); fail('frame'); });
  E2.Frames.loadAll(first).then(function () { document.documentElement.setAttribute('data-e2', 'all'); });
};
