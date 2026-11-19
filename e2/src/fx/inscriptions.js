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
// «Оставить надпись» → витрина (sale.url, /buy/). С e2.0.13 — пункт меню (как у e1.62, секция #pSale в page.html), в углу экрана её больше нет (отзыв Нарека на e2.0.11):
// на экране только ‹ меню ›. С e2.0.20 — компактная бумажная бирка с пером, как кнопка B на главной (.p-tag в page.html, зона 44 px). Нет мест, личная ссылка ?n= (зритель
// уже купил) или нет настроек продажи — секция остаётся скрытой.
E2.Sale = (function () {
  var T = {
    go: { hy: 'Թողնել մակագրություն', ru: 'Оставить надпись', en: 'Leave an inscription' },
    left: { hy: 'մնացել է {n}-ը {t}-ից', ru: 'осталось {n} из {t}', en: '{n} of {t} left' }
  };
  var PEN = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5.4 25.6 Q9.6 21.2 13.8 16.9"/><path d="M12.2 15.3 L19.6 7.8 Q21.4 6.2 23.4 7.4 Q25.2 9.1 23.8 11 L16.4 18.6 Z"/><path d="M6.2 28.2 Q15.8 27.6 26.6 28.3"/></svg>';
  var S = null, sec = null, a = null;
  function fill() {   // подписи — на языке страницы (зритель мог сменить язык в меню)
    if (!a || !S) return;
    var l = E2.lang();
    // e2.0.20: компактная бирка как кнопка B на главной (без счётчика на самой бирке — он в подсказке title/aria)
    var left = (T.left[l] || T.left.en).replace('{n}', S.left).replace('{t}', S.total);
    a.innerHTML = PEN + '<span>' + (T.go[l] || T.go.en) + '</span>';
    a.title = left; a.setAttribute('aria-label', (T.go[l] || T.go.en) + ' · ' + left);
  }
  return {
    init: function (cfg, personal) {
      S = cfg.sale || null;
      sec = document.getElementById('pSale'); a = document.getElementById('saleBtn');
      if (!S || !(S.left > 0) || personal || !sec || !a) return;
      a.href = S.url || '/buy/';
      fill(); sec.hidden = false;
    },
    relang: fill,
    after: function () {}
  };
})();
E2.effect({
  name: 'inscriptions',
  low: 'on',
  init: function (cfg) { E2.Insc.init(cfg); E2.Sale.init(cfg, E2.Insc.first() !== null); },
  after: function (S) { E2.Insc.after(S); E2.Sale.after(); }
});
