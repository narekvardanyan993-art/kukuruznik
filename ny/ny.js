/* chka.am/ny — новогодняя открытка (второй проход). Рисунки и герои готовые (Погос-Петрос: Gemini, Veo): код их двигает по карте глубины,
   зажигает нарисованные окна, кладёт снег по готовой маске и листает кадры роликов. Ролики лежат листами кадров (*-h, *-t, *-w), а не видео:
   iPhone в режиме экономии видео сам не запускает, а лист листается всегда, без рывка на стыке и с любой скоростью.
   Всё движение — от одних часов now() и очереди go(): так страницу можно снять покадрово (tools/test_ny.mjs --film).
   Имя — только в ссылке после «#» (см. head.js). */
(function () {
  'use strict';
  var T = {
    hy: { to: 'Ում', from: 'Ումից', send: 'Ուղարկել', save: 'Պահել նկարը', copy: 'Պատճենել հղումը', copied: 'Հղումը պատճենված է', ready: 'Բացիկը պատրաստ է', again: 'Եվս մեկը', shop: 'Թանգարանի խանութ',
      own: 'Ուղարկել քոնը', old: 'Տեսնել հին Երևանը', open: 'Բացել նամակը', tilt: 'Թեքել', hold: 'Սեղմած պահիր նկարը՝ պահելու համար', share: 'Քեզ բացիկ է եկել հին Երևանից', mute: 'Ձայն', mark: 'Նամականիշ', s: { a: 'Պողոս-Պետրոս եկեղեցի', b: 'Շունը պատի տակ', f: 'Կինոթատրոն' }, sub: '', title: 'Ամանորյա բացիկ հին Երևանից · Չկա' },
    ru: { to: 'Кому', from: 'От кого', send: 'Отправить', save: 'Сохранить картинку', copy: 'Скопировать ссылку', copied: 'Ссылка скопирована', ready: 'Открытка готова', again: 'Ещё одну', shop: 'Лавка музея',
      own: 'Отправить свою', old: 'Посмотреть старый Ереван', open: 'Открыть письмо', tilt: 'Наклон', hold: 'Подержи палец на картинке, чтобы сохранить', share: 'Тебе открытка из старого Еревана', mute: 'Звук', mark: 'Марка', s: { a: 'Церковь Погос-Петрос', b: 'Собака у стены', f: 'Кинотеатр' }, sub: 'С Новым годом', title: 'Новогодняя открытка из старого Еревана · Չկա' },
    en: { to: 'To', from: 'From', send: 'Send', save: 'Save picture', copy: 'Copy link', copied: 'Link copied', ready: 'Your card is ready', again: 'One more', shop: 'Museum shop',
      own: 'Send your own', old: 'See old Yerevan', open: 'Open the letter', tilt: 'Tilt', hold: 'Press and hold the picture to save it', share: 'A card for you from old Yerevan', mute: 'Sound', mark: 'Stamp', s: { a: 'Poghos-Petros church', b: 'The dog by the wall', f: 'Cinema' }, sub: 'Happy New Year', title: 'A New Year card from old Yerevan · Չկա' }
  };
  var META = {"a-h":{"n":110,"cols":12,"w":114,"h":141,"g":2,"sw":1416,"sh":1450,"fps":24,"x":225,"y":1251},"b-h":{"n":173,"cols":12,"w":178,"h":137,"g":2,"sw":2184,"sh":2115,"fps":24,"x":345,"y":1271},"b-t":{"n":161,"cols":11,"w":173,"h":118,"g":2,"sw":1947,"sh":1830,"fps":24,"x":350,"y":1292},"f-h":{"n":89,"cols":10,"w":147,"h":153,"g":2,"sw":1510,"sh":1413,"fps":12,"x":97,"y":1239},"f-w":{"n":37,"cols":5,"w":356,"h":206,"g":2,"sw":1800,"sh":1680,"fps":12,"x":412,"y":1192}};
  var AW = 768, AH = 1600, MAX = 24, G1 = 'Շնորհավոր', G2 = 'Նոր տարի';
  // spire — где кончается небо; low — низ героя; mark — кусок рисунка на марке; near — откуда падает снег с ветки (доли ширины и строки рисунка)
  var SC = {
    a: { spire: 566, low: 1396, zoom: 1.25, fx: 430, mark: [150, 570, 480], hero: 'a-h', pace: 0.9, mouth: [293, 1284], near: [[0.86, 985], [0.92, 960], [0.97, 1000]], lamp: 6 },
    b: { spire: 690, low: 1420, zoom: 1.42, fx: 385, mark: [215, 985, 440], hero: 'b-h', tap: 'b-t', pace: 1, near: [[0.03, 930], [0.07, 960], [0.11, 985]], lamp: 6 },
    f: { spire: 700, low: 1398, zoom: 1.2, fx: 335, mark: [70, 850, 500], hero: 'f-h', water: 'f-w', pace: 1, near: [[0.2, 1040], [0.5, 1030], [0.8, 1035]], lamp: 8 }
  };
  var $ = function (id) { return document.getElementById(id); }, root = document.documentElement;
  var stage = $('stage'), sceneEl = $('scene'), gl = $('gl'), near = $('near'), skyC = $('sky'), greet = $('greet');
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches, coarse = matchMedia('(pointer: coarse)').matches;
  var card = NY.card, lang = NY.lang, scene = card ? card.s : 'a', mode = card ? 'full' : 'mark', opened = false;
  var clamp = function (x, a, b) { return x < a ? a : x > b ? b : x; }, ss = function (a, b, x) { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }, mix = function (a, b, k) { return a + (b - a) * k; };
  var now = function () { return performance.now(); }, rnd = Math.random;

  // ---------- часы и очередь движений ----------
  var E = { out: function (p) { return 1 - Math.pow(1 - p, 4); }, io: function (p) { return p * p * p * (p * (p * 6 - 15) + 10); }, 'in': function (p) { return p * p * p; }, lin: function (p) { return p; }, back: function (p) { var c = 1.4; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); } };
  var Q = [];
  function go(at, dur, ease, fn, done) { var q = { t: now() + at, d: Math.max(1, dur), e: E[ease] || E.out, f: fn, z: done, on: false }; Q.push(q); return q; }
  function after(at, fn) { return go(at, 1, 'lin', null, fn); }
  function drop(q) { var i = Q.indexOf(q); if (i >= 0) Q.splice(i, 1); }
  function tick(t) {
    for (var i = 0, L = Q.slice(); i < L.length; i++) { var q = L[i], p = (t - q.t) / q.d; if (p < 0 || Q.indexOf(q) < 0) continue; if (q.f) q.f(q.e(Math.min(1, p)), Math.min(1, p)); if (p >= 1) { drop(q); if (q.z) q.z(); } }
  }

  // ---------- имя: любые буквы, до 24 знаков, без управляющих и «переворачивающих» символов ----------
  var seg = window.Intl && Intl.Segmenter ? new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
  function signs(s) { return seg ? Array.from(seg.segment(s), function (x) { return x.segment; }) : Array.from(s); }
  function clean(s, live) {
    s = String(s || '').replace(/[\u0000-\u001f\u007f-\u009f\u200b\u200e\u200f\u2028-\u202e\u2060-\u206f\ufeff]/g, ' ').replace(/\s+/g, ' ');
    s = live ? s.replace(/^ /, '') : s.trim();
    var a = signs(s).slice(0, MAX), t = a.join('');
    while (t.length > 72) { a.pop(); t = a.join(''); }
    return t;
  }
  function pack(s, l, to, from) {
    var u = new TextEncoder().encode(s + NY.langs.indexOf(l) + '\n' + to + (from ? '\n' + from : '')), b = '', i;
    for (i = 0; i < u.length; i++) b += String.fromCharCode(u[i]);
    return 'k' + btoa(b).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '') + '1';       // последний знак — всегда цифра: мессенджер не откусит хвост ссылки
  }
  if (card) { card.to = clean(card.to); card.from = clean(card.from); if (!card.to) { card = null; mode = 'mark'; root.className = 'send'; } }
  function who() { return card ? card : { to: clean($('to').value), from: clean($('from').value) }; }

  // ---------- язык ----------
  function words() {
    var t = T[lang]; root.lang = lang; document.title = t.title;
    document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = t[e.getAttribute('data-t')]; });
    $('mute').setAttribute('aria-label', t.mute); $('tilt').setAttribute('aria-label', t.tilt); $('env').setAttribute('aria-label', t.open); $('marks').setAttribute('aria-label', t.mark + ': ' + t.s[scene]);
    document.querySelectorAll('#langs button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-l') === lang)); });
    if (!$('ready').hidden) $('said').textContent = t.ready;
  }
  $('langs').addEventListener('click', function (e) {
    var l = e.target.getAttribute && e.target.getAttribute('data-l'); if (!l) return;
    lang = l; try { localStorage.setItem('chka-lang', l); } catch (x) {}
    words(); made.key = '';
  });

  // ---------- перо: буквы — штрихи (pen.json), толщина от направления и нажима ----------
  var PEN = null, prepd = {};
  var penReady = fetch('pen.json?v=2').then(function (r) { return r.json(); }).then(function (j) { PEN = j; }).catch(function () { PEN = {}; });
  function glyph(ch) {      // → {a: ширина, s: [[x,y,w,…]…], L: длина}
    var g = prepd[ch]; if (g) return g; var d = PEN[ch];
    if (ch === ' ') return (prepd[ch] = { a: 270, s: [], L: 60 });
    if (!d) return (prepd[ch] = { a: 0, s: [], L: 300, txt: ch });                     // знака нет в пере — ставим шрифтом
    g = { a: d[0], s: [], L: 0 };
    d[1].forEach(function (q) {
      var P = [], O = [], i, k; for (i = 0; i < q.length; i += 2) P.push([q[i], q[i + 1]]);
      for (i = 0; i < P.length - 1; i++) {
        var a = P[Math.max(0, i - 1)], b = P[i], c = P[i + 1], e = P[Math.min(P.length - 1, i + 2)], n = Math.max(1, Math.ceil(Math.hypot(c[0] - b[0], c[1] - b[1]) / 17));
        for (k = 0; k < n; k++) { var t = k / n, z = function (m) { return 0.5 * (2 * b[m] + (c[m] - a[m]) * t + (2 * a[m] - 5 * b[m] + 4 * c[m] - e[m]) * t * t + (3 * b[m] - a[m] - 3 * c[m] + e[m]) * t * t * t); }; O.push([z(0), z(1)]); }
      }
      O.push(P[P.length - 1]); var w = 0, R = [], N = O.length;
      for (i = 0; i < N; i++) {
        var u = O[Math.max(0, i - 1)], v = O[Math.min(N - 1, i + 1)], dx = v[0] - u[0], dy = v[1] - u[1], an = Math.atan2(dy, dx);
        var pw = (0.52 + 0.74 * Math.max(0, Math.sin(an + 0.15)) + 0.12 * Math.abs(Math.cos(an))) * Math.min(1, 0.45 + i / 4, 0.42 + (N - 1 - i) / 5); if (N < 5) pw = 1.25;
        w = i ? w * 0.6 + pw * 0.4 : pw; R.push(O[i][0], O[i][1], w); if (i) g.L += Math.hypot(O[i][0] - O[i - 1][0], O[i][1] - O[i - 1][1]);
      }
      g.s.push(R); g.L += 120;
    });
    return (prepd[ch] = g);
  }
  var tctx = document.createElement('canvas').getContext('2d');
  function adv(ch) { var g = glyph(ch); if (g.txt) { tctx.font = '700px "Chka Serif", Georgia, serif'; g.a = g.a || tctx.measureText(ch).width + 40; } return g.a; }
  function wide(s) { return signs(s).reduce(function (a, c) { return a + adv(c); }, 0); }
  // строка → список букв с местом; px — кегль (1000 единиц)
  function lay(text, x, y, px, pen, col, ls) { var out = []; signs(text).forEach(function (c) { var g = glyph(c), a = adv(c); if (c !== ' ') out.push({ g: g, x: x, y: y, s: px / 1000, w: pen, c: col }); x += a * px / 1000 * (ls || 1); }); return out; }
  // рисует букву от доли p0 до p1
  function stroke(ctx, it, p0, p1, halo) {
    var g = it.g, s = it.s, from = p0 * g.L, to = p1 * g.L, L = 0, i, j;
    if (g.txt) { if (p1 >= 1 && p0 < 1) { ctx.fillStyle = it.c; ctx.font = (700 * s) + 'px "Chka Serif", Georgia, serif'; ctx.textAlign = 'left'; ctx.fillText(g.txt, it.x + 20 * s, it.y); } return null; }
    var last = null; ctx.lineCap = 'round'; ctx.strokeStyle = it.c;
    for (i = 0; i < g.s.length; i++) {
      var S = g.s[i];
      for (j = 3; j < S.length; j += 3) {
        var d = Math.hypot(S[j] - S[j - 3], S[j + 1] - S[j - 2]); if (L > to) return last;
        if (L + d >= from) {
          var x0 = it.x + S[j - 3] * s, y0 = it.y + S[j - 2] * s, x1 = it.x + S[j] * s, y1 = it.y + S[j + 1] * s;
          ctx.lineWidth = Math.max(0.6, it.w * S[j + 2]); ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
          if (halo) { ctx.globalCompositeOperation = 'destination-over'; ctx.strokeStyle = halo; ctx.lineWidth = it.w * 5; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); ctx.globalCompositeOperation = 'source-over'; ctx.strokeStyle = it.c; }
          last = [x1, y1];
        }
        L += d;
      }
      L += 120;
    }
    return last;
  }
  // «писарь»: очередь букв на холсте, пишет со временем
  function Writer(ctx, halo) { this.c = ctx; this.h = halo; this.q = []; this.i = 0; this.p = 0; this.v = 4200; this.many = 1; this.tip = null; this.onletter = null; }
  Writer.prototype.set = function (items, done) { this.q = items; this.i = done || 0; this.p = 0; for (var i = 0; i < this.i; i++) stroke(this.c, items[i], 0, 1, this.h); };
  Writer.prototype.step = function (dt) {
    var left = this.q.length - this.i; if (left <= 0) return false; var go = this.v * dt * (this.many === 1 ? 1 + Math.max(0, left - 2) * 0.7 : 1);
    while (go > 0.01 && this.i < this.q.length) {
      var it = this.q[this.i], L = it.g.L, n = Math.min(1, this.p + go / L); if (this.p === 0 && this.onletter) this.onletter(it);
      this.tip = stroke(this.c, it, this.p, n, this.h) || this.tip; go -= (n - this.p) * L; this.p = n; if (n >= 1) { this.i++; this.p = 0; }
    }
    return true;
  };
  Writer.prototype.rush = function () { while (this.i < this.q.length) this.step(1); };
  function fitc(c, w, h) { var d = Math.min(window.devicePixelRatio || 1, 2.5), cw = Math.round(w * d), ch = Math.round(h * d); if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; } var x = c.getContext('2d'); x.setTransform(d, 0, 0, d, 0, 0); x.clearRect(0, 0, w, h); return x; }
  function split(name) {      // имя на две строки: по пробелу или дефису ближе к середине, иначе пополам
    var a = signs(name), best = -1, i; for (i = 1; i < a.length - 1; i++) if ((a[i] === ' ' || a[i] === '-') && (best < 0 || Math.abs(i - a.length / 2) < Math.abs(best - a.length / 2))) best = i;
    if (best < 0) { best = Math.ceil(a.length / 2) - 1; return [a.slice(0, best + 1).join('') , a.slice(best + 1).join('')]; }
    return [a.slice(0, a[best] === ' ' ? best : best + 1).join(''), a.slice(best + 1).join('')];
  }

  // ---------- поздравление в небе: раскладка общая для экрана и картинки ----------
  function verse(W, H, k0, one) {
    var w = who(), sub = T[lang].sub, k = k0, rows, i, tall, n1 = w.to ? [w.to] : [], split2 = false;
    var build = function () {
      rows = []; var fit = function (t, px, lo) { return Math.max(lo, Math.min(px, W / Math.max(1, wide(t)) * 1000)); }, G = one ? [G1 + ' ' + G2 + (w.to ? ',' : '')] : [G1, G2 + (w.to ? ',' : '')];
      G.forEach(function (t) { rows.push([t, fit(t, (one ? 37 : 45) * k, 10), 1.02, '#fff8ec', 'g']); });
      if (sub) rows.push([sub, fit(sub, 22 * k, 12), 1.12, 'rgba(255,248,236,.8)', 'sub']);
      if (w.to) {
        var px = 58 * k, need = W / wide(w.to) * 1000; if (need < 34 * k && signs(w.to).length > 9) { n1 = split(w.to); split2 = true; }
        px = Math.min.apply(null, n1.map(function (t) { return fit(t, px, 13); })); n1.forEach(function (t, j) { rows.push([t, px, j ? 0.98 : 1.14, '#f6d695', 'n']); });
      }
      if (w.from) rows.push(['— ' + w.from, fit('— ' + w.from, 29 * k, 11), 1.5, 'rgba(255,248,236,.94)', 'f']);
      tall = rows.reduce(function (a, r) { return a + r[1] * r[2]; }, 0) + rows[rows.length - 1][1] * 0.28;
    };
    build(); for (i = 0; i < 40 && tall > H; i++) { k *= 0.965; build(); }
    return { rows: rows, tall: tall, k: k };
  }
  function put(v, cx, top, pen) {      // → буквы и рамки строк
    var y = top, items = [], boxes = []; v.rows.forEach(function (r) {
      y += r[1] * r[2]; var w = wide(r[0]) * r[1] / 1000, x = cx - w / 2; items = items.concat(lay(r[0], x, y - r[1] * 0.1, r[1], Math.max(pen * 0.8, r[1] * 0.056), r[3]));
      boxes.push({ c: r[4], text: r[0], l: x, r: x + w, t: y - r[1] * 0.92, b: y + r[1] * 0.2, px: r[1] });
    }); return { items: items, boxes: boxes };
  }
  var greetW = null, boxes = [], greetOn = false;
  function speak() { var w = who(); greet.textContent = G1 + ' ' + G2 + (w.to ? ', ' + w.to : '') + (w.from ? '. ' + w.from : ''); }
  function write(anim, ms) {      // anim — выводит пером за ms
    var x = fitc(skyC, V.w, V.h), H = box.bottom - box.top, W = V.w * 0.88, k = clamp(V.w / 390, 0.6, 1.6), v = verse(W, H, k, false); if (v.k < k * 0.82) { var v1 = verse(W, H, k, true); if (v1.k > v.k * 1.02) v = v1; }
    var r = put(v, V.w / 2, box.top + Math.max(0, (H - v.tall) * 0.42), 1.5); boxes = r.boxes; greetOn = true; speak();
    greetW = new Writer(x, 'rgba(10,12,34,.05)'); greetW.many = 2; var len = r.items.reduce(function (a, i) { return a + i.g.L; }, 0); greetW.v = len / ((ms || 1000) / 1000);
    greetW.set(r.items, anim ? 0 : r.items.length); if (anim) { var c = 0; greetW.onletter = function () { if (c++ % 3 === 0) play('s-pen', 0.05, 0, 0.8 + rnd() * 0.3); }; }
  }
  function hush() { greetOn = false; greetW = null; boxes = []; fitc(skyC, V.w, V.h); }

  // ---------- вид: какая часть рисунка на экране ----------
  var V = { w: 1, h: 1, s: 1, x: 0, y: 0, d: 1 }, box = { top: 0, bottom: 100 };
  function view() {
    var w = sceneEl.clientWidth || 1, h = sceneEl.clientHeight || 1, S = SC[scene]; V.d = Math.min(window.devicePixelRatio || 1, 2); V.w = w; V.h = h;
    if (mode === 'mark') { V.d = Math.min(3, V.d * 1.5); V.s = w / S.mark[2]; V.x = S.mark[0]; V.y = S.mark[1]; }
    else {
      // камера ближе к герою, насколько пускает экран: сверху — место поздравлению в небе, снизу — двум строкам
      var full = mode === 'full', st = parseFloat(getComputedStyle($('corner')).top) || 0, top = full ? st + 30 : h * 0.05, need = full ? clamp(h * 0.23, 140, 205) : h * 0.27, foot = full ? 98 : h * 0.035, s0 = Math.max(w * 1.05 / AW, h * 1.012 / AH);
      V.s = clamp((h - foot - need - top) / (S.low - S.spire), s0, s0 * S.zoom); var vw = w / V.s, pad = 14; V.x = clamp(S.fx - vw / 2, pad, AW - vw - pad);
      V.y = clamp(S.low - (h - foot) / V.s, 8, Math.max(8, S.spire - (need * 0.8 + top) / V.s)); V.y = Math.min(V.y, AH - h / V.s - 6);
      box.top = top; box.bottom = (S.spire - V.y) * V.s - 8;
    }
    [gl, near].forEach(function (c) { var cw = Math.round(w * V.d), ch = Math.round(h * V.d); if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; } });
  }

  // ---------- сцена (WebGL) ----------
  var G = null, tex = {}, cur = null;
  var VS = 'attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}';
  var FS = 'precision highp float;varying vec2 v;uniform sampler2D A,B,D,M,H,I;uniform vec4 R;uniform vec2 L;uniform float T,C,O,Y,W,K,J;' +
    'uniform vec4 h1,g1,f1,h2,g2,f2;uniform vec2 z1,z2;' +
    'float m(vec2 p,float x,float y){return texture2D(M,(clamp(p,.003,.997)+vec2(x,y))*vec2(.25,.5)).r;}' +
    'vec3 cell(sampler2D S,vec4 g,vec2 z,float f,vec2 p,vec2 wh){f=floor(f+.5);float c=mod(f,g.x),r=floor(f/g.x+.0001);return texture2D(S,(vec2(c,r)*(wh+2.*g.y)+g.y+p*wh)/z).rgb;}' +
    'vec4 act(sampler2D S,vec4 h,vec4 g,vec2 z,vec4 f,vec2 q){vec2 p=(q*vec2(768.,1600.)-h.xy)/h.zw;if(f.w<=0.||p.x<0.||p.y<0.||p.x>1.||p.y>1.)return vec4(0.);' +
    'vec3 c=mix(cell(S,g,z,f.x,p,h.zw),cell(S,g,z,f.y,p,h.zw),f.z);return vec4(c,cell(S,g,z,g.z,p,h.zw).r*f.w);}' +
    'void main(){vec2 p=R.xy+v*R.zw,q=p;for(int i=0;i<6;i++)q=p-L*(m(q,0.,0.)-.34);' +
    'float sw=m(q,1.,1.)*2.,dr=clamp(m(q,3.,0.)*2.-1.,0.,1.);' +
    'vec2 wv=vec2((sin(T*1.15+q.y*11.)+.55*sin(T*2.35+q.y*19.+1.7)+.3*sin(T*4.6+q.x*30.))*.0030*W+J*.006*sin(T*17.),0.);' +
    'vec2 rp=vec2(sin(q.y*300.-T*2.6)*.0016+sin(q.y*140.+T*1.7)*.0012,0.);' +
    'q+=sw*mix(wv,rp,K);q.x+=dr*.020*sin(T*.055);q=clamp(q,.001,.999);' +
    'vec3 a=texture2D(A,q).rgb,b=texture2D(B,q).rgb;float o=m(q,0.,1.),br=sw*(1.-K);' +
    'vec3 c=mix(a,b,smoothstep(o-.12,o+.12,C*1.14-.12-br*J*.9));' +
    'vec4 u=act(H,h1,g1,z1,f1,q);c=mix(c,u.rgb,u.a);u=act(I,h2,g2,z2,f2,q);c=mix(c,u.rgb,u.a);' +
    'float l=dot(c,vec3(.299,.587,.114)),g=m(q,1.,0.),k=m(q,2.,0.),e=m(q,3.,1.),s=clamp(m(q,3.,0.)*2.,0.,1.);' +
    'float on=smoothstep(k*.86,k*.86+.05,O),hit=on*(1.-smoothstep(k*.86+.05,k*.86+.16,O));' +
    'float fl=.105*sin(T*(1.5+k*2.1)+k*40.)+.075*sin(T*(3.7+k*3.3)+k*17.)+.05*sin(T*(9.1+k*5.)+k*71.);' +
    'vec3 off=vec3(.29,.26,.36)*(.62+.5*l);c=mix(c,mix(off,c*(1.+fl+hit*.35),on),g);c*=1.+e*((on*(1.+fl*1.5+hit*.25))-1.)*.62*(1.-g);' +
    'float w=s*smoothstep(.34,.7,l)*step(q.y,.42);vec2 n=floor(q*vec2(48.,100.));c*=1.+w*.6*sin(T*1.6+fract(sin(dot(n,vec2(12.98,78.23)))*4375.5)*6.28);' +
    'if(Y<1.){vec3 d=texture2D(D,q).rgb;float y=smoothstep(q.y*.55,q.y*.55+.45,Y);vec3 t=mix(d,d*vec3(.62,.56,.74),smoothstep(0.,.5,y));c=mix(t,c,smoothstep(.25,1.,y));}' +
    'gl_FragColor=vec4(c,1.);}';
  var VP = 'attribute vec4 p;attribute vec2 e;uniform vec2 S;varying vec4 k;void main(){gl_Position=vec4(p.x/S.x*2.-1.,1.-p.y/S.y*2.,0.,1.);gl_PointSize=p.z*1.42;k=vec4(p.w,e.x,cos(e.y),sin(e.y));}';
  var FP = 'precision mediump float;uniform sampler2D A;varying vec4 k;void main(){vec2 q=(gl_PointCoord-.5)*1.42;q=vec2(q.x*k.z-q.y*k.w,q.x*k.w+q.y*k.z);if(max(abs(q.x),abs(q.y))>.49)discard;' +
    'vec4 t=texture2D(A,vec2((q.x+.5+k.y)*.25,(q.y+.5)*.5));gl_FragColor=vec4(t.rgb*vec3(.90,.94,1.)*t.a,t.a)*k.x;}';
  function prog(g, v, f) {
    var p = g.createProgram(); [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]].forEach(function (x) { var s = g.createShader(x[0]); g.shaderSource(s, x[1]); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(s) || 'shader'); g.attachShader(p, s); });
    g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw new Error(g.getProgramInfoLog(p) || 'link');
    var U = {}, i, n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS); for (i = 0; i < n; i++) { var u = g.getActiveUniform(p, i).name; U[u] = g.getUniformLocation(p, u); } return { p: p, U: U };
  }
  function initGL() {
    var g = gl.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' }); if (!g) return null;
    var o = { g: g, a: prog(g, VS, FS), b: prog(g, VP, FP), q: g.createBuffer(), s: g.createBuffer() };
    g.bindBuffer(g.ARRAY_BUFFER, o.q); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW);
    o.nil = g.createTexture(); g.bindTexture(g.TEXTURE_2D, o.nil); g.texImage2D(g.TEXTURE_2D, 0, g.RGB, 1, 1, 0, g.RGB, g.UNSIGNED_BYTE, new Uint8Array([0, 0, 0])); return o;
  }
  var imgs = {};
  function img(n) { return imgs[n] || (imgs[n] = new Promise(function (ok, no) { var i = new Image(); i.onload = function () { ok(i); }; i.onerror = function () { delete imgs[n]; no(new Error(n)); }; i.src = n; })); }
  function up(i, alpha) {
    var g = G.g, t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    g.texImage2D(g.TEXTURE_2D, 0, alpha ? g.RGBA : g.RGB, alpha ? g.RGBA : g.RGB, g.UNSIGNED_BYTE, i);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE);
    if (alpha) { g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR); } else g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
    return t;
  }
  function load(s) {      // сначала рисунки, следом — листы героев
    return Promise.all([img(s + '0.webp'), img(s + '.webp'), img(s + '-m.webp'), img('fl.webp'), card ? img(s + '-d.webp') : null]).then(function (r) {
      if (!G) { gl.style.backgroundImage = 'url(' + s + '.webp)'; return; }
      if (!tex[s]) tex[s] = { A: up(r[0]), B: up(r[1]), M: up(r[2]), D: r[4] ? up(r[4]) : G.nil }; if (!tex.fl) tex.fl = up(r[3], true);
      if (s === scene) cur = s; actors(s);
    });
  }
  var actorsP = {};
  function actors(s) {
    if (actorsP[s]) return actorsP[s]; var S = SC[s], x = tex[s];
    return (actorsP[s] = img(S.hero + '.webp').then(function (i) { if (G) x.H = up(i); return S.tap || S.water ? img((S.tap || S.water) + '.webp') : null; }).then(function (i) { if (G && i) x.I = up(i); }).catch(function () { delete actorsP[s]; }));
  }

  // ---------- герой: время идёт само, касание ускоряет или зовёт ----------
  var hero = { t: 0, a: 0, live: !card, boost: 0, tap: -1, ta: 0, w: 0 };
  function heroStep(dt) {
    var x = tex[cur]; if (!x || !x.H || !hero.live) return; var S = SC[cur], m = META[S.hero];
    hero.a = Math.min(1, hero.a + dt * 2.4); hero.boost *= Math.exp(-dt * 0.75); if (hero.boost < 0.02) hero.boost = 0;
    if (!(S.tap && hero.ta > 0.98)) hero.t += dt * m.fps * S.pace * (1 + hero.boost);
    if (S.water && x.I) hero.w += dt * META[S.water].fps * (1 + hero.boost * 0.4);
    if (S.tap && hero.tap >= 0) {
      var q = META[S.tap]; hero.tap += dt * q.fps; var out = hero.tap > q.n - 8; hero.ta = clamp(hero.ta + dt * (out ? -4 : 5), 0, 1);
      if (out && hero.t > 1) { hero.t = 0; } if (hero.tap >= q.n - 1) { hero.tap = q.n - 1; if (hero.ta <= 0) hero.tap = -1; }
    }
  }
  function poke() {      // отклик героя
    var S = SC[scene]; shake(); if (!hero.live) return;
    if (S.tap && tex[cur] && tex[cur].I) { if (hero.tap < 0) { hero.tap = 0; hero.ta = 0; } else if (hero.tap > 60 && hero.tap < META[S.tap].n - 20) hero.tap = 52; }      // спит → поднимает голову; уже смотрит → снова виляет
    else hero.boost = calm ? 0.6 : Math.min(1.7, hero.boost + 1.5);
  }
  function frames(u, h, g, f, z, name, t, a) {
    var gg = G.g, m = META[name]; if (!m) { gg.uniform4f(f, 0, 0, 0, 0); return; }
    var i = Math.floor(t) % m.n, j = name.slice(-1) === 't' ? Math.min(m.n - 1, i + 1) : (i + 1) % m.n;
    gg.uniform4f(h, m.x, m.y, m.w, m.h); gg.uniform4f(g, m.cols, m.g, m.n, 0); gg.uniform2f(z, m.sw, m.sh); gg.uniform4f(f, i, j, t - Math.floor(t), a);
  }

  // ---------- снег ----------
  var N = 0, NF = 0, NB = 70, P = null, buf = null, X = 0, Yy = 1, Z = 2, UX = 3, UY = 4, PH = 5, OM = 6, CE = 7, RO = 8, LA = 9, AG = 10, KK = 11, clump = [], cl = 0;
  function born(i, any) { var o = i * KK; P[o + X] = (rnd() * 1.2 - 0.12) * V.w; P[o + Yy] = any ? (rnd() * 1.1 - 0.05) * V.h : -30 - rnd() * 40; P[o + UX] = P[o + UY] = 0; P[o + LA] = 0.74 + 0.22 * P[o + Z] + 0.1 * rnd(); P[o + AG] = 0; }
  function snow() {
    var small = mode === 'mark'; N = small ? 46 : clamp(Math.round(V.w * V.h / 1500), 90, 240); NF = small ? 0 : 16; P = new Float32Array((N + NF) * KK); buf = new Float32Array((N + NB) * 6); clump = [];
    for (var i = 0; i < N + NF; i++) { var o = i * KK; P[o + Z] = i < N ? 0.05 + 0.95 * Math.pow(rnd(), 1.7) : 1.3 + 0.9 * rnd(); P[o + PH] = rnd() * 6.283; P[o + OM] = 0.7 + rnd() * 0.8; P[o + CE] = Math.floor(rnd() * 4); P[o + RO] = (rnd() - 0.5) * 1.6; born(i, true); P[o + AG] = 9; }
  }
  function step(dt, t) {
    var dr = Math.exp(-1.25 * dt), breeze = 5 + 5 * Math.sin(t * 0.21) + 3 * Math.sin(t * 0.53 + 1), i, o;
    for (i = 0; i < N + NF; i++) {
      o = i * KK; var z = P[o + Z], vy = (0.035 + 0.055 * z) * V.h; P[o + UX] *= dr; P[o + UY] *= dr; P[o + AG] += dt;
      P[o + X] += (breeze * (0.4 + z) + Math.sin(t * P[o + OM] + P[o + PH]) * (5 + 9 * z) + P[o + UX]) * dt; P[o + Yy] += (vy + P[o + UY]) * dt;
      if (P[o + Yy] > V.h * P[o + LA] + (i < N ? 0 : 200) || P[o + X] > V.w * 1.14 || P[o + X] < -V.w * 0.16 || P[o + Yy] < -140) born(i, false);
    }
    for (i = clump.length; i--;) { var c = clump[i]; c.t += dt; if (c.t < 0) continue; c.vy += 320 * dt * V.s; c.vx *= dr; c.vy *= Math.exp(-0.9 * dt); c.x += c.vx * dt; c.y += c.vy * dt; if (c.t > c.life) clump.splice(i, 1); }
  }
  var gust = 0, quiet = false;
  function shake() {      // с ветки (или карниза) осыпается снег
    if (!P || mode === 'mark') return; gust = 1; SC[scene].near.forEach(function (b, j) { for (var i = 0; i < 15 && clump.length < NB; i++) clump.push({ x: (b[0] * AW - V.x + (rnd() - 0.5) * 74) * V.s, y: (b[1] - V.y + (rnd() - 0.5) * 60) * V.s, vx: (rnd() - 0.4) * 26 * V.s, vy: rnd() * 30 * V.s, r: 2.4 + rnd() * rnd() * 7, t: -rnd() * 0.6 - j * 0.12, life: 0.9 + rnd() * 0.8, ce: Math.floor(rnd() * 4), a: rnd() * 6 }); });
    play('s-drop', 0.22, 0.12, 0.8 + rnd() * 0.2);
  }
  function whirl(x, y, vx, vy, pow) {
    if (!P) return; if (calm) { pow *= 0.35; vx = vy = 0; } var R = V.w * 0.42;
    for (var i = 0; i < N + NF; i++) {
      var o = i * KK, dx = P[o + X] - x, dy = P[o + Yy] - y, r = Math.hypot(dx, dy) + 1; if (r > R) continue;
      var f = (1 - r / R), a = f * f * pow * (0.55 + 0.5 * Math.min(1.4, P[o + Z])), c = f * 0.32;
      P[o + UX] = clamp(P[o + UX] + (-dy / r * 210 + dx / r * 60) * a + vx * c, -420, 420); P[o + UY] = clamp(P[o + UY] + (dx / r * 210 + dy / r * 60 - 120) * a + vy * c, -420, 420);
    }
  }

  // ---------- наклон ----------
  var tilt = { x: 0, y: 0, tx: 0, ty: 0, px: 0, py: 0, gx: 0, gy: 0, b0: null, g0: null, live: false };
  function onTilt(e) {
    if (e.gamma == null || e.beta == null) return; tilt.live = true;
    var a = (screen.orientation && screen.orientation.angle) || window.orientation || 0, gx = e.gamma, gy = e.beta;
    if (a === 90) { gx = e.beta; gy = -e.gamma; } else if (a === -90 || a === 270) { gx = -e.beta; gy = e.gamma; }
    if (tilt.b0 === null) { tilt.b0 = gy; tilt.g0 = gx; }
    tilt.b0 += (gy - tilt.b0) * 0.008; tilt.g0 += (gx - tilt.g0) * 0.008;                       // «ноль» медленно едет за рукой: как бы ни держали телефон
    tilt.gx = clamp((gx - tilt.g0) / 20, -1, 1); tilt.gy = clamp((gy - tilt.b0) / 20, -1, 1);
  }
  var ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (/Mac/.test(navigator.platform || '') && navigator.maxTouchPoints > 1);
  var DOE = window.DeviceOrientationEvent, must = !!DOE && typeof DOE.requestPermission === 'function', ask = must && ios;     // iPhone спрашивает окном — только по кнопке в углу; остальные дают сразу
  function tiltOn() { addEventListener('deviceorientation', onTilt); }
  if (!calm && DOE && !must) tiltOn();
  else if (!calm && must && !ios) addEventListener('pointerup', function () { DOE.requestPermission().then(function (s) { if (s === 'granted') tiltOn(); }).catch(function () {}); }, { once: true });
  $('tilt').addEventListener('click', function () { DOE.requestPermission().then(function (s) { if (s === 'granted') tiltOn(); }).catch(function () {}); $('tilt').hidden = true; });

  // ---------- кадр ----------
  var fx = near.getContext('2d'), sprite = null, last = 0, raf = 0, stat = { n: 0, js: 0, max: 0 };
  var S0 = { night: card ? 0 : 1, lights: card ? 0 : 1, cover: card ? 0.1 : 0.55, grow: !card, shown: !card, sweep: 0 };      // состояние сцены: ночь, огни, снег на земле
  img('fl.webp').then(function (i) { sprite = i; }).catch(function () {});
  function draw(t) {
    if (!S0.shown || sceneEl.hidden) return;
    var s = t / 1000, lx = calm ? 0 : clamp(tilt.x + S0.sweep, -1.2, 1.2), ly = calm ? 0 : tilt.y, fall = card ? ss(0.35, 0.8, S0.night) : 1;
    if (mode === 'mark') lx = calm ? 0 : Math.sin(s * 0.7) * 0.35;
    if (G && cur) {
      var g = G.g, u = G.a.U, x = tex[cur], S = SC[cur], list = [x.A, x.B, x.D, x.M, x.H || G.nil, x.I || G.nil], i, o;
      g.viewport(0, 0, gl.width, gl.height); g.useProgram(G.a.p); g.bindBuffer(g.ARRAY_BUFFER, G.q); var la = g.getAttribLocation(G.a.p, 'a'); g.enableVertexAttribArray(la); g.vertexAttribPointer(la, 2, g.FLOAT, false, 0, 0);
      for (i = 0; i < 6; i++) { g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, list[i]); } g.uniform1i(u.A, 0); g.uniform1i(u.B, 1); g.uniform1i(u.D, 2); g.uniform1i(u.M, 3); g.uniform1i(u.H, 4); g.uniform1i(u.I, 5);
      g.uniform4f(u.R, V.x / AW, V.y / AH, V.w / V.s / AW, V.h / V.s / AH); g.uniform2f(u.L, lx * 0.034, ly * 0.010); g.uniform1f(u.T, quiet ? 7 : s % 1000); g.uniform1f(u.C, S0.cover); g.uniform1f(u.O, S0.lights * 1.05); g.uniform1f(u.Y, S0.night);
      g.uniform1f(u.W, 1 + 0.6 * Math.sin(s * 0.4) + gust * (calm ? 0.3 : 1.6)); g.uniform1f(u.K, cur === 'f' ? 1 : 0); g.uniform1f(u.J, calm ? 0 : gust);
      frames(u, u.h1, u.g1, u.f1, u.z1, x.H ? S.hero : null, hero.t, hero.a * (hero.a < 1 ? 1 : 1));
      if (S.water) frames(u, u.h2, u.g2, u.f2, u.z2, x.I ? S.water : null, hero.w, x.I ? hero.a : 0); else frames(u, u.h2, u.g2, u.f2, u.z2, S.tap && x.I && hero.tap >= 0 ? S.tap : null, Math.max(0, hero.tap), ss(0, 1, hero.ta));
      g.disable(g.BLEND); g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
      if (P && tex.fl && fall > 0 && !quiet) {
        var small = mode === 'mark' ? 0.42 : 1, n = 0;
        for (i = 0; i < N; i++) {
          o = i * KK; var z = P[o + Z], j = n * 6, fade = Math.min(1, P[o + AG] * 1.5) * (1 - ss(P[o + LA] - 0.05, P[o + LA], P[o + Yy] / V.h)) * fall; if (fade <= 0.01) continue; n++;
          buf[j] = (P[o + X] + lx * z * 16) * V.d; buf[j + 1] = (P[o + Yy] + ly * z * 8) * V.d; buf[j + 2] = (2.4 + 6.4 * z) * V.d * small; buf[j + 3] = fade * (0.5 + 0.42 * z); buf[j + 4] = P[o + CE]; buf[j + 5] = P[o + PH] + s * P[o + RO];
        }
        for (i = 0; i < clump.length; i++) { var c = clump[i]; if (c.t < 0) continue; j = n++ * 6; buf[j] = c.x * V.d; buf[j + 1] = c.y * V.d; buf[j + 2] = c.r * V.d; buf[j + 3] = 0.95 * (1 - ss(c.life * 0.6, c.life, c.t)); buf[j + 4] = c.ce; buf[j + 5] = c.a + c.t * 3; }
        g.useProgram(G.b.p); g.bindBuffer(g.ARRAY_BUFFER, G.s); g.bufferData(g.ARRAY_BUFFER, buf.subarray(0, n * 6), g.DYNAMIC_DRAW);
        var lp = g.getAttribLocation(G.b.p, 'p'), le = g.getAttribLocation(G.b.p, 'e'); g.enableVertexAttribArray(lp); g.enableVertexAttribArray(le); g.vertexAttribPointer(lp, 4, g.FLOAT, false, 24, 0); g.vertexAttribPointer(le, 2, g.FLOAT, false, 24, 16);
        g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, tex.fl); g.uniform1i(G.b.U.A, 0); g.uniform2f(G.b.U.S, gl.width, gl.height);
        g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.drawArrays(g.POINTS, 0, n); g.disableVertexAttribArray(la === lp ? le : lp);
      }
    }
    if (NF) {
      fx.clearRect(0, 0, near.width, near.height);
      if (P && sprite && fall > 0) for (var m = G ? N : 0; m < N + NF; m++) {      // ближний снег идёт перед буквами: крупный, мягкий, редкий
        var b = m * KK, zz = P[b + Z], r = (9 + 15 * zz) * V.d * clamp(V.w / 390, 0.6, 1.4), a = Math.min(1, P[b + AG] * 1.5) * fall;
        fx.globalAlpha = a * (m < N ? 0.7 : 0.6); fx.drawImage(sprite, P[b + CE] * 64, m < N ? 0 : 64, 64, 64, (P[b + X] + lx * zz * 18) * V.d - r / 2, (P[b + Yy] + ly * zz * 9) * V.d - r / 2, r, r);
      }
    }
    // пар от дыхания старика: та же мягкая снежинка, только растёт и тает
    var M = SC[scene].mouth; if (M && NF && hero.live && sprite && hero.a >= 1) for (var bi = 0; bi < 5; bi++) {
      var bt = (s * (1 + hero.boost * 0.4) + 0) % 3.6 - bi * 0.16; if (bt < 0 || bt > 1.9) continue; var bp = bt / 1.9, bs = (5 + 15 * bp) * V.s * V.d * 1.5; fx.globalAlpha = 0.30 * Math.sin(Math.min(1, bp * 1.6) * Math.PI / 2) * (1 - bp);
      fx.drawImage(sprite, (bi % 4) * 64, 64, 64, 64, ((M[0] + bp * 17 + bi * 1.2 - V.x) * V.s + lx * 6) * V.d - bs / 2, (M[1] - bp * bp * 13 + Math.sin(bi * 2) * 1.5 - V.y) * V.s * V.d - bs / 2, bs, bs);
    }
    if (greetOn) skyC.style.transform = 'translate3d(' + (-lx * 5).toFixed(2) + 'px,' + (-ly * 3).toFixed(2) + 'px,0)';
  }
  // стол живёт: лампа дышит, по дереву и бумаге плывут мягкие тени снега за окном
  var dust = $('dust'), dx = null, dw = 0, dh = 0, D0 = [];
  function room(t) {
    if ($('lamp').hidden) return; var s = t / 1000; $('lamp').style.opacity = (0.74 + 0.15 * Math.sin(s * 1.7) + 0.09 * Math.sin(s * 4.3 + 1) + 0.06 * Math.sin(s * 9.7)).toFixed(3);
    if (!sprite) return; if (!dx) { dw = stage.clientWidth; dh = stage.clientHeight; dust.width = dw; dust.height = dh; dx = dust.getContext('2d'); D0 = []; for (var i = 0; i < 30; i++) D0.push([rnd(), rnd(), 26 + rnd() * 64, 0.032 + rnd() * 0.05, rnd() * 6.28, 0.05 + rnd() * 0.09, Math.floor(rnd() * 4)]); }
    dx.clearRect(0, 0, dw, dh); D0.forEach(function (d) { var y = (d[1] + s * d[3]) % 1.2 - 0.1, x = (d[0] + s * d[3] * 0.35 + 0.02 * Math.sin(s * 0.6 + d[4])) % 1.2 - 0.1; dx.globalAlpha = d[5]; dx.drawImage(sprite, d[6] * 64, 64, 64, 64, x * dw - d[2] / 2, y * dh - d[2] / 2, d[2], d[2]); });
  }
  function frame(t) {
    raf = requestAnimationFrame(frame); t = now(); var j0 = t, dt = clamp((t - (last || t)) / 1000, 0, 0.1); last = t;
    tick(t);
    var hx = tilt.live ? tilt.gx : 0, hy = tilt.live ? tilt.gy : 0, k = 1 - Math.exp(-dt * 7);
    tilt.tx = clamp(hx + tilt.px, -1, 1); tilt.ty = clamp(hy + tilt.py, -1, 1); if (!drag) { var back = Math.exp(-dt * 1.1); tilt.px *= back; tilt.py *= back; }
    tilt.x += (tilt.tx - tilt.x) * k; tilt.y += (tilt.ty - tilt.y) * k; gust *= Math.exp(-dt * 1.5); if (gust < 0.01) gust = 0;
    if (S0.grow) S0.cover = Math.min(1, S0.cover + dt * (S0.cover < 0.55 ? 0.10 : 0.0145));                             // снег ложится: сначала быстро, потом копится ещё полминуты
    if (P && (!card || S0.night > 0.3)) step(dt, t / 1000); heroStep(dt); draw(t); room(t); if (greetW) greetW.step(dt); if (!card) desk(t, dt);
    j0 = now() - j0; stat.n++; stat.js += j0; stat.max = Math.max(stat.max, j0);
  }
  function run(on) { cancelAnimationFrame(raf); last = 0; if (on) raf = requestAnimationFrame(frame); }
  document.addEventListener('visibilitychange', function () { run(!document.hidden); if (snd.ctx) { if (document.hidden) snd.ctx.suspend(); else if (!snd.off) snd.ctx.resume(); } });

  // ---------- палец по сцене: вихрь, наклон, герой ----------
  var drag = null;
  gl.addEventListener('pointerdown', function (e) { if (mode === 'mark' || (card && S0.night < 1)) return; drag = { x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, t: e.timeStamp, px: tilt.px, py: tilt.py }; try { gl.setPointerCapture(e.pointerId); } catch (x) {} var p = at(e); whirl(p[0], p[1], 0, 0, 1); poke(); air(); });
  gl.addEventListener('pointermove', function (e) {
    if (mode === 'mark') return; if (!drag) { if (e.pointerType === 'mouse') { var q = at(e); tilt.px = (q[0] / V.w - 0.5) * 0.9; tilt.py = (q[1] / V.h - 0.5) * 0.6; } return; }
    var dt = Math.max(8, e.timeStamp - drag.t) / 1000, p = at(e), vx = clamp((e.clientX - drag.lx) / dt, -900, 900), vy = clamp((e.clientY - drag.ly) / dt, -900, 900);
    whirl(p[0], p[1], vx * 0.3, vy * 0.3, 0.06); drag.lx = e.clientX; drag.ly = e.clientY; drag.t = e.timeStamp;
    tilt.px = clamp(drag.px + (e.clientX - drag.x) / V.w * 1.8, -1, 1); tilt.py = clamp(drag.py + (e.clientY - drag.y) / V.h * 1.6, -1, 1);
  });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (n) { gl.addEventListener(n, function () { drag = null; }); });
  function at(e) { var r = gl.getBoundingClientRect(); return [(e.clientX - r.left) * V.w / r.width, (e.clientY - r.top) * V.h / r.height]; }

  // ---------- звук: тихо и только после касания ----------
  var snd = { ctx: null, b: {}, off: false, airT: -1e9, log: [] };
  var SND = card ? ['s-card', 's-tear', 's-slide', 's-dark', 's-click', 's-settle', 's-pen', 's-drop', 'hum', 'wind', 'air'] : ['s-pen', 's-stamp', 's-card', 's-slide', 's-fly', 's-pen', 's-settle', 's-drop', 'hum', 'air'];
  function wake() {
    var AC = window.AudioContext || window.webkitAudioContext; if (snd.ctx || !AC) return;
    try { snd.ctx = new AC(); snd.out = snd.ctx.createGain(); snd.out.connect(snd.ctx.destination); snd.ctx.resume(); } catch (e) { snd.ctx = null; return; }
    SND.forEach(function (n) { if (snd.b[n]) return; snd.b[n] = fetch(n + '.mp3').then(function (r) { return r.arrayBuffer(); }).then(function (a) { return new Promise(function (ok, no) { snd.ctx.decodeAudioData(a, ok, no); }); }).catch(function () { return null; }); });
    $('mute').hidden = false;
  }
  function play(n, vol, wait, rate) {
    snd.log.push([Math.round(now()), n]); if (!snd.ctx || !snd.b[n]) return; var at0 = snd.ctx.currentTime + (wait || 0);
    snd.b[n].then(function (b) { if (!b || snd.ctx.currentTime > at0 + 0.4) return; var s = snd.ctx.createBufferSource(), g = snd.ctx.createGain(); s.buffer = b; s.playbackRate.value = rate || 1; g.gain.value = vol; s.connect(g); g.connect(snd.out); s.start(Math.max(at0, snd.ctx.currentTime)); });
  }
  function blow() { snd.log.push([Math.round(now()), 'wind']); if (snd.b.wind) snd.b.wind.then(function (b) { if (b) wind(b, snd.ctx.currentTime + 0.1, true); }); }
  function wind(b, when, first) {      // ветер — петля внахлёст: стыка не слышно
    var s = snd.ctx.createBufferSource(), g = snd.ctx.createGain(), d = b.duration, x = 1.2, v = 0.34; s.buffer = b; s.connect(g); g.connect(snd.out);
    g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(v, when + (first ? 2.4 : x)); g.gain.setValueAtTime(v, when + d - x); g.gain.linearRampToValueAtTime(0, when + d); s.start(when);
    setTimeout(function next() { if (snd.ctx.state !== 'running') { setTimeout(next, 500); return; } wind(b, Math.max(snd.ctx.currentTime + 0.05, when + d - x), false); }, Math.max(100, (when + d - x - snd.ctx.currentTime - 0.6) * 1000));
  }
  function air() { var n = now(); if (n - snd.airT < 900) return; snd.airT = n; play('air', 0.10, 0, 0.85 + rnd() * 0.25); }
  $('mute').addEventListener('click', function () { snd.off = !snd.off; $('mute').setAttribute('aria-pressed', String(snd.off)); if (snd.ctx) { snd.ctx.resume(); snd.out.gain.setTargetAtTime(snd.off ? 0 : 1, snd.ctx.currentTime, 0.12); } });
  function buzz(ms) {      // Android — вибрация; на iPhone её нет, там толчок даёт системный переключатель (iOS 17.4+)
    try { if (navigator.vibrate) { navigator.vibrate(ms); return; } if (!ios) return; var l = document.createElement('label'), i = document.createElement('input'); i.type = 'checkbox'; i.setAttribute('switch', ''); l.style.cssText = 'position:absolute;opacity:0;pointer-events:none'; l.setAttribute('aria-hidden', 'true'); l.appendChild(i); document.body.appendChild(l); l.click(); l.remove(); } catch (e) {}
  }

  // ---------- штемпель «ԵՐԵՎԱՆ · 31.12» ----------
  function postmark(c, u) {
    var x = fitc(c, 150 * u, 96 * u), col = '#2b2a3d', i, a; x.save(); x.scale(u, u); x.translate(104, 48); x.rotate(-0.2); x.strokeStyle = x.fillStyle = col; x.textAlign = 'center'; x.textBaseline = 'middle';
    x.lineWidth = 1.9; x.beginPath(); x.arc(0, 0, 40, 0, 7); x.stroke(); x.lineWidth = 1; x.beginPath(); x.arc(0, 0, 25.5, 0, 7); x.stroke();
    var arc = function (t, r, mid, sp, px) { var L = Array.from(t); x.font = '600 ' + px + 'px "Chka Serif", Georgia, serif'; L.forEach(function (ch, n) { a = mid + (n - (L.length - 1) / 2) * sp; x.save(); x.rotate(a); x.translate(0, -r); x.fillText(ch, 0, 0); x.restore(); }); };
    arc('ԵՐԵՎԱՆ', 32.6, 0, 0.36, 11);
    var L = 'CHKA.AM'; x.font = '600 8px "Chka Serif", Georgia, serif'; for (i = 0; i < L.length; i++) { a = Math.PI - (i - 3) * 0.25; x.save(); x.rotate(a); x.translate(0, -32.6); x.rotate(Math.PI); x.fillText(L[i], 0, 0); x.restore(); }
    x.font = '600 15px "Chka Serif", Georgia, serif'; x.fillText('31.12', 0, 0.5); x.lineWidth = 1; [-10.5, 10.5].forEach(function (y) { x.beginPath(); x.moveTo(-22, y); x.lineTo(22, y); x.stroke(); });
    x.lineWidth = 1.5; for (i = -2; i <= 2; i++) { x.beginPath(); for (a = -102; a <= -44; a += 2) { var y = i * 8.5 + Math.sin(a * 0.22) * 2.4; if (a === -102) x.moveTo(a, y); else x.lineTo(a, y); } x.stroke(); }
    x.globalCompositeOperation = 'destination-out'; var sd = 11, rn = function () { sd = (sd * 16807) % 2147483647; return sd / 2147483647; }; for (i = 0; i < 420; i++) { x.globalAlpha = 0.25 + rn() * 0.6; x.beginPath(); x.arc(-104 + rn() * 150, -48 + rn() * 96, 0.3 + rn() * 1.1, 0, 7); x.fill(); }
    x.restore();
  }

  // ---------- картинка для сторис 1080×1920 ----------
  var made = { key: '', p: null };
  function picture() {
    var w = who(), key = scene + '|' + lang + '|' + w.to + '|' + w.from; if (made.key === key && made.p) return made.p; made.key = key; var sc = scene;
    return (made.p = Promise.all([img(sc + '.webp'), img('fl.webp'), penReady, document.fonts.load('400 32px "Chka Serif"', 'chka.am').catch(function () {})]).then(function (r) {
      var c = document.createElement('canvas'), x = c.getContext('2d'), s = 1080 / AW * 1.004, i, g; c.width = 1080; c.height = 1920;
      var sd = 7, rn = function () { sd = (sd * 16807) % 2147483647; return sd / 2147483647; };
      var fl = function (n, lo, hi, al, row) { for (i = 0; i < n; i++) { var z = lo + (hi - lo) * Math.pow(rn(), 1.9), k = Math.floor(rn() * 4); x.save(); x.globalAlpha = al * (0.55 + 0.45 * rn()); x.translate(rn() * 1080, row ? 740 + rn() * 1000 : rn() * 1800); x.rotate(rn() * 6.28); x.drawImage(r[1], k * 64, row || 0, 64, 64, -z / 2, -z / 2, z, z); x.restore(); } };
      var top = 262, y0 = clamp(1510 - 1920 / s, 8, Math.max(8, SC[sc].spire - (430 + top) / s)), end = (SC[sc].spire - y0) * s - 24, v = verse(920, end - top, 2.7, false), v1 = verse(920, end - top, 2.7, true); if (v1.k > v.k * 1.12) v = v1;
      x.imageSmoothingQuality = 'high'; x.drawImage(r[0], -2, -y0 * s, AW * s, AH * s); g = x.createLinearGradient(0, 1920, 0, 1560); g.addColorStop(0, 'rgba(13,15,34,.9)'); g.addColorStop(1, 'rgba(13,15,34,0)'); x.fillStyle = g; x.fillRect(0, 1560, 1080, 360);
      fl(230, 5, 18, 0.9);
      var ink = document.createElement('canvas'); ink.width = 1080; ink.height = 1920; var ix = ink.getContext('2d'); put(v, 540, top + Math.max(0, (end - top - v.tall) * 0.4), 4).items.forEach(function (it) { stroke(ix, it, 0, 1, 'rgba(10,12,34,.045)'); }); x.drawImage(ink, 0, 0);
      x.textAlign = 'center'; x.font = '400 32px "Chka Serif", Georgia, serif'; x.shadowColor = 'rgba(8,10,28,.75)'; x.shadowBlur = 12; x.fillStyle = 'rgba(242,211,154,.92)'; x.fillText('chka.am', 540, 1838); x.shadowBlur = 0;
      fl(14, 60, 150, 0.7, 64);
      return new Promise(function (ok, no) { c.toBlob(function (b) { b ? ok(new File([b], 'chka-ny.jpg', { type: 'image/jpeg' })) : no(new Error('jpeg')); }, 'image/jpeg', 0.92); });
    }));
  }

  // ================= ОТПРАВИТЕЛЬ: карточка на столе =================
  var U = 1, post = $('post'), url = '', sending = false, inkX = null, order = ['a', 'b', 'f'], F = {
    to: { x: 22, y: 236, w: 262, px: 46, W: null, s: '', y2: 0 }, from: { x: 40, y: 318, w: 250, px: 38, W: null, s: '', y2: 0 }
  };
  function pose(y, rz, ry, sc, op) { post.style.transform = 'perspective(' + Math.round(1500 * U) + 'px) translate3d(0,' + y.toFixed(2) + 'px,0) rotateZ(' + rz.toFixed(3) + 'deg) rotateY(' + ry.toFixed(2) + 'deg) scale(' + sc.toFixed(4) + ')'; post.style.opacity = op == null ? 1 : op; side(post.children[0], post.children[1], ry); }
  // какая сторона видна — решаем сами по углу: не всякий браузер прячет изнанку (backface-visibility)
  function side(a, b, ry) { var f = Math.cos(ry * Math.PI / 180) >= 0; if (a._f === f) return; a._f = f; a.style.visibility = f ? 'visible' : 'hidden'; b.style.visibility = f ? 'hidden' : 'visible'; }
  var home = 0, land = 0;
  function sizeCard() {
    var w = stage.clientWidth, h = stage.clientHeight, st = parseFloat(getComputedStyle($('corner')).top) || 0; U = Math.min(w * 0.86 / 312, (h - st - 46 - 92) / 488); post.style.setProperty('--u', U.toFixed(4) + 'px');
    home = st + 44 + Math.max(0, (h - st - 46 - 92 - 488 * U) * 0.4); $('send').style.top = (home + 488 * U + 22) + 'px'; pose(home, -1.1, 0, 1);
  }
  // раскладка имени на линии: сначала крупно, длинное — мельче; буквы, что уже написаны, не переписываются
  function field(id, fresh) {
    var f = F[id], s = clean($(id).value, true), old = f.s, px = Math.min(f.px, f.w / Math.max(1, wide(s)) * 1000), i = 0, a = signs(s), b = signs(old); px = Math.max(px, 13);
    while (i < a.length && i < b.length && a[i] === b[i]) i++;
    var same = !fresh && f.pxNow === px && f.W && f.W.i >= a.slice(0, i).filter(function (c) { return c !== ' '; }).length, items = lay(s, f.x * U, f.y * U, px * U, Math.max(1.1, px * U * 0.05), '#1f2a63');
    var kept = a.slice(0, i).filter(function (c) { return c !== ' '; }).length, was = f.W ? f.W.i : 0; f.s = s; f.pxNow = px; f.end = (f.x + wide(s) * px / 1000) * U;
    f.items = items; f.part = kept > was ? f.part : 0; f.start = Math.min(kept, was); repaint();
  }
  function repaint() {
    inkX = fitc($('ink'), 312 * U, 488 * U); ['to', 'from'].forEach(function (id) { var f = F[id]; if (!f.items) return; var w = new Writer(inkX); w.v = 5200; w.onletter = scratch; w.set(f.items, Math.min(f.start == null ? f.items.length : f.start, f.items.length)); if (f.part && w.i < w.q.length) { w.p = f.part; stroke(inkX, w.q[w.i], 0, w.p); } f.W = w; });
  }
  function scratch(it) { play('s-pen', 0.16 + rnd() * 0.06, 0, 0.82 + rnd() * 0.36); }
  var focus = null, blinkT = 0;
  function desk(t, dt) {
    if (post.hidden) return; ['to', 'from'].forEach(function (id) { var f = F[id]; if (f.W) { f.W.step(dt); f.start = f.W.i; f.part = f.W.p; } });
    // перо ждёт на линии «кому», пока человек не начал
    var id = focus || (!F.to.s && !sending ? 'to' : null), c = $('caret'); if (!id || sending) c.style.opacity = 0;
    else { var f = F[id], writing = f.W && f.W.i < f.W.q.length, tip = writing && f.W.tip, x = tip ? tip[0] : (f.s ? f.end + 3 * U : f.x * U), y = tip ? tip[1] : f.y * U; c.style.transform = 'translate3d(' + x.toFixed(1) + 'px,' + (y - (tip ? 30 : 27) * U).toFixed(1) + 'px,0) rotate(' + (tip ? 24 : 10) + 'deg)'; c.style.opacity = writing ? 0.75 : (0.18 + 0.62 * (0.5 + 0.5 * Math.sin(t / 1000 * 4.4))).toFixed(2); }
    if (!sending) { var s = t / 1000; var l = 1 - land; pose(home + Math.sin(s * 0.9) * 0.8 - 70 * l, -1.1 + Math.sin(s * 0.55) * 0.12 + 5 * l, 0, 1 + 0.10 * l, calm ? land : Math.min(1, land * 2.2)); fan(s); }
  }
  // три марки: верхняя живая, две выглядывают из-под неё
  var mk = document.querySelectorAll('#marks .mark'), M2 = mk[0], M1 = mk[1], M0 = mk[2], busy = false;
  function fan(s) { if (busy) return; var b = Math.pow(Math.max(0, Math.sin(s * 1.05)), 8); M1.style.transform = 'translate(' + (-5 - b * 5) * U + 'px,' + (4 + b * 2) * U + 'px) rotate(' + (-5 - b * 4) + 'deg)'; M2.style.transform = 'translate(' + (6 + b * 3) * U + 'px,' + (6 + b * 3) * U + 'px) rotate(' + (5.5 + b * 3) + 'deg)'; }
  function dress() {
    var i = order.indexOf(scene), n = function (k) { return order[(i + k) % 3] + '-k.webp'; }; M0.querySelector('img').src = n(0); M1.querySelector('img').src = n(1); M2.querySelector('img').src = n(2);
    $('marks').setAttribute('aria-label', T[lang].mark + ': ' + T[lang].s[scene]); post.style.setProperty('--vig', 'url("' + scene + '-v.webp")'); go(250, 1900, 'lin', function (p) { post.style.setProperty('--vp', (p * 145 - 25).toFixed(1) + '%'); });
  }
  function toMark() { mode = 'mark'; M0.appendChild(sceneEl); sceneEl.hidden = false; view(); snow(); }
  function pick(s) { scene = s; made.key = ''; cur = tex[s] ? s : null; sceneEl.style.opacity = cur ? 1 : 0; hero.t = hero.w = 0; hero.a = 0; hero.tap = -1; hero.ta = 0; S0.cover = 0.55; dress(); view(); load(s).then(function () { if (scene === s) go(0, 260, 'lin', function (p) { sceneEl.style.opacity = p; }); }).catch(function () {}); }
  function flipMark() {
    if (busy || sending) return; busy = true; wake(); play('s-slide', 0.35, 0, 1.1); var nx = order[(order.indexOf(scene) + 1) % 3];
    if (calm) { go(0, 260, 'lin', function (p) { M0.style.opacity = 1 - p; }, function () { pick(nx); go(0, 260, 'lin', function (p) { M0.style.opacity = p; }, function () { busy = false; }); }); return; }
    go(0, 300, 'io', function (p) { M0.style.transform = 'translate(' + (-46 * p * U) + 'px,' + (-10 * p * U) + 'px) rotate(' + (-13 * p) + 'deg) scale(' + (1 + 0.08 * p) + ')'; }, function () {
      pick(nx); M0.style.opacity = 1; play('s-card', 0.4, 0.12);
      go(0, 340, 'back', function (p) { M0.style.transform = 'translate(' + (mix(14, 0, p) * U) + 'px,' + (mix(-16, 0, p) * U) + 'px) rotate(' + mix(9, 0, p) + 'deg) scale(' + mix(1.12, 1, p) + ')'; }, function () { M0.style.transform = ''; busy = false; });
    });
  }
  function link() { var w = who(); return location.origin + location.pathname.replace(/index\.html$/, '') + '#' + pack(scene, lang, w.to, w.from); }
  function say(k) { $('said').textContent = T[lang][k]; }
  function copy() {
    var hand = function () { var i = document.createElement('textarea'), ok = false; i.value = url; i.setAttribute('readonly', ''); i.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px'; document.body.appendChild(i); i.select(); i.setSelectionRange(0, 9999); try { ok = document.execCommand('copy'); } catch (e) {} i.remove(); return ok; };
    return (navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(url).then(function () { return true; }, hand) : Promise.resolve(hand())).then(function (ok) { say(ok ? 'copied' : 'ready'); return ok; });
  }
  function ready() {      // карточка улетела, а живая копия ложится на стол: видно, что отправлено, и стол не пустой
    var H = stage.clientHeight, room0 = H - 190 - 40, k = Math.min(0.78, room0 / (488 * U)), y1 = 40 + room0 / 2 - 244 * U; post.hidden = false; S0.grow = true;
    if (calm) go(150, 500, 'lin', function (p) { post.style.transform = 'translate3d(0,' + y1.toFixed(1) + 'px,0) scale(' + k.toFixed(3) + ')'; post.style.opacity = p; });
    else { pose(-H, 9, 180, k); go(150, 760, 'out', function (p) { pose(mix(-H * 0.8, y1, p), mix(9, 1.4, p), 180, mix(k * 1.15, k, p)); }); after(420, function () { play('s-settle', 0.4); }); }
    say('ready'); $('ready').hidden = false; go(0, 500, 'out', function (p) { $('ready').style.opacity = p; $('ready').style.transform = 'translate3d(0,' + (1 - p) * 12 + 'px,0)'; }); }
  function share(first) {
    if (!navigator.share) { if (first) ready(); copy(); return; }
    navigator.share({ text: T[lang].share, url: url }).then(function () { if (first) ready(); $('share2').hidden = true; }, function (x) { if (first) ready(); if (x && x.name === 'AbortError') return; $('share2').hidden = false; if (!x || x.name !== 'NotAllowedError') copy(); });
  }
  function submit() {
    if (sending) return; $('to').value = clean($('to').value); $('from').value = clean($('from').value);
    if (!$('to').value) { wake(); $('to').focus(); if (!calm) go(0, 520, 'lin', function (p) { F.nudge = Math.sin(p * 18) * (1 - p) * 5; post.style.marginTop = '0px'; document.querySelector('.ln.to').style.transform = 'translateX(' + F.nudge.toFixed(1) + 'px)'; }); return; }
    sending = true; wake(); if (document.activeElement) document.activeElement.blur(); field('to'); field('from'); ['to', 'from'].forEach(function (id) { if (F[id].W) F[id].W.rush(); }); speak(); url = link(); made.key = ''; penReady.then(function () { picture().catch(function () {}); });
    var sl = $('seal'), btn = $('send'), y0 = home, r0 = -1.1; go(0, 260, 'lin', function (p) { btn.style.opacity = 1 - p; }, function () { btn.hidden = true; btn.style.opacity = ''; });
    // удар штемпеля
    if (calm) go(160, 320, 'lin', function (p) { sl.style.opacity = p * 0.9; }); else go(140, 150, 'in', function (p) { sl.style.opacity = Math.min(1, p * 1.4) * 0.9; sl.style.transform = 'scale(' + mix(1.7, 1, p) + ') rotate(' + mix(6, 0, p) + 'deg)'; });
    after(290, function () { play('s-stamp', 0.8); buzz(28); if (!calm) go(0, 300, 'lin', function (p) { var k = Math.pow(1 - p, 2); pose(y0 + Math.sin(p * 26) * 5 * k, r0 + Math.sin(p * 21) * 1.1 * k, 0, 1 - 0.012 * k); }); });
    // переворот: под рисунком уже ночь
    var turn = function () { mode = 'card'; $('front').appendChild(sceneEl); sceneEl.style.opacity = 1; view(); snow(); hush(); hero.live = true; };
    after(760, function () { play('s-card', 0.6); });
    if (calm) { after(820, function () { go(0, 380, 'lin', function (p) { pose(y0, 0, 0, 1, 1 - p); }, function () { turn(); $('front').style.transform = 'none'; $('front').style.visibility = 'visible'; $('front').style.zIndex = 2; go(0, 420, 'lin', function (p) { post.style.opacity = p; }); }); }); }
    else { after(790, turn); go(800, 760, 'io', function (p) { var l = Math.sin(p * Math.PI); pose(y0 - 16 * l, mix(r0, 1.2, p), 180 * p, 1 + 0.07 * l); }); }
    after(1520, function () { write(true, 850); play('hum', 0.2); });
    after(1950, function () { shake(); if (SC[scene].tap) poke(); else hero.boost = 1.2; });
    // улетает
    after(2850, function () { play('s-fly', 0.5); });
    if (calm) go(2850, 450, 'lin', function (p) { post.style.opacity = 1 - p; }, gone); else go(2850, 620, 'in', function (p, q) { pose(mix(y0, -stage.clientHeight * 0.95, p), mix(1.2, 13, p), 180 + 26 * q, mix(1, 0.62, p)); }, gone);
    function gone() { post.hidden = true; share(true); }
  }
  function again() {
    $('ready').hidden = true; $('share2').hidden = true; post.style.opacity = 1; $('to').value = ''; F.to.s = ''; F.to.items = []; F.to.start = 0; if (F.from.items) F.from.start = F.from.items.length; $('seal').style.opacity = 0; hush(); $('front').style.transform = ''; $('front').style.zIndex = ''; post.children[0]._f = null; toMark(); sending = false; post.hidden = false; $('send').hidden = false; repaint(); S0.cover = 0.55; $('to').focus();
    if (!calm) go(0, 620, 'out', function (p) { sending = p < 1; pose(mix(stage.clientHeight, home, p), mix(6, -1.1, p), 0, 1); });
  }
  if (!card) {
    post.hidden = false; $('send').hidden = false; go(60, calm ? 500 : 720, 'out', function (p) { land = p; }); dress(); sizeCard(); postmark($('seal'), U); toMark(); repaint();
    ['to', 'from'].forEach(function (id) {
      var el = $(id), ime = false, on = function () { if (ime || !PEN) return; var c = clean(el.value, true); if (c !== el.value) el.value = c; made.key = ''; field(id); };
      el.addEventListener('compositionstart', function () { ime = true; }); el.addEventListener('compositionend', function () { ime = false; on(); }); el.addEventListener('input', on);
      el.addEventListener('focus', function () { focus = id; wake(); }); el.addEventListener('blur', function () { if (focus === id) focus = null; scrollTo(0, 0); }); penReady.then(on);
    });
    $('to').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('from').focus(); } }); $('from').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('from').blur(); } });
    $('marks').addEventListener('click', flipMark); post.addEventListener('submit', function (e) { e.preventDefault(); submit(); }); $('share2').addEventListener('click', function () { share(false); }); $('copy').addEventListener('click', copy); $('again').addEventListener('click', again);
    $('save').addEventListener('click', function () {
      picture().then(function (f) {
        var can = false; try { can = coarse && !!navigator.canShare && navigator.canShare({ files: [f] }); } catch (e) {}
        var href = URL.createObjectURL(f), show = function () { $('pic').querySelector('img').src = href; $('pic').hidden = false; };
        if (can) navigator.share({ files: [f] }).catch(function (x) { if (x && x.name !== 'AbortError') show(); });
        else if (ios) show();
        else { var a = document.createElement('a'); a.href = href; a.download = f.name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(href); }, 4e4); }
      }).catch(function () { made.key = ''; });
    });
    $('pic').addEventListener('click', function (e) { if (e.target.tagName !== 'IMG') $('pic').hidden = true; });
  }

  // ================= ПОЛУЧАТЕЛЬ: конверт =================
  var EU = 1, env = $('env'), eback = $('eback'), epock = $('epock'), mat = $('mat'), addrW = null;
  function sizeEnv() {
    EU = Math.min(stage.clientWidth * 0.88 / 336, stage.clientHeight * 0.42 / 226); stage.style.setProperty('--e', EU.toFixed(4) + 'px'); postmark($('seal2'), EU); var x = fitc($('addr'), 336 * EU, 226 * EU);
    var a = signs(card.to), W = 250, px = Math.min(58, W / wide(card.to) * 1000), rows = [card.to]; if (px < 34 && a.length > 9) { rows = split(card.to); px = Math.min.apply(null, [50].concat(rows.map(function (t) { return W / wide(t) * 1000; }))); }
    var items = [], y = rows.length > 1 ? 142 : 160; rows.forEach(function (t, i) { items = items.concat(lay(t, 34 * EU, (y + i * px * 1.05) * EU, px * EU, Math.max(1.3, px * EU * 0.05), '#1f2a63')); });
    addrBox = { l: 34 * EU, r: (34 + Math.max.apply(null, rows.map(wide)) * px / 1000) * EU, b: (y + (rows.length - 1) * px * 1.05 + px * 0.25) * EU, w: 336 * EU, h: 226 * EU }; var old = addrW; addrW = new Writer(x); addrW.v = items.reduce(function (s, i) { return s + i.g.L; }, 0) / 1.5; addrW.set(items, old ? items.length : 0);
  }
  var addrBox = null, idle = null, come = 0;
  function epose(el, y, rz, ry, sc) { el.style.transform = 'perspective(' + Math.round(1400 * EU) + 'px) translate3d(0,' + y.toFixed(2) + 'px,0) rotateZ(' + rz.toFixed(3) + 'deg) rotateY(' + ry.toFixed(2) + 'deg) scale(' + sc.toFixed(4) + ')'; side(el.children[0], el.children[1], ry); }
  // карточка в конверте: сцена, обрезанная до карточки, растёт до всего экрана
  function place(cx, cy, k, t, b, r, pad) {      // центр на экране, масштаб, видимая полоса сцены t…b, скругление, поле бумаги
    var w = V.w, h = b - t; sceneEl.style.transformOrigin = '0 0'; sceneEl.style.transform = 'translate3d(' + (cx - w * k / 2).toFixed(2) + 'px,' + (cy - (t + h / 2) * k).toFixed(2) + 'px,0) scale(' + k.toFixed(4) + ')'; sceneEl.style.clipPath = 'inset(' + t.toFixed(1) + 'px 0 ' + (V.h - b).toFixed(1) + 'px 0 round ' + r + 'px)';
    mat.style.width = (w * k + pad * 2).toFixed(1) + 'px'; mat.style.height = (h * k + pad * 2).toFixed(1) + 'px'; mat.style.transform = 'translate3d(' + (cx - w * k / 2 - pad).toFixed(2) + 'px,' + (cy - h * k / 2 - pad).toFixed(2) + 'px,0)';
  }
  function open() {
    if (opened) return; opened = true; wake(); if (idle) idle = null; if (addrW) addrW.rush(); snd.t0 = now(); snd.log = [];
    var W = stage.clientWidth, H = stage.clientHeight, ew = 336 * EU, eh = 226 * EU, cy = H / 2, k0 = ew * 0.9 / W, pad0 = 5 * EU, vis = Math.min(V.h * 0.72, eh * 1.55 / k0), t0 = clamp(V.h * 0.9 - vis, 0, V.h), top = cy - eh / 2;
    var flaps = function (p) { var f1 = epock.querySelector('.flap'), f2 = eback.querySelector('.flap'); if (p < 0.5) { f1.style.transform = 'scaleY(' + Math.cos(p * Math.PI).toFixed(3) + ')'; f1.style.filter = 'brightness(' + (1 - p * 0.5) + ')'; } else { f1.style.visibility = 'hidden'; f2.style.visibility = 'visible'; f2.style.transform = 'scaleY(' + Math.cos(p * Math.PI).toFixed(3) + ')'; } };
    var layers = function () { env.hidden = true; eback.hidden = epock.hidden = false; sceneEl.hidden = mat.hidden = false; S0.shown = true; };
    var slide = function (p) {      // выезжает вверх: видна только часть над карманом
      var hc = vis * k0, up = mix(0, eh * 0.86, p), cyc = top + 12 * EU + hc / 2 - up, floor = top + eh - 6 * EU, bottom = cyc + hc / 2, cut = Math.max(0, bottom - floor) / k0; place(W / 2, cyc - cut * k0 / 2, k0, t0, t0 + vis - cut, 3 / k0, pad0);
    };
    if (calm) {      // без переворотов и рывков: конверт тает, карточка проявляется
      play('s-card', 0.5); go(0, 700, 'io', function (p) { env.style.opacity = 1 - p; }, function () { env.hidden = true; }); after(120, function () { sceneEl.hidden = false; S0.shown = true; place(W / 2, H / 2, 1, 0, V.h, 0, 0); mat.hidden = true; play('s-slide', 0.4); go(0, 1000, 'io', function (p) { sceneEl.style.opacity = p; }); });
    } else {
      play('s-card', 0.6); go(0, 640, 'io', function (p) { var l = Math.sin(p * Math.PI); epose(env, -14 * l, mix(-2.2, 0, p), 180 * p, 1 + 0.05 * l); }, function () { layers(); slide(0); });
      after(640, function () { play('s-tear', 0.55); }); go(660, 560, 'io', flaps);
      after(1200, function () { play('s-slide', 0.6); }); go(1200, 820, 'io', slide);
      after(1960, function () { play('air', 0.16); slide(1); });
      go(1980, 900, 'io', function (p) {
        var hc = vis * k0, c0 = top + 12 * EU + hc / 2 - eh * 0.86, floor = top + eh - 6 * EU + 300 * EU * p, bottom = c0 + hc / 2, cut = Math.max(0, bottom - floor) / k0 * Math.max(0, 1 - p * 3);
        var k = mix(k0, 1, p), t = mix(t0, 0, p), b = mix(t0 + vis - cut, V.h, p); place(W / 2, mix(c0 - cut * k0 / 2, V.h / 2, p), k, t, b, mix(3 / k0, 0, p), mix(pad0, 0, p));
        [eback, epock].forEach(function (e) { e.style.transform = 'translate3d(0,' + (H * 0.75 * p).toFixed(1) + 'px,0) rotate(' + (-5 * p).toFixed(2) + 'deg)'; });
      }, function () { eback.hidden = epock.hidden = mat.hidden = true; sceneEl.style.clipPath = 'none'; sceneEl.style.transform = 'none'; $('lamp').hidden = true; dust.hidden = true; });
    }
    // рисунок темнеет в ночь → огни по одному → герой → поздравление
    var z = calm ? -700 : 0;
    after(2760 + z, function () { play('s-dark', 0.5); blow(); }); go(2760 + z, 1250, 'lin', function (p) { S0.night = p; }, function () { S0.night = 1; }); after(3300 + z, function () { S0.grow = true; });
    var n = SC[scene].lamp, i; go(3620 + z, 1500, 'lin', function (p) { S0.lights = p; }); for (i = 0; i < n; i++) (function (i) { after(3640 + z + i * 1500 / n, function () { play('s-click', 0.26 - i * 0.02, 0, 0.86 + i * 0.05); }); })(i);
    after(4500 + z, function () { hero.live = true; play('s-settle', 0.5); });
    if (!calm) go(3000, 3600, 'io', function (p) { S0.sweep = -0.75 * Math.sin(p * Math.PI); });
    after(5050 + z, function () { write(true, 1500); play('hum', 0.3); });
    after(6700 + z, function () { stage.classList.add('done'); $('after').hidden = false; go(0, 900, 'out', function (p) { $('shade').style.opacity = p; $('after').style.opacity = p; }); if (ask && !calm) $('tilt').hidden = false; });
  }
  if (card) {
    env.hidden = false; $('envName').textContent = card.to; env.querySelector('.addr .mark img').src = scene + '-k.webp'; epose(env, 0, -2.2, 0, 1);
    penReady.then(function () { sizeEnv(); if (opened) addrW.rush(); }); env.style.opacity = 0;
    env.addEventListener('click', function () { if (come < 0.5) return; come = 1; env.style.opacity = 1; open(); }); $('own').addEventListener('click', function (e) { e.preventDefault(); history.pushState(null, '', location.pathname); location.reload(); });
    idle = function (t) { if (opened) return; if (addrW && come > 0.8) addrW.step(Math.min(0.1, (t - (idle.t || t)) / 1000)); idle.t = t; var s = t / 1000, b = calm ? 0 : Math.pow(Math.max(0, Math.sin(s * 1.5)), 6), l = 1 - come; env.style.opacity = calm ? come : Math.min(1, come * 3); epose(env, Math.sin(s * 1.2) * 1.6 - b * 5 + (calm ? 0 : stage.clientHeight * 0.5 * l), -2.2 + Math.sin(s * 0.8) * 0.35 + b * 1.1 + (calm ? 0 : 16 * l), 0, 1 + b * 0.014); };
    go(80, calm ? 500 : 820, 'out', function (p) { come = p; });
  }

  // ---------- старт ----------
  addEventListener('popstate', function () { location.reload(); }); addEventListener('hashchange', function () { if (location.hash) location.reload(); });      // «назад» к открытке и новая ссылка в той же вкладке
  words();
  try { G = initGL(); } catch (e) { G = null; if (window.console) console.warn(e.message); }
  gl.addEventListener('webglcontextlost', function (e) { e.preventDefault(); G = null; tex = {}; cur = null; gl.style.backgroundImage = 'url(' + scene + '.webp)'; });
  if (card) { sceneEl.hidden = false; sceneEl.style.opacity = 1; view(); snow(); sceneEl.hidden = true; }
  var first = load(scene).catch(function () { gl.style.backgroundImage = 'url(' + scene + '.webp)'; }); Promise.all([first, penReady]).then(function () { root.classList.add('ok'); });
  var f0 = frame; frame = function (t) { if (idle) idle(now()); f0(t); };
  if (document.fonts && document.fonts.ready) document.fonts.load('600 12px "Chka Serif"', 'ԵՐԵՎԱՆ31.12').then(function () { if (card) { if (PEN && addrW) sizeEnv(); } else postmark($('seal'), U); }).catch(function () {});
  var rz = 0; addEventListener('resize', function () {
    clearTimeout(rz); rz = setTimeout(function () { var w = V.w, h = V.h; dx = null;
      if (!card) { if (sending) return; sizeCard(); postmark($('seal'), U); view(); if (F.to.items) field('to', true); if (F.from.items) field('from', true); } else { if (!opened && PEN) sizeEnv(); var hid = sceneEl.hidden; sceneEl.hidden = false; view(); sceneEl.hidden = hid; if (greetOn) write(false); }
      if (Math.abs(w - V.w) > 40 || Math.abs(h - V.h) > 200) snow(); }, 60);
  });
  run(true);
  window.__ny = { stat: stat, picture: picture, pack: pack, clean: clean, view: V, tilt: tilt, box: box, hero: hero, S: S0, actors: function () { return actors(scene); }, sounds: snd, boxes: function () { return boxes; }, addr: function () { return addrBox; }, fields: F,
    busy: function () { return Q.length; }, still: function (on) { quiet = on; }, heroBox: function () { var m = META[SC[scene].hero], k = V.s * V.d; return [Math.max(0, Math.round((m.x - V.x) * k)), Math.max(0, Math.round((m.y - V.y) * k)), Math.round(m.w * k), Math.round(m.h * k)]; },
    peek: function () { var g = G.g, b = this.heroBox(), x = b[0], w = Math.min(b[2], gl.width - x), h = Math.min(b[3], gl.height - b[1]), p = new Uint8Array(w * h * 4); draw(now()); g.readPixels(x, gl.height - b[1] - h, w, h, g.RGBA, g.UNSIGNED_BYTE, p); return p; },
    written: function () { return !greetW || greetW.i >= greetW.q.length; }, spire: function () { return (SC[scene].spire - V.y) * V.s; }, state: function () { return { gl: !!G, scene: scene, cur: cur, mode: mode, opened: opened, n: N, clump: clump.length, sending: sending }; },
    wind: function () { var s = 0; for (var i = 0; i < N + NF; i++) s += Math.hypot(P[i * KK + UX], P[i * KK + UY]); return s; } };
})();
