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
// Кнопка «Оставить надпись» → витрина (sale.url, /buy/). У e1.62 она лежала в нижней панели, как простой пункт меню, и её не замечали.
// Правила (docs/SALES-MACHINE.md): не на первом кадре и не больше одного продающего элемента на экран. Поэтому: появляется после первого
// действия зрителя (касание или смена кадра), прячется, пока открыта карточка точки, открытка, идёт шоу, и на личной ссылке ?n= (там зритель
// уже купил). Настоящая кнопка: цвет «красная охра» акварели, карандашная рамка и сдвинутая тень, перо, глагол, счётчик мест, зона ≥ 48 px.
E2.Sale = (function () {
  var S = null, a = null, armed = false, f0 = null;
  var T = {
    go: { hy: 'Թողնել մակագրություն', ru: 'Оставить надпись', en: 'Leave an inscription' },
    left: { hy: 'մնացել է {n}-ը {t}-ից', ru: 'осталось {n} из {t}', en: '{n} of {t} left' }
  };
  var PEN = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5.4 25.6 Q9.6 21.2 13.8 16.9"/><path d="M12.2 15.3 L19.6 7.8 Q21.4 6.2 23.4 7.4 Q25.2 9.1 23.8 11 L16.4 18.6 Z"/><path d="M6.2 28.2 Q15.8 27.6 26.6 28.3"/></svg>';
  function busy() {
    var pop = document.getElementById('hsPopup'), sh = E2.fxGet('show');
    return !!((pop && pop.classList.contains('show')) || document.body.classList.contains('card-open') || (sh && sh.run));
  }
  return {
    init: function (cfg, personal) {
      S = cfg.sale || null;
      if (!S || !(S.left > 0) || personal) return;
      var l = E2.lang();
      a = document.createElement('a'); a.id = 'saleBtn'; a.href = S.url || '/buy/'; a.target = '_blank'; a.rel = 'noopener';
      a.innerHTML = PEN + '<span class="sale-t"><b>' + (T.go[l] || T.go.en) + '</b><small>' + (T.left[l] || T.left.en).replace('{n}', S.left).replace('{t}', S.total) + '</small></span>';
      document.body.appendChild(a);
      document.addEventListener('pointerdown', function () { armed = true; }, true);
    },
    after: function () {
      if (!a) return;
      var fr = E2.Stage.frame();
      if (f0 === null) { if (document.documentElement.getAttribute('data-e2') !== 'first' && document.documentElement.getAttribute('data-e2') !== 'all') return; f0 = fr; }
      if (fr !== f0) armed = true;
      var on = armed && !busy() && !E2.Stage.fading();
      if (a.classList.contains('on') !== on) a.classList.toggle('on', on);
    }
  };
})();
E2.effect({
  name: 'inscriptions',
  low: 'on',
  init: function (cfg) { E2.Insc.init(cfg); E2.Sale.init(cfg, E2.Insc.first() !== null); },
  after: function (S) { E2.Insc.after(S); E2.Sale.after(); }
});
