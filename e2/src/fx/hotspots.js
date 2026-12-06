// fx/hotspots.js — точки-инфо: блик света на объекте, по касанию — текст прямо на рисунке («Луч»; решение Нарека 05.12, вариант V4 из 55-hotspots-variants,
// e2.0.49: остальные варианты и прежняя карточка-бумага убраны).
// Точка едет вместе с объектом при наклоне: глубина — та же, что у шейдера (слой здания — глубина по точкам, иначе средняя глубина здания;
// земля — размытая карта глубины кадра), экранное место — обратный ход крючка uv (E2.Stage.view().project), считается ПОСЛЕ кадра (крючок after),
// поэтому точка не отстаёт от камеры шоу. Текст — facts здания на языке страницы (E2.lang). Без шейдера, cost 0.
// Касание: точка 44 px. Открыто: сцена мягко гаснет вокруг (круг света остаётся на точке), под текстом — тёмный мягкий подклад, текст проявляется
// спокойно, как свет в зале музея; закрытие — так же мягко (не быстрее появления, ~600 мс ease-in-out, текст чуть позже затемнения) и без движения.
// Текст — по центру экрана (чуть ниже середины, под большой палец), крестик под текстом на широкой зоне; закрыть — касание в любое место, короткое касание текста, смах вниз. Окно не закрывает героя кадра (прямоугольники actors.list[].rect на экране),
// остальные точки при чтении притухают. Место и затемнение едут за точкой только transform-ом (120 Гц, без перекладки вёрстки).
// Другие эффекты добавляют свои точки через E2.Spots.provide(fn(i) → [{key, layer, u, v, text, cls}]) — так надписи (fx/inscriptions.js).
E2.Spots = (function () {
  var providers = [], box = null, pop = null, ttl = null, txt = null, btn = null, dim = null, disc = null, safe = null, fit = '', active = [], built = -1,
      forDot = null, cfgRef = null, heroes = [], side = '', discS = 0;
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
    if (!pop) return;
    pop.classList.remove('show'); dim.classList.remove('show'); document.body.classList.remove('hs-reading'); box.classList.remove('hs-open'); forDot = null;
    active.forEach(function (a) { a.el.classList.remove('on'); });
  }
  // Место для текста по высоте: от выреза сверху (Dynamic Island / статус, env(safe-area-inset-top) через пробник #hsSafe; не выше 56 px)
  // до верха нижнего ряда ‹ меню › (под ним — полоска iPhone). Текст не выше этого места; лишнее прокручивается внутри #hsText.
  function room() {
    var H = window.innerHeight, s = safe ? safe.getBoundingClientRect() : null, bar = document.getElementById('bar');
    var top = Math.max(56, (s ? s.top : 0) + 8), bot = H - (s ? H - s.bottom : 0) - 8;
    var br = bar && bar.getBoundingClientRect();
    if (br && br.height && br.top > top + 160) bot = Math.min(bot, br.top - 8);
    return [top, Math.max(top + 120, bot)];
  }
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
  function open(a) {
    var p = parts(text(a.hs));
    ttl.textContent = p[0]; ttl.hidden = !p[0]; txt.textContent = p[1]; txt.scrollTop = 0;
    active.forEach(function (b) { b.el.classList.toggle('on', b === a); });
    box.classList.add('hs-open'); fit = ''; side = '';
    forDot = a; place(a);
    void pop.offsetWidth;   // место встало до перехода: текст проявляется на своём месте, а не едет из прошлого
    pop.classList.add('show'); document.body.classList.add('hs-reading');   // плашки кадра тихо гаснут на время чтения
    if (!a.hs.insc) dim.classList.add('show');   // у надписи сцена не гаснет — её же и смотрят (под текстом всё равно свой подклад)
  }
  function place(a) {   // текст по центру экрана (чуть ниже середины — под большой палец); героя не закрывает: сдвиг выше/ниже; пока открыт — не прыгает
    var r = room(), W = window.innerWidth, st = document.getElementById('stage').getBoundingClientRect();
    var key = r[0] + ':' + r[1] + ':' + W + ':' + txt.textContent;
    if (key !== fit) {
      fit = key; txt.style.maxHeight = ''; var rest = pop.offsetHeight - txt.offsetHeight; txt.style.maxHeight = Math.max(48, r[1] - r[0] - rest) + 'px';
      var w = pop.offsetWidth, h = pop.offsetHeight, x = E2.clamp(st.left + st.width / 2 - w / 2, 12, Math.max(12, W - 12 - w));
      var lo = r[0], hi = Math.max(lo, r[1] - h), ideal = E2.clamp((r[0] + r[1]) / 2 + 0.04 * (r[1] - r[0]) - h / 2, lo, hi), best = null;
      for (var y = lo; y <= hi + 0.5; y += 8) {   // ближе к центру — лучше; герой под текстом — дорого; точка под текстом — тоже невыгодно
        var cover = (a.x + st.left >= x - 28 && a.x + st.left <= x + w + 28 && a.y >= y - 28 && a.y <= y + h + 28) ? 600 : 0;
        var score = overlap(x, y, w, h) * 20 + cover + Math.abs(y - ideal);
        if (!best || score < best[1]) best = [y, score];
      }
      place.x = x; place.y = best ? best[0] : ideal; side = Math.abs(place.y - ideal) < 12 ? 'center' : (place.y < ideal ? 'up' : 'down');
    }
    pop.style.transform = 'translate3d(' + place.x.toFixed(1) + 'px,' + place.y.toFixed(1) + 'px,0)';
    var S = 2 * Math.max(window.innerWidth, window.innerHeight);   // диск затемнения: больше экрана вдвое, чтобы край не попал в кадр при любой точке
    if (S !== discS) { discS = S; disc.style.width = disc.style.height = S + 'px'; }
    disc.style.transform = 'translate3d(' + (a.x - S / 2).toFixed(1) + 'px,' + (a.y - S / 2).toFixed(1) + 'px,0)';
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
      b.style.setProperty('--i', String(active.length));   // свой такт у каждой точки, чтобы не мигали хором
      b.addEventListener('pointerdown', function () { press(a, true); });   // нажатие видно сразу, до отпускания пальца
      ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) { b.addEventListener(t, function () { press(a, false); }); });
      box.appendChild(b); active.push(a);
    });
  }
  function press(a, on) { a.el.classList.toggle('press', !!on); }
  return {
    provide: function (fn) { providers.push(fn); },
    init: function (cfg) {
      cfgRef = cfg;
      var stage = document.getElementById('stage');
      dim = el('div', 'hsDim', '', stage); disc = el('div', 'hsDisc', '', dim);
      box = el('div', 'hotspots', '', stage);
      safe = el('div', 'hsSafe');   // пробник вырезов экрана: top/bottom = env(safe-area-inset-*)
      pop = el('div', 'hsPopup');
      ttl = el('div', 'hsTitle', '', pop); txt = el('div', 'hsText', '', pop); btn = el('button', 'hsBack', '', pop); btn.type = 'button';
      btn.textContent = '×'; btn.setAttribute('aria-label', { hy: 'փակել', ru: 'закрыть', en: 'close' }[E2.lang()]);
      btn.addEventListener('click', close);
      // закрыть: касание в любое место затемнения; на самом тексте — короткое касание или смахивание вниз (протяжка внутри прокручиваемого текста — это чтение, не закрытие)
      document.addEventListener('pointerdown', function (e) { if (forDot && pop.classList.contains('show') && !pop.contains(e.target) && e.target !== forDot.el) close(); });
      var sw = null;
      pop.addEventListener('pointerdown', function (e) { sw = { id: e.pointerId, x: e.clientX, y: e.clientY, t: e.timeStamp, scroll: txt.scrollHeight > txt.clientHeight + 2 && txt.contains(e.target) }; });
      pop.addEventListener('pointercancel', function () { sw = null; });
      pop.addEventListener('pointerup', function (e) {
        var g = sw; sw = null; if (!g || g.id !== e.pointerId || !pop.classList.contains('show')) return;
        var dx = e.clientX - g.x, dy = e.clientY - g.y;
        if (Math.abs(dx) < 10 && Math.abs(dy) < 10 && e.timeStamp - g.t < 600) close();
        else if (!g.scroll && dy > 56 && dy > Math.abs(dx) * 1.4) close();
      });
      document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    },
    // после каждого кадра: при смене кадра точки прячутся, на новом — строятся заново; иначе едут за наклоном
    after: function (S, view) {
      var i = E2.Stage.frame(), fading = E2.Stage.fading(), css = view.css();
      if (fading || !S.fa) { if (active.length && active[0].el.classList.contains('show')) { close(); active.forEach(function (a) { a.el.classList.remove('show'); }); } return; }
      if (built !== i) build(i, S.fa);
      heroes = heroRects(i, S.fa, view, css);
      active.forEach(function (a) {
        var q = view.project(a.hs.u, a.hs.v, a.d);
        a.x = q[0] * css[0]; a.y = q[1] * css[1];
        a.el.style.transform = 'translate(' + a.x.toFixed(1) + 'px,' + a.y.toFixed(1) + 'px)';
        if (!a.el.classList.contains('show')) a.el.classList.add('show');
      });
      if (forDot && pop.classList.contains('show')) place(forDot);   // текст и затемнение едут вместе с точкой
    },
    open: function (key) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (!a) return false; open(a); return true; },
    close: function () { close(); },
    press: function (key, on) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (a) press(a, on); return !!a; },   // проверки и снимки
    mark: function (key, cls) { var a = active.filter(function (x) { return x.hs.key === key; })[0]; if (a) a.el.classList.add(cls); return !!a; },
    // для проверок (window.__e2.spots): точки текущего кадра — ключ, место на экране, видна ли; открытый текст и его место
    state: function () {
      return { frame: built, dots: active.map(function (a) { return { key: a.hs.key, x: +a.x.toFixed(1), y: +a.y.toFixed(1), d: +a.d.toFixed(3), shown: a.el.classList.contains('show'), cls: a.el.className }; }),
        open: forDot && pop.classList.contains('show') ? { key: forDot.hs.key, text: text(forDot.hs), box: (function (q) { return [q.left, q.top, q.right, q.bottom].map(function (v) { return +v.toFixed(1); }); })(pop.getBoundingClientRect()), side: side } : null,
        heroes: heroes.map(function (q) { return q.map(function (v) { return +v.toFixed(1); }); }) };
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
