// fx/hotspots.js — точки-подсказки (перенос e1.62, viewer.js «точки-подсказки»): маленькая точка на объекте, по тапу — карточка-бумага с текстом.
// Точка едет вместе с объектом при наклоне: глубина — та же, что у шейдера (слой здания — глубина по точкам, иначе средняя глубина здания;
// земля — размытая карта глубины кадра), экранное место — обратный ход крючка uv (E2.Stage.view().project), считается ПОСЛЕ кадра (крючок after),
// поэтому точка не отстаёт от камеры шоу. Текст — facts здания на языке страницы (E2.lang). Без шейдера, cost 0.
// Другие эффекты добавляют свои точки через E2.Spots.provide(fn(i) → [{key, layer, u, v, text, cls}]) — так надписи (fx/inscriptions.js).
E2.Spots = (function () {
  var providers = [], box = null, pop = null, txt = null, btn = null, safe = null, fit = '', active = [], built = -1, forDot = null, cfgRef = null;
  function el(tag, id, cls, parent) { var e = document.createElement(tag); if (id) e.id = id; if (cls) e.className = cls; (parent || document.body).appendChild(e); return e; }
  function text(h) {
    if (h.text) return h.text[E2.lang()] || h.text.en || '';
    var f = (cfgRef.facts || {})[h.key];
    return (f && (f[E2.lang()] || f.en)) || '';
  }
  function depth(entry, h) {   // та же глубина, что читает шейдер (e1.62: bldDepthAt / dB / depthAt)
    if (h.layer === 'building') {
      var bd = entry.bldD;
      if (!bd) return entry.kd ? entry.kd[1] : 0.5;
      return bd.d[E2.clamp(Math.round(h.v * (bd.h - 1)), 0, bd.h - 1) * bd.w + E2.clamp(Math.round(h.u * (bd.w - 1)), 0, bd.w - 1)] / 255;
    }
    var dm = entry.depthMap;
    if (!dm) return 0.5;
    return dm.d[E2.clamp(Math.round(h.v * (dm.h - 1)), 0, dm.h - 1) * dm.w + E2.clamp(Math.round(h.u * (dm.w - 1)), 0, dm.w - 1)] / 255;
  }
  function close() { if (!pop) return; pop.classList.remove('show'); document.getElementById('stage').classList.remove('reading'); forDot = null; }
  // Место для карточки по высоте: от выреза сверху (Dynamic Island / статус, env(safe-area-inset-top) через пробник #hsSafe; не выше прежних 56 px)
  // до верха нижнего ряда ‹ меню › (под ним — полоска iPhone). Карточка не выше этого места; лишний текст прокручивается внутри #hsText.
  function room() {
    var H = window.innerHeight, s = safe ? safe.getBoundingClientRect() : null, bar = document.getElementById('bar');
    var top = Math.max(56, (s ? s.top : 0) + 8), bot = H - (s ? H - s.bottom : 0) - 8;
    var br = bar && bar.getBoundingClientRect();
    if (br && br.height && br.top > top + 160) bot = Math.min(bot, br.top - 8);
    return [top, Math.max(top + 120, bot)];
  }
  function place(a) {   // карточка над точкой; мало места сверху — под точкой; не влезает ни туда, ни туда — по центру свободного места (без хвостика)
    var r = room(), cssW = window.innerWidth, gap = 11 + 16;
    var key = r[0] + ':' + r[1] + ':' + cssW + ':' + txt.textContent;
    if (key !== fit) {   // высоту текста пересчитывать только при новом тексте или размере экрана (place идёт каждый кадр)
      fit = key; txt.style.maxHeight = '';   // без ограничения: сколько окна занимает всё, кроме текста (поля, рамка, промежуток, кнопка)
      var rest = pop.offsetHeight - txt.offsetHeight;
      txt.style.maxHeight = Math.max(48, r[1] - r[0] - rest) + 'px';
    }
    var w = pop.offsetWidth, h = pop.offsetHeight;
    var by = Math.max(a.y + 11, r[0] - 16);   // под точкой, но не в вырезе (точка сама может стоять под Dynamic Island)
    var above = a.y - gap - h >= r[0], below = !above && by + 16 + h <= r[1], center = !above && !below;
    var sx = document.getElementById('stage').getBoundingClientRect().left;   // e2.0.26: на ПК сцена — столбик по центру, точка — в её координатах
    var x = center ? cssW / 2 : a.x + sx, left = x - w / 2, cl = E2.clamp(left, 8, Math.max(8, cssW - 8 - w));
    pop.classList.toggle('below', below); pop.classList.toggle('center', center);
    pop.style.left = x + 'px'; pop.style.top = (center ? (r[0] + r[1]) / 2 : below ? by : a.y - 11) + 'px';     // сцена от верха экрана: y — тот же
    pop.style.setProperty('--shift', (cl - left) + 'px');
  }
  function open(a) {
    txt.textContent = text(a.hs); txt.scrollTop = 0;
    forDot = a; place(a); pop.classList.add('show');
    if (!a.hs.insc) document.getElementById('stage').classList.add('reading');   // у надписи фон не размывается — её же и смотрят
  }
  function build(i, entry) {
    box.innerHTML = ''; active = []; close(); built = i;
    var list = ((cfgRef.frames[i].effects.hotspots || {}).list || []).slice();
    providers.forEach(function (fn) { list = list.concat(fn(i) || []); });
    list.forEach(function (hs) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'hs-dot' + (hs.cls ? ' ' + hs.cls : '');
      b.setAttribute('aria-label', text(hs) || hs.key);
      var a = { el: b, hs: hs, d: depth(entry, hs), x: -99, y: -99 };
      b.addEventListener('click', function (e) { e.stopPropagation(); if (forDot === a && pop.classList.contains('show')) close(); else open(a); });
      box.appendChild(b); active.push(a);
    });
  }
  return {
    provide: function (fn) { providers.push(fn); },
    init: function (cfg) {
      cfgRef = cfg;
      box = el('div', 'hotspots', '', document.getElementById('stage'));
      safe = el('div', 'hsSafe');   // пробник вырезов экрана: top/bottom = env(safe-area-inset-*)
      pop = el('div', 'hsPopup'); txt = el('div', 'hsText', '', pop); btn = el('button', 'hsBack', '', pop); btn.type = 'button';
      btn.textContent = { hy: '× փակել', ru: '× закрыть', en: '× close' }[E2.lang()];
      btn.addEventListener('click', close);
      document.addEventListener('pointerdown', function (e) { if (forDot && pop.classList.contains('show') && !pop.contains(e.target) && e.target !== forDot.el) close(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    },
    // после каждого кадра: при смене кадра точки прячутся, на новом — строятся заново; иначе едут за наклоном
    after: function (S, view) {
      var i = E2.Stage.frame(), fading = E2.Stage.fading(), css = view.css();
      if (fading || !S.fa) { if (active.length && active[0].el.classList.contains('show')) { close(); active.forEach(function (a) { a.el.classList.remove('show'); }); } return; }
      if (built !== i) build(i, S.fa);
      active.forEach(function (a) {
        var q = view.project(a.hs.u, a.hs.v, a.d);
        a.x = q[0] * css[0]; a.y = q[1] * css[1];
        a.el.style.transform = 'translate(' + a.x.toFixed(1) + 'px,' + a.y.toFixed(1) + 'px)';
        if (!a.el.classList.contains('show')) a.el.classList.add('show');
      });
      if (forDot && pop.classList.contains('show')) place(forDot);   // карточка едет вместе с точкой
    },
    open: function (key) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (!a) return false; open(a); return true; },
    mark: function (key, cls) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (a) a.el.classList.add(cls); return !!a; },
    // для проверок (window.__e2.spots): точки текущего кадра — ключ, место на экране, видна ли; открытая карточка
    state: function () {
      return { frame: built, dots: active.map(function (a) { return { key: a.hs.key, x: +a.x.toFixed(1), y: +a.y.toFixed(1), d: +a.d.toFixed(3), shown: a.el.classList.contains('show'), cls: a.el.className }; }),
        open: forDot && pop.classList.contains('show') ? { key: forDot.hs.key, text: txt.textContent } : null };
    }
  };
})();
E2.effect({
  name: 'hotspots',
  low: 'on',            // точки — интерфейс, на слабой ступени остаются
  init: function (cfg) { E2.Spots.init(cfg); },
  upload: function (G, entry, r) { entry.bldD = r.bldD || null; },   // глубина здания по точкам (та же, что в альфе земли у шейдера)
  after: function (S, view) { E2.Spots.after(S, view); }
});
