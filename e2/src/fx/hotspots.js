// fx/hotspots.js — точки-подсказки (перенос e1.62, viewer.js «точки-подсказки»): маленькая точка на объекте, по тапу — карточка-бумага с текстом.
// Точка едет вместе с объектом при наклоне: глубина — та же, что у шейдера (слой здания — глубина по точкам, иначе средняя глубина здания;
// земля — размытая карта глубины кадра), экранное место — обратный ход крючка uv (E2.Stage.view().project), считается ПОСЛЕ кадра (крючок after),
// поэтому точка не отстаёт от камеры шоу. Текст — facts здания на языке страницы (E2.lang). Без шейдера, cost 0.
// Другие эффекты добавляют свои точки через E2.Spots.provide(fn(i) → [{key, layer, u, v, text, cls}]) — так надписи (fx/inscriptions.js).
// e2.0.46–47 (отзыв Нарека 02.12 «точечки и окна дёшево, старьё»): ?hs=V1..V4 — четыре разных подхода на выбор (вид — page.html, html[data-hs]);
// без параметра — прежние точка и карточка e2.0.45 без изменений. Общее у вариантов: касание 44 px, заголовок факта отдельно от текста,
// окно не закрывает героя кадра (прямоугольники actors.list[].rect на экране), остальные точки при чтении притухают.
//   V1 «Этикетка» — точка-капля света, тонкая нить к музейной этикетке; V2 «Акварель» — пятно краски, окно распускается из точки;
//   V3 «Строка» — искорки по очереди, текст строкой у края экрана (где нет героя); V4 «Луч» — блик на рисунке, по касанию свет гаснет вокруг, текст прямо на сцене.
E2.Spots = (function () {
  var providers = [], box = null, pop = null, txt = null, btn = null, safe = null, fit = '', active = [], built = -1, forDot = null, cfgRef = null;
  var HV = /^V[1-4]$/.test(String(E2.query('hs') || '').toUpperCase()) ? String(E2.query('hs')).toUpperCase() : null;
  var ttl = null, line = null, dim = null, heroes = [], side = '';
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
  function parts(s) {   // «Заголовок. Текст» → [заголовок, текст] (армянская точка ։ тоже); без заголовка — ['', s]
    var m = /^([^.։:!?]{2,48})[.։:]\s+([\s\S]+)$/.exec(s || '');
    return m ? [m[1], m[2]] : ['', s || ''];
  }
  function close() {
    if (!pop) return; pop.classList.remove('show'); document.getElementById('stage').classList.remove('reading'); forDot = null;
    if (HV) { document.getElementById('stage').classList.remove('hs-read'); box.classList.remove('hs-open'); if (line) line.classList.remove('show'); if (dim) dim.classList.remove('show');
      active.forEach(function (a) { a.el.classList.remove('on'); }); }
  }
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
    if (HV) return openV(a);
    txt.textContent = text(a.hs); txt.scrollTop = 0;
    forDot = a; place(a); pop.classList.add('show');
    if (!a.hs.insc) document.getElementById('stage').classList.add('reading');   // у надписи фон не размывается — её же и смотрят
  }
  // ---------- варианты ?hs=V1..V4 ----------
  function heroRects(i, entry, view, css) {   // герои кадра на экране: углы rect через ту же проекцию, глубина — земля в центре героя
    var list = ((cfgRef.frames[i].effects.actors || {}).list || []), out = [];
    list.forEach(function (h) {
      var r = h.rect; if (!r) return;
      var d = depth(entry, { layer: 'ground', u: (r[0] + r[2]) / 2, v: (r[1] + r[3]) / 2 });
      var p0 = view.project(r[0], r[1], d), p1 = view.project(r[2], r[3], d);
      out.push([Math.min(p0[0], p1[0]) * css[0], Math.min(p0[1], p1[1]) * css[1], Math.max(p0[0], p1[0]) * css[0], Math.max(p0[1], p1[1]) * css[1]]);
    });
    return out;
  }
  function overlap(x0, y0, w, h) {
    var s = 0; heroes.forEach(function (r) { s += Math.max(0, Math.min(x0 + w, r[2]) - Math.max(x0, r[0])) * Math.max(0, Math.min(y0 + h, r[3]) - Math.max(y0, r[1])); });
    return s;
  }
  function openV(a) {
    var p = parts(text(a.hs));
    ttl.textContent = p[0]; ttl.hidden = !p[0]; txt.textContent = p[1]; txt.scrollTop = 0;
    active.forEach(function (b) { b.el.classList.toggle('on', b === a); });
    box.classList.add('hs-open'); fit = ''; side = '';
    forDot = a; placeV(a);
    void pop.offsetWidth;   // место и точка начала встали до перехода: окно растёт из своей точки, а не из прошлой
    pop.classList.add('show'); if (line) line.classList.add('show'); if (dim) dim.classList.add('show');
    if (!a.hs.insc) document.getElementById('stage').classList.add('hs-read');
  }
  function placeV(a) {
    var r = room(), W = window.innerWidth, sx = document.getElementById('stage').getBoundingClientRect().left, ax = a.x + sx, ay = a.y;
    var key = r[0] + ':' + r[1] + ':' + W + ':' + txt.textContent;
    if (HV === 'V3') pop.style.width = Math.min(W - 20, 460) + 'px';
    if (key !== fit) { fit = key; txt.style.maxHeight = ''; var rest = pop.offsetHeight - txt.offsetHeight; txt.style.maxHeight = Math.max(48, r[1] - r[0] - rest) + 'px'; }
    var w = pop.offsetWidth, h = pop.offsetHeight, gap = HV === 'V4' ? 70 : HV === 'V1' ? 46 : 22, cands;
    var hx = function (x) { return E2.clamp(x - w / 2, 10, Math.max(10, W - 10 - w)); };
    if (HV === 'V3') cands = [['top', (W - w) / 2, r[0]], ['bot', (W - w) / 2, r[1] - h]];
    else cands = [['above', hx(ax), ay - gap - h], ['below', hx(ax), ay + gap], ['top', hx(ax), r[0]], ['bot', hx(ax), r[1] - h]];
    var best = null;
    cands.forEach(function (c, k) {
      var fits = c[2] >= r[0] - 0.5 && c[2] + h <= r[1] + 0.5, cover = c[0] === 'top' || c[0] === 'bot' ? (ay >= c[2] - 12 && ay <= c[2] + h + 12) : false;
      var score = (fits ? 0 : 1e9) + overlap(c[1], c[2], w, h) * 20 + (cover ? 1e6 : 0) + k * 10 + (side && c[0] !== side ? 1500 : 0);   // side — не прыгать туда-сюда, пока окно открыто
      if (!best || score < best[3]) best = [c[0], c[1], c[2], score];
    });
    side = best[0];
    pop.setAttribute('data-side', best[0]);
    pop.style.left = best[1].toFixed(1) + 'px'; pop.style.top = best[2].toFixed(1) + 'px';
    pop.style.setProperty('--ox', (ax - best[1]).toFixed(1) + 'px'); pop.style.setProperty('--oy', (ay - best[2]).toFixed(1) + 'px');
    if (line) {   // V1: нить от точки до края этикетки (вертикально; на краю экрана — до ближайшего угла)
      var ex = E2.clamp(ax, best[1] + 10, best[1] + w - 10), ey = ay < best[2] ? best[2] : best[2] + h, dx = ex - ax, dy = ey - ay, len = Math.max(0, Math.sqrt(dx * dx + dy * dy) - 7);
      line.style.left = ax.toFixed(1) + 'px'; line.style.top = ay.toFixed(1) + 'px'; line.style.height = len.toFixed(1) + 'px';
      line.style.setProperty('--rot', (Math.atan2(-dx, dy) * 180 / Math.PI).toFixed(2) + 'deg');
    }
    if (dim) { dim.style.setProperty('--sx', a.x.toFixed(1) + 'px'); dim.style.setProperty('--sy', a.y.toFixed(1) + 'px'); }
  }
  function press(a, on) { a.el.classList.toggle('press', !!on); }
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
      if (HV) {   // нажатие видно сразу (до отпускания пальца); --i — свой такт у каждой точки, чтобы не мигали хором
        b.style.setProperty('--i', String(active.length));
        b.addEventListener('pointerdown', function () { press(a, true); });
        ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) { b.addEventListener(t, function () { press(a, false); }); });
      }
      box.appendChild(b); active.push(a);
    });
  }
  return {
    provide: function (fn) { providers.push(fn); },
    init: function (cfg) {
      cfgRef = cfg;
      box = el('div', 'hotspots', '', document.getElementById('stage'));
      safe = el('div', 'hsSafe');   // пробник вырезов экрана: top/bottom = env(safe-area-inset-*)
      pop = el('div', 'hsPopup');
      if (HV) {
        document.documentElement.setAttribute('data-hs', HV);
        ttl = el('div', 'hsTitle', '', pop);
        if (HV === 'V1') line = el('div', 'hsLine');
        if (HV === 'V4') { dim = document.createElement('div'); dim.id = 'hsDim'; document.getElementById('stage').insertBefore(dim, box); }
      }
      txt = el('div', 'hsText', '', pop); btn = el('button', 'hsBack', '', pop); btn.type = 'button';
      btn.textContent = { hy: '× փակել', ru: '× закрыть', en: '× close' }[E2.lang()];
      if (HV) { btn.textContent = '×'; btn.setAttribute('aria-label', { hy: 'փակել', ru: 'закрыть', en: 'close' }[E2.lang()]); }
      btn.addEventListener('click', close);
      document.addEventListener('pointerdown', function (e) { if (forDot && pop.classList.contains('show') && !pop.contains(e.target) && e.target !== forDot.el) close(); });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    },
    // после каждого кадра: при смене кадра точки прячутся, на новом — строятся заново; иначе едут за наклоном
    after: function (S, view) {
      var i = E2.Stage.frame(), fading = E2.Stage.fading(), css = view.css();
      if (fading || !S.fa) { if (active.length && active[0].el.classList.contains('show')) { close(); active.forEach(function (a) { a.el.classList.remove('show'); }); } return; }
      if (built !== i) build(i, S.fa);
      if (HV) heroes = heroRects(i, S.fa, view, css);
      active.forEach(function (a) {
        var q = view.project(a.hs.u, a.hs.v, a.d);
        a.x = q[0] * css[0]; a.y = q[1] * css[1];
        a.el.style.transform = 'translate(' + a.x.toFixed(1) + 'px,' + a.y.toFixed(1) + 'px)';
        if (!a.el.classList.contains('show')) a.el.classList.add('show');
      });
      if (forDot && pop.classList.contains('show')) (HV ? placeV : place)(forDot);   // карточка едет вместе с точкой
    },
    open: function (key) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (!a) return false; open(a); return true; },
    close: function () { close(); },
    press: function (key, on) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (a) press(a, on); return !!a; },   // проверки и снимки вариантов
    variant: function () { return HV; },
    mark: function (key, cls) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (a) a.el.classList.add(cls); return !!a; },
    // для проверок (window.__e2.spots): точки текущего кадра — ключ, место на экране, видна ли; открытая карточка
    state: function () {
      return { frame: built, dots: active.map(function (a) { return { key: a.hs.key, x: +a.x.toFixed(1), y: +a.y.toFixed(1), d: +a.d.toFixed(3), shown: a.el.classList.contains('show'), cls: a.el.className }; }),
        open: forDot && pop.classList.contains('show') ? { key: forDot.hs.key, text: HV ? text(forDot.hs) : txt.textContent, box: HV ? (function (q) { return [q.left, q.top, q.right, q.bottom].map(function (v) { return +v.toFixed(1); }); })(pop.getBoundingClientRect()) : undefined, side: HV ? side : undefined } : null,
        variant: HV, heroes: HV ? heroes.map(function (q) { return q.map(function (v) { return +v.toFixed(1); }); }) : undefined };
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
