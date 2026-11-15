// fx/inscriptions.js — купленные надписи (перенос e1.60–e1.62). Сама надпись уже в рисунке (stanok insert --inscription, во всех версиях кадра);
// здесь — её точка «Надпись: ТЕКСТ · год» (через E2.Spots) и личная ссылка покупателя ?n=<id>: страница сразу открывается на кадре надписи,
// точка пульсирует, через 0,9 с открывается карточка. Тексты карточки — как у e1.62 (build_pages.py: «Փորագրություն՝ … · …»). Без шейдера, cost 0.
E2.Insc = (function () {
  var list = [], want = null, done = false, t0 = null;
  var LBL = { hy: 'Փորագրություն՝ ', ru: 'Надпись: ', en: 'Carved: ' };
  function q() { var m = /^[a-z0-9-]{2,40}$/.exec(String(E2.query('n') || '').toLowerCase()); return m ? m[0] : null; }   // та же форма, что у e1.62
  return {
    init: function (cfg) {
      var names = cfg.frames.map(function (f) { return f.name; });
      list = (cfg.inscriptions || []).map(function (x) { return { id: x.id, fi: names.indexOf(x.frame), u: x.u, v: x.v, layer: x.layer, text: x.text, year: x.year }; })
        .filter(function (x) { return x.fi >= 0; });
      var id = q();
      want = id ? list.filter(function (x) { return x.id === id; })[0] || null : null;
      E2.Spots.provide(function (i) {
        return list.filter(function (x) { return x.fi === i; }).map(function (x) {
          var t = {}; Object.keys(LBL).forEach(function (l) { t[l] = LBL[l] + x.text + ' · ' + x.year; });
          return { key: 'insc:' + x.id, layer: x.layer, u: x.u, v: x.v, text: t, insc: true, cls: 'hs-insc' };
        });
      });
    },
    first: function () { return want ? want.fi : null; },   // core/boot.js: по личной ссылке первым грузится кадр надписи
    after: function (S) {
      if (!want || done) return;
      if (E2.Stage.frame() !== want.fi) { if (E2.Frames.get(want.fi)) E2.Stage.go(want.fi); else E2.Frames.loadDay(want.fi); return; }
      if (E2.Stage.fading()) return;
      if (t0 === null) { if (E2.Spots.mark('insc:' + want.id, 'insc-me')) t0 = S.t; return; }
      if (S.t - t0 >= 900) { done = E2.Spots.open('insc:' + want.id); }
    },
    state: function () { return { want: want ? want.id : null, frame: want ? want.fi : null, opened: done, count: list.length }; }
  };
})();
E2.effect({
  name: 'inscriptions',
  low: 'on',
  init: function (cfg) { E2.Insc.init(cfg); },
  after: function (S) { E2.Insc.after(S); }
});
