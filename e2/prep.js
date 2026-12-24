/* ============================================================================
   ТЯЖЁЛАЯ ПОДГОТОВКА КАДРОВ — работает в Web Worker (главный поток не занят, приветствие и анимации идут плавно).
   Если Worker/OffscreenCanvas нет — тот же код выполняется в главном потоке (см. depth.html).

   Что делает: декодирует картинки (fetch + createImageBitmap), готовит карту глубины, вырезку здания, маски окон,
   окружение (небо, деревья, окна), «землю» (кадр с подложкой на месте здания) и тексуры закатa/ночи. Возвращает
   типизированные массивы (transfer), готовые для texImage2D.
   Функции ниже — тот же код, что раньше жил в depth.html (логика не менялась).
   ============================================================================ */
(function (root) {
  'use strict';
  var IN_WORKER = typeof importScripts === 'function';
  var CONFIG = {};
  var STATE = {};   // по номеру кадра: то, что нужно для закатa/ночи (маска здания, дневные пиксели, подложка, окна)

  function clamp(v, a, b) { return v < a ? a : (v > b ? b : v); }
  function mkCanvas() { return IN_WORKER ? new OffscreenCanvas(1, 1) : document.createElement('canvas'); }
  function nw(img) { return img.naturalWidth || img.width; }
  function nh(img) { return img.naturalHeight || img.height; }

  // загрузка картинки: в воркере fetch + createImageBitmap (декодирование вне главного потока); в главном — Image.decode
  function load(url, tries) {
    tries = tries == null ? 2 : tries;
    var p;
    if (typeof url !== 'string' && url && typeof Blob !== 'undefined' && url instanceof Blob) {     // e2.0.110: файл уже скачан страницей (общий кэш E2_PRE)
      if (IN_WORKER) return createImageBitmap(url, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
      var bu = URL.createObjectURL(url);
      return load(bu, tries);
    }
    if (IN_WORKER) {
      p = fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + url); return r.blob(); })
        .then(function (b) { return createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); });
    } else {
      p = new Promise(function (res, rej) {
        var img = new Image();
        img.onload = function () { (img.decode ? img.decode().catch(function () {}) : Promise.resolve()).then(function () { res(img); }); };
        img.onerror = function () { rej(new Error('не загрузилось: ' + url)); };
        img.src = url;
      });
    }
    return p.catch(function (err) {
      if (tries <= 0) throw err;
      return new Promise(function (r) { setTimeout(r, 400); }).then(function () { return load(url, tries - 1); });
    });
  }

  // Не больше MAX_TEX_SIZE по длинной стороне — иначе iPhone выгружает
  // большие кадры из памяти. Возвращает {src, w, h}: src — img или canvas.
  function fitToCap(img) {
    var w = nw(img), h = nh(img), m = Math.max(w, h), cap = CONFIG.MAX_TEX_SIZE;
    if (m <= cap) return { src: img, w: w, h: h };
    var s = cap / m, c = mkCanvas();
    c.width = Math.max(1, Math.round(w * s));
    c.height = Math.max(1, Math.round(h * s));
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return { src: c, w: c.width, h: c.height };
  }

  // Скользящий бокс-блюр по одной оси с зажатием краёв.
  function blurPass(src, dst, w, h, r, horiz) {
    var n = horiz ? w : h, lines = horiz ? h : w;
    var stride = horiz ? 1 : w, lineStride = horiz ? w : 1, div = 2 * r + 1;
    for (var l = 0; l < lines; l++) {
      var base = l * lineStride, sum = 0, k, i;
      for (k = -r; k <= r; k++) sum += src[base + Math.min(n - 1, Math.max(0, k)) * stride];
      for (i = 0; i < n; i++) {
        dst[base + i * stride] = (sum / div + 0.5) | 0;
        sum += src[base + Math.min(n - 1, i + r + 1) * stride] - src[base + Math.max(0, i - r) * stride];
      }
    }
  }
  function boxBlur(a, w, h, r) { // блюр на месте (две оси)
    var tmp = new Uint8Array(a.length);
    blurPass(a, tmp, w, h, r, true);
    blurPass(tmp, a, w, h, r, false);
  }

  // Тот же бокс-блюр, но для Float32Array (для нормированного сглаживания глубины здания).
  function blurPassF(src, dst, w, h, r, horiz) {
    var n = horiz ? w : h, lines = horiz ? h : w;
    var stride = horiz ? 1 : w, lineStride = horiz ? w : 1, div = 2 * r + 1;
    for (var l = 0; l < lines; l++) {
      var base = l * lineStride, sum = 0, k, i;
      for (k = -r; k <= r; k++) sum += src[base + Math.min(n - 1, Math.max(0, k)) * stride];
      for (i = 0; i < n; i++) {
        dst[base + i * stride] = sum / div;
        sum += src[base + Math.min(n - 1, i + r + 1) * stride] - src[base + Math.max(0, i - r) * stride];
      }
    }
  }
  function boxBlurF(a, w, h, r) { var tmp = new Float32Array(a.length); blurPassF(a, tmp, w, h, r, true); blurPassF(tmp, a, w, h, r, false); }

  // Глубина здания ПО ТОЧКАМ (настройка BUILDING_DEPTH_PIXEL; по умолчанию выключена — здание едет жёстко на средней глубине).
  // Зачем: у здания, которое уходит к зрителю (лестница постамента), низ стоит на земле ближе средней глубины; при жёстком сдвиге
  // нижняя кромка едет иначе, чем пол под ней, и на стыке «плывёт». Здесь у каждой точки здания — своя глубина из карты глубины:
  // внутри вырезки (отступив от края, чтобы не захватить небо/землю за силуэтом) — сглаженная карта, к краю и наружу — продолжение
  // ближайших значений (наружу нужно для обратного поиска в шейдере у края силуэта). Нижняя кромка тогда совпадает с глубиной
  // пола в точке контакта: карта глубины на стыке непрерывна. Возвращает Uint8Array w*h (0 далеко … 255 близко).
  function buildingDepthField(keep, alphaPx, dm, w, h) {
    var n = w * h, i, x, y;
    var R = Math.max(2, Math.round(w / 96)), E = Math.max(2, Math.round(w / 128));
    var core = new Uint8Array(n);
    for (i = 0; i < n; i++) core[i] = keep[i] && alphaPx[i * 4 + 3] > 200 ? 255 : 0;
    boxBlur(core, w, h, E);                                          // ≈ сужение маски на E px: глубина у силуэта смешана с фоном
    var D = new Float32Array(n), M = new Float32Array(n), cnt = 0;
    for (y = 0; y < h; y++) {
      var dy = clamp(((y + 0.5) / h * dm.h) | 0, 0, dm.h - 1) * dm.w;
      for (x = 0; x < w; x++) {
        i = y * w + x;
        if (core[i] >= 250) { M[i] = 1; D[i] = dm.d[dy + clamp(((x + 0.5) / w * dm.w) | 0, 0, dm.w - 1)]; cnt++; }
      }
    }
    var out = new Uint8Array(n), done = new Uint8Array(n);
    if (!cnt) return null;
    for (var r = R, pass = 0; pass < 12; r *= 2, pass++) {               // нормированное сглаживание; каждый следующий радиус заполняет то, что не дотянулось
      var DM = new Float32Array(n), MM = M.slice(), left = 0;
      for (i = 0; i < n; i++) DM[i] = D[i] * M[i];
      boxBlurF(DM, w, h, r); boxBlurF(MM, w, h, r);
      for (i = 0; i < n; i++) {
        if (done[i]) continue;
        if (MM[i] > 0.02 || (pass === 0 && M[i])) { out[i] = clamp(Math.round(DM[i] / Math.max(MM[i], 1e-6)), 0, 255); done[i] = 1; }
        else left++;
      }
      if (!left || r > Math.max(w, h)) break;
    }
    return out;
  }

  // Карта глубины -> 1 канал: растягиваем контраст по 2–98 перцентилю
  // (плоскость фокуса всегда в середине диапазона), затем размываем
  // 3 проходами бокс-блюра (~CONFIG.DEPTH_BLUR_PX) — резкие ступеньки
  // глубины на границе здания и неба иначе рвут картинку.
  function prepareDepth(img, raw) {   // raw (e1.5, frame.depthRaw): карта уже в нужном диапазоне — контраст не растягивать
    var fit = fitToCap(img), w = fit.w, h = fit.h;
    var c = mkCanvas();
    c.width = w; c.height = h;
    var ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(fit.src, 0, 0, w, h);
    var px = ctx.getImageData(0, 0, w, h).data, n = w * h;
    var a = new Uint8Array(n), hist = new Uint32Array(256), i;
    for (i = 0; i < n; i++) { a[i] = px[i * 4]; hist[a[i]]++; }
    var lo = 0, hi = 255, acc = 0;
    for (i = 0; i < 256; i++) { acc += hist[i]; if (acc >= n * 0.02) { lo = i; break; } }
    acc = 0;
    for (i = 255; i >= 0; i--) { acc += hist[i]; if (acc >= n * 0.02) { hi = i; break; } }
    if (hi - lo < 8 || raw) { lo = 0; hi = 255; }
    var span = hi - lo;
    for (i = 0; i < n; i++) a[i] = clamp(Math.round((a[i] - lo) * 255 / span), 0, 255);
    var r = Math.max(1, Math.round(CONFIG.DEPTH_BLUR_PX / 2)), tmp = new Uint8Array(n);
    for (i = 0; i < 3; i++) {
      blurPass(a, tmp, w, h, r, true);
      blurPass(tmp, a, w, h, r, false);
    }
    return { w: w, h: h, d: a };
  }

  // Вырезка здания (RGBA, маска SAM): оставляем только самый большой
  // связный кусок (обрывки фона в маске не должны ехать вместе со зданием),
  // считаем маску окон (окна темнее своего окружения) и среднюю глубину
  // здания — по ней здание двигается целиком.
  function analyzeBuilding(img, depth, frameImg, bgImg) {
    var fit = fitToCap(img), w = fit.w, h = fit.h, n = w * h, i;
    var c = mkCanvas();
    c.width = w; c.height = h;
    var ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(fit.src, 0, 0, w, h);
    var id = ctx.getImageData(0, 0, w, h), px = id.data;

    // 1) самый большой связный кусок маски (alpha > 128)
    var lab = new Int32Array(n), stack = new Int32Array(n), sizes = [0], nl = 0, best = 0, bestSize = 0;
    for (i = 0; i < n; i++) {
      if (lab[i] || px[i * 4 + 3] <= 128) continue;
      nl++;
      var sp = 0, size = 0;
      stack[sp++] = i; lab[i] = nl;
      while (sp) {
        var p = stack[--sp], x = p % w, y = (p / w) | 0;
        size++;
        if (x > 0 && !lab[p - 1] && px[(p - 1) * 4 + 3] > 128) { lab[p - 1] = nl; stack[sp++] = p - 1; }
        if (x < w - 1 && !lab[p + 1] && px[(p + 1) * 4 + 3] > 128) { lab[p + 1] = nl; stack[sp++] = p + 1; }
        if (y > 0 && !lab[p - w] && px[(p - w) * 4 + 3] > 128) { lab[p - w] = nl; stack[sp++] = p - w; }
        if (y < h - 1 && !lab[p + w] && px[(p + w) * 4 + 3] > 128) { lab[p + w] = nl; stack[sp++] = p + w; }
      }
      if (size > bestSize) { bestSize = size; best = nl; }
    }
    // Пиксели чужих кусков и мягкий ореол вокруг них убираем; ореол главного
    // куска (label 0, но рядом с ним) оставляем как есть.
    var keep = new Uint8Array(n);
    for (i = 0; i < n; i++) keep[i] = lab[i] === best ? 1 : 0;
    var grown = new Uint8Array(n); // главный кусок, расширенный на 6 px — там мягкий край оставляем
    for (i = 0; i < n; i++) grown[i] = keep[i] * 255;
    boxBlur(grown, w, h, 6);
    for (i = 0; i < n; i++) if (!keep[i] && grown[i] === 0) px[i * 4 + 3] = 0;
    for (i = 0; i < n; i++) if (lab[i] && lab[i] !== best) px[i * 4 + 3] = 0;

    // 2) маска окон: темнее своего окружения (окно 9 px против 2 px)
    var L = new Uint8Array(n), sum = 0, cnt = 0;
    for (i = 0; i < n; i++) {
      var l = (0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2]) | 0;
      L[i] = l;
      if (keep[i]) { sum += l; cnt++; }
    }
    var mean = cnt ? (sum / cnt) | 0 : 128;
    for (i = 0; i < n; i++) if (!keep[i]) L[i] = mean;
    var big = L.slice(), small = L.slice();
    // размеры окон зависят от масштаба кадра (крупный план — окна втрое больше): радиусы по ширине главного здания
    var bx0 = w, bx1 = 0;
    for (i = 0; i < n; i++) if (keep[i]) { var xq = i % w; if (xq < bx0) bx0 = xq; if (xq > bx1) bx1 = xq; }
    var kS = clamp((bx1 - bx0 + 1) / 170, 1, 3.4);
    boxBlur(big, w, h, Math.round(9 * kS));
    boxBlur(small, w, h, Math.round(2 * kS));
    var win = new Uint8Array(n);
    // порог подстраивается под контраст кадра: у тёплых/светлых башен окна менее контрастны
    var hist = new Uint32Array(256), hc = 0;
    for (i = 0; i < n; i++) if (keep[i]) { hist[Math.max(0, big[i] - small[i])]++; hc++; }
    var q90 = 40, acc2 = 0;
    for (i = 255; i >= 0; i--) { acc2 += hist[i]; if (acc2 >= hc * 0.10) { q90 = Math.max(12, i); break; } }
    for (i = 0; i < n; i++) {
      var dv = (big[i] - small[i]) / 255;
      var wv = clamp((dv * 255 - 0.35 * q90) / (0.6 * q90), 0, 1);
      win[i] = keep[i] ? (wv * (px[i * 4 + 3] / 255) * 255) | 0 : 0;
    }
    blurPass(win, small, w, h, 1, true); blurPass(small, win, w, h, 1, false); // мягкое свечение

    // 3) средняя глубина здания по маске
    var dsum = 0, dc = 0, dm = depth;
    for (i = 0; i < n; i++) {
      if (!keep[i]) continue;
      var xx = i % w, yy = (i / w) | 0;
      dsum += dm.d[clamp(((yy + 0.5) / h * dm.h) | 0, 0, dm.h - 1) * dm.w + clamp(((xx + 0.5) / w * dm.w) | 0, 0, dm.w - 1)];
      dc++;
    }
    var meanD = dc ? dsum / dc / 255 : 0.5;
    var bldD = CONFIG.BUILDING_DEPTH_PIXEL ? buildingDepthField(keep, px, dm, w, h) : null;

    // 4) «земля»: цельный кадр (подиум, лестницы, всё вокруг), а на месте
    // самого здания — фон без здания. Здание поверх едет жёстко и открывает этот фон.
    function pixelsOf(im) {
      var cc = mkCanvas();
      cc.width = w; cc.height = h;
      var x2 = cc.getContext('2d', { willReadFrequently: true });
      x2.drawImage(im, 0, 0, w, h);
      return { cv: cc, ctx: x2, id: x2.getImageData(0, 0, w, h) };
    }
    var G = pixelsOf(frameImg), gp = G.id.data, bp = pixelsOf(bgImg).id.data;
    var dayPx = new Uint8ClampedArray(gp);   // дневные пиксели без заплатки — нужны, чтобы подогнать закат/ночь под подложку
    var hole = new Uint8Array(n);
    for (i = 0; i < n; i++) hole[i] = px[i * 4 + 3];
    boxBlur(hole, w, h, 3); // маска чуть шире здания: его ореол в землю не попадает
    for (i = 0; i < n; i++) {
      var ha = Math.min(255, hole[i] * 3) / 255;
      if (ha <= 0) continue;
      gp[i * 4] = gp[i * 4] * (1 - ha) + bp[i * 4] * ha;
      gp[i * 4 + 1] = gp[i * 4 + 1] * (1 - ha) + bp[i * 4 + 1] * ha;
      gp[i * 4 + 2] = gp[i * 4 + 2] * (1 - ha) + bp[i * 4 + 2] * ha;
    }
    // результат — массивы для GPU: земля RGB и здание RGBA с предумноженной альфой (края без тёмной каймы)
    var ground = new Uint8Array(n * 3), bldPm = new Uint8Array(n * 4);
    for (i = 0; i < n; i++) {
      ground[i * 3] = gp[i * 4]; ground[i * 3 + 1] = gp[i * 4 + 1]; ground[i * 3 + 2] = gp[i * 4 + 2];
      var aa = px[i * 4 + 3];
      bldPm[i * 4] = (px[i * 4] * aa + 127) / 255 | 0; bldPm[i * 4 + 1] = (px[i * 4 + 1] * aa + 127) / 255 | 0;
      bldPm[i * 4 + 2] = (px[i * 4 + 2] * aa + 127) / 255 | 0; bldPm[i * 4 + 3] = aa;
    }
    var alpha = new Uint8Array(n);
    for (i = 0; i < n; i++) alpha[i] = px[i * 4 + 3];
    return { w: w, h: h, ground: ground, bldPm: bldPm, alpha: alpha, dayPx: dayPx, plate: bp, win: { w: w, h: h, d: win }, meanD: meanD, bldD: bldD };
  }

  function rng(seed) { // mulberry32: одинаковые «случайные» окна при каждом запуске
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function rand(R, a, b) { return a + (b - a) * R(); }

  function readChannels(img, w, h) { // RGBA -> Uint8Array RGBA нужного размера
    var c = mkCanvas();
    c.width = w; c.height = h;
    var x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0, w, h);
    return x.getImageData(0, 0, w, h).data;
  }

  function halfMax(src, w, h, stride, ch) { // уменьшение вдвое, берём максимум 2×2 (маска окон не тает)
    var w2 = (w + 1) >> 1, h2 = (h + 1) >> 1, out = new Uint8Array(w2 * h2), x, y;
    for (y = 0; y < h2; y++) for (x = 0; x < w2; x++) {
      var m = 0, dy, dx;
      for (dy = 0; dy < 2; dy++) for (dx = 0; dx < 2; dx++) {
        var sx = Math.min(w - 1, x * 2 + dx), sy = Math.min(h - 1, y * 2 + dy);
        var v = src[(sy * w + sx) * stride + ch];
        if (v > m) m = v;
      }
      out[y * w2 + x] = m;
    }
    return out;
  }

  function halfAvg(src, w, h, stride, ch) { // уменьшение вдвое средним 2×2: маска окон не «пухнет» за контур
    var w2 = (w + 1) >> 1, h2 = (h + 1) >> 1, out = new Uint8Array(w2 * h2), x, y;
    for (y = 0; y < h2; y++) for (x = 0; x < w2; x++) {
      var sum = 0, dy, dx;
      for (dy = 0; dy < 2; dy++) for (dx = 0; dx < 2; dx++) {
        sum += src[(Math.min(h - 1, y * 2 + dy) * w + Math.min(w - 1, x * 2 + dx)) * stride + ch];
      }
      out[y * w2 + x] = sum >> 2;
    }
    return out;
  }
  function hsh(a, b) { // детерминированный «случайный» hash: узор окон фиксирован для кадра
    var x = Math.imul(a ^ 0x9E3779B9, 0x85EBCA6B) ^ Math.imul((b + 0x7F4A7C15) | 0, 0xC2B2AE35);
    x ^= x >>> 15; x = Math.imul(x, 0x2C1B3C6D); x ^= x >>> 12; x = Math.imul(x, 0x297A2D39); x ^= x >>> 15;
    return (x >>> 0) / 4294967296;
  }

  // Каждое связное пятно маски — одно окно. Берём только уверенно распознанные (форма овала/прямоугольника,
  // нормальный размер). Свет — строго внутри окна: контурные пиксели остаются тусклыми, середина полная.
  function labelWindows(mask, w, h, thr, opt) {
    var n = w * h, lab = new Int32Array(n), stack = new Int32Array(n), out = [], nl = 0, i;
    for (i = 0; i < n; i++) {
      if (lab[i] || mask[i] <= thr) continue;
      var sp = 0, list = [], x0 = w, x1 = 0, y0 = h, y1 = 0;
      stack[sp++] = i; lab[i] = ++nl;
      while (sp) {
        var p = stack[--sp], x = p % w, y = (p / w) | 0;
        list.push(p);
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        if (x > 0 && !lab[p - 1] && mask[p - 1] > thr) { lab[p - 1] = nl; stack[sp++] = p - 1; }
        if (x < w - 1 && !lab[p + 1] && mask[p + 1] > thr) { lab[p + 1] = nl; stack[sp++] = p + 1; }
        if (y > 0 && !lab[p - w] && mask[p - w] > thr) { lab[p - w] = nl; stack[sp++] = p - w; }
        if (y < h - 1 && !lab[p + w] && mask[p + w] > thr) { lab[p + w] = nl; stack[sp++] = p + w; }
      }
      var bw = x1 - x0 + 1, bh = y1 - y0 + 1, aspect = bw / bh, fill = list.length / (bw * bh);
      if (list.length < (opt.min || 6) || bw * bh > 3000 || aspect > opt.amax || aspect < opt.amin || fill < opt.fill) continue;
      // Овал по рамке найденного пятна: свет строго внутри эллипса (мягкий край внутрь), ничего за контуром.
      // Пятно должно быть похоже на овал (заполнение ~0.6–0.95 рамки), иначе считаем распознавание неуверенным.
      if (fill > 0.97 && !opt.rect) continue;   // e1.12: окна из маски Gemini (nightWins) — прямоугольники, их берём
      var cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, rx = bw / 2 + 0.3, ry = bh / 2 + 0.3;
      var idx = [], val = [], yr, xr;
      for (yr = y0; yr <= y1; yr++) for (xr = x0; xr <= x1; xr++) {
        var ex = (xr - cx) / rx, ey = (yr - cy) / ry, r = Math.sqrt(ex * ex + ey * ey);
        if (r > 1) continue;
        idx.push(yr * w + xr); val.push(r < 0.7 ? 255 : (255 * (1 - (r - 0.7) / 0.3) * 0.75 + 30) | 0);
      }
      if (idx.length < 4) continue;
      out.push({ idx: new Int32Array(idx), val: new Uint8Array(val), bw: bw, bh: bh, cx: cx, cy: cy });
    }
    return out;
  }

  // Окружение кадра для GPU: карта глубины+небо+деревья (RGBA), окна с состояниями, звёзды, лампы.
  function prepareEnv(imgEnv, imgWin2, depth, bld, frameIdx, imgFig) {
    var w = depth.w, h = depth.h, n = w * h, i;
    var env = readChannels(imgEnv, w, h), w2px = readChannels(imgWin2, w, h);
    var fig = imgFig ? readChannels(imgFig, w, h) : null;   // e1.22: маска фигур кадра (R)
    var ew = (w + 1) >> 1, eh = (h + 1) >> 1, en = ew * eh;
    // GPU-текстура: R глубина, G небо, B высота дерева, A фаза (вдвое мельче)
    var gd = new Uint8Array(en * 4), x, y, skyCount = 0;
    for (y = 0; y < eh; y++) for (x = 0; x < ew; x++) {
      var o = y * ew + x, s0 = Math.min(h - 1, y * 2) * w + Math.min(w - 1, x * 2), s1 = Math.min(h - 1, y * 2 + 1) * w + Math.min(w - 1, x * 2 + 1);
      gd[o * 4] = (depth.d[s0] + depth.d[s1]) >> 1;
      gd[o * 4 + 1] = (env[s0 * 4] + env[s1 * 4]) >> 1;
      gd[o * 4 + 2] = (env[s0 * 4 + 1] + env[s1 * 4 + 1]) >> 1;
      gd[o * 4 + 3] = env[s0 * 4 + 2];
      // e1.22 FIGURES: где нет дерева (высота дерева ≤ 2), фаза ветра не нужна — там в альфе маска фигур (или 0, если у кадра фигур нет);
      // шейдер сдвигает выборку только при env.b < 0,008 и env.a > 0. Без фигур у здания (FIG_ON false) — как было.
      if (CONFIG.FIG_ON && gd[o * 4 + 2] <= 2) gd[o * 4 + 3] = fig ? (fig[s0 * 4] + fig[s1 * 4]) >> 1 : 0;
      if (gd[o * 4 + 1] > 127) skyCount++;
    }
    var skyFrac = skyCount / en;
    var cells = CONFIG.STAR_CELLS[0] * CONFIG.STAR_CELLS[1];   // ячейки звёздной сетки (от размера кадра здания)
    var starQ = clamp(CONFIG.STARS / (cells * Math.max(0.05, skyFrac)), 0, 0.6);
    // окна: главное здание (маска из analyzeBuilding) и другие здания (win2)
    var maskT = halfAvg(bld.win.d, w, h, 1, 0), maskO = halfAvg(w2px, w, h, 4, 0);
    var emis = new Uint8Array(en * 4);
    // B — окна для заката без рисунка: главное здание и другие здания в одном канале (места разные; шейдер берёт B в своих координатах);
    // A — окна других зданий; у кадра снаружи A потом занимает карта полудня (noonMap), у интерьера B — карта света (insideLight), A — окна рисунка
    for (i = 0; i < en; i++) { emis[i * 4 + 2] = Math.max(maskT[i], maskO[i]); emis[i * 4 + 3] = maskO[i]; }
    var seed = 1000003 * (frameIdx + 1) + 91733;          // свой узор на каждом кадре, но фиксированный
    var winsT = labelWindows(maskT, ew, eh, 55, { amin: 0.9, amax: 3.6, fill: 0.5 });
    // окна у краёв главного здания, видные меньше чем наполовину (узкие из-за изгиба), не зажигаем
    var widths = winsT.map(function (q) { return q.bw; }).sort(function (a, b) { return a - b; });
    var med = widths.length ? widths[widths.length >> 1] : 0;
    var areas = winsT.map(function (q) { return q.bw * q.bh; }).sort(function (a, b) { return a - b; });
    var a85 = areas.length ? areas[Math.floor(areas.length * 0.85)] : 0;
    winsT = winsT.filter(function (q) { var a = q.bw * q.bh; return q.bw >= 0.55 * med && a >= 0.4 * a85 && a <= 1.9 * a85; });
    // e1.18 (s14): NIGHT_MAIN_WINS false — у главного слоя кадра окон нет (памятник): тёмная табличка/капитель постамента
    // не попадает в окна и не «зажигается» жёлтым пятном при переключении окон ночью
    if (CONFIG.NIGHT_MAIN_WINS === false) winsT = [];
    var gw = CONFIG.NIGHT_WINS && CONFIG.NIGHT_WINS[frameIdx];   // e1.12: окна других зданий из маски Gemini — мелкие и прямоугольные
    var winsO = labelWindows(maskO, ew, eh, 100, gw ? { amin: 0.25, amax: 4, fill: 0.45, min: 2, rect: true } : { amin: 0.6, amax: 2.6, fill: 0.7 });
    var wins = [];
    [[winsT, 0, CONFIG.NIGHT_MAIN_LIT], [winsO, 1, CONFIG.NIGHT_OTHER_LIT]].forEach(function (g) {
      var frac = g[2][0] + (g[2][1] - g[2][0]) * hsh(seed, 1000 + g[1]);
      g[0].forEach(function (it) {
        var key = it.idx[0], lit = hsh(seed, key) < frac;
        var dim = lit && hsh(seed, key + 7) < 0.2;      // 20% горящих — тусклый свет, как за шторой
        wins.push({
          idx: it.idx, val: it.val, ch: g[1], on: lit, cur: lit ? 1 : 0,
          bright: dim ? 0.2 + 0.18 * hsh(seed, key + 13) : CONFIG.WINDOW_BRIGHT[0] + (CONFIG.WINDOW_BRIGHT[1] - CONFIG.WINDOW_BRIGHT[0]) * hsh(seed, key + 13),
          delay: hsh(seed, key + 3) * 0.88, lvl: 0, animT0: -1, animFrom: 0
        });
      });
    });
    return { gpuDepth: gd, ew: ew, eh: eh, emis: emis, wins: wins, skyFrac: skyFrac, starQ: starQ, dirty: false, winsT: winsT };
  }

  // e1.26 SWAY (s23, только у зданий с look.gusts.swayMaxPx и кадрами frames[].sway): карта окружения становится двухэтажной —
  // сверху как была (R глубина, G небо, B высота дерева, A фаза), снизу поля качания крон из <кадр>_sway.png (вдвое мельче кадра,
  // сам файл — высота ×2: верх R = u, G = v, B = высота h; низ R = фаза): R u, G v, B h, A фаза. Лишнего сэмплера не нужно.
  // Кадр без файла (или файл не загрузился) — нижний этаж нулевой: деревья кадра стоят (h = 0).
  function swayEnabled() { return !!CONFIG.SWAY_ON; }   // решает viewer.js (SWAY) — у Кукурузника нет
  function addSway(env, img) {
    var en = env.ew * env.eh, out = new Uint8Array(en * 8);
    out.set(env.gpuDepth);
    if (img) {
      var sw = readChannels(img, env.ew, env.eh * 2), b = en * 4;
      for (var i = 0; i < en; i++) { out[b + i * 4] = sw[i * 4]; out[b + i * 4 + 1] = sw[i * 4 + 1]; out[b + i * 4 + 2] = sw[i * 4 + 2]; out[b + i * 4 + 3] = sw[(en + i) * 4]; }
    }
    env.swayRows = true;
    return out;
  }

  // e2 wind (docs/STANOK.md §4.3): поле ветра (<кадр>_windfield.png, высота ×2: сверху R — мягкая «оболочка» крон, B — высота внутри кроны,
  // снизу R — фаза дерева) становится вторым этажом карты окружения: R оболочка, G трепет, B высота, A фаза. Лишнего сэмплера не нужно.
  function addWind(env, img) {
    var en = env.ew * env.eh, out = new Uint8Array(en * 8), wf = readChannels(img, env.ew, env.eh * 2), b = en * 4;
    out.set(env.gpuDepth);
    for (var i = 0; i < en; i++) { out[b + i * 4] = wf[i * 4]; out[b + i * 4 + 1] = wf[i * 4 + 1]; out[b + i * 4 + 2] = wf[i * 4 + 2]; out[b + i * 4 + 3] = wf[(en + i) * 4]; }   // G — трепет лёгкого (e2.0.35; у старых полей 0)
    env.windRows = true;
    return out;
  }

  // e2 weather: карта посадки осадков (docs/STANOK.md §4.2). Сцена кадра имеет глубину (земля — карта глубины, главное здание — своя);
  // частица с глубиной z падает сверху и садится на первую поверхность, которая не дальше неё: land[z][u] = v посадки (0..254, доли
  // высоты кадра; 255 — долетает до низа). Дальняя снежинка гаснет на линии крыши, ближняя пролетает перед зданием и ложится на землю.
  var LAND_W = 128, LAND_Z = 32;
  function landMap(depth, bld) {
    var w = bld.w, h = bld.h, out = new Uint8Array(LAND_W * LAND_Z), x, y, l;
    for (x = 0; x < LAND_W; x++) {
      var px = clamp(Math.round((x + 0.5) / LAND_W * w - 0.5), 0, w - 1), dx = clamp(((px + 0.5) / w * depth.w) | 0, 0, depth.w - 1), next = 0;
      for (l = 0; l < LAND_Z; l++) out[l * LAND_W + x] = 255;
      for (y = 0; y < h && next < LAND_Z; y++) {
        var i = y * w + px, d = bld.alpha[i] > 127 ? (bld.bldD ? bld.bldD[i] : bld.meanD * 255) : depth.d[clamp(((y + 0.5) / h * depth.h) | 0, 0, depth.h - 1) * depth.w + dx];
        while (next < LAND_Z && d >= (next + 0.5) / LAND_Z * 255) { out[next * LAND_W + x] = Math.min(254, Math.round(y / h * 255)); next++; }
      }
    }
    return { w: LAND_W, z: LAND_Z, d: out };
  }

  // Интерьер (e2.0.48, docs/STANOK.md §2.5): карта нарисованного света — где рисунок светлее своей округи на крупном масштабе (пятна света
  // на полу и стенах), а не у отдельного штриха: яркость кадра, размытая на ≈ 20 px, против размытой на ≈ 120 px (вдвое мельче, бокс ×2).
  // Кладётся в синий канал карты окон (em.b): у интерьера он свободен — окна главного здания для заката (em.b) там не нужны: закатной окраски нет;
  // огни ночи и их номера (R, G) и окна рисунка (A) не трогаются. Шейдер полудня внутри (fx/tod.js) поднимает свет по этой карте.
  function insideLight(img, env) {
    var ew = env.ew, eh = env.eh, n = ew * eh, px = readChannels(img, ew, eh), near = new Uint8Array(n), far = new Uint8Array(n), i, d, L;
    for (i = 0; i < n; i++) near[i] = far[i] = (0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2] + 0.5) | 0;
    boxBlur(near, ew, eh, 3); boxBlur(near, ew, eh, 3);
    boxBlur(far, ew, eh, 18); boxBlur(far, ew, eh, 18);
    for (i = 0; i < n; i++) {
      d = (near[i] - far[i]) / 255; L = near[i] / 255;
      env.emis[i * 4 + 2] = Math.round(255 * sstep(0.02, 0.10, d) * sstep(0.40, 0.65, L));
    }
  }

  // Полдень «тени от зенита» (V4, e2.0.48) — карта считается один раз здесь, а не в шейдере на каждый пиксель (в шейдере это было ~20 выборок
  // на точку: в G16 SwiftShader не укладывался в свой срок; и слой здания, куда пишут ролики героев, давал ореол вокруг движущегося героя).
  // t 0..1 в альфе карты окон (em.a), вдвое мельче кадра: max(тень от зенита — выше точки, до 12 px, карта глубины ближе к нам или стоит
  // здание; нарисованная светотень — точка темнее своей округи 22 px, небо в округу не берётся). Шейдер: темнее и холоднее на t (fx/tod.js).
  function noonMap(img, env, bld) {
    var ew = env.ew, eh = env.eh, n = ew * eh, gd = env.gpuDepth, px = readChannels(img, ew, eh), w = bld.w, h = bld.h;
    var L = new Float32Array(n), A = new Float32Array(n), S = new Float32Array(n), D = new Float32Array(n), x, y, i, k, j, yy;
    for (y = 0; y < eh; y++) for (x = 0; x < ew; x++) {
      i = y * ew + x;
      L[i] = (0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2]) / 255;
      D[i] = gd[i * 4] / 255; S[i] = gd[i * 4 + 1] / 255;
      A[i] = bld.alpha[Math.min(h - 1, y * 2) * w + Math.min(w - 1, x * 2)] / 255;
    }
    var R = 11, nb = [[R, 0], [-R, 0], [0, R], [0, -R]];
    for (y = 0; y < eh; y++) for (x = 0; x < ew; x++) {
      i = y * ew + x;
      var shd = 0;
      for (k = 1; k <= 6; k++) {
        yy = y - 2 * k;
        if (yy >= 0) shd = Math.max(shd, sstep(0.008, 0.045, D[yy * ew + x] - D[i]) * (1 - k / 8));
        yy = Math.round(y - 1.25 * k);
        if (yy >= 0) shd = Math.max(shd, Math.max(A[yy * ew + x] - A[i], 0) * (1 - k / 7));
      }
      shd *= 1 - sstep(0.2, 0.6, S[i]);
      var la = 0, lw = 0;
      for (k = 0; k < 4; k++) {
        var xx = clamp(x + nb[k][0], 0, ew - 1), y2 = clamp(y + nb[k][1], 0, eh - 1);
        j = y2 * ew + xx;
        var ws = 1 - sstep(0.2, 0.6, S[j] * (1 - A[j]));
        la += L[j] * ws; lw += ws;
      }
      la = lw > 0.5 ? la / lw : L[i];
      var dl = clamp((L[i] - la) * 1.4, -0.25, 0) * (1 - sstep(0.3, 0.7, S[i]));
      env.emis[i * 4 + 3] = Math.round(255 * Math.max(shd, sstep(0.02, 0.15, -dl) * 0.8));
    }
  }

  // ---------- один кадр: день ----------
  function prepDay(f, i) {
    var swayOn = swayEnabled();
    return Promise.all([load(f.color), load(f.depth), load(f.bg.color), load(f.building.color), load(f.env), load(f.win2), f.fig ? load(f.fig) : null,
      swayOn && f.sway ? load(f.sway).catch(function () { return null; }) : null, f.lights ? load(f.lights) : null,
      CONFIG.WIND_ON && f.crown && f.windfield ? load(f.crown) : null, CONFIG.WIND_ON && f.crown && f.windfield ? load(f.windfield) : null,
      CONFIG.WIND_ON && f.crown && f.windfield && f.crownN ? load(f.crownN) : null]).then(function (imgs) {
      var depth = prepareDepth(imgs[1], !!f.depthRaw);
      var bld = analyzeBuilding(imgs[3], depth, imgs[0], imgs[2]);
      var env = prepareEnv(imgs[4], imgs[5], depth, bld, i, imgs[6]);
      if (imgs[8]) {   // e2 lights: маска огней станка (<кадр>_lights.png) — в свободные каналы карты окон: R — маска, G — номер огня
        var lp = readChannels(imgs[8], env.ew, env.eh), le = env.ew * env.eh;
        for (var li = 0; li < le; li++) { env.emis[li * 4] = lp[li * 4]; env.emis[li * 4 + 1] = lp[li * 4 + 1]; }
      }
      if (CONFIG.INSIDE && CONFIG.INSIDE[i]) insideLight(imgs[0], env);
      else if (CONFIG.NOON_MAP) noonMap(imgs[0], env, bld);
      if (swayOn) env.gpuDepth = addSway(env, imgs[7]);
      if (imgs[10]) env.gpuDepth = addWind(env, imgs[10]);
      // список окон главного здания (центр и размер, доли кадра) — для «живых» деталей ночью
      var winList = (env.winsT || []).map(function (q) { return { u: q.cx / env.ew, v: q.cy / env.eh, w: q.bw / env.ew, h: q.bh / env.eh }; });
      STATE[i] = { w: bld.w, h: bld.h, alpha: bld.alpha, dayPx: bld.dayPx, plate: bld.plate, ew: env.ew, eh: env.eh, winList: winList };
      // миниатюра дня (makeThumbBlob) нужна была e1.62 для ленты кадров; в e2 её никто не читает — не считаем (экономия на каждом кадре, П6)
      return Promise.resolve(null).then(function (tb) {
        var out = {
          w: bld.w, h: bld.h, depth: depth, kB: bld.meanD * 2 - 1, dB: bld.meanD,
          ground: bld.ground, bldPm: bld.bldPm, gpuDepth: env.gpuDepth, swayRows: !!env.swayRows, windRows: !!env.windRows, ew: env.ew, eh: env.eh, emis: env.emis,
          wins: env.wins, skyFrac: env.skyFrac, starQ: env.starQ, winList: winList, thumb: tb,
          land: landMap(depth, bld)
        };
        if (bld.bldD) {   // глубина здания по точкам — в альфе «земли» (лишний сэмплер шейдеру не нужен: на iPhone их ровно 16)
          var n4 = bld.w * bld.h, g4 = new Uint8Array(n4 * 4);
          for (var q = 0; q < n4; q++) { g4[q * 4] = bld.ground[q * 3]; g4[q * 4 + 1] = bld.ground[q * 3 + 1]; g4[q * 4 + 2] = bld.ground[q * 3 + 2]; g4[q * 4 + 3] = bld.bldD[q]; }
          out.ground4 = g4; out.bldD = { w: bld.w, h: bld.h, d: bld.bldD };
          if (imgs[9] && env.windRows) {   // e2 wind: подложка — двух- или трёхэтажная: сверху земля как была, ниже крона дня (разность «кадр − подложка», байт 128 = нет разности),
            // ещё ниже (e2.0.35, если станок дал <кадр>_crownN.png) — крона ночи: та же маска, разность от ночного рисунка (ветер ночью)
            var fl = imgs[11] ? 3 : 2, g8 = new Uint8Array(n4 * 4 * fl);
            g8.set(g4);
            [imgs[9], imgs[11]].forEach(function (im, k) {
              if (!im) return;
              var cr = readChannels(im, bld.w, bld.h), o = n4 * 4 * (k + 1);
              for (var cq = 0; cq < n4; cq++) { g8[o + cq * 4] = cr[cq * 4]; g8[o + cq * 4 + 1] = cr[cq * 4 + 1]; g8[o + cq * 4 + 2] = cr[cq * 4 + 2]; g8[o + cq * 4 + 3] = 255; }
            });
            out.ground4 = g8; out.atlas = true; out.floors = fl;
          }
        }
        return out;
      });
    });
  }

  // Миниатюра дня в тех же красках, что и кадр (шейдер: небо голубое, зелень зеленее) — упрощённая копия той же формулы.
  function sstep(a, b, x) { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
  function rgb2hsv(r, g, b) {
    var mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, h = 0;
    if (d > 1e-6) { h = mx === r ? ((g - b) / d) % 6 : (mx === g ? (b - r) / d + 2 : (r - g) / d + 4); h /= 6; if (h < 0) h += 1; }
    return [h, mx > 1e-6 ? d / mx : 0, mx];
  }
  function hsv2rgb(h, s, v) {
    var k = function (n) { return (n + h * 6) % 6; }, f = function (n) { return v - v * s * Math.max(0, Math.min(k(n), 4 - k(n), 1)); };
    return [f(5), f(3), f(1)];
  }
  function gradeThumb(im, w, h, env, fi) {
    var D = CONFIG.DAY; if (!D) return;
    var ref = D.SKY_REF[fi] || 0.86, end = D.SKY_END[fi] || 0.55, gd = env.gpuDepth, ew = env.ew, eh = env.eh, d = im.data, x, y, o, k;
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      o = (y * w + x) * 4;
      var v = y / h, e = ((Math.min(eh - 1, (v * eh) | 0)) * ew + Math.min(ew - 1, ((x / w) * ew) | 0)) * 4;
      var r0 = d[o] / 255, g0 = d[o + 1] / 255, b0 = d[o + 2] / 255, r = r0, g = g0, b = b0, lum = 0.299 * r + 0.587 * g + 0.114 * b, rel = lum / ref;
      var sky = sstep(0.35, 0.85, gd[e + 1] / 255) * (1 - sstep(0.10, 0.19, r - b)) * (1 - sstep(end - 0.03, end + 0.01, v)) * (1 - sstep(0.12, 0.28, gd[e] / 255));
      if (sky > 0.001) {
        var t = sstep(0.02, 0.42, v), tint = Math.min(rel, 1.06), wt = sstep(1.03, 1.12, rel) * 0.75, wv = Math.min(1, lum * 1.05 + 0.02), kp = sstep(0.55, 0.85, rel) * sky;
        var q = [0, 1, 2].map(function (c) { return (D.SKY_TOP[c] + (D.SKY_HOR[c] - D.SKY_TOP[c]) * t) * Math.max(0, tint); });
        var col = [r, g, b];
        for (k = 0; k < 3; k++) { var tk = q[k] + (wv - q[k]) * wt; col[k] = col[k] + (tk - col[k]) * kp; }
        r = col[0]; g = col[1]; b = col[2]; sky = kp;
      }
      var hv = rgb2hsv(r, g, b), gw = sstep(0.10, 0.16, hv[0]) * (1 - sstep(0.36, 0.45, hv[0])) * sstep(0.06, 0.16, hv[1]) * sstep(0.18, 0.40, hv[2]) * (1 - sky);
      if (gw > 0.001) {
        hv[0] = hv[0] + (D.GREEN_HUE - hv[0]) * gw * D.GREEN_PULL;
        hv[1] = clamp(hv[1] * (1 + gw * (D.GREEN_SAT - 1)) + gw * 0.05, 0, 1);
        var rgb = hsv2rgb(hv[0], hv[1], hv[2]); r = rgb[0]; g = rgb[1]; b = rgb[2];
      }
      var mx = D.MIX == null ? 1 : D.MIX;   // середина между v11 и v12, как в шейдере
      d[o] = clamp((r0 + (r - r0) * mx) * 255, 0, 255); d[o + 1] = clamp((g0 + (g - g0) * mx) * 255, 0, 255); d[o + 2] = clamp((b0 + (b - b0) * mx) * 255, 0, 255);
    }
  }
  function makeThumbBlob(img, env, fi) {
    var c = mkCanvas(), w = 180, h = Math.round(w * nh(img) / nw(img));
    c.width = w; c.height = h;
    var cx = c.getContext('2d', { willReadFrequently: true });
    cx.drawImage(img, 0, 0, w, h);
    try { var im = cx.getImageData(0, 0, w, h); gradeThumb(im, w, h, env, fi); cx.putImageData(im, 0, 0); } catch (e) { /* не вышло — миниатюра остаётся как есть */ }
    if (c.convertToBlob) return c.convertToBlob({ type: 'image/jpeg', quality: 0.7 }).catch(function () { return null; });
    return new Promise(function (res) { c.toBlob(function (b) { res(b); }, 'image/jpeg', 0.7); });
  }

  // ---------- закат / ночь: картинка от Nano Banana, уже приведена к размеру кадра (tools/gemini_intake.py) ----------
  // Земля — картинка состояния, где на месте главного здания лежит дневная подложка, подогнанная по яркости под это состояние
  // (по кольцу вокруг главного здания); главное здание — сама картинка (альфа берётся из дневной вырезки в шейдере). Оба — RGB.
  // e2: extra.alpha — маска снега кадра (<кадр>_snow.webp, канал R) → альфа «земли»; extra.alpha2 — порядок появления снега
  // (<кадр>_wx.webp, станок) → альфа «всей картинки»
  // (маска снега и порядок его появления живут в альфе ночных текстур — лишних текстур шейдеру не нужно).
  function prepState(i, kind, url, extra) {
    var S = STATE[i];
    if (!S) return Promise.reject(new Error('нет дневного кадра ' + i));
    if (kind === 'raw') return prepRaw(url);
    return Promise.all([load(url, 1), extra && extra.alpha ? load(extra.alpha, 1) : null, extra && extra.alpha2 ? load(extra.alpha2, 1) : null]).then(function (both) {
      var img = both[0], aimg = both[1], aimg2 = both[2];
      var w = S.w, h = S.h, n = w * h, k, q;
      var cc = mkCanvas(); cc.width = w; cc.height = h;
      var x2 = cc.getContext('2d', { willReadFrequently: true });
      x2.drawImage(img, 0, 0, w, h);
      var np = x2.getImageData(0, 0, w, h).data, D = S.dayPx, P = S.plate, alpha = S.alpha;
      var full = new Uint8Array(n * 3);
      for (q = 0; q < n; q++) { full[q * 3] = np[q * 4]; full[q * 3 + 1] = np[q * 4 + 1]; full[q * 3 + 2] = np[q * 4 + 2]; }
      // во сколько раз состояние темнее/ярче дня по кольцу вокруг главного здания (яркие горящие окна не считаем)
      var near = alpha.slice(), far = alpha.slice();
      boxBlur(near, w, h, 8); boxBlur(far, w, h, 26);
      var sn = [0, 0, 0], sd = [0, 0, 0];
      for (q = 0; q < n; q++) {
        if (!(far[q] > 0 && near[q] === 0)) continue;
        var lum = 0.299 * np[q * 4] + 0.587 * np[q * 4 + 1] + 0.114 * np[q * 4 + 2];
        if (lum > 190) continue;
        for (k = 0; k < 3; k++) { sn[k] += np[q * 4 + k]; sd[k] += D[q * 4 + k]; }
      }
      var ratio = [0, 1, 2].map(function (z) { return sd[z] > 0 ? clamp(sn[z] / sd[z], 0.05, 1.6) : 0.3; });
      // окна главного здания: горит ли (яркий тёплый центр) — для «живых» деталей
      var lit = null;
      if (kind === 'night') {
        lit = S.winList.map(function (wn) {
          var x = clamp(Math.round(wn.u * w), 0, w - 1), y = clamp(Math.round(wn.v * h), 0, h - 1), o = (y * w + x) * 4;
          return (0.299 * np[o] + 0.587 * np[o + 1] + 0.114 * np[o + 2]) > 150 ? 1 : 0;
        });
      }
      var hole = alpha.slice();
      boxBlur(hole, w, h, 3);
      var ground = new Uint8Array(n * 3);
      // e1.18 (s14), только при NIGHT_EDGE "solid" (Ленин): подложка под зданием подгоняется по МЕСТНОМУ тону (ночь/день вокруг точки,
      // окно ~50 px только вне здания), а не одним числом на кольцо. Общий коэффициент кольца (небо + кроны + постамент) делал подложку
      // у силуэта статуи светлее ночного неба — при наклоне она выглядывает из-под края: почти невидимая светлая «обводка» (G, A, C).
      // Кроме того подложка не заходит наружу за край вырезки (у Кукурузника — как было).
      var loc = null;
      if (CONFIG.NIGHT_EDGE === 'solid' && kind === 'night') {
        var R = Math.max(8, Math.round(w / 15)), mo = new Float32Array(n);
        for (q = 0; q < n; q++) mo[q] = near[q] === 0 ? 1 : 0;
        var mb = mo.slice(); boxBlurF(mb, w, h, R); boxBlurF(mb, w, h, R);
        loc = [0, 1, 2].map(function (z) {
          var a1 = new Float32Array(n), a2 = new Float32Array(n);
          for (q = 0; q < n; q++) { a1[q] = mo[q] * np[q * 4 + z]; a2[q] = mo[q] * D[q * 4 + z]; }
          boxBlurF(a1, w, h, R); boxBlurF(a1, w, h, R); boxBlurF(a2, w, h, R); boxBlurF(a2, w, h, R);
          for (q = 0; q < n; q++) a1[q] = mb[q] > 0.02 && a2[q] > 1 ? clamp(a1[q] / a2[q], 0.05, 1.6) : ratio[z];
          return a1;
        });
      }
      for (q = 0; q < n; q++) {
        var ha = loc ? (alpha[q] > 0 ? Math.min(255, hole[q] * 3) / 255 : 0) : Math.min(255, hole[q] * 3) / 255;
        for (k = 0; k < 3; k++) ground[q * 3 + k] = ha > 0 ? np[q * 4 + k] * (1 - ha) + P[q * 4 + k] * (loc ? loc[k][q] : ratio[k]) * ha : np[q * 4 + k];
      }
      var res = { ground: ground, full: full, lit: lit, w: w, h: h };
      if (aimg) {
        var ap = readChannels(aimg, w, h), ap2 = aimg2 ? readChannels(aimg2, w, h) : null, g4 = new Uint8Array(n * 4), f4 = new Uint8Array(n * 4);
        for (q = 0; q < n; q++) {
          g4[q * 4] = ground[q * 3]; g4[q * 4 + 1] = ground[q * 3 + 1]; g4[q * 4 + 2] = ground[q * 3 + 2]; g4[q * 4 + 3] = ap[q * 4];
          f4[q * 4] = full[q * 3]; f4[q * 4 + 1] = full[q * 3 + 1]; f4[q * 4 + 2] = full[q * 3 + 2]; f4[q * 4 + 3] = ap2 ? ap2[q * 4] : 0;
        }
        res.ground4 = g4; res.full4 = f4; res.ground = null; res.full = null;
      }
      return res;
    });
  }
  // картинка как есть (RGBA, альфа не умножена): лист частиц, радуга
  function prepRaw(url) {
    return load(url, 1).then(function (img) {
      var w = nw(img), h = nh(img);
      return { w: w, h: h, px: new Uint8Array(readChannels(img, w, h).buffer) };
    });
  }

  function transferList(o) {
    var t = [], seen = [];
    (function walk(v) {
      if (!v || typeof v !== 'object') return;
      if (ArrayBuffer.isView(v)) { if (seen.indexOf(v.buffer) < 0) { seen.push(v.buffer); t.push(v.buffer); } return; }
      if (Array.isArray(v)) { v.forEach(walk); return; }
      if (v instanceof Blob) return;
      Object.keys(v).forEach(function (k) { walk(v[k]); });
    })(o);
    return t;
  }

  var API = {
    init: function (cfg) { CONFIG = cfg; return Promise.resolve(true); },
    day: function (f, i) { return prepDay(f, i); },
    state: function (i, kind, url, extra) { return prepState(i, kind, url, extra); },
    raw: function (url) { return prepRaw(url); }
  };

  if (IN_WORKER) {
    root.onmessage = function (e) {
      var m = e.data;
      Promise.resolve().then(function () { return API[m.method].apply(null, m.args); }).then(function (res) {
        root.postMessage({ id: m.id, ok: true, res: res }, transferList(res));
      }, function (err) { root.postMessage({ id: m.id, ok: false, err: String(err && err.message || err) }); });
    };
  } else {
    root.Prep = API;
  }
})(typeof self !== 'undefined' ? self : this);
