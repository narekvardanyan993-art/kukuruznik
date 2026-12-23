/* chka.am/ny — новогодняя открытка. Рисунки готовые (Погос-Петрос, Gemini): код их только двигает по карте глубины, зажигает нарисованные
   окна, кладёт нарисованный снег и пускает нарисованные снежинки. Имя — только в ссылке после «#» (см. head.js). */
(function () {
  'use strict';
  var T = {
    hy: { to: 'Ո՞ւմ', from: 'Ումի՞ց', send: 'Ուղարկել', save: 'Պահել նկարը', copy: 'Պատճենել հղումը', copied: 'Հղումը պատճենված է', ready: 'Բացիկը պատրաստ է', again: 'Եվս մեկը', shop: 'Թանգարանի խանութ',
      own: 'Ուղարկել քոնը', old: 'Տեսնել հին Երևանը', 'for': 'Քեզ համար', tap: 'Հպվիր ու բացիր', tilt: 'Թեքիր հեռախոսը', hold: 'Սեղմած պահիր նկարը՝ պահելու համար', share: 'Քեզ բացիկ է եկել հին Երևանից', scene: 'Նկար', mute: 'Ձայն', s: ['Պողոս-Պետրոս եկեղեցի', 'Հին փողոց', 'Կինոթատրոն'], sub: '', title: 'Ամանորյա բացիկ հին Երևանից · Չկա' },
    ru: { to: 'Кому', from: 'От кого', send: 'Отправить', save: 'Сохранить картинку', copy: 'Скопировать ссылку', copied: 'Ссылка скопирована', ready: 'Открытка готова', again: 'Ещё одну', shop: 'Лавка музея',
      own: 'Отправить свою', old: 'Посмотреть старый Ереван', 'for': 'Для тебя', tap: 'Коснись, чтобы открыть', tilt: 'Наклоняй телефон', hold: 'Подержи палец на картинке, чтобы сохранить', share: 'Тебе открытка из старого Еревана', scene: 'Рисунок', mute: 'Звук', s: ['Церковь Погос-Петрос', 'Старая улица', 'Кинотеатр'], sub: 'С Новым годом', title: 'Новогодняя открытка из старого Еревана · Չկա' },
    en: { to: 'To', from: 'From', send: 'Send', save: 'Save picture', copy: 'Copy link', copied: 'Link copied', ready: 'Your card is ready', again: 'One more', shop: 'Museum shop',
      own: 'Send your own', old: 'See old Yerevan', 'for': 'For you', tap: 'Touch to open', tilt: 'Tilt your phone', hold: 'Press and hold the picture to save it', share: 'A card for you from old Yerevan', scene: 'Picture', mute: 'Sound', s: ['Poghos-Petros church', 'Old street', 'Cinema'], sub: 'Happy New Year', title: 'A New Year card from old Yerevan · Չկա' }
  };
  var AW = 768, AH = 1600, SPIRE = { a: 568, c: 470, f: 700 }, MAX = 24, GREET = 'Շնորհավոր Նոր\u00a0տարի';     // SPIRE — где кончается небо, строка рисунка
  var $ = function (id) { return document.getElementById(id); }, root = document.documentElement;
  var stage = $('stage'), gl = $('gl'), front = $('front'), greet = $('greet'), panel = $('panel');
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches, coarse = matchMedia('(pointer: coarse)').matches;
  var card = NY.card, lang = NY.lang, scene = card ? card.s : 'a', opened = false;
  var clamp = function (x, a, b) { return x < a ? a : x > b ? b : x; }, ss = function (a, b, x) { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };

  // ---------- имя: любые буквы, до 24 знаков, без управляющих и «переворачивающих» символов; дальше — только textContent ----------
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
  if (card) { card.to = clean(card.to); card.from = clean(card.from); if (!card.to) { card = null; root.className = 'send'; } }

  // ---------- язык ----------
  function words() {
    var t = T[lang]; root.lang = lang; document.title = t.title;
    document.querySelectorAll('[data-t]').forEach(function (e) { e.textContent = t[e.getAttribute('data-t')]; });
    $('scenes').setAttribute('aria-label', t.scene); $('mute').setAttribute('aria-label', t.mute);
    document.querySelectorAll('#scenes button').forEach(function (b, i) { b.setAttribute('aria-label', t.s[i]); });
    document.querySelectorAll('#langs button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-l') === lang)); });
    if (!$('ready').hidden) $('said').textContent = t.ready;
  }
  $('langs').addEventListener('click', function (e) {
    var l = e.target.getAttribute && e.target.getAttribute('data-l'); if (!l) return;
    lang = l; try { localStorage.setItem('chka-lang', l); } catch (x) {}
    words(); write(false); layout();
  });

  // ---------- поздравление ----------
  var delay = 0;
  function line(cls, text, step) {
    var d = document.createElement('div'); d.className = cls; d.setAttribute('aria-hidden', 'true');
    text.split(' ').forEach(function (w, i) {
      if (i) d.appendChild(document.createTextNode(' '));
      var o = document.createElement('span'); o.className = 'w';
      signs(w).forEach(function (c) { var s = document.createElement('span'); s.textContent = c; s.style.setProperty('--d', Math.round(delay)); delay += step; o.appendChild(s); });
      d.appendChild(o);
    });
    greet.appendChild(d); return d;
  }
  function who() { return card ? card : { to: clean($('to').value), from: clean($('from').value) }; }
  function write(anim) {
    var w = who(), t = T[lang]; greet.textContent = ''; delay = 0; greet.className = anim ? 'in' : '';
    var full = document.createElement('p'); full.className = 'sr'; full.textContent = GREET + (w.to ? ', ' + w.to : '') + (w.from ? '. ' + w.from : ''); greet.appendChild(full);
    line('g', GREET + (w.to ? ',' : ''), 55);
    if (t.sub) { delay += 100; line('sub', t.sub, 18); }
    if (w.to) { delay += 260; line('n', w.to, 80); }
    if (w.from) { delay += 420; line('f', '— ' + w.from, 40); }
    fit();
  }
  // небо над куполом: ужимаем всё вместе, пока не войдёт; длинное имя — сначала само
  var box = { top: 0, bottom: 100 };
  function fit() {
    var W = greet.clientWidth - 2, H = box.bottom - box.top, k = clamp(stage.clientWidth / 390, 0.8, 1.5), i;
    var tall = function () { return greet.offsetHeight > H; };
    greet.style.setProperty('--k', k.toFixed(3)); greet.classList.remove('one');
    // имя и «от кого»: сначала мельче, а слово без пробелов на всю ширину — ещё и переносится
    [['.n', 0.52], ['.f', 0.78]].forEach(function (q) {
      var e = greet.querySelector(q[0]), wide = 0; if (!e) return; e.classList.remove('cut'); e.style.setProperty('--n', 1);
      e.querySelectorAll('.w').forEach(function (w) { wide = Math.max(wide, w.offsetWidth); });
      e.style.setProperty('--n', clamp(W / wide, q[1], 1).toFixed(3)); e.classList.toggle('cut', W / wide < q[1]);
    });
    if (tall()) greet.classList.add('one');
    for (i = 0; i < 24 && tall(); i++) { k *= 0.965; greet.style.setProperty('--k', k.toFixed(3)); }
    greet.style.top = (box.top + Math.max(0, (H - greet.offsetHeight) * 0.42)) + 'px';
  }

  // ---------- вид: какая часть рисунка на экране ----------
  var V = { w: 1, h: 1, s: 1, x: 0, y: 0, d: 1 }, ZOOM = 1.05;
  function layout() {
    var w = stage.clientWidth, ph = card ? 0 : panel.offsetHeight - 1, h, st = parseFloat(getComputedStyle($('corner')).top) || 0;
    stage.style.setProperty('--ph', ph + 'px'); h = stage.clientHeight - ph;
    V.d = Math.min(window.devicePixelRatio || 1, 2); V.w = w; V.h = h;
    V.s = Math.max(w * ZOOM / AW, h * 1.012 / AH); V.x = (AW - w / V.s) / 2;
    var top = st + (card ? 34 : 36), need = card ? 190 : clamp(h * 0.34, 130, 190), vis = h / V.s;
    V.y = clamp(1500 - vis, 8, Math.max(8, SPIRE[scene] - (need + top) / V.s)); V.y = Math.min(V.y, AH - vis - 8);
    box.top = top; box.bottom = (SPIRE[scene] - V.y) * V.s - 10;
    [gl, front].forEach(function (c) { var cw = Math.round(w * V.d), ch = Math.round(h * V.d); if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; } });
    fit(); if (calm) once();
  }

  // ---------- сцена (WebGL): рисунок + глубина + огни + снег, который ложится ----------
  var G = null, tex = {}, cur = null, prev = null, tCur = 0, t0 = performance.now(), openT = -1e9, lightsT = -1e9;
  var VS = 'attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}';
  var FS = 'precision highp float;varying vec2 v;uniform sampler2D A,B,M;uniform vec4 R;uniform vec2 L;uniform float T,C,O,F;' +
    'float m(vec2 p,vec2 o){return texture2D(M,(clamp(p,.002,.998)+o)*.5).r;}' +
    'void main(){vec2 p=R.xy+v*R.zw,q=p;for(int i=0;i<6;i++)q=p-L*(m(q,vec2(0.))-.34);q=clamp(q,.001,.999);' +
    'vec3 a=texture2D(A,q).rgb,b=texture2D(B,q).rgb;float o=clamp((q.y-.28)/.72,0.,1.);' +
    'vec3 c=mix(a,b,smoothstep(o*.7,o*.7+.3,C));float l=dot(c,vec3(.299,.587,.114)),g=m(q,vec2(1.,0.)),k=m(q,vec2(0.,1.)),s=m(q,vec2(1.,1.));' +
    'float on=smoothstep(k*.8,k*.8+.12,O);float fl=1.+.055*sin(T*(1.7+k*2.3)+k*40.)+.035*sin(T*(5.1+k*3.)+k*17.);' +
    'vec3 off=vec3(.29,.26,.36)*(.62+.5*l);c=mix(c,mix(off,c*fl,on),g);' +
    'float w=s*smoothstep(.34,.7,l)*step(q.y,.42);vec2 h=floor(q*vec2(48.,100.));c*=1.+w*.55*sin(T*1.3+fract(sin(dot(h,vec2(12.98,78.23)))*4375.5)*6.28);' +
    'gl_FragColor=vec4(c,F);}';
  var VP = 'attribute vec4 p;attribute vec2 e;uniform vec2 S;varying vec4 k;void main(){gl_Position=vec4(p.x/S.x*2.-1.,1.-p.y/S.y*2.,0.,1.);gl_PointSize=p.z*1.42;k=vec4(p.w,e.x,cos(e.y),sin(e.y));}';
  var FP = 'precision mediump float;uniform sampler2D A;varying vec4 k;void main(){vec2 q=(gl_PointCoord-.5)*1.42;q=vec2(q.x*k.z-q.y*k.w,q.x*k.w+q.y*k.z);if(max(abs(q.x),abs(q.y))>.49)discard;' +
    'vec4 t=texture2D(A,vec2((q.x+.5+k.y)*.25,(q.y+.5)*.5));gl_FragColor=vec4(t.rgb*vec3(.90,.94,1.)*t.a,t.a)*k.x;}';
  function prog(g, v, f) {
    var p = g.createProgram(); [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]].forEach(function (x) { var s = g.createShader(x[0]); g.shaderSource(s, x[1]); g.compileShader(s); g.attachShader(p, s); });
    g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw new Error(g.getProgramInfoLog(p) || 'link');
    var U = {}, i, n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS); for (i = 0; i < n; i++) { var u = g.getActiveUniform(p, i).name; U[u] = g.getUniformLocation(p, u); } return { p: p, U: U };
  }
  function initGL() {
    var g = gl.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' }); if (!g) return null;
    var o = { g: g, a: prog(g, VS, FS), b: prog(g, VP, FP), q: g.createBuffer(), s: g.createBuffer() };
    g.bindBuffer(g.ARRAY_BUFFER, o.q); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW); return o;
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
  function load(s) {
    return Promise.all([img(s + '0.webp'), img(s + '.webp'), img(s + '-m.webp'), img('fl.webp')]).then(function (r) {
      if (!G) { gl.style.backgroundImage = 'url(' + s + '.webp)'; return; }
      if (!tex[s]) tex[s] = [up(r[0]), up(r[1]), up(r[2])]; if (!tex.fl) tex.fl = up(r[3], true);
      if (s !== scene || cur === s) return; prev = cur; cur = s; tCur = performance.now(); if (calm) once();
    });
  }

  // ---------- снег: каждая снежинка живёт сама; касание закручивает вихрь, воздух его гасит ----------
  var N = 0, P = null, NF = 0, buf = null, rnd = Math.random;
  var X = 0, Y = 1, Z = 2, UX = 3, UY = 4, PH = 5, OM = 6, CE = 7, RO = 8, LA = 9, AG = 10, K = 11;
  function born(i, any) { var o = i * K; P[o + X] = (rnd() * 1.2 - 0.12) * V.w; P[o + Y] = any ? (rnd() * 1.1 - 0.05) * V.h : -30 - rnd() * 40; P[o + UX] = P[o + UY] = 0; P[o + LA] = 0.74 + 0.22 * P[o + Z] + 0.1 * rnd(); P[o + AG] = 0; }
  function snow() {
    N = clamp(Math.round(V.w * V.h / 1500), 110, 240); NF = 16; P = new Float32Array((N + NF) * K); buf = new Float32Array(N * 6);
    for (var i = 0; i < N + NF; i++) { var o = i * K; P[o + Z] = i < N ? 0.05 + 0.95 * Math.pow(rnd(), 1.7) : 1.3 + 0.9 * rnd(); P[o + PH] = rnd() * 6.283; P[o + OM] = 0.7 + rnd() * 0.8; P[o + CE] = Math.floor(rnd() * 4); P[o + RO] = (rnd() - 0.5) * 1.6; born(i, true); P[o + AG] = 9; }
  }
  function step(dt, t) {
    var dr = Math.exp(-1.25 * dt), breeze = 5 + 5 * Math.sin(t * 0.21) + 3 * Math.sin(t * 0.53 + 1);
    for (var i = 0; i < N + NF; i++) {
      var o = i * K, z = P[o + Z], vy = (0.035 + 0.055 * z) * V.h;
      P[o + UX] *= dr; P[o + UY] *= dr; P[o + AG] += dt;
      P[o + X] += (breeze * (0.4 + z) + Math.sin(t * P[o + OM] + P[o + PH]) * (5 + 9 * z) + P[o + UX]) * dt; P[o + Y] += (vy + P[o + UY]) * dt;
      if (P[o + Y] > V.h * P[o + LA] + (i < N ? 0 : 200) || P[o + X] > V.w * 1.14 || P[o + X] < -V.w * 0.16 || P[o + Y] < -140) born(i, false);
    }
  }
  function whirl(x, y, vx, vy, pow) {
    if (calm || !P) return; var R = V.w * 0.42;
    for (var i = 0; i < N + NF; i++) {
      var o = i * K, dx = P[o + X] - x, dy = P[o + Y] - y, r = Math.hypot(dx, dy) + 1; if (r > R) continue;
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
  var DOE = window.DeviceOrientationEvent, need = !!DOE && typeof DOE.requestPermission === 'function', ask = need && ios;     // iPhone спрашивает окном — только по кнопке в углу; остальные дают сразу
  function tiltOn() { addEventListener('deviceorientation', onTilt); }
  if (!calm && DOE && !need) tiltOn();
  else if (!calm && need && !ios) addEventListener('pointerup', function () { DOE.requestPermission().then(function (s) { if (s === 'granted') tiltOn(); }).catch(function () {}); }, { once: true });
  $('tilt').addEventListener('click', function () { DOE.requestPermission().then(function (s) { if (s === 'granted') tiltOn(); }).catch(function () {}); $('tilt').hidden = true; });

  // ---------- кадр ----------
  var fx = front.getContext('2d'), sprite = null, last = 0, raf = 0, stat = { n: 0, js: 0, max: 0 };
  img('fl.webp').then(function (i) { sprite = i; });
  function draw(t) {
    var s = t / 1000, since = (t - openT) / 1000, sweep = card && opened && !calm ? -0.9 * (1 - ss(0.2, 5.5, since)) : 0;
    var lx = clamp(tilt.x + sweep, -1.2, 1.2), ly = tilt.y, C = calm ? 1 : card ? 0.12 + 0.88 * ss(1, 11, since) : 1, O = calm ? 1 : clamp((t - lightsT) / 3400, 0, 1);
    if (G && cur) {
      var g = G.g, u = G.a.U, one = function (k, f) {
        var q = tex[k]; for (var i = 0; i < 3; i++) { g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, q[i]); }
        g.uniform1f(u.F, f); g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
      };
      g.viewport(0, 0, gl.width, gl.height); g.useProgram(G.a.p); g.bindBuffer(g.ARRAY_BUFFER, G.q); g.enableVertexAttribArray(0); g.bindAttribLocation(G.a.p, 0, 'a'); g.vertexAttribPointer(g.getAttribLocation(G.a.p, 'a'), 2, g.FLOAT, false, 0, 0);
      g.uniform1i(u.A, 0); g.uniform1i(u.B, 1); g.uniform1i(u.M, 2);
      g.uniform4f(u.R, V.x / AW, V.y / AH, V.w / V.s / AW, V.h / V.s / AH); g.uniform2f(u.L, lx * 0.034, ly * 0.010); g.uniform1f(u.T, s % 1000); g.uniform1f(u.C, C); g.uniform1f(u.O, O);
      var f = clamp((t - tCur) / 700, 0, 1); g.disable(g.BLEND);
      if (prev && f < 1) { one(prev, 1); g.enable(g.BLEND); g.blendFunc(g.SRC_ALPHA, g.ONE_MINUS_SRC_ALPHA); one(cur, f * f * (3 - 2 * f)); } else one(cur, 1);
      if (P && tex.fl) {
        for (var i = 0; i < N; i++) {
          var o = i * K, z = P[o + Z], j = i * 6, fade = Math.min(1, P[o + AG] * 1.5) * (1 - ss(P[o + LA] - 0.05, P[o + LA], P[o + Y] / V.h));
          buf[j] = (P[o + X] + lx * z * 16) * V.d; buf[j + 1] = (P[o + Y] + ly * z * 8) * V.d; buf[j + 2] = (2.4 + 6.4 * z) * V.d; buf[j + 3] = fade * (0.5 + 0.42 * z); buf[j + 4] = P[o + CE]; buf[j + 5] = P[o + PH] + s * P[o + RO];
        }
        g.useProgram(G.b.p); g.bindBuffer(g.ARRAY_BUFFER, G.s); g.bufferData(g.ARRAY_BUFFER, buf, g.DYNAMIC_DRAW);
        var lp = g.getAttribLocation(G.b.p, 'p'), le = g.getAttribLocation(G.b.p, 'e'); g.enableVertexAttribArray(lp); g.enableVertexAttribArray(le); g.vertexAttribPointer(lp, 4, g.FLOAT, false, 24, 0); g.vertexAttribPointer(le, 2, g.FLOAT, false, 24, 16);
        g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, tex.fl); g.uniform1i(G.b.U.A, 0); g.uniform2f(G.b.U.S, gl.width, gl.height);
        g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.drawArrays(g.POINTS, 0, N); g.disableVertexAttribArray(lp === 0 ? le : lp);
      }
    }
    fx.clearRect(0, 0, front.width, front.height);
    if (P && sprite) for (var m = G ? N : 0; m < N + NF; m++) {      // ближний снег идёт перед буквами: крупный, мягкий, редкий
      var b = m * K, zz = P[b + Z], r = (9 + 15 * zz) * V.d, a = Math.min(1, P[b + AG] * 1.5);
      fx.globalAlpha = a * (m < N ? 0.7 : 0.6); fx.drawImage(sprite, P[b + CE] * 64, m < N ? 0 : 64, 64, 64, (P[b + X] + lx * zz * 18) * V.d - r / 2, (P[b + Y] + ly * zz * 9) * V.d - r / 2, r, r);
    }
    greet.style.transform = 'translate3d(' + (-lx * 5).toFixed(2) + 'px,' + (-ly * 3).toFixed(2) + 'px,0)';
  }
  function frame(t) {
    raf = requestAnimationFrame(frame); var j0 = performance.now(), dt = Math.min(0.05, (t - (last || t)) / 1000); last = t;
    var hx = tilt.live ? tilt.gx : 0, hy = tilt.live ? tilt.gy : 0, k = 1 - Math.exp(-dt * 7);
    tilt.tx = clamp(hx + tilt.px, -1, 1); tilt.ty = clamp(hy + tilt.py, -1, 1); if (!drag) { var back = Math.exp(-dt * 1.1); tilt.px *= back; tilt.py *= back; }
    tilt.x += (tilt.tx - tilt.x) * k; tilt.y += (tilt.ty - tilt.y) * k;
    if (P) step(dt, t / 1000); draw(t);
    j0 = performance.now() - j0; stat.n++; stat.js += j0; stat.max = Math.max(stat.max, j0);
  }
  function once() { requestAnimationFrame(function (t) { draw(t); }); }
  function run(on) { cancelAnimationFrame(raf); last = 0; if (calm) { if (on) once(); return; } if (on) raf = requestAnimationFrame(frame); }
  document.addEventListener('visibilitychange', function () { run(!document.hidden); if (snd.ctx) { if (document.hidden) snd.ctx.suspend(); else if (!snd.off) snd.ctx.resume(); } });

  // ---------- палец: вихрь + наклон ----------
  var drag = null;
  gl.addEventListener('pointerdown', function (e) { drag = { x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, t: e.timeStamp, px: tilt.px, py: tilt.py }; try { gl.setPointerCapture(e.pointerId); } catch (x) {} var p = at(e); whirl(p[0], p[1], 0, 0, 1); if (!card) wake(); air(); });
  gl.addEventListener('pointermove', function (e) {
    if (!drag) { if (e.pointerType === 'mouse') { var q = at(e); tilt.px = (q[0] / V.w - 0.5) * 0.9; tilt.py = (q[1] / V.h - 0.5) * 0.6; } return; }
    if (calm) return;
    var dt = Math.max(8, e.timeStamp - drag.t) / 1000, p = at(e), vx = clamp((e.clientX - drag.lx) / dt, -900, 900), vy = clamp((e.clientY - drag.ly) / dt, -900, 900);
    whirl(p[0], p[1], vx * 0.3, vy * 0.3, 0.06); drag.lx = e.clientX; drag.ly = e.clientY; drag.t = e.timeStamp;
    tilt.px = clamp(drag.px + (e.clientX - drag.x) / V.w * 1.8, -1, 1); tilt.py = clamp(drag.py + (e.clientY - drag.y) / V.h * 1.6, -1, 1);
  });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (n) { gl.addEventListener(n, function () { drag = null; }); });
  function at(e) { var r = gl.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }

  // ---------- звук: тихо и только после касания ----------
  var snd = { ctx: null, b: {}, off: false, airT: 0 };
  function wake() {
    var AC = window.AudioContext || window.webkitAudioContext; if (snd.ctx || !AC) return;
    try { snd.ctx = new AC(); snd.out = snd.ctx.createGain(); snd.out.connect(snd.ctx.destination); snd.ctx.resume(); } catch (e) { snd.ctx = null; return; }
    ['paper', 'hum', 'wind', 'air'].forEach(function (n) {
      snd.b[n] = fetch(n + '.mp3').then(function (r) { return r.arrayBuffer(); }).then(function (a) { return new Promise(function (ok, no) { snd.ctx.decodeAudioData(a, ok, no); }); }).catch(function () { return null; });
    });
    snd.b.wind.then(function (b) { if (b) wind(b, snd.ctx.currentTime + 0.3, true); });
    $('mute').hidden = false;
  }
  function play(n, vol, wait, rate) {
    if (!snd.ctx || !snd.b[n]) return; var at0 = snd.ctx.currentTime + (wait || 0);
    snd.b[n].then(function (b) { if (!b) return; var s = snd.ctx.createBufferSource(), g = snd.ctx.createGain(); s.buffer = b; s.playbackRate.value = rate || 1; g.gain.value = vol; s.connect(g); g.connect(snd.out); s.start(Math.max(at0, snd.ctx.currentTime)); });
  }
  function wind(b, when, first) {      // ветер — петля внахлёст: стыка не слышно
    var s = snd.ctx.createBufferSource(), g = snd.ctx.createGain(), d = b.duration, x = 1.2, v = 0.34; s.buffer = b; s.connect(g); g.connect(snd.out);
    g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(v, when + (first ? 2.4 : x)); g.gain.setValueAtTime(v, when + d - x); g.gain.linearRampToValueAtTime(0, when + d); s.start(when);
    s.onended = function () { }; setTimeout(function next() { if (snd.ctx.state !== 'running') { setTimeout(next, 500); return; } wind(b, Math.max(snd.ctx.currentTime + 0.05, when + d - x), false); }, Math.max(100, (when + d - x - snd.ctx.currentTime - 0.6) * 1000));
  }
  function air() { var n = performance.now(); if (calm || n - snd.airT < 900) return; snd.airT = n; play('air', 0.10, 0, 0.85 + rnd() * 0.25); }
  $('mute').addEventListener('click', function () { snd.off = !snd.off; $('mute').setAttribute('aria-pressed', String(snd.off)); if (snd.ctx) { snd.ctx.resume(); snd.out.gain.setTargetAtTime(snd.off ? 0 : 1, snd.ctx.currentTime, 0.12); } });

  // ---------- картинка для сторис 1080×1920 ----------
  var made = { key: '', p: null };
  function picture() {
    var w = who(), key = scene + '|' + lang + '|' + w.to + '|' + w.from; if (made.key === key && made.p) return made.p; made.key = key;
    var sc = scene, sub = T[lang].sub, fam = '"Chka Serif", Georgia, serif', all = GREET + ',— ' + w.to + w.from + sub + 'chka.am';
    return (made.p = Promise.all([img(sc + '.webp'), img('fl.webp'), document.fonts.load('400 60px "Chka Serif"', all).catch(function () {})]).then(function (r) {
      var c = document.createElement('canvas'), x = c.getContext('2d'), s = 1080 / AW * 1.004, i, g; c.width = 1080; c.height = 1920;
            var sd = 7, rn = function () { sd = (sd * 16807) % 2147483647; return sd / 2147483647; };
      var fl = function (n, lo, hi, al, row) { for (i = 0; i < n; i++) { var z = lo + (hi - lo) * Math.pow(rn(), 1.9), k = Math.floor(rn() * 4); x.save(); x.globalAlpha = al * (0.55 + 0.45 * rn()); x.translate(rn() * 1080, row ? 740 + rn() * 1000 : rn() * 1800); x.rotate(rn() * 6.28); x.drawImage(r[1], k * 64, row || 0, 64, 64, -z / 2, -z / 2, z, z); x.restore(); } };
      var rows = [], fits = function (txt, px, lo) { do { x.font = '400 ' + px + 'px ' + fam; if (x.measureText(txt).width <= 900) break; px -= 2; } while (px > lo); return px; };
      if (sc === 'f') { rows.push(['Շնորհավոր', 88, '#fff8ec', 1.2]); rows.push(['Նոր տարի' + (w.to ? ',' : ''), 88, '#fff8ec', 1.22]); } else rows.push([GREET + (w.to ? ',' : ''), fits(GREET + ',', 84, 40), '#fff8ec', 1.2]);      // под куполом неба меньше — одна строка if (sub) rows.push([sub, 36, 'rgba(255,248,236,.76)', 1.5]);
      if (w.to) {
        var px = fits(w.to, 116, 78), parts = [w.to]; x.font = '400 ' + px + 'px ' + fam;
        if (x.measureText(w.to).width > 900 && w.to.indexOf(' ') > 0) { var ws = w.to.split(' '), best = 1e9, h; for (i = 1; i < ws.length; i++) { h = Math.max(x.measureText(ws.slice(0, i).join(' ')).width, x.measureText(ws.slice(i).join(' ')).width); if (h < best) { best = h; parts = [ws.slice(0, i).join(' '), ws.slice(i).join(' ')]; } } }
        px = Math.min.apply(null, parts.map(function (p) { return fits(p, px, 30); })); parts.forEach(function (p, n) { rows.push([p, px, '#f2d39a', n ? 1.12 : 1.3]); });
      }
      if (w.from) rows.push(['— ' + w.from, fits('— ' + w.from, 46, 26), 'rgba(255,248,236,.92)', 1.9]);
      var need = rows.reduce(function (a, q) { return a + q[1] * q[3]; }, 0), top = 262, y0 = clamp(1510 - 1920 / s, 8, Math.max(8, SPIRE[sc] - (need * 1.06 + top + 34) / s)), end = (SPIRE[sc] - y0) * s - 34, kk = Math.min(1, (end - top) / need), y = top + Math.max(0, (end - top - need * kk) * 0.4);
      x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.drawImage(r[0], -2, -y0 * s, AW * s, AH * s);
      g = x.createLinearGradient(0, 1920, 0, 1560); g.addColorStop(0, 'rgba(13,15,34,.9)'); g.addColorStop(1, 'rgba(13,15,34,0)'); x.fillStyle = g; x.fillRect(0, 1560, 1080, 360);
      fl(230, 5, 18, 0.9);
      x.textAlign = 'center'; x.textBaseline = 'alphabetic'; x.shadowColor = 'rgba(8,10,28,.75)'; x.shadowBlur = 26; x.shadowOffsetY = 2;
      rows.forEach(function (q) { y += q[1] * q[3] * kk; x.font = '400 ' + (q[1] * kk).toFixed(1) + 'px ' + fam; x.fillStyle = q[2]; x.fillText(q[0], 540, y - q[1] * kk * 0.2); });
      x.shadowBlur = 12; x.font = '400 32px ' + fam; x.fillStyle = 'rgba(242,211,154,.92)'; x.fillText('chka.am', 540, 1838); x.shadowBlur = 0; x.shadowOffsetY = 0;
      fl(14, 60, 150, 0.7, 64);
      return new Promise(function (ok, no) { c.toBlob(function (b) { b ? ok(new File([b], 'chka-ny.jpg', { type: 'image/jpeg' })) : no(new Error('jpeg')); }, 'image/jpeg', 0.92); });
    }));
  }

  // ---------- отправитель ----------
  var url = '';
  function link() { var w = who(); return location.origin + location.pathname.replace(/index\.html$/, '') + '#' + pack(scene, lang, w.to, w.from); }
  function say(k) { $('said').textContent = T[lang][k]; }
  function swap(a, b) { $(a).hidden = true; $(b).hidden = false; $(b).classList.add('swap'); layout(); }
  function copy() {
    var hand = function () { var i = document.createElement('textarea'), ok = false; i.value = url; i.setAttribute('readonly', ''); i.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px'; document.body.appendChild(i); i.select(); i.setSelectionRange(0, 9999); try { ok = document.execCommand('copy'); } catch (e) {} i.remove(); return ok; };
    return (navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(url).then(function () { return true; }, hand) : Promise.resolve(hand())).then(function (ok) { say(ok ? 'copied' : 'ready'); return ok; });
  }
  if (!card) {
    var tm = 0;
    ['to', 'from'].forEach(function (id) {
      var el = $(id), ime = false, go = function () {
        if (ime) return; var c = clean(el.value, true); if (c !== el.value) el.value = c;
        el.parentNode.classList.remove('ask'); clearTimeout(tm); tm = setTimeout(function () { write(false); }, 60);
      };
      el.addEventListener('compositionstart', function () { ime = true; }); el.addEventListener('compositionend', function () { ime = false; go(); }); el.addEventListener('input', go);
      el.addEventListener('blur', function () { scrollTo(0, 0); });
    });
    $('to').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('from').focus(); } });
    $('from').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('from').blur(); } });
    var pick = function (s) { scene = s; document.querySelectorAll('#scenes button').forEach(function (b) { var on = b.getAttribute('data-s') === s; b.setAttribute('aria-checked', String(on)); b.tabIndex = on ? 0 : -1; }); layout(); load(s).catch(function () {}); };
    $('scenes').addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) pick(b.getAttribute('data-s')); });
    $('scenes').addEventListener('keydown', function (e) { var d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!d) return; e.preventDefault(); var s = 'acf'['acf'.indexOf(scene) + d]; if (s) { pick(s); document.querySelector('#scenes [data-s="' + s + '"]').focus(); } });
    panel.addEventListener('submit', function (e) {
      e.preventDefault(); $('to').value = clean($('to').value); $('from').value = clean($('from').value);
      if (!$('to').value) { var l = $('to').parentNode; l.classList.remove('ask'); void l.offsetWidth; l.classList.add('ask'); $('to').focus(); return; }
      if (document.activeElement) document.activeElement.blur(); write(false); url = link(); made.key = '';
      var after = function () { say('ready'); swap('write', 'ready'); picture().catch(function () {}); };
      if (navigator.share) navigator.share({ text: T[lang].share, url: url }).then(after, function (x) { after(); if (!x || x.name !== 'AbortError') copy(); });
      else { after(); copy(); }
    });
    $('copy').addEventListener('click', copy);
    $('again').addEventListener('click', function () { $('to').value = ''; write(false); swap('ready', 'write'); $('to').focus(); });
    $('save').addEventListener('click', function () {
      picture().then(function (f) {
        var can = false; try { can = coarse && !!navigator.canShare && navigator.canShare({ files: [f] }); } catch (e) {}
        var href = URL.createObjectURL(f);
        var show = function () { $('pic').querySelector('img').src = href; $('pic').hidden = false; };
        if (can) navigator.share({ files: [f] }).catch(function (x) { if (x && x.name !== 'AbortError') show(); });
        else if (ios) show();
        else { var a = document.createElement('a'); a.href = href; a.download = f.name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(href); }, 4e4); }
      }).catch(function () { made.key = ''; });
    });
    $('pic').addEventListener('click', function (e) { if (e.target.tagName !== 'IMG') $('pic').hidden = true; });
    document.querySelector('[data-s="a"]').setAttribute('aria-checked', 'true');
  }

  // ---------- получатель ----------
  function open() {
    if (opened) return; opened = true; wake(); play('paper', 0.5, 0.1); play('hum', 0.3, 1.5);
    var seal = $('seal'), n = performance.now(); openT = n; lightsT = n + 900; seal.classList.add('go'); if (calm) once();
    setTimeout(function () { write(true); }, calm ? 300 : 1500);
    setTimeout(function () { seal.hidden = true; }, calm ? 700 : 2400);
    var end = calm ? 900 : 1500 + delayOf() + 1300;
    setTimeout(function () { stage.classList.add('done'); $('after').hidden = false; if (ask && !calm) { $('tilt').hidden = false; setTimeout(function () { $('tilt').querySelector('span').hidden = true; }, 7000); } }, end);
  }
  function delayOf() { return 55 * GREET.length + 260 + 80 * signs(card.to).length + (card.from ? 420 + 40 * signs(card.from).length : 0); }
  if (card) {
    $('slipName').textContent = card.to; $('seal').hidden = false; stage.style.setProperty('--cover', 'url("' + scene + '-p.webp")');
    var sn = $('slipName'), slim = function () { var i, n = 1; sn.style.overflowWrap = 'normal'; for (i = 0; i < 12; i++) { sn.style.setProperty('--n', n); if (sn.scrollWidth <= sn.clientWidth + 1) break; n *= 0.94; } sn.style.overflowWrap = 'anywhere'; cover(); };
    // рисунок на обложке встаёт под надписью: имя — на чистой бумаге, не на стенах
    var cover = function () { var sl = document.querySelector('.slip'), w = stage.clientWidth, h = w * 1138 / 640, y = sl.offsetTop + sl.offsetHeight + 8 - { a: 0.192, c: 0.122, f: 0.29 }[scene] * h; stage.style.setProperty('--ct', Math.max(y, stage.clientHeight - h - 40).toFixed(1) + 'px'); };
    addEventListener('resize', cover);
    slim(); if (document.fonts && document.fonts.ready) document.fonts.ready.then(slim);
    $('seal').addEventListener('click', open);
    $('own').addEventListener('click', function (e) { e.preventDefault(); history.pushState(null, '', location.pathname); location.reload(); });
  }

  // ---------- старт ----------
  addEventListener('popstate', function () { location.reload(); }); addEventListener('hashchange', function () { if (location.hash) location.reload(); });      // «назад» к открытке и новая ссылка в той же вкладке
  words();
  try { G = initGL(); } catch (e) { G = null; }
  gl.addEventListener('webglcontextlost', function (e) { e.preventDefault(); G = null; tex = {}; cur = null; gl.style.backgroundImage = 'url(' + scene + '.webp)'; });
  if (!card) { lightsT = performance.now() + 500; write(false); }
  layout(); snow(); load(scene).then(function () { root.classList.add('ok'); }).catch(function () { gl.style.backgroundImage = 'url(' + scene + '.webp)'; });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);
  var rz = 0; addEventListener('resize', function () { cancelAnimationFrame(rz); rz = requestAnimationFrame(function () { var w = V.w, h = V.h; layout(); if (Math.abs(w - V.w) > 40 || Math.abs(h - V.h) > 200) snow(); }); });
  run(true);
  window.__ny = { stat: stat, picture: picture, pack: pack, clean: clean, view: V, tilt: tilt, box: box, state: function () { return { gl: !!G, scene: scene, cur: cur, opened: opened, n: N }; }, wind: function () { var s = 0; for (var i = 0; i < N + NF; i++) s += Math.hypot(P[i * K + UX], P[i * K + UY]); return s; } };
})();
