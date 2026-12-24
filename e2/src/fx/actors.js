// fx/actors.js — герои с эмоцией (docs/STANOK.md §4.6, матрица §3): ролик Veo или картинка Gemini по условию «время × погода» + тап.
// Код ничего не рисует: смешивает пиксели ролика (картинки) с пикселями рисунка в куске слоя здания (texSubImage2D) — поэтому наклон,
// день, полдень, закат шейдером, погода и снег на предметах те же, что у всего кадра. В версии кадра, которая лежит отдельной картинкой
// (закатный рисунок, ночной рисунок), герой пишется ТОНОМ: версия + (ролик − день) × (версия / день, размыто) — его видно во всех версиях.
// Где ролик заметно отличается от рисунка (герой пришёл или ушёл) — сам пиксель ролика × (версия / день): герой непрозрачен и ночью (e2.0.20, compose).
// Условие (слот): дождь или снег (если на кадре есть погода) → ночь (ночной рисунок лёг больше чем наполовину) → день; закат берёт дневные
// ролики. Ночь без своего ночного ролика (нет media.night или "drawing") — тот же дневной ролик в ночном тоне (e2.0.25: герой ночью живёт,
// непрозрачно — compose); до e2.0.25 «drawing» значил «герой = ночной рисунок, неподвижен» (?break=actors-nightdrawing).
// ЖИВОЙ СЛОЙ (e2.0.32, отзыв Нарека 28.11 «у фаэтонщика одна и та же петля по кругу — глаз устаёт», docs/STANOK.md §4.6.1): герой не крутит
// петлю. Расписание: ролик один раз → возврат в рисунок (последний кадр петли = рисунок, вес мягко гаснет) → пауза случайной длины REST_S →
// следующий вариант слота (случайный по часам движка, не тот же подряд; один вариант — он же после паузы). Первый выход — после своей
// задержки FIRST_S (у каждого героя кадра своя: герои не синхронны; первый кадр здания = рисунок, как и раньше). Смена условия
// (дождь, снег, ночь) и тап — ролик сразу. ?life=loop — старое (петля без пауз, e2.0.31): так гейты тона и видимости (G7 G10 G16 G17 G19)
// меряют героя в игре; расписание меряет G21 без этого ключа. ?break=life-loop — то же как красный случай G21 «пауз нет»;
// ?break=life-repeat — тот же вариант подряд (красный случай G21 «повтор»); ?break=life-sync — у героев кадра одна задержка первого выхода
// (красный случай G21 «синхронно», e2.0.36); ?break=actors-nightdim — отличие героя ночью снова гасит второе затемнение шейдера (e2.0.36).
// Смена ролика и условия — мягкая (fadeS).
// Время ролика — от часов движка: в проверках (?vt=1) ролик не играет сам, а ставится на свой момент (G6, G10); __e2.fx('actors').pending
// говорит, сколько роликов ещё не встали на нужный кадр.
// ?off=actors — героев нет (рисунок как есть); ?break=actors-sunset — герои гаснут на закате (старая ошибка e1: «актёр пропал на «Закате»»,
// красный случай G10); ?break=actors-wxfreeze — в дождь и снег ролики стоят (красный случай G10 «замер»); ?break=actors-version — герой
// не пишется в закатный и ночной рисунок (баг e1.62 «пропала будка», красный случай G16); ?break=actors-nightclip — тон в версии снова
// только «отличием» (баг e2.0.19: собака ночью прозрачная, тёмный след у головы — красный случай G16).
E2.effect({
  name: 'actors',
  low: 'on',            // изюминки отключаются последними (§5.1)
  // e2.0.93 (отзыв 09.12 «паузы короче»): днём 2–6 с (было 3–11), ночью 1–3,5 с (было 1,5–5)
  // e2.0.105 (Нарек 23.12 «всё статично»): герой не стоит дольше 2 с — днём 1–1,5 с, ночью 0,95–1,3 с (G21 ловит «посреди паузы рисунок»
  // через fadeS + 0,3 с после конца ролика, поэтому пауза не короче ~1 с)
  // e2.0.109 (задача 179): G21 на 1–1,5 с не находил ни одной паузы — замер «посреди паузы рисунок» ждёт fadeS + 0,3 с от начала паузы и ещё 0,5 с
  // до следующего выхода (шаг выборки 0,5 с) → пауза нужна ≥ 1,5 с. Днём 1,5–2 с, ночью 1,45–1,9 с — герой по-прежнему не стоит дольше 2 с.
  REST_S: [1.5, 2],     // пауза героя в рисунке между роликами, секунд (случайно по часам движка, своя у каждого выхода)
  // e2.0.45 (отзыв Нарека 02.12 «ночью всё замерзает — пара на последнем кадре застывает»): ночью рисунок тёмный и неподвижен (ни теней облаков,
  // ни полуденного света), и пауза 3–11 с плюс тихий хвост ролика (у пары 2,5 с) читались как «заморозка» до 14 с. Ночью пауза короче;
  // ролик кончается там, где кончилось движение героя (variant.end — считает станок, `stanok ends`), а не в конце файла.
  // ?break=life-nightrest — ночью дневная пауза; ?break=life-tail — ролик доигрывает тихий хвост (красные случаи G22 «стоит рисунком»).
  REST_NIGHT_S: [1.45, 1.9],
  FIRST_S: [0.6, 5],    // первый выход героя после показа кадра — своя задержка у каждого героя (не синхронно)
  loopMode: function () { return E2.query('life') === 'loop' || E2.brk('life-loop'); },
  RELIGHT: [24, 64],    // отличие ролика от дневного рисунка (0..255, наибольший канал): ниже — тон «отличием» (дождь, блики), выше — пиксель ролика в тоне версии (силуэт сдвинулся; e2.0.20)
  init: function (cfg) {
    this.C = cfg.effects.actors;
    var TN = cfg.effects.tod && cfg.effects.tod.night;
    this.nightDim = TN && TN.dim != null ? TN.dim : 1;     // шейдер ночи: тёмное ×dim (fx/tod.js) — ночной кусок героя его возмещает (nightK)
    this.all = [];        // все варианты всех кадров с роликом (пауза, когда кадр не на экране)
    var self = this;
    this.reduced = E2.RM && E2.brk('rm-still') && !E2.Clock.virtual;     // e2.0.106: мягкий режим — герои идут и при «Уменьшить движение» (core/util.js E2.RM)
    this.tapIn = null;
    var el = document.getElementById('stage');
    if (el) {
      el.addEventListener('pointerdown', function (e) { self.tapIn = { x: e.clientX, y: e.clientY, t: E2.Clock.now() }; });
      el.addEventListener('pointerup', function (e) {
        var q = self.tapIn; self.tapIn = null;
        if (!q) return;
        var C = self.C, dx = e.clientX - q.x, dy = e.clientY - q.y;
        if (dx * dx + dy * dy > C.tapMaxPx * C.tapMaxPx || E2.Clock.now() - q.t > C.tapMaxS * 1000) return;
        var r = el.getBoundingClientRect();
        E2.safe('actors.tap', function () { self.tap(e.clientX - r.left, e.clientY - r.top); });
      });
    }
  },
  // ---------- загрузка: кусок слоя здания под всеми героями кадра ----------
  upload: function (G, entry, r) {
    var L = (entry.cfg.effects.actors || {}).list || [];
    if (!L.length) return;
    var W = r.w, H = r.h, u0 = 1, v0 = 1, u1 = 0, v1 = 0;
    L.forEach(function (a) {
      var rs = [a.rect];
      Object.keys(a.media).forEach(function (k) { var m = a.media[k]; (Array.isArray(m) ? m : (m && m.rect ? [m] : [])).forEach(function (v) { rs.push(v.rect); }); });
      rs.forEach(function (q) { u0 = Math.min(u0, q[0]); v0 = Math.min(v0, q[1]); u1 = Math.max(u1, q[2]); v1 = Math.max(v1, q[3]); });
    });
    var x0 = Math.max(0, Math.floor(u0 * W)), y0 = Math.max(0, Math.floor(v0 * H)), x1 = Math.min(W, Math.ceil(u1 * W)), y1 = Math.min(H, Math.ceil(v1 * H));
    var w = x1 - x0, h = y1 - y0, n = w * h, base = new Uint8Array(n * 4), dfull = new Uint8Array(n * 3);
    var pm = r.bldPm, g = r.ground4 || r.ground, gc = r.ground4 ? 4 : 3;
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var o = (y0 + y) * W + x0 + x, q = y * w + x, al = pm[o * 4 + 3] / 255;
      for (var c = 0; c < 4; c++) base[q * 4 + c] = pm[o * 4 + c];
      for (c = 0; c < 3; c++) dfull[q * 3 + c] = Math.min(255, pm[o * 4 + c] + g[o * gc + c] * (1 - al));
    }
    var st = { x0: x0, y0: y0, w: w, h: h, W: W, H: H, base: base, dfull: dfull, out: new Uint8Array(n * 4), versions: {}, actors: [], dirty: true, last: -1e9, off: null, idx: entry.idx,
      stamp: new Int16Array(n), overlap: 0, overlapMax: 0, ready: false, depthFix: 0 };
    // e2.0.92 (отзыв Нарека 09.12 «при наклоне видно, что на картинку положили видео» — фотограф, собака): кусок героя живёт в слое здания и при
    // наклоне ехал по ГЛУБИНЕ ЗДАНИЯ (альфа земли — поле bldD, вне вырезки оно лишь продолжает глубину стены), а место под героем (мостовая,
    // ступень) — по карте глубины рисунка. Разница глубин × сдвиг наклона = окно героя съезжает с места, край виден. Теперь там, где герой
    // пишется в слой (маски всех его вариантов, с запасом), глубина слоя здания = глубина того, что нарисовано в этой точке: где в рисунке
    // здание — его глубина, где земля — карта глубины земли (та же выборка, что у шейдера: половинная сетка, линейно). Ролик и рисунок под
    // ним едут одним сдвигом. ?break=actors-depth — старое (красный случай G23). Земли «по точкам» нет (r.ground4) — правки нет (depthFix −1).
    if (r.ground4 && r.gpuDepth) {
      var gd = r.gpuDepth, ew = r.ew, eh = r.eh, g4c = new Uint8Array(n * 4), gdep = new Float32Array(n), cl = function (v, m) { return v < 0 ? 0 : (v > m ? m : v); };
      for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
        var oo = (y0 + y) * W + x0 + x, qq = y * w + x;
        for (var cc = 0; cc < 4; cc++) g4c[qq * 4 + cc] = r.ground4[oo * 4 + cc];
        var fx = (x0 + x + 0.5) / W * ew - 0.5, fy = (y0 + y + 0.5) / H * eh - 0.5, ix = Math.floor(fx), iy = Math.floor(fy), ax = fx - ix, ay = fy - iy;
        var xa = cl(ix, ew - 1), xb = cl(ix + 1, ew - 1), ya = cl(iy, eh - 1), yb = cl(iy + 1, eh - 1);
        gdep[qq] = (gd[(ya * ew + xa) * 4] * (1 - ax) + gd[(ya * ew + xb) * 4] * ax) * (1 - ay) + (gd[(yb * ew + xa) * 4] * (1 - ax) + gd[(yb * ew + xb) * 4] * ax) * ay;
      }
      st.dp = { g4: g4c, gd: gdep };
    } else st.depthFix = -1;
    var self = this;
    L.forEach(function (a, k) {
      var A = { cfg: a, k: k, slot: null, pool: [], cur: null, prev: null, w: 0, want: null, n: 0 };
      A.vars = {};
      Object.keys(a.media).forEach(function (sl) {
        var m = a.media[sl];
        if (m === 'drawing' || !m) return;
        (Array.isArray(m) ? m : [m]).forEach(function (v) { if (!A.vars[v.name]) A.vars[v.name] = self.variant(entry, st, v); });
      });
      st.actors.push(A);
      // e2.0.105 (Нарек 23.12 «всё статично», герой — к 3-й секунде): ролик, с которого герой войдёт в кадр (тот же выбор, что у pick при первом
      // выходе), начинает качаться сразу, вместе с масками, а не после всех масок и картинок непогоды (+0,3–0,6 с на 4G). ?break=actors-lateload — как было.
      if (!E2.brk('actors-lateload') && !E2.Clock.virtual) E2.safe('actors.early', function () {
        if (E2.Stage.target && entry.idx !== E2.Stage.target()) return;     // только кадр на экране; соседи — своим чередом (core/frames.js loadAll)
        var pool = self.poolOf(A, self.slotNow(entry));
        if (!pool.length) return;
        var V0 = pool[Math.floor(E2.hash(entry.idx * 131 + k, 1) * pool.length) % pool.length];
        if (V0 && V0.cfg.video) self.video(V0);
      });
    });
    entry.actors = st;
  },
  variant: function (entry, st, v) {   // один ролик или картинка героя: свой прямоугольник, маска, кадр ролика — в доли куска
    var W = st.W, H = st.H, files = entry.cfg.files;
    var bx = [Math.round(v.rect[0] * W) - st.x0, Math.round(v.rect[1] * H) - st.y0, Math.round(v.rect[2] * W) - st.x0, Math.round(v.rect[3] * H) - st.y0];
    var bw = bx[2] - bx[0], bh = bx[3] - bx[1];
    var ir = v.imageRect || v.rect, ibx = [Math.round(ir[0] * W) - st.x0, Math.round(ir[1] * H) - st.y0, Math.round(ir[2] * W) - st.x0, Math.round(ir[3] * H) - st.y0];
    var V = { cfg: v, files: files, box: bx, bw: bw, bh: bh, ibox: ibx, iw: ibx[2] - ibx[0], ih: ibx[3] - ibx[1], img: null, mask: null, vid: null, vdata: null, vT: -1, t0: 0, ended: false, bad: false, seen: 0, want: -1 };
    function pixels(file, fn, ww, hh) {
      ww = ww || bw; hh = hh || bh;
      var im = new Image(); im.crossOrigin = 'anonymous';
      im.onload = function () { E2.safe('actors ' + file, function () { var cv = document.createElement('canvas'); cv.width = ww; cv.height = hh; var x = cv.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0, ww, hh); fn(x.getImageData(0, 0, ww, hh).data); st.dirty = true; }); };
      im.onerror = function () { E2.err('actors', file + ' не загрузился'); V.bad = true; };
      // e2.0.110: маска уже в общем кэше страницы (early) — тот же Blob, второй раз по сети не идёт; кэша нет — адрес, как до e2.0.110
      if (window.E2_blob && window.URL && URL.createObjectURL) window.E2_blob(files[file]).then(function (b) { im.src = URL.createObjectURL(b); }, function () { im.src = files[file]; });
      else im.src = files[file];
    }
    if (v.image) pixels(v.image, function (d) { V.img = d; }, V.iw, V.ih);
    if (v.mask) pixels(v.mask, function (d) { var m = new Uint8Array(bw * bh); for (var i = 0; i < m.length; i++) m[i] = d[i * 4]; V.mask = m; });
    if (v.video) { V.cv = document.createElement('canvas'); V.cv.width = bw; V.cv.height = bh; V.cx = V.cv.getContext('2d', { willReadFrequently: true }); this.all.push(V); }
    return V;
  },
  // e2.0.110 (задача «живые страницы быстро»: герой двигался на 3,5 с — ролик начинал качаться только после подготовки первого кадра, ~2,7 с):
  // при запуске движка — ролик, с которого герой войдёт в кадр на экране (тот же выбор, что в upload «actors.early»), и маски/картинки вариантов
  // этого кадра (без них герой не выходит — prepare) — в сеть сразу, пока воркер готовит кадр. ?break=actors-lateload — как было.
  pre: {},
  early: function (cfg, first) {
    if (E2.brk('actors-lateload') || E2.Clock.virtual) return;
    var f = cfg.frames[first], L = f && ((f.effects || {}).actors || {}).list, self = this, files = f && f.files;
    if (!L || !L.length || !files) return;
    L.forEach(function (a, k) {
      var A = { cfg: a, vars: {} };
      Object.keys(a.media).forEach(function (sl) {
        var m = a.media[sl]; if (m === 'drawing' || !m) return;
        (Array.isArray(m) ? m : [m]).forEach(function (v) {
          if (!A.vars[v.name]) A.vars[v.name] = { cfg: v, bad: false };
          [v.mask, v.image].forEach(function (fn) { if (fn && files[fn] && window.E2_blob) window.E2_blob(files[fn], 'low').catch(function () {}); });
        });
      });
      var pool = self.poolOf(A, self.slotNow({}));
      if (!pool.length) return;
      var V0 = pool[Math.floor(E2.hash(first * 131 + k, 1) * pool.length) % pool.length];
      if (V0 && V0.cfg.video) self.video({ cfg: V0.cfg, files: files });
    });
  },
  video: function (V) {   // ролик создаётся при первом показе (без звука, inline, в скрытом слое документа — так он стартует на iPhone)
    if (V.vid || !V.cfg.video) return V.vid;
    var key = V.files[V.cfg.video] + '|' + V.files[V.cfg.webm];
    if (this.pre[key]) { V.vid = this.pre[key]; delete this.pre[key]; V.vid.__V = V; return V.vid; }     // e2.0.110: уже качается с запуска (early)
    var vd = document.createElement('video'), f = V.files;
    vd.muted = true; vd.defaultMuted = true; vd.playsInline = true; vd.preload = 'auto'; vd.crossOrigin = 'anonymous';
    vd.setAttribute('muted', ''); vd.setAttribute('playsinline', ''); vd.setAttribute('webkit-playsinline', '');
    vd.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:0;pointer-events:none;z-index:-1';
    vd.__V = V;     // e2.0.110: ролик, начатый в early, получает своего героя позже — события идут тому, кто им владеет сейчас
    vd.addEventListener('error', function () { E2.err('actors', V.cfg.video + ' не загрузился'); vd.__V.bad = true; });
    vd.addEventListener('seeked', function () { vd.__V.seekDone = true; });
    document.body.appendChild(vd);
    var mp4 = vd.canPlayType('video/mp4; codecs="avc1.4d401f"');
    vd.src = mp4 ? f[V.cfg.video] : f[V.cfg.webm];      // нет H.264 (облачный Chromium) — запасной WebM; у обоих свой ?v из manifest
    if (!V.box) { this.pre[key] = vd; return vd; }     // early: героя ещё нет (кадр готовится) — ролик ждёт его в pre
    V.vid = vd;
    return vd;
  },
  onState: function (G, entry, kind, r) {   // закатный или ночной рисунок кадра лёг — кусок версии + тон «версия / день» (размыто)
    var st = entry.actors;
    if (!st || (kind !== 'sunset' && kind !== 'night')) return;
    var src = kind === 'night' ? (r.full4 || r.full) : r.full, ch = (kind === 'night' && r.full4) ? 4 : 3, w = st.w, h = st.h, n = w * h, W = st.W;
    if (!src) return;
    var base = new Uint8Array(n * ch), ver = new Float32Array(n * 3), day = new Float32Array(n * 3);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var o = ((st.y0 + y) * W + st.x0 + x) * ch, q = y * w + x;
      for (var c = 0; c < ch; c++) base[q * ch + c] = src[o + c];
      for (c = 0; c < 3; c++) { ver[q * 3 + c] = src[o + c]; day[q * 3 + c] = st.dfull[q * 3 + c]; }
    }
    var R = new Float32Array(n * 3), bv = this.blur(ver, w, h, this.C.toneBlurPx), bd = this.blur(day, w, h, this.C.toneBlurPx);
    for (var i = 0; i < n * 3; i++) R[i] = E2.clamp(bv[i] / Math.max(bd[i], 8), 0, 1.6);
    var L = this.lin(day, ver, w, h, this.C.toneBlurPx, bd, bv);
    // e2.0.36 (02.12, Никольский: голубь c-pigeon и собака a-dog ночью «пропали», G16): шейдер ночи кладёт ночной рисунок и ещё раз темнит
    // тёмное (×night.dim, плавно по яркости 0,30…0,60 — fx/tod.js). Рисунок от этого просто темнее, а ОТЛИЧИЕ героя от рисунка (он поднял
    // голову, шагнул) сжималось второй раз — поверх тона художника: серый голубь на тёмной ступени уходил под заметность (26 % дневного).
    // Теперь отличие «кусок героя − ночной рисунок» в ночной версии делится на этот множитель в точке: после шейдера отличие = тон художника
    // (как у нарисованной ночи), сам рисунок — как был (где ролик = рисунку, отличие 0 — ровно ночной рисунок, G19). ?break=actors-nightdim — старое.
    var K = null;
    if (kind === 'night' && this.nightDim < 1 && !E2.brk('actors-nightdim')) {
      K = new Float32Array(n);
      for (i = 0; i < n; i++) {
        var lu = (0.299 * ver[i * 3] + 0.587 * ver[i * 3 + 1] + 0.114 * ver[i * 3 + 2]) / 255, s = E2.clamp((lu - 0.30) / 0.30, 0, 1);
        K[i] = 1 / (this.nightDim + (1 - this.nightDim) * s * s * (3 - 2 * s));
      }
    }
    var mk = kind === 'night' && !E2.brk('actors-nightdim') ? (this.C.nightMinK || 0) : 0;
    st.versions[kind] = { base: base, ch: ch, R: R, Ga: L.a, Ga2: L.a2, Gb: L.b, K: K, mk: mk, mN: (K || mk > 0) ? bv : null,
      out: new Uint8Array(n * ch), tex: kind === 'night' ? entry.nb : entry.sb };
    st.dirty = true;
  },
  // Местная линейная связь «дневной рисунок → рисунок версии» по каждому каналу (управляемый фильтр, окно rad): версия ≈ a·день + b.
  // e2.0.26, отзыв Нарека 21.11 на e2.0.25: «ночью пара двигается, но как мёртвые — цвет кожи и одежды застыл». Было: движущийся пиксель
  // героя = ролик × (размытая версия / размытый день) — одно отношение на окно, где мостовая перевешивает лицо и куртку: кожа и коричневая
  // куртка ночью уходили в общий серо-синий. Связь a·x + b переносит в ночь каждый тон так, как его перевёл художник в ночном рисунке
  // (кожа — в ночную кожу, мостовая — в мокрую ночную мостовую), а на неподвижном месте даёт сам ночной рисунок. EPS — шум штриха (0..255²).
  // Два наклона: a — чистая связь (неподвижное: «рисунок версии + a·(ролик − день)» — дрожь штриха Veo не серит ночной рисунок героя);
  // a2 (и b под него) — стянутая к отношению версия/день: на ровном окне чистая связь вырождается в константу, и сдвинувшееся (голова поверх
  // стены) теряло бы контраст — «прозрачный» (G17). Только для героя, который ночью живёт на ДНЕВНОМ ролике (fromDay): дождь, снег, свой
  // ночной ролик — прежний тон (с чистой связью будка и зонт в дождь гасли ночью, G16).
  LIN_EPS: 100,
  lin: function (I, P, w, h, rad, mI, mP) {
    var n3 = I.length, II = new Float32Array(n3), IP = new Float32Array(n3), i;
    for (i = 0; i < n3; i++) { II[i] = I[i] * I[i]; IP[i] = I[i] * P[i]; }
    var mII = this.blur(II, w, h, rad), mIP = this.blur(IP, w, h, rad), a = new Float32Array(n3), a2 = new Float32Array(n3), b = new Float32Array(n3);
    for (i = 0; i < n3; i++) {
      var va = mII[i] - mI[i] * mI[i], cv = mIP[i] - mI[i] * mP[i], r0 = E2.clamp(mP[i] / Math.max(mI[i], 8), 0, 1.6);
      var k = E2.clamp(cv / (va + this.LIN_EPS), 0, 1.6), k2 = E2.clamp((cv + this.LIN_EPS * r0) / (va + this.LIN_EPS), 0, 1.6);
      a[i] = k; a2[i] = k2; b[i] = mP[i] - k2 * mI[i];
    }
    return { a: this.blur(a, w, h, rad), a2: this.blur(a2, w, h, rad), b: this.blur(b, w, h, rad) };
  },
  blur: function (a, w, h, rad) {   // два прохода скользящего среднего по строкам и столбцам (≈ гаусс), 3 канала
    var b = new Float32Array(a.length), t = new Float32Array(a.length), pass, x, y, c, k;
    for (pass = 0; pass < 2; pass++) {
      var src = pass ? b : a;
      for (y = 0; y < h; y++) for (c = 0; c < 3; c++) { var s = 0, cnt = 0; for (k = 0; k <= rad && k < w; k++) { s += src[(y * w + k) * 3 + c]; cnt++; }
        for (x = 0; x < w; x++) { t[(y * w + x) * 3 + c] = s / cnt; var ad = x + rad + 1, rm = x - rad; if (ad < w) { s += src[(y * w + ad) * 3 + c]; cnt++; } if (rm >= 0) { s -= src[(y * w + rm) * 3 + c]; cnt--; } } }
      for (x = 0; x < w; x++) for (c = 0; c < 3; c++) { s = 0; cnt = 0; for (k = 0; k <= rad && k < h; k++) { s += t[(k * w + x) * 3 + c]; cnt++; }
        for (y = 0; y < h; y++) { b[(y * w + x) * 3 + c] = s / cnt; ad = y + rad + 1; rm = y - rad; if (ad < h) { s += t[(ad * w + x) * 3 + c]; cnt++; } if (rm >= 0) { s -= t[(rm * w + x) * 3 + c]; cnt--; } } }
    }
    return b;
  },
  // ---------- условие: какой слот сейчас ----------
  slotNow: function (f) {
    var wx = E2.fxGet('weather'), tod = E2.fxGet('tod'), on = f.wxOn || { rain: false, snow: false };
    if (wx && (wx.state.kind === 'rain' || wx.state.kind === 'snow') && on[wx.state.kind]) return wx.state.kind;
    if (tod && tod.state.night > 0.5) return 'night';
    return 'day';
  },
  poolOf: function (A, slot) {
    var m = A.cfg.media, p = m[slot];
    // Ночь без своего ночного ролика (media.night нет или "drawing"): e2.0.25, отзыв Нарека 20.11 «ночью замирают пара, фонтан, старик — днём живые».
    // До e2.0.25 слот «drawing» отдавал героя самому ночному рисунку — неподвижным (дневной ролик «отличием» давал призраков, lessons §4).
    // С e2.0.20 ролик пишется в ночной рисунок непрозрачно (пиксель ролика в тоне версии, compose) — призрака нет, и ночью идёт ТОТ ЖЕ дневной
    // ролик в ночном тоне. ?break=actors-nightdrawing — старое (герой ночью замер; красный случай G10).
    // e2.0.45: ночной вариант, вырезанный станком из дневного ролика (`stanok actor-cut`, lit: "day" — старик без голубей), — тот же дневной
    // свет: тон ночью — как у дневного ролика (местная связь, подъём), а не как у своего ночного ролика Veo
    var dayLit = slot === 'night' && Array.isArray(p) && p.length > 0 && p.every(function (v) { return v.lit === 'day'; });
    var fromDay = (slot === 'night' && (p === undefined || p === 'drawing') && !E2.brk('actors-nightdrawing')) || dayLit;
    A.fromDay = fromDay;
    if (slot === 'night' && (p === undefined || p === 'drawing')) p = fromDay ? m.day : 'drawing';
    // ролик слота — дневной (день, закат, ночь и непогода без своих роликов): только ему ночью нужен подъём тона (nightMinK, nk, e2.0.37);
    // свой ночной или погодный ролик Veo уже в своём свете — его отличие от ДНЕВНОГО рисунка во всё окно, подъём рисовал рамку окна
    A.dayClip = slot === 'day' || slot === 'sunset' || fromDay || ((slot === 'rain' || slot === 'snow') && p === undefined);
    if ((slot === 'rain' || slot === 'snow') && p === undefined) p = m.day;     // погоды у героя нет — живёт как днём
    // e2.0.109 (задача 179, G16 «Ночь + Снег»: фотограф Никольского пропадал — 2726 точек против 7704 днём): погодный слот, записанный тем же
    // ДНЕВНЫМ роликом (media.snow = vid_e_photographer, как media.day), — тоже дневной ролик: ночью ему нужен тот же подъём тона, что fromDay
    if (!A.dayClip && (slot === 'rain' || slot === 'snow') && Array.isArray(p) && Array.isArray(m.day) && p.length && !E2.brk('actors-wxdayclip') &&
        p.every(function (v) { return m.day.some(function (d) { return d.name === v.name; }); })) A.dayClip = true;
    if (p === 'drawing' || !p) return [];
    p = p.map(function (v) { return A.vars[v.name]; }).filter(function (V) { return V && !V.bad; });
    if (slot === 'day' || slot === 'sunset' || fromDay) {                         // часы зрителя: утренний и дневной ролик (?vt=1 — 12:00)
      var hr = E2.Clock.hour(), inH = function (V) { var q = V.cfg.hours; return !q || (q[0] <= q[1] ? hr >= q[0] && hr < q[1] : hr >= q[0] || hr < q[1]); };
      var ok = p.filter(inH); if (ok.length) p = ok;
    }
    return p;
  },
  start: function (A, V, st, at) {   // at — момент выхода по часам движка (конец паузы), если его заметили позже (ролик догружался)
    if (A.cur === V) return;
    var now = at === undefined ? E2.Clock.now() : Math.min(at, E2.Clock.now());
    if (A.prev === V) { A.prev = null; A.pw = 0; }     // тот же ролик ещё гаснет после паузы-нуля — не держать его дважды
    // e2.0.92 (отзыв 09.12 «в дождь видео лезут друг на друга»): смена условия посреди ролика (дождь, ночь, тап) раньше СМЕШИВАЛА два ролика
    // героя — старый гас, новый проявлялся в том же окне за те же fadeS. Теперь старый сначала гаснет в рисунок, новый выходит после (gap):
    // в одном окне в один момент — один ролик. ?break=actors-overlap — смешивание, как было (красный случай G21 «накладываются»).
    var gap = 0;
    if (A.cur && A.cw > 0.01) { if (A.prev && A.prev !== A.cur) this.stopVid(A.prev); A.prev = A.cur; A.pw0 = A.cw; A.tp = now; if (!E2.brk('actors-overlap')) gap = this.C.fadeS * 1000; } else if (A.cur) this.stopVid(A.cur);
    else if (A.prev && A.pw > 0.002 && !E2.brk('actors-overlap')) gap = Math.max(0, this.C.fadeS * 1000 - (now - A.tp));     // прежний ещё гаснет после паузы-нуля
    var off = A.enterOff || 0; A.enterOff = 0;      // e2.0.93: вход в кадр — ролик с середины (enter), с этой секунды
    // e2.0.109 (задача 179, Никольский: кучер выходил на 5,6 с): середина ролика ещё не скачана — не ждать её, а играть с первого готового куска
    // (кадр 0 ролика = рисунок, герой просто начинает движение). Проверки по виртуальным часам — как было (там ролик ставится на свой миг).
    if (off > 0 && V.vid && !E2.Clock.virtual && !E2.brk('actors-midwait')) {
      var bf = V.vid.buffered, got = 0;
      try { for (var bi = 0; bi < bf.length; bi++) if (bf.start(bi) <= 0.05) got = Math.max(got, bf.end(bi)); } catch (e) { got = 0; }
      if (got < off + 0.5) off = got > 1.7 ? got - 1.2 : 0;
    }
    A.cur = V; A.cw = 0; A.tc = now + gap; V.t0 = now + gap - off * 1000; V.ended = false; V.endAt = 0; V.vT = -1; V.want = -1;
    if (off > 0) A.tc = now - this.C.fadeS * 1000;   // герой уже виден целиком — кадр сам проявляется сменой кадров
    A.phase = 'play'; A.lastV = V; A.plays = (A.plays || 0) + 1;
    if (V.vid && !E2.Clock.virtual) { try { V.vid.currentTime = off; } catch (e) {} }
    st.dirty = true;
  },
  stopVid: function (V) { if (V && V.vid && !V.vid.paused) { try { V.vid.pause(); } catch (e) {} } },
  // e2.0.92: когда маски и картинки всех вариантов кадра загрузились — (1) окна соседей не пересекаются, (2) глубина слоя под героями = глубине места.
  prepare: function (f, st) {
    var all = [], k = 0;
    st.actors.forEach(function (A) { Object.keys(A.vars).forEach(function (nm) { all.push([A, A.vars[nm]]); }); });
    if (!all.every(function (p) { var V = p[1]; return V.bad || ((!V.cfg.mask || V.mask) && (!V.cfg.image || V.img)); })) return false;
    var w = st.w, h = st.h, n = w * h;
    all.forEach(function (p) { p[1].uid = k++; });
    function each(V, fn) {      // точки варианта в куске: маска ролика и альфа картинки погоды
      if (V.mask) for (var y = 0; y < V.bh; y++) for (var x = 0; x < V.bw; x++) { var X = V.box[0] + x, Y = V.box[1] + y; if (X >= 0 && Y >= 0 && X < w && Y < h) fn(Y * w + X, V.mask, y * V.bw + x, 1); }
      if (V.img) for (y = 0; y < V.ih; y++) for (x = 0; x < V.iw; x++) { X = V.ibox[0] + x; Y = V.ibox[1] + y; if (X >= 0 && Y >= 0 && X < w && Y < h) fn(Y * w + X, V.img, (y * V.iw + x) * 4 + 3, 4); }
    }
    // (1) Одно окно — один ролик (отзыв 09.12 «в дождь видео лезут друг на друга»): где маски двух героев кадра пересекаются (лаваш под караваном,
    // голубь у кошки), точка остаётся только меньшему герою — у большего там рисунок (Veo перерисовал соседа «по-своему», два ролика в одной
    // точке давали двойной контур). ?break=actors-overlap — как было (красный случай G21 «накладываются»).
    if (st.actors.length > 1 && !E2.brk('actors-overlap')) {
      var own = st.actors.map(function (A) {
        var U = new Uint8Array(n), area = 0;
        Object.keys(A.vars).forEach(function (nm) { each(A.vars[nm], function (q, src, i) { if (src[i] > 5 && !U[q]) { U[q] = 1; area++; } }); });
        return { A: A, U: U, area: area };
      }).sort(function (a, b) { return a.area - b.area; });
      for (var i = 1; i < own.length; i++) {
        var big = own[i];
        Object.keys(big.A.vars).forEach(function (nm) {
          each(big.A.vars[nm], function (q, src, j) { for (var s = 0; s < i; s++) if (own[s].U[q]) { src[j] = 0; break; } });
        });
      }
    }
    // (2) глубина места под героем — в альфу земли (поле глубины слоя здания), только в масках героев с запасом 4 px (+ мягкий край 2 px наружу)
    var dp = st.dp;
    if (dp && !E2.brk('actors-depth')) {
      var M = new Float32Array(n), T = new Float32Array(n), R = 4, x, y, q;
      all.forEach(function (p) { each(p[1], function (qq, src, j) { if (src[j] > 5) M[qq] = 1; }); });
      for (y = 0; y < h; y++) for (x = 0; x < w; x++) { var m = 0; for (var dx = -R; dx <= R && !m; dx++) { var xx = x + dx; if (xx >= 0 && xx < w && M[y * w + xx]) m = 1; } T[y * w + x] = m; }
      for (y = 0; y < h; y++) for (x = 0; x < w; x++) { m = 0; for (var dy = -R; dy <= R && !m; dy++) { var yy = y + dy; if (yy >= 0 && yy < h && T[yy * w + x]) m = 1; } M[y * w + x] = m; }
      var S = M.slice(), B = 2;      // мягкий край: среднее 5×5 — внутри маски (запас 4 > 2) вес ровно 1
      for (y = 0; y < h; y++) for (x = 0; x < w; x++) { var sm = 0, c2 = 0; for (dy = -B; dy <= B; dy++) for (dx = -B; dx <= B; dx++) { xx = x + dx; yy = y + dy; if (xx >= 0 && yy >= 0 && xx < w && yy < h) { sm += M[yy * w + xx]; c2++; } } S[y * w + x] = sm / c2; }
      var out = dp.g4.slice(), ch = 0;
      for (q = 0; q < n; q++) {
        var wq = S[q] * (1 - st.base[q * 4 + 3] / 255);       // где в рисунке здание (альфа слоя) — глубина здания как была
        if (wq <= 0) continue;
        var bd = dp.g4[q * 4 + 3], nd = Math.round(bd + (dp.gd[q] - bd) * wq);
        if (nd !== bd) { out[q * 4 + 3] = nd; ch++; }
      }
      if (f.bg) {
        var gl = E2.GL.gl();
        gl.activeTexture(gl.TEXTURE0); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
        gl.bindTexture(gl.TEXTURE_2D, f.bg); gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, out);
      }
      st.depthFix = ch;
    }
    st.dp = null;
    return true;
  },
  // Доля окна FIRST_S для первого выхода героя (e2.0.36, G21 на Никольском: свеча и кошка кадра c вышли в одну полсекунды — у каждого была
  // своя случайная задержка, но две случайные точки на 4,4 с сходятся часто). Теперь окно делится на столько долей, сколько героев у кадра;
  // порядок долей — случайный (детерминированный hash), место в доле — случайное в её середине (25…75 %): соседние выходы — не ближе
  // половины доли (3 героя — ≥ 0,73 с, 4 — ≥ 0,55 с). ?break=life-sync — «у всех одна задержка» (красный случай G21 «синхронно»).
  firstK: function (st, A) {
    if (E2.brk('life-sync')) return 0.5;
    var n = st.actors.length, key = function (q) { return E2.hash(st.idx * 131 + q.k, 7919); }, me = key(A), slot = 0;
    st.actors.forEach(function (B) { var kb = key(B); if (B !== A && (kb < me || (kb === me && B.k < A.k))) slot++; });
    return (slot + 0.25 + 0.5 * E2.hash(st.idx * 131 + A.k, 7907)) / n;
  },
  // e2.0.93: с какой секунды ролика герой стоит при входе в кадр — с середины движения (12…62 % до конца движения variant.end), у каждого героя
  // кадра своя доля (firstK — те же доли, что были у первого выхода): герои не синхронны. Остаток ролика ≥ 1,2 с. ?break=life-sync — все
  // кончают первый ролик в одну секунду (красный случай G21 «синхронно»).
  enterOff: function (st, A, V) {
    var E = V && V.cfg.end > 0 ? V.cfg.end : (V && V.vid && V.vid.duration > 0 ? V.vid.duration : 0);
    if (!(E > 1.5)) return 0;
    if (E2.brk('life-sync')) return Math.max(0, E - 2.5);
    return Math.min(E - 1.2, E * (0.12 + 0.5 * this.firstK(st, A)));
  },
  pick: function (A, pool, st, avoid) {   // следующий ролик слота: случайный по часам движка, по возможности другой
    if (E2.brk('life-repeat')) avoid = null;      // красный случай G21: тот же вариант подряд
    var c = pool.length > 1 && avoid ? pool.filter(function (V) { return V !== avoid; }) : pool;
    A.n++;
    return c[Math.floor(E2.hash(st.idx * 131 + A.k, A.n) * c.length) % c.length];
  },
  tap: function (x, y) {
    var f = E2.Frames.get(E2.Stage.frame()), st = f && f.actors;
    if (!st || E2.Stage.fading()) return false;
    var d = f.kd ? f.kd[1] : 0.5, hit = false;
    st.actors.forEach(function (A) {
      var c = A.cfg, h = c.hit;
      if (!h || !c.media.tap || hit) return;
      var p0 = E2.Stage.project(h[0], h[1], d), p1 = E2.Stage.project(h[2], h[3], d);
      if (x >= p0[0] && x <= p1[0] && y >= p0[1] && y <= p1[1]) { A.want = A.vars[c.media.tap.name]; hit = true; }
    });
    return hit;
  },
  // ---------- шаг: выбрать, сдвинуть ролики, смешать кусок ----------
  step: function (S) {
    var self = this, now = S.t;
    if (this.lastGc === undefined || now - this.lastGc > 500) {
      this.lastGc = now;
      this.all.forEach(function (V) { if (now - V.seen > 400) self.stopVid(V); });
    }
    [S.fa, S.fb].forEach(function (f) { if (f && f.actors) E2.safe('actors.frame', function () { self.frameStep(f, S); }); });
  },
  frameStep: function (f, S) {
    var st = f.actors, self = this, now = S.t, C = this.C;
    if (E2.brk('actors-late') && now < 4000) return;     // красный случай G25: герои стоят первые 4 с
    if (!st.ready && (st.ready = this.prepare(f, st))) st.dirty = true;
    // e2.0.93 (отзыв Нарека 09.12 «при входе на кадр пара сначала стоит, через пару секунд говорит и снова замирает»): кадр вне экрана не шагает,
    // и при возврате расписание шло со старых часов — ролик «давно кончился», и герой вставал в паузу. Теперь каждый вход в кадр (шага не было
    // > 1,5 с) — заново: герой сразу в движении, ролик с середины (enterOff). ?break=life-enter — как было.
    if (st.stepAt !== undefined && now - st.stepAt > 1500 && !E2.brk('life-enter')) {
      st.actors.forEach(function (A) { self.stopVid(A.cur); self.stopVid(A.prev); A.cur = null; A.prev = null; A.cw = 0; A.pw = 0; A.slot = null; A.phase = 'rest'; });
      st.dirty = true;
    }
    st.stepAt = now;
    var off = E2.off('actors'), tod = E2.fxGet('tod');
    if (off !== st.off) { st.off = off; st.dirty = true; }
    var slot = this.slotNow(f), mute = st.showMute || 0;
    st.pending = 0;
    var loopMode = this.loopMode();
    var LM = function (A) { return loopMode || (A.cfg.loop && !E2.brk('life-waterrest')); };     // e2.0.93: вода и пламя (loop) — без пауз и без входа с середины
    function rest(A, ms, at) {                     // возврат в рисунок: ролик мягко гаснет (его последний кадр = рисунок), пауза до restTo
      at = at === undefined ? now : at;            // от момента конца ролика по часам движка, а не от шага, где конец заметили (G6:
      if (A.cur) { if (A.prev && A.prev !== A.cur) self.stopVid(A.prev); A.prev = A.cur; A.pw0 = A.cw; A.tp = at; A.cur = null; A.cw = 0; }   // ролик мог догрузиться позже)
      A.phase = 'rest'; A.restTo = at + ms; A.rests = (A.rests || 0) + 1;
    }
    function span(q, k) { return (q[0] + (q[1] - q[0]) * k) * 1000; }
    st.actors.forEach(function (A) {
      if (slot !== A.slot) {                       // условие сменилось — новый ролик слота (старый мягко гаснет)
        var first = A.slot === null;
        A.slot = slot; A.pool = self.poolOf(A, slot);
        if (!A.pool.length) rest(A, 0);
        else if (first && !LM(A) && E2.brk('life-enter')) rest(A, span(self.FIRST_S, self.firstK(st, A)));   // до e2.0.93: первый выход — после своей задержки (красный случай G21 «при входе стоит»)
        else if (first && !LM(A)) { var V0 = self.pick(A, A.pool, st, null); A.enterOff = self.enterOff(st, A, V0); self.start(A, V0, st); }
        else self.start(A, self.pick(A, A.pool, st, null), st);
      }
      if (A.want) { var wv = A.want; A.want = null; if (!wv.bad) { self.start(A, wv, st); A.tapOn = true; } }
      var V = A.cur;
      if (LM(A)) {
        if (V && V.ended && (A.pool.length > 1 || A.tapOn)) {
          A.tapOn = false;
          // стык двух петель: последний кадр старой = рисунок = первый кадр новой — смена сразу, без затухания (иначе герой полсекунды
          // «полупрозрачный»: вес нового ролика 0,2 — G10 «пропала»)
          if (A.pool.length) { var at0 = Math.min(now, V.endAt || now); self.start(A, self.pick(A, A.pool, st, V), st, at0); A.tc = at0 - C.fadeS * 1000; A.cur.t0 = at0; if (A.prev === V) { self.stopVid(V); A.prev = null; A.pw = 0; } }
        }
      } else {
        // конец → пауза → выход — за один проход (G6: перерисовка того же момента состояние не меняет; конец, замеченный поздно,
        // кладётся на свой момент по часам движка: endAt, restTo)
        for (var it = 0; it < 6; it++) {
          V = A.cur;
          if (V && V.ended) {                      // ролик кончился → в рисунок, пауза случайной длины
            A.tapOn = false;
            rest(A, span(slot === 'night' && !E2.brk('life-nightrest') ? self.REST_NIGHT_S : self.REST_S, E2.hash(st.idx * 131 + A.k + 17, A.n + 1)), Math.min(now, V.endAt || now));
            continue;
          }
          if (!V && A.phase === 'rest' && A.pool.length && now >= A.restTo) self.start(A, self.pick(A, A.pool, st, A.lastV), st, A.restTo);
          break;
        }
        V = A.cur;
      }
      var k = self.reduced ? 0 : 1;
      if (E2.brk('actors-sunset') && tod) k *= 1 - tod.state.sun;
      k *= 1 - mute * (A.cfg.underShow === false ? 0 : 1);
      // веса — от часов движка (сколько прошло с начала смены), а не накоплением шагов: перерисовка того же момента их не меняет (G6)
      var cw0 = A.cw, pw0 = A.pw || 0, fd = C.fadeS * 1000;
      A.cw = A.cur ? Math.min(k, E2.clamp((now - A.tc) / fd, 0, 1)) : 0;
      if (A.prev) { A.pw = A.pw0 * (1 - E2.clamp((now - A.tp) / fd, 0, 1)) * (k > 0 ? 1 : 0); if (A.pw <= 0.002) { self.stopVid(A.prev); A.prev = null; A.pw = 0; } }
      if (Math.abs(A.cw - cw0) > 0.004 || Math.abs((A.pw || 0) - pw0) > 0.004) st.dirty = true;
      [A.cur, A.prev].forEach(function (Q) { if (Q && Q.cfg.video) self.advance(Q, A, st, now, Q === A.cur ? A.cw : A.pw, slot); });
    });
    var busy = st.actors.some(function (A) { return (A.cur && A.cur.cfg.video && A.cw > 0.005) || A.prev; });
    if (!st.dirty) return;
    if (!E2.Clock.virtual && busy && now - st.last < C.updateMs) return;     // кусок обновляется ~25 раз в секунду, не каждый кадр
    st.last = now; st.dirty = false;
    this.compose(f, st, tod);
  },
  advance: function (V, A, st, now, w, slot) {   // ролик идёт по часам движка; в проверках — ставится на нужный момент
    var vd = this.video(V);
    V.seen = now;
    if (!vd) return;
    if (w <= 0.002 && V !== A.cur) { this.stopVid(V); return; }
    var dur = vd.duration, loop = (this.loopMode() || (A.cfg.loop && !E2.brk('life-waterrest'))) && A.pool.length <= 1 && !A.tapOn;   // e2.0.93: loop — вода, пламя: петля без пауз   // живой слой: ролик идёт один раз (петля — только ?life=loop)
    var frozen = E2.brk('actors-wxfreeze') && (slot === 'rain' || slot === 'snow');
    // конец живого: движение героя кончилось раньше файла (тихий хвост — герой уже в позе рисунка) — ролик «кончился» там (e2.0.45)
    var endS = !loop && V.cfg.end > 0 && !E2.brk('life-tail') && dur > 0 ? Math.min(dur, V.cfg.end + 0.05) : dur;
    if (E2.Clock.virtual) {
      if (!(vd.readyState >= 1) || !(dur > 0)) { st.pending++; return; }
      var tt = frozen ? 0 : Math.max(0, (now - V.t0) / 1000);     // e2.0.92: до выхода (gap) ролик стоит на кадре 0
      if (!loop && tt >= endS - 0.05) {
        // конец замечен только сейчас (ролик догрузился) — состояние героя сменится на следующей перерисовке: проверки ждут (pending)
        if (!V.ended) { V.endAt = V.t0 + (endS - 0.05) * 1000; if (V === A.cur) { st.pending++; st.dirty = true; } }
        V.ended = true; tt = endS - 0.05;
      }
      if (loop) tt = tt % Math.max(0.1, dur - 0.05);
      tt = Math.round(tt * 30) / 30;
      // новая перемотка — только когда прежняя закончилась: длинный advance() идёт без событий браузера, и перематывать на каждом шаге
      // бессмысленно (дорого и всё равно встанет на последнюю цель). Снимок ждёт pending = 0 — тогда кадр ролика ровно на своей секунде.
      if (tt !== V.want && !vd.seeking) { V.want = tt; V.seekDone = false; try { vd.currentTime = tt; } catch (e) {} }
      if (vd.seeking || !V.seekDone || V.want !== tt || vd.readyState < 2) { st.pending++; return; }
      if (V.vT !== tt) this.grab(V, st, tt);
      return;
    }
    vd.loop = loop;
    if (frozen) { this.stopVid(V); return; }
    if (now < V.t0) { this.stopVid(V); if (vd.currentTime > 0.01 && !vd.seeking) { try { vd.currentTime = 0; } catch (e) {} } return; }     // e2.0.92: ждёт, пока прежний ролик погаснет
    // e2.0.105: iPhone в «Экономии энергии» (и любой браузер без автозапуска) отказывает play() даже беззвучному ролику — тогда ролик идёт
    // перемоткой по часам движка (кадр за кадром, ~15 раз в секунду): герой движется и без play(); первое касание страницы пробует play() снова.
    // ?break=actors-noplay — отказ play() нарочно (проверка запасного хода G25)
    if (V.noplay || E2.brk('actors-noplay')) { this.scrub(V, A, st, now, vd, dur, endS, loop); return; }
    if (vd.paused && !V.ended) {
      var pr = vd.play(), self = this;
      if (pr && pr.catch) pr.catch(function (er) { if (er && er.name === 'NotAllowedError') { V.noplay = true; self.noplay = (self.noplay || 0) + 1; self.wakeOnTouch(); } });
    }
    if (!loop && now - V.t0 > 500 && (vd.ended || (dur > 0 && vd.currentTime >= endS - 0.06))) { V.ended = true; V.endAt = now; }   // 0,5 с — перемотка на 0 после повтора ещё идёт
    if (vd.readyState >= 2 && !vd.seeking && vd.currentTime !== V.vT) this.grab(V, st, vd.currentTime);
  },
  scrub: function (V, A, st, now, vd, dur, endS, loop) {
    if (!(vd.readyState >= 1) || !(dur > 0)) { try { if (vd.preload !== 'auto') vd.preload = 'auto'; if (vd.networkState === 0) vd.load(); } catch (e) {} return; }
    var tt = Math.max(0, (now - V.t0) / 1000);
    if (!loop && tt >= endS - 0.05) { if (!V.ended) { V.ended = true; V.endAt = V.t0 + (endS - 0.05) * 1000; } tt = endS - 0.05; }
    if (loop) tt = tt % Math.max(0.1, dur - 0.05);
    tt = Math.round(tt * 15) / 15;
    if (tt !== V.want && !vd.seeking) { V.want = tt; try { vd.currentTime = tt; } catch (e) {} }
    if (vd.readyState >= 2 && !vd.seeking && vd.currentTime !== V.vT) this.grab(V, st, vd.currentTime);
  },
  wakeOnTouch: function () {   // касание страницы — разрешение браузера на play(): ролики снова идут сами, перемотка больше не нужна
    if (this.woke) return;
    this.woke = true;
    var all = this.all;
    function go() {
      all.forEach(function (V) { if (V.noplay && V.vid) { var p = V.vid.play(); if (p && p.then) p.then(function () { V.noplay = false; V.vid.pause(); }, function () {}); } });
    }
    ['touchend', 'pointerup', 'click'].forEach(function (ev) { document.addEventListener(ev, go, { passive: true, capture: true }); });
  },
  moving: function (f) {   // e2.0.105, гейт G25: герои кадра — вес ролика, секунда ролика, перемотка вместо play()
    var st = f && f.actors;
    if (!st) return [];
    return st.actors.map(function (A) { var V = A.cur; return { id: A.cfg.id, loop: !!A.cfg.loop, w: +(A.cw || 0).toFixed(3), vT: V && V.vid ? V.vT : null, phase: A.phase || null, noplay: !!(V && V.noplay), video: !!(V && V.cfg.video) }; });
  },
  grab: function (V, st, t) {
    try { V.cx.drawImage(V.vid, 0, 0, V.bw, V.bh); V.vdata = V.cx.getImageData(0, 0, V.bw, V.bh).data; V.vT = t; st.dirty = true; }
    catch (e) { E2.err('actors кадр ролика', e); V.bad = true; }
  },
  compose: function (f, st, tod) {   // кусок слоя здания (+ тон в закатный и ночной рисунок, когда они видны)
    var w = st.w, o = st.out, c;
    o.set(st.base);
    var layers = [];
    // e2.0.92: героев нет, пока не загрузились маски всех вариантов кадра (prepare: окна соседей и глубина места) — первый выход и так через 0,6–5 с
    if (!st.off && st.ready) st.actors.forEach(function (A) {     // ?off=actors — рисунок как есть (замеры сравнивают один момент с героями и без: веса не трогаем)
      if (A.prev && A.pw > 0.002) layers.push([A.prev, A.pw, A.fromDay, A.dayClip]);
      if (A.cur && A.cw > 0.002) layers.push([A.cur, A.cw, A.fromDay, A.dayClip]);
    });
    var vers = [];
    if (tod) { if (st.versions.sunset && tod.state.sun * (1 - tod.state.night) > 0.002 && f.sb) vers.push(st.versions.sunset); if (st.versions.night && tod.state.night > 0.002 && f.nb) vers.push(st.versions.night); }
    if (E2.brk('actors-version')) vers = [];     // красный случай G16 (баг e1.62, будка Погоса 16.11): герой не пишется в закатный и ночной рисунок
    vers.forEach(function (Q) { Q.out.set(Q.base); });
    var D = st.dfull, relight = !E2.brk('actors-nightclip'), ratio = E2.brk('actors-ratio'), RL = this.RELIGHT, rk = 1 / (RL[1] - RL[0]);
    // Тон в закатный и ночной рисунок (e2.0.20, отзыв Нарека 19.11 «собака ночью: чёрная тень у головы, местами прозрачная»). Было только
    // «версия + (ролик − день) × (версия / день)»: оно переносит лишь ОТЛИЧИЕ, а ночной рисунок держит собаку в позе рисунка. Голова поднялась
    // над стеной → отличие «голова − стена» почти 0 → ночью голова = стена («прозрачная»); где лежала голова рисунка → «стена − собака» < 0 →
    // тёмный след («чёрная тень»). Теперь, где ролик заметно отличается от дневного рисунка (герой пришёл или ушёл), берётся сам пиксель ролика
    // в тоне версии: ролик × (версия / день, размыто) — герой непрозрачен по силуэту, а ушедший — открывает стену в ночном свете; где ролик = рисунку,
    // остаётся прежняя формула (ошибка 0 — ровно рисунок версии). Доля — плавно по отличию RELIGHT. ?break=actors-nightclip — старая формула (красный случай G16).
    var stamp = st.stamp, ovl = 0;
    stamp.fill(-1);
    function lay(src, bx, bw, alpha, k, lin, boost, uid) {     // uid — вариант героя: точка, куда за один шаг пишут два разных варианта, — наложение (G21, e2.0.92)   // lin — тон местной связью (герой ночью на дневном ролике, e2.0.26); boost — подъём тона ночью (дневной ролик, e2.0.37)   // один слой героя: src — RGBA своего прямоугольника, alpha(p) — непрозрачность точки 0..1
      var ya = Math.max(0, bx[1]), yb = Math.min(st.h, bx[3]), xa = Math.max(0, bx[0]), xb = Math.min(w, bx[2]), rw = xb - xa, dm = null;
      if (vers.length && relight && rw > 0 && yb > ya) {
        // отличие «ролик − дневной рисунок» — наибольшее в окрестности 3×3: версия может стоять на 1 px в стороне от дня (G9 допускает 1 px),
        // и штрих ночного рисунка рядом со штрихом дня иначе проступал бы сквозь героя
        var rh = yb - ya, d0 = new Uint8Array(rw * rh), d1 = new Uint8Array(rw * rh), yy, xx, ii;
        for (yy = 0; yy < rh; yy++) for (xx = 0; xx < rw; xx++) {
          var pp = (yy + ya - bx[1]) * bw + (xx + xa - bx[0]), ss = pp * 4, qq = ((yy + ya) * w + xx + xa) * 3;
          d0[yy * rw + xx] = Math.max(Math.abs(src[ss] - D[qq]), Math.abs(src[ss + 1] - D[qq + 1]), Math.abs(src[ss + 2] - D[qq + 2]));
        }
        for (yy = 0; yy < rh; yy++) for (xx = 0; xx < rw; xx++) { ii = yy * rw + xx; d1[ii] = Math.max(d0[ii], xx > 0 ? d0[ii - 1] : 0, xx < rw - 1 ? d0[ii + 1] : 0); }
        for (yy = 0; yy < rh; yy++) for (xx = 0; xx < rw; xx++) { ii = yy * rw + xx; d0[ii] = Math.max(d1[ii], yy > 0 ? d1[ii - rw] : 0, yy < rh - 1 ? d1[ii + rw] : 0); }
        dm = d0;
      }
      for (var y = ya; y < yb; y++) for (var x = xa; x < xb; x++) {
        var p = (y - bx[1]) * bw + (x - bx[0]), a = alpha(p) * k;
        if (a <= 0.002) continue;
        var q = y * w + x, s4 = p * 4, b1 = 1 - a;
        if (a > 0.05) { if (stamp[q] >= 0 && stamp[q] !== uid) ovl++; stamp[q] = uid; }
        o[q * 4] = src[s4] * a + o[q * 4] * b1; o[q * 4 + 1] = src[s4 + 1] * a + o[q * 4 + 1] * b1; o[q * 4 + 2] = src[s4 + 2] * a + o[q * 4 + 2] * b1;
        o[q * 4 + 3] = 255 * a + o[q * 4 + 3] * b1;       // слой здания: цвет умножен на альфу, герой непрозрачен
        if (!vers.length) continue;
        var kd = 0;
        if (dm) { kd = E2.clamp((dm[(y - ya) * rw + (x - xa)] - RL[0]) * rk, 0, 1); kd = kd * kd * (3 - 2 * kd); }
        for (var vi = 0; vi < vers.length; vi++) {
          // ?break=actors-ratio — формула e2.0.25 ЦЕЛИКОМ: без подъёма nightMinK и возмещения night.dim (их в e2.0.25 не было). e2.0.39: с подъёмом
          // наклон ≥ 0,9 ставился в обеих формулах, и поломка ничего не ломала — G19 «тон» на Никольском не краснел (лист report/pogos-regress)
          var Q = vers[vi], ch = Q.ch, R = Q.R, B = Q.base, O = Q.out, nk = boost && Q.K && !ratio ? Q.K[q] : 1, mq = boost && !ratio ? Q.mk : 0;
          for (c = 0; c < 3; c++) {
            // ?break=actors-ratio — e2.0.25 (ролик × размытое отношение: «мёртвый» серый цвет героя ночью, красный случай G19 «тон»)
            // ?break=actors-ratio — везде e2.0.25 (ролик × размытое отношение: «мёртвый» серый цвет пары ночью, красный случай G19 «тон»)
            var qc = q * 3 + c, L = lin && !ratio, rq = L ? Q.Ga[qc] : R[qc], bq = B[q * ch + c], dd = src[s4 + c] - D[qc];
            // e2.0.37, ночью (nk — мимо второго затемнения шейдера, mk — nightMinK: контраст героя не слабее mk × дневного):
            // ОТЛИЧИЕ (ролик почти = рисунку) — ночной рисунок + отличие × наклон, наклон ≥ mk, всё × nk;
            // ПИКСЕЛЬ РОЛИКА (kd: герой ушёл с места или пришёл) — его ночной тон P усиливается вокруг МЕСТНОГО СРЕДНЕГО ночного рисунка mN,
            // а не вокруг рисунка в точке: под героем в рисунке другой предмет (нарисованный хвост кошки), и усиленное «ступень − хвост»
            // рисовало светлый контур хвоста там, где его уже нет (лист report/nk-heroes, 02.12).
            if (mq > 0 && Math.abs(rq) < mq) rq = mq;
            var tg = bq + dd * rq * nk;
            if (kd > 0) {
              var sl = L ? Q.Ga2[qc] : R[qc], P = L ? src[s4 + c] * sl + Q.Gb[qc] : src[s4 + c] * sl;
              if (Q.mN && boost) { var gk = nk * (mq > 0 && sl < mq ? mq / Math.max(sl, 0.05) : 1); P = Q.mN[qc] + (P - Q.mN[qc]) * gk; }
              tg += (P - tg) * kd;
            }
            O[q * ch + c] = Math.max(0, Math.min(255, tg * a + O[q * ch + c] * b1));
          }
        }
      }
    }
    layers.forEach(function (L) {   // картинка героя (погода, поза), поверх неё — ролик по маске
      var V = L[0], k = L[1], img = V.img, vd = V.vdata, m = V.mask;
      if (img) lay(img, V.ibox, V.iw, function (p) { return img[p * 4 + 3] / 255; }, k, L[2], L[3], V.uid);
      if (V.cfg.video && vd && m) lay(vd, V.box, V.bw, function (p) { return m[p] / 255; }, k, L[2], L[3], V.uid);
    });
    st.overlap = ovl; if (ovl > st.overlapMax) st.overlapMax = ovl;
    var gl = E2.GL.gl();
    gl.activeTexture(gl.TEXTURE0);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    var byShow = !!(f.show && f.show.vis > 0 && f.show.overlap);
    if (byShow) { f.show.dirty = true; if (Object.keys(f.show.versions || {}).length) return; }     // идёт шоу поверх героев: кусок слоя (и с e2.0.20 его закат/ночь) пишет шоу
    else { gl.bindTexture(gl.TEXTURE_2D, f.bld); gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, w, st.h, gl.RGBA, gl.UNSIGNED_BYTE, o); }
    // версии: пишем, пока видны, и один раз — «чистый» кусок, когда погасли (иначе там остался бы последний кадр ролика)
    ['sunset', 'night'].forEach(function (kd) {
      var Q = st.versions[kd]; if (!Q) return;
      var tex = kd === 'night' ? f.nb : f.sb, on = vers.indexOf(Q) >= 0;
      if (!tex || (!on && !Q.dirtyTex)) return;
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, w, st.h, Q.ch === 4 ? gl.RGBA : gl.RGB, gl.UNSIGNED_BYTE, on ? Q.out : Q.base);
      Q.dirtyTex = on;
    });
  },
  pendingNow: function () { var p = 0; [E2.Stage.frame()].forEach(function (i) { var f = E2.Frames.get(i); if (f && f.actors) p += f.actors.pending || 0; }); return p; },
  debug: function (f) {
    var st = f && f.actors;
    if (!st) return { actors: [], pending: 0 };
    return {
      pending: st.pending || 0, slot: this.slotNow(f), mute: st.showMute || 0,
      box: [st.x0, st.y0, st.w, st.h],
      ready: !!st.ready, overlap: st.overlap || 0, overlapMax: st.overlapMax || 0, depthFix: st.depthFix,     // e2.0.92: точек с двумя роликами (G21), точек с глубиной места (G23)
      actors: st.actors.map(function (A) {
        var c = A.cfg;
        function bb(V, mb) {    // где герой на самом деле (маска ролика, иначе альфа картинки) — доли кадра
          var L = V.mask ? [V.mask, V.box, V.bw, V.bh, 1, 0] : (V.img ? [V.img, V.ibox, V.iw, V.ih, 4, 3] : null);
          if (!L) return mb;
          for (var y = 0; y < L[3]; y++) for (var x = 0; x < L[2]; x++) {
            if (L[0][(y * L[2] + x) * L[4] + L[5]] < 128) continue;
            var u = (st.x0 + L[1][0] + x) / st.W, v = (st.y0 + L[1][1] + y) / st.H;
            if (!mb) mb = [u, v, u, v]; else { mb[0] = Math.min(mb[0], u); mb[1] = Math.min(mb[1], v); mb[2] = Math.max(mb[2], u); mb[3] = Math.max(mb[3], v); }
          }
          return mb;
        }
        var day = c.media.day ? A.vars[c.media.day[0].name] : null, fig = A.cur ? bb(A.cur, null) : (day ? bb(day, null) : null);
        var pts = [], PV = A.cur || day;      // точки героя (сетка 6 px по маске) — доли кадра: «сколько героя в экране» (G7)
        if (PV && (PV.mask || PV.img)) {
          var L2 = PV.mask ? [PV.mask, PV.box, PV.bw, PV.bh, 1, 0] : [PV.img, PV.ibox, PV.iw, PV.ih, 4, 3];
          for (var yy = 0; yy < L2[3]; yy += 6) for (var xx = 0; xx < L2[2]; xx += 6) if (L2[0][(yy * L2[2] + xx) * L2[4] + L2[5]] >= 128) pts.push([+((st.x0 + L2[1][0] + xx) / st.W).toFixed(4), +((st.y0 + L2[1][1] + yy) / st.H).toFixed(4)]);
        }
        return { id: c.id, emotion: c.emotion, loop: !!c.loop, rect: c.rect, hit: c.hit || null, figure: fig, pts: pts, slot: A.slot,
          cur: A.cur ? A.cur.cfg.name : null, kind: A.cur ? (A.cur.cfg.video ? 'clip' : 'image') : (A.slot === 'night' && c.media.day && (c.media.night === undefined || c.media.night === 'drawing') && E2.brk('actors-nightdrawing') ? 'drawing' : 'none'),
          w: +(A.cw || 0).toFixed(3), vT: A.cur ? A.cur.vT : null, tap: !!A.tapOn, pool: A.pool.map(function (V) { return V.cfg.name; }),
          phase: A.phase || null, restTo: A.restTo === undefined ? null : A.restTo, plays: A.plays || 0, rests: A.rests || 0, last: A.lastV ? A.lastV.cfg.name : null };
      })
    };
  }
});
