// fx/show.js — шоу кадра «до и после» (docs/STANOK.md §4.5): ролик Veo «было → снос → стало» по маске в куске слоя здания + камера
// (наезд на точку кадра) + время суток по ходу показа. Запуск — кнопкой, повторное нажатие — остановить (гаснет за stopMs).
// Ролик из самого рисунка (первый кадр = рисунок): пиксель ролика берётся только там, где он отличается от рисунка (diff), — небо куска
// не красится; keep — отличие ложится поверх здания (фаэтон C целиком); без keep ролик там, где он = подложке, стирает здание (снос B).
// Герои, чей прямоугольник под шоу, плавно гаснут (собака не «телепортируется»): шоу смешивает свой кусок поверх того, что сейчас
// показывают герои. Время показа — от часов движка; __e2.show(i, sec) в проверках ставит показ на секунду (ролик встаёт на свой кадр).
// Перенесено из e1.62 (showVideo e1.50–e1.57, камера e1.43, SHOW_TOD e1.45) без изменения формул — сверка: tools/stanok_show.mjs.
//
// Тип fx — шоу из самого рисунка (fx.items e1.37–e1.53, кадры D, E, F Погоса). Кодом ничего не рисуется:
//   grade — обработка пикселей сцены в шейдере (viewer.js showGrade e1.40–e1.43: candles, doorlight, cinema) + огни рисунка pix (flame,
//           halo — pixFx e1.40–e1.43: меняются яркость и выборка пикселей Gemini в рамке огня). Формулы — без изменений. Шейдер ветвится
//           по числу кадра shw.x: не идёт шоу — ни одной лишней выборки (кода нет и у зданий без шоу fx).
//   letters — резьба надписи из атласов Gemini (details.js fxWrite e1.52 + fxBlaze e1.53: те же операции холста — маска по карте времени,
//           шум огня с постоянным зерном, ореол — уменьшенная копия); у e1.62 слои клались CSS-смешиванием поверх WebGL, здесь — тем же
//           смешиванием в той же сцене (проход over, как радуга): groove — multiply, light / огонь / ореол — screen. Холсты слоёв — вдвое мельче атласа (атлас ×3 к кадру).
//   image — картинка Gemini во весь кадр (призрак F, fxImageDraw e1.42–e1.46) проявляется поверх сцены; glow — та же картинка «экраном»; ночью — в тон ночи.
// Время огней pix — время неба (sky.state.t: у e1.62 и облака рисунка, и огни шли от одних часов pixT; паритет ставит его снаружи).
E2.effect({
  name: 'show',
  low: 'on',
  frameUniforms: [['vec4', 'shw']],     // шоу fx кадра: вид обработки (2 candles, 4 doorlight, 5 cinema), секунда окна, длина окна, проявление
  KIND: { candles: 2, doorlight: 4, cinema: 5 },
  PIXK: { flame: 5, halo: 7 },
  // закат/ночь (e2.0.23): «ролик ≠ рисунку» — по картинкам, размытым на blur px (дрожь штриха Veo не в счёт), доля «пиксель ролика» — плавно по lim
  RELIGHT_LP: { blur: 3, lim: [14, 36] },
  // ночь (e2.0.25, отзыв Нарека 20.11 на e2.0.23 «в „Ожить“ ночью всё ещё тень»): новое из ролика ночью — без дневной светотени ролика.
  // blur — крупная яркость ролика (px кадра), по ней снимается солнце; k — сила (0 — как e2.0.23, 1 — ровный свет); cap — доля тона выше медианы
  // fill, fillLim — сплошность нового: размытие доли «нового» (px кадра) и порог её
  NIGHT_FLAT: { blur: 14, k: 1.0, lim: [0.5, 2.4], cap: 1.1, fill: 7, fillLim: [0.3, 0.6] },
  ORAD: 32,     // e2.0.26: тон нового из ролика — по окружению вне старого здания, растянутый на столько точек кадра (onState, Ro)
  KEYS: { all: 0, water: 1, white: 2, warm: 3, dark: 4 },
  // e2.0.26: размытие (как actors.blur: два прохода скользящего среднего) на сетке вдвое реже — ch каналов, радиус rad в точках кадра.
  // Для крупных карт (тон, доля «нового»): вчетверо меньше точек; читается ближайшей точкой сетки (p → (y>>1, x>>1)).
  // рамка маски шоу (+ поле BBM px кадра на размытия) и номер точки сетки lp2 внутри неё для каждой точки маски: ночные карты шоу считаются
  // только в рамке (маска шоу A — колокольня — малая часть куска: размытия по всему куску делали ночь ×9 дня). Один раз на кадр.
  BBM: 32,
  ib: function (st) {
    if (st.ibb && st.ibb.length === st.idx.length) return st.ibb;
    var w = st.w, x0 = w, y0 = st.h, x1 = 0, y1 = 0, k, p, x, y;
    for (k = 0; k < st.idx.length; k++) { p = st.idx[k]; x = p % w; y = p / w | 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    var M = this.BBM; st.bb = [Math.max(0, x0 - M), Math.max(0, y0 - M), Math.min(w, x1 + 1 + M), Math.min(st.h, y1 + 1 + M)];
    var w2 = (st.bb[2] - st.bb[0] + 1) >> 1, r = new Int32Array(st.idx.length);
    for (k = 0; k < r.length; k++) { p = st.idx[k]; r[k] = (((p / w | 0) - st.bb[1]) >> 1) * w2 + (((p % w) - st.bb[0]) >> 1); }
    return (st.ibb = r);
  },
  i2: function (st) {   // для каждой точки маски шоу (st.idx) — номер точки сетки lp2 (вдвое реже); считается один раз
    if (st.i2 && st.i2.length === st.idx.length) return st.i2;
    var w = st.w, w2 = (w + 1) >> 1, r = new Int32Array(st.idx.length);
    for (var k = 0; k < r.length; k++) { var p = st.idx[k]; r[k] = ((p / w | 0) >> 1) * w2 + ((p % w) >> 1); }
    return (st.i2 = r);
  },
  lp2: function (a, W, H, ch, rad, bx) {     // bx — [x0, y0, x1, y1]: только эта рамка картинки W×H (нет — вся)
    var X0 = bx ? bx[0] : 0, Y0 = bx ? bx[1] : 0, w = bx ? bx[2] - bx[0] : W, h = bx ? bx[3] - bx[1] : H;
    var w2 = (w + 1) >> 1, h2 = (h + 1) >> 1, d = new Float32Array(w2 * h2 * ch), t = new Float32Array(w2 * h2 * ch), r = Math.max(1, Math.round(rad / 2)), x, y, c, k;
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) for (c = 0; c < ch; c++) d[((y >> 1) * w2 + (x >> 1)) * ch + c] += a[((Y0 + y) * W + X0 + x) * ch + c] * 0.25;
    if (w & 1) for (y = 0; y < h2; y++) for (c = 0; c < ch; c++) d[(y * w2 + w2 - 1) * ch + c] *= 2;
    if (h & 1) for (x = 0; x < w2; x++) for (c = 0; c < ch; c++) d[((h2 - 1) * w2 + x) * ch + c] *= 2;
    for (var pass = 0; pass < 2; pass++) {
      for (y = 0; y < h2; y++) for (c = 0; c < ch; c++) { var s = 0, n = 0; for (k = 0; k <= r && k < w2; k++) { s += d[(y * w2 + k) * ch + c]; n++; }
        for (x = 0; x < w2; x++) { t[(y * w2 + x) * ch + c] = s / n; var ad = x + r + 1, rm = x - r; if (ad < w2) { s += d[(y * w2 + ad) * ch + c]; n++; } if (rm >= 0) { s -= d[(y * w2 + rm) * ch + c]; n--; } } }
      for (x = 0; x < w2; x++) for (c = 0; c < ch; c++) { s = 0; n = 0; for (k = 0; k <= r && k < h2; k++) { s += t[(k * w2 + x) * ch + c]; n++; }
        for (y = 0; y < h2; y++) { d[(y * w2 + x) * ch + c] = s / n; ad = y + r + 1; rm = y - r; if (ad < h2) { s += t[(ad * w2 + x) * ch + c]; n++; } if (rm >= 0) { s -= t[(rm * w2 + x) * ch + c]; n--; } } }
    }
    return { d: d, w: w2, h: h2 };
  },
  init: function (cfg) { this.B = cfg; this.C = cfg.effects.show; this.run = null; this.stod = { on: false, base: 0 }; this.cam = { k: 0, C: null, fr: -1 }; this.btnOn = null; this.shade = null; },
  // сколько огней pix держит шейдер (наибольшее у кадров с шоу fx); нет ни одной обработки — шейдер шоу не нужен вовсе
  pn: function (cfg) {
    var n = 0, any = false;
    cfg.frames.forEach(function (f) { var s = f.effects.show; if (s && s.type === 'fx' && s.grade) { any = true; n = Math.max(n, (s.pix || []).length); } });
    return any ? n : -1;
  },
  glsl: function (cfg, opts) {
    var N = this.pn(cfg), glf = E2.glf;
    if (N < 0 || !(opts && opts.fx)) return null;     // код шоу fx — только во второй программе сцены (core/stage.js, вариант fx)
    var FW = cfg.look.frameSize[0], FH = cfg.look.frameSize[1];
    var funcs = [];
    if (N > 0) funcs.push([
      'uniform vec4 uShPix[' + (3 * N) + '];',
      'uniform vec2 uShPixNT;',     // число огней кадра шоу, время огней (с)
      'float showKey(float kk, float lo, float hi, vec3 c) {',   // маска из цвета самого рисунка (pixKey e1.40)
      '  float lum = dot(c, vec3(0.299, 0.587, 0.114));',
      '  if (kk < 0.5) return 1.0;',
      '  if (kk < 1.5) return smoothstep(lo, hi, c.b - c.r) * smoothstep(0.30, 0.45, lum);',
      '  if (kk < 2.5) return smoothstep(lo, hi, lum) * (1.0 - smoothstep(0.10, 0.24, max(max(c.r, c.g), c.b) - min(min(c.r, c.g), c.b)));',
      '  if (kk < 3.5) return smoothstep(lo, hi, lum) * smoothstep(0.08, 0.18, c.r - c.b);',
      '  return 1.0 - smoothstep(lo, hi, lum);',
      '}',
      // pixFx e1.40–e1.43, виды flame и halo: сдвиг выборки (px кадра), множитель яркости, тёплый свет вокруг огней; q — точка кадра, c — цвет рисунка в ней
      'vec4 showPix(vec2 q, vec3 c, vec4 show) {',
      '  vec2 off = vec2(0.0); float gain = 1.0, warm = 0.0, t = uShPixNT.y;',
      '  vec2 W = vec2(' + glf(FW) + ', ' + glf(FH) + '), qp = q * W;',
      '  for (int i = 0; i < ' + N + '; i++) {',
      '    if (float(i) >= uShPixNT.x) break;',
      '    vec4 G = uShPix[3 * i];',
      '    vec4 K = uShPix[3 * i + 1];',
      '    vec4 P = uShPix[3 * i + 2];',
      '    vec2 bs = (G.zw - G.xy) * W, bp = (qp - G.xy * W) / bs;',
      '    float inb = step(0.0, bp.x) * step(bp.x, 1.0) * step(0.0, bp.y) * step(bp.y, 1.0) * smoothstep(0.0, 4.0, min(min(bp.x, 1.0 - bp.x) * bs.x, min(bp.y, 1.0 - bp.y) * bs.y));',
      '    if (K.x > 4.5 && K.x < 5.5) {',   // flame: мерцание огня P.x, частота P.y; P.z — радиус тёплого света (px), P.w — очередь
      '      float on = 1.0, sk = 0.0;',
      '      float grow = 1.0; vec2 ell = vec2(1.0);',
      '      if (show.x > 1.5 && show.x < 2.5) { sk = show.w; on = smoothstep(1.4 + 0.85 * P.w, 2.1 + 0.85 * P.w, show.y); }',
      '      if (show.x > 3.5 && show.x < 4.5) { sk = show.w; on = smoothstep(0.8 + 0.6 * P.w, 2.0 + 0.6 * P.w, show.y); grow = mix(0.25, 1.0, smoothstep(0.08, 0.55, show.y / max(show.z, 0.1))); ell = vec2(1.0, 0.62); }',
      '      vec2 cc = (G.xy + G.zw) * 0.5 * W; vec2 dd = (qp - cc) * ell / (P.z * grow);',
      '      warm += sk * on * exp(-dot(dd, dd) * 1.6) * 0.75;',
      '      if (inb < 0.002) continue;',
      '      float m = inb * showKey(K.y, K.z, K.w, c), fi = float(i);',
      '      float fl = sin(t * P.y * 6.3 + fi * 1.7) * 0.6 + sin(t * P.y * 10.7 + fi * 3.1) * 0.4;',
      '      off.x += m * 0.6 * sin(t * P.y * 4.1 + fi + bp.y * 3.0) * (1.0 - bp.y);',
      '      gain *= 1.0 + m * (P.x * fl + sk * (mix(-0.55, 0.9, on)));',
      '      continue;',
      '    }',
      '    if (K.x > 6.5 && K.x < 7.5) {',   // halo: фреска мягко светится в шоу candles (P.x сила, P.y радиус свечения px, P.z с — когда загорается)
      '      float on = 0.0;',
      '      if (show.x > 1.5 && show.x < 2.5) on = show.w * smoothstep(P.z, P.z + 2.2, show.y) * (1.0 - smoothstep(show.z - 3.5, show.z - 1.0, show.y));',
      '      if (on < 0.002) continue;',
      '      vec2 dq = max(max(G.xy * W - qp, qp - G.zw * W), 0.0); float hl = exp(-dot(dq, dq) / (P.y * P.y));',
      '      float pul = 1.0 + 0.06 * sin(t * 1.3 + float(i) * 2.0);',
      '      gain *= 1.0 + on * P.x * pul * (0.45 * inb + 0.3 * hl);',
      '      warm += on * P.x * hl * 0.10;',
      '      continue;',
      '    }',
      '  }',
      '  return vec4(off / W, gain, warm);',
      '}'
    ].join('\n'));
    funcs.push([   // showGrade e1.40–e1.43 (виды 2 candles, 4 doorlight, 5 cinema); wl — тёплый свет огней в точке
      'vec3 showGrade(vec3 c, vec2 q, vec4 show, float wl) {',
      '  float k = show.y / max(show.z, 0.1), e = show.w, lum = dot(c, vec3(0.299, 0.587, 0.114));',
      '  if (show.x > 3.5 && show.x < 4.5) {',   // doorlight (D): чуть темнеет к вечеру, свет свечей из двери заливает снег
      '    c *= 1.0 - 0.32 * e * smoothstep(0.03, 0.35, k) * (1.0 - smoothstep(0.85, 1.0, k));',
      '    c *= 1.0 + vec3(1.05, 0.58, 0.18) * wl * 1.9;',
      '  } else if (show.x > 4.5 && show.x < 5.5) {',   // cinema (F): кадр темнеет и выцветает (виньетка как в кино); на выходе цвет возвращается
      '    c = mix(c, vec3(lum) * vec3(0.95, 1.0, 1.07), 0.85 * e);',
      '    vec2 vq = q - 0.5;',
      '    c *= (1.0 - 0.5 * e) * (1.0 - 0.55 * e * smoothstep(0.06, 0.42, dot(vq, vq)));',
      '  } else {',   // candles (E): сумрак и серость, свечи загораются, стены теплеют, фрески наливаются цветом; длинное шоу (> 20 с) — цвет раньше
      '    float lk = show.z > 20.0 ? 1.0 : 0.0;',
      '    float col = mix(smoothstep(0.42, 0.85, k), smoothstep(0.24, 0.46, k), lk), dark = e * (1.0 - mix(smoothstep(0.50, 0.90, k), smoothstep(0.28, 0.50, k), lk));',
      '    c = mix(c, vec3(lum) * vec3(1.03, 1.0, 0.95), e * (1.0 - col));',
      '    c *= 1.0 - 0.55 * dark;',
      '    c *= 1.0 + vec3(0.95, 0.55, 0.18) * wl;',
      '  }',
      '  return c;',
      '}'
    ].join('\n'));
    var g = { funcs: funcs.join('\n'), night: '  if (shw.x > 0.5) c = showGrade(c, uv, shw, ' + (N > 0 ? 'mix(spx.w, spxb.w, b.a)' : '0.0') + ');' };   // после ночного рисунка, до погоды — как у e1.62
    if (N > 0) {
      g.uv = [   // огни: сдвиг выборки земли и слоя здания (после наклона и ветра — как у e1.62)
        '  vec4 spx = vec4(0.0, 0.0, 1.0, 0.0), spxb = vec4(0.0, 0.0, 1.0, 0.0);',
        '  if (shw.x > 0.5) {',
        '    spx = showPix(pc, bgT(bg, atl, pc).rgb, shw); pc = clamp(pc + spx.xy, 0.0, 1.0);',
        '    vec4 shb0 = texture2D(bld, pb); if (shb0.a > 0.02) { spxb = showPix(pb, shb0.rgb / shb0.a, shw); pb += spxb.xy; }',
        '  }'
      ].join('\n');
      g.base = '  if (shw.x > 0.5) { c = b.rgb * spxb.z + (c - b.rgb) * spx.z; b.rgb *= spxb.z; }';   // = земля × яркость огней земли, здание × своих (e1.62: до смешения)
      g.tod = '  if (shw.x > 0.5 && nk > 0.001) cn = texture2D(nb, pb).rgb * spxb.z * bn + texture2D(ng, pc).rgb * spx.z * (1.0 - bn);';   // ночной рисунок — с той же яркостью огней
    }
    return g;
  },
  upload: function (G, entry, r) {
    var sh = entry.cfg.effects.show;
    if (sh && sh.type === 'fx') { this.uploadFx(entry, sh); return; }
    if (!sh || sh.type !== 'video' || !sh.video) return;
    var S = sh.video, W = r.w, H = r.h;
    var x0 = Math.max(0, Math.floor(S.rect[0] * W)), y0 = Math.max(0, Math.floor(S.rect[1] * H)), x1 = Math.min(W, Math.ceil(S.rect[2] * W)), y1 = Math.min(H, Math.ceil(S.rect[3] * H));
    var w = x1 - x0, h = y1 - y0;
    if (w < 2 || h < 2) return;
    var pm = r.bldPm, gs = r.ground4 || r.ground, gc = r.ground4 ? 4 : 3, base = new Uint8Array(w * h * 4), ref = null, gref = null;
    for (var y = 0; y < h; y++) base.set(pm.subarray(((y0 + y) * W + x0) * 4, ((y0 + y) * W + x0 + w) * 4), y * w * 4);
    if (S.diff) {      // рисунок в рамке (здание поверх земли) — с ним сравнивается кадр ролика; gref — подложка
      ref = new Uint8Array(w * h * 3);
      for (y = 0; y < h; y++) for (var x = 0; x < w; x++) { var o = (y0 + y) * W + x0 + x, q = (y * w + x) * 3, ab = pm[o * 4 + 3] / 255; for (var c = 0; c < 3; c++) ref[q + c] = pm[o * 4 + c] + gs[o * gc + c] * (1 - ab); }
      if (!S.keep) { gref = new Uint8Array(w * h * 3); for (y = 0; y < h; y++) for (x = 0; x < w; x++) { o = (y0 + y) * W + x0 + x; q = (y * w + x) * 3; for (c = 0; c < 3; c++) gref[q + c] = gs[o * gc + c]; } }
    }
    var D = new Uint8Array(w * h * 3), gd = new Uint8Array(w * h * 3);     // день в рамке (здание поверх земли) и земля — для тона в закатный и ночной рисунок (e2.0.20)
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) { o = (y0 + y) * W + x0 + x; q = (y * w + x) * 3; ab = pm[o * 4 + 3] / 255; for (c = 0; c < 3; c++) { gd[q + c] = gs[o * gc + c]; D[q + c] = Math.min(255, pm[o * 4 + c] + gs[o * gc + c] * (1 - ab)); } }
    var st = { cfg: S, sh: sh, x0: x0, y0: y0, w: w, h: h, W: W, base: base, ref: ref, gref: gref, D: D, gd: gd, versions: {}, dlo: S.diff ? S.diff[0] : 0, dk: S.diff ? 1 / Math.max(1, S.diff[1] - S.diff[0]) : 0,
      out: new Uint8Array(w * h * 4), vis: 0, vT: -1, vdata: null, idx: null, al: null, dirty: false, active: false, want: -1, pending: false,
      eraseRow: S.eraseV == null ? 1e9 : Math.round(S.eraseV * H) - y0 };
    var A = (entry.cfg.effects.actors || {}).list || [];
    st.overlap = A.some(function (a) { return a.underShow !== false && a.rect[0] < S.rect[2] && a.rect[2] > S.rect[0] && a.rect[1] < S.rect[3] && a.rect[3] > S.rect[1]; });
    var mi = new Image(); mi.crossOrigin = 'anonymous';
    mi.onload = function () {
      E2.safe('show mask', function () {
        var cv = document.createElement('canvas'); cv.width = w; cv.height = h; var cx = cv.getContext('2d', { willReadFrequently: true }); cx.drawImage(mi, 0, 0, w, h);
        var d = cx.getImageData(0, 0, w, h).data, n = 0, k = 0, i;
        for (i = 0; i < w * h; i++) if (d[i * 4] > 2) n++;
        var idx = new Int32Array(n), al = new Float32Array(n);
        for (i = 0; i < w * h; i++) if (d[i * 4] > 2) { idx[k] = i; al[k] = d[i * 4] / 255; k++; }
        st.idx = idx; st.al = al;
      });
    };
    mi.onerror = function () { E2.err('show', S.mask + ' не загрузилась'); st.bad = true; };
    mi.src = entry.cfg.files[S.mask];
    st.files = entry.cfg.files;
    entry.show = st;
  },
  // Шоу ночью и на закате (e2.0.20, отзыв Нарека 19.11: «шоу должно идти в текущем времени суток»). Ролик шоу снят из дневного рисунка и пишется
  // в дневной слой здания — в закатный и ночной рисунок он ложится ТОНОМ, как герои (fx/actors.js): версия + (день после ролика − день) × (версия / день,
  // размыто). Снос (стирание здания) ночью виден сам: альфа слоя здания падает, шейдер берёт ночную землю.
  onState: function (G, entry, kind, r) {
    var st = entry.show, A = E2.fxGet('actors');
    if (!st || !A || (kind !== 'sunset' && kind !== 'night')) return;
    var src = kind === 'night' ? (r.full4 || r.full) : r.full, ch = (kind === 'night' && r.full4) ? 4 : 3, w = st.w, h = st.h, n = w * h, W = st.W;
    if (!src) return;
    var base = new Uint8Array(n * ch), ver = new Float32Array(n * 3), day = new Float32Array(n * 3);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var o = ((st.y0 + y) * W + st.x0 + x) * ch, q = y * w + x;
      for (var c = 0; c < ch; c++) base[q * ch + c] = src[o + c];
      for (c = 0; c < 3; c++) { ver[q * 3 + c] = src[o + c]; day[q * 3 + c] = st.D[q * 3 + c]; }
    }
    var R = new Float32Array(n * 3), bv = A.blur(ver, w, h, A.C.toneBlurPx), bd = A.blur(day, w, h, A.C.toneBlurPx);
    for (var i = 0; i < n * 3; i++) R[i] = E2.clamp(bv[i] / Math.max(bd[i], 8), 0, 1.6);
    // общий тон версии по куску (медиана по каналам) — им ночью освещается НОВОЕ из ролика (e2.0.25, см. compose: NIGHT_FLAT)
    var Rg = [0, 1, 2].map(function (c) { var a = []; for (var j = c; j < n * 3; j += 3 * 7) a.push(R[j]); a.sort(function (u, v) { return u - v; }); return a.length ? a[a.length >> 1] : 1; });
    // e2.0.26 (отзыв Нарека 21.11 на e2.0.25: «после „разрушения“ в шоу остаётся тень здания»): НОВОЕ из ролика (небо на месте снесённой
    // церкви, новое здание) тонировалось местным R — отношением «версия / день» самой церкви (ночью она светлее неба: фонарь, подсветка),
    // и на ночном небе проступал силуэт башен. Тон нового — Ro: то же отношение, но только по точкам вне старого здания (альфа слоя здания
    // днём < 0,1), растянутое внутрь силуэта нормированным размытием (ORAD px кадра); где снаружи точек нет — общий тон Rg.
    // ?break=show-ghost — e2.0.25 (красный случай G19 «тень снесённого»).
    var m = new Float32Array(n), vm = new Float32Array(n * 3), dm = new Float32Array(n * 3);
    for (i = 0; i < n; i++) { var mo = st.base[i * 4 + 3] < 26 ? 1 : 0; m[i] = mo; for (c = 0; c < 3; c++) { vm[i * 3 + c] = ver[i * 3 + c] * mo; dm[i * 3 + c] = day[i * 3 + c] * mo; } }
    var hm = this.lp2(m, w, h, 1, this.ORAD), hv = this.lp2(vm, w, h, 3, this.ORAD), hdd = this.lp2(dm, w, h, 3, this.ORAD), Ro = new Float32Array(hm.w * hm.h * 3);
    for (i = 0; i < hm.w * hm.h; i++) for (c = 0; c < 3; c++) Ro[i * 3 + c] = hm.d[i] > 0.03 && hdd.d[i * 3 + c] > 1 ? E2.clamp(hv.d[i * 3 + c] / hdd.d[i * 3 + c], 0, 1.6) : Rg[c];
    // земля версии под куском (ночью у шейдера там, где шоу стёрло здание): дневная подложка, переведённая в версию одним тоном, — ночью
    // светлее настоящего ночного неба вокруг; днём это прячет дневная обработка неба, ночью — нет: «тень снесённого». Шоу пишет её само (compose).
    var gs = kind === 'night' ? (r.ground4 || r.ground) : r.ground, gch = (kind === 'night' && r.ground4) ? 4 : 3, gbase = null;
    if (gs) { gbase = new Uint8Array(n * gch); for (y = 0; y < h; y++) for (x = 0; x < w; x++) { var go = ((st.y0 + y) * W + st.x0 + x) * gch, gq = (y * w + x) * gch; for (c = 0; c < gch; c++) gbase[gq + c] = gs[go + c]; } }
    st.versions[kind] = { base: base, ch: ch, R: R, Rg: Rg, Ro: Ro, Rw: hm.w, out: new Uint8Array(n * ch), on: false, gbase: gbase, gch: gch, gout: gbase ? new Uint8ClampedArray(n * gch) : null, gon: false };
    st.dirty = true;
  },
  // вторая программа сцены (с кодом шоу fx): нужна, пока идёт обработка шоу; компилируется заранее, когда зритель встал на кадр с шоу fx
  needsFx: function () { return !!this.shade; },
  warmFx: function (S) { var sh = S.fa && S.fa.cfg.effects.show; return !!(sh && sh.type === 'fx' && sh.grade); },
  has: function (i) { var f = this.B.frames[i]; return !!(f && f.effects.show && f.effects.show.type !== 'none'); },
  pendingNow: function () {
    var f = E2.Frames.get(E2.Stage.frame()), X = f && f.showFx;
    if (X && this.run && this.run.fr === f.idx && !X.bad && X.got < X.need) return 1;     // картинки шоу fx ещё грузятся
    return f && f.show && f.show.pending ? 1 : 0;
  },
  // ---------- тип fx: подготовка кадра ----------
  uploadFx: function (entry, sh) {
    var self = this, PN = Math.max(0, this.pn(this.B)), X = { n: 0, pix: null, need: 0, got: 0, bad: false, L: null, img: null, tex: null };
    if (PN > 0) {     // огни: на огонь 3 vec4 — рамка, вид/маска (вид, ключ, порог от, до), числа вида (как PIX_BUF e1.62)
      X.pix = new Float32Array(12 * PN);
      (sh.pix || []).slice(0, PN).forEach(function (it, j) {
        var g = it.box, pp = (it.p || []).concat([0, 0, 0, 0]).slice(0, 4);
        X.pix.set([g[0], g[1], g[2], g[3], self.PIXK[it.kind] || 0, self.KEYS[it.key || 'all'] || 0, it.lo == null ? 0 : it.lo, it.hi == null ? 1 : it.hi, pp[0], pp[1], pp[2], pp[3]], 12 * j);
      });
      X.n = Math.min((sh.pix || []).length, PN);
    }
    var load = function (name, cb) {
      X.need++;
      var im = new Image(); im.crossOrigin = 'anonymous';
      im.onload = function () { E2.safe('show ' + name, function () { cb(im); }); X.got++; };
      im.onerror = function () { E2.err('show', name + ' не загрузилась'); X.bad = true; };
      im.src = entry.cfg.files[name];
    };
    if (sh.letters) { X.L = { im: {}, S: null }; ['groove', 'light', 'time'].forEach(function (k) { load(sh.letters[k], function (im) { X.L.im[k] = im; }); }); }
    if (sh.image) load(sh.image.src, function (im) { X.img = im; });
    entry.showFx = X;
  },
  // окно детали внутри показа (как stepFx e1.62): t [с0, с1] (нет — весь показ), fade [вход, выход]; null — детали сейчас нет
  win: function (it, ck, dur) {
    var tw = it.t || [0, dur], tt = ck.t - tw[0], len = tw[1] - tw[0], fd = it.fade || [0.6, 0.9];
    if (tt < 0 || tt > len) return null;
    var a = E2.clamp(Math.min(tt / fd[0], (len - tt) / fd[1]), 0, 1) * (1 - ck.kill);
    return a > 0 ? { tt: tt, len: len, a: a } : null;
  },
  bind: function (gl, U, f, s) {
    var u = U['uShw' + s];
    if (!u) return;
    var v = this.shade && f && this.shade.fr === f.idx ? this.shade.v : null;
    gl.uniform4f(u, v ? v[0] : 0, v ? v[1] : 0, v ? v[2] : 1, v ? v[3] : 0);
  },
  uniforms: function (gl, U, S) {
    if (!U.uShPix) return;
    var f = this.shade ? E2.Frames.get(this.shade.fr) : null, X = f && f.showFx;
    if (X && X.pix) gl.uniform4fv(U.uShPix, X.pix);
    var sky = E2.fxGet('sky');
    gl.uniform2f(U.uShPixNT, X ? X.n : 0, sky ? sky.state.t : (S.still ? 0 : S.t / 1000));
  },
  start: function (i) {
    if (this.run || E2.Stage.fading() || !E2.Frames.get(i) || !this.has(i)) return false;
    var sh = E2.Frames.get(i).cfg.effects.show;
    this.run = { fr: i, t0: E2.Clock.now(), abort: 0, fix: null, len: sh.dur };
    return true;
  },
  // Смена кадра во время шоу (e2.0.20, отзыв Нарека 19.11: «при листании шоу продолжается где-то на фоне»): раньше шоу жило до конца смены кадра,
  // ролик старого кадра не ставился на паузу, а его кусок оставался в слое здания (вернёшься — шоу «застыло»). Теперь core/stage.js на go()
  // зовёт leave(): шоу гаснет сразу и целиком — ролик на паузе, кусок слоя и закат/ночь чистые, герои снова видны, внизу снова «‹ Меню ›».
  leave: function () { if (!E2.brk('show-leave')) this.halt(); },
  halt: function () {
    var R = this.run, self = this;
    if (!R) return false;
    this.run = null; this.shade = null; this.cam.k = 0;
    var f = E2.Frames.get(R.fr), st = f && f.show;
    if (st) E2.safe('show.halt', function () {
      if (st.vid && !st.vid.paused) { try { st.vid.pause(); } catch (e) {} }
      st.vdata = null; st.vT = -1; st.want = -1; st.vis = 0; st.pending = false;
      self.compose(f, st);
    });
    if (f && f.actors && f.actors.showMute) { f.actors.showMute = 0; f.actors.dirty = true; }
    Array.prototype.forEach.call(document.querySelectorAll('[data-show]'), function (b) { b.classList.remove('on'); });
    return true;
  },
  stop: function () { if (this.run && !this.run.abort) { this.run.abort = E2.Clock.now(); return true; } return false; },
  freeze: function (sec) { if (this.run) this.run.fix = sec == null ? null : sec * 1000; return !!this.run; },   // секунда показа; null — снова по часам
  clock: function (now) {
    var R = this.run;
    if (!R) return null;
    return { fr: R.fr, t: ((R.fix != null ? R.fix : now - R.t0)) / 1000, len: R.len, kill: R.abort ? E2.clamp((now - R.abort) / this.C.stopMs, 0, 1) : 0, frozen: R.fix != null };
  },
  step: function (S) {
    var self = this, now = S.t, ck = this.clock(now);
    if (ck && (ck.fr !== E2.Stage.frame() || (!ck.frozen && ck.t >= ck.len) || ck.kill >= 1)) { this.run = null; ck = null; }
    E2.safe('show.tod', function () { self.stepTod(ck, S); });
    this.shade = null;     // шоу fx: обработка пикселей сцены сейчас (вид, секунда окна, длина окна, проявление) — для шейдера
    var shf = ck && !E2.off('show') ? this.B.frames[ck.fr].effects.show : null;
    if (shf && shf.type === 'fx' && shf.grade) { var w = this.win(shf.grade, ck, shf.dur); if (w) this.shade = { fr: ck.fr, v: [this.KIND[shf.grade.kind], w.tt, w.len, w.a] }; }
    [S.fa, S.fb].forEach(function (f) { if (f && f.show) E2.safe('show.video', function () { self.video(f, ck, now); }); });
    // кнопка «Ожить» (шоу) доступна только на кадре с шоу
    var on = this.has(E2.Stage.frame()) && !E2.Stage.fading();
    if (on !== this.btnOn) { this.btnOn = on; Array.prototype.forEach.call(document.querySelectorAll('[data-show]'), function (b) { b.disabled = !on; }); }
    Array.prototype.forEach.call(document.querySelectorAll('[data-show]'), function (b) { var a = !!self.run; if (b.classList.contains('on') !== a) b.classList.toggle('on', a); });
  },
  stepTod: function (ck, S) {   // шоу ведёт время суток (show.tod [[с, p], …]: 0 день, 1 закат, 2.1667 ночь); после показа — плавно назад
    var tod = E2.fxGet('tod'), st = this.stod;
    if (!tod) return;
    var SH = ck && ck.fr === E2.Stage.frame() && !E2.Stage.fading() ? (S.fa.cfg.effects.show || {}) : null, K = SH ? SH.tod : null;
    var T = S.cfg.effects.tod, toT = function (p) { return p <= 1 ? T.daySunsetS * p : T.daySunsetS + T.sunsetNightS * (p - 1); };
    if (K && K.length) {
      if (!st.on) { st.on = true; st.base = tod.state.anim ? tod.state.anim.p1 : tod.state.p; }
      if (tod.state.anim) { st.base = tod.state.anim.p1; tod.state.anim = null; }
      var w = E2.clamp(ck.t / 1.0, 0, 1) * (1 - ck.kill);
      // e2.0.20: шоу идёт в текущем времени суток — ключ времени не отматывает назад (ночью A–C не включают день), только продвигает вперёд
      // (D: день → вечер; ночью D остаётся ночью). Ключ «как есть» — только с причиной needDay. ?break=show-day — старое (шоу делает день).
      var key = this.keyAt(K, ck.t);
      if (!SH.needDay && !E2.brk('show-day')) key = Math.max(key, st.base);
      tod.apply(st.base + (key - st.base) * w);
    } else if (st.on) {
      st.on = false;
      if (Math.abs(tod.state.p - st.base) > 0.002) tod.state.anim = { t0: null, T0: toT(tod.state.p), T1: toT(st.base), p1: st.base };
    }
  },
  keyAt: function (K, t) {
    if (t <= K[0][0]) return K[0][1];
    for (var i = 1; i < K.length; i++) if (t <= K[i][0]) { var a = K[i - 1], b = K[i]; return a[1] + (b[1] - a[1]) * E2.sstep(a[0], b[0], t); }
    return K[K.length - 1][1];
  },
  // камера шоу (наезд): точка кадра at приезжает в точку экрана to, крупнее в zoom раз; t — [наезд от, до, отъезд от, до] с. Только «cover».
  camera: function (S) {
    if (E2.RM) { this.cam.k = 0; return null; }     // e2.0.106: «Уменьшить движение» — шоу идёт без наезда камеры
    var ck = this.clock(S.t), f = S.fa, cs = ck && f && ck.fr === f.idx && !S.fb ? (f.cfg.effects.show || {}).cam : null, C = this.cam;
    if (cs) { C.C = cs; C.fr = ck.fr; C.k = this.camCurve(cs.t, ck.t) * (1 - ck.kill); }
    else if (C.k > 0) C.k = (f && C.fr === f.idx && !S.fb && C.k > 0.003) ? C.k * (1 - E2.lerpK(0.05, S.dt)) : 0;
    return C.k > 0 && C.C ? { at: C.C.at, zoom: C.C.zoom, to: C.C.to, k: C.k } : null;
  },
  camCurve: function (T, t) { var e = function (a, b) { var x = E2.clamp((t - a) / Math.max(0.01, b - a), 0, 1); return x * x * (3 - 2 * x); }; return e(T[0], T[1]) * (1 - e(T[2], T[3])); },
  videoEl: function (st) {
    if (st.vid) return st.vid;
    var vd = document.createElement('video');
    vd.muted = true; vd.defaultMuted = true; vd.loop = false; vd.playsInline = true; vd.preload = 'auto'; vd.crossOrigin = 'anonymous';
    vd.setAttribute('muted', ''); vd.setAttribute('playsinline', ''); vd.setAttribute('webkit-playsinline', '');
    vd.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;opacity:0;pointer-events:none;z-index:-1';
    vd.addEventListener('error', function () { E2.err('show', st.cfg.video + ' не загрузился'); st.bad = true; });
    vd.addEventListener('seeked', function () { st.seekDone = true; });
    document.body.appendChild(vd);
    vd.src = vd.canPlayType('video/mp4; codecs="avc1.4d401f"') ? st.files[st.cfg.video] : st.files[st.cfg.webm];
    st.cv = document.createElement('canvas'); st.cv.width = st.w; st.cv.height = st.h; st.cx = st.cv.getContext('2d', { willReadFrequently: true });
    st.vid = vd;
    return vd;
  },
  video: function (f, ck, now) {
    var st = f.show, C = st.cfg, T = C.t, fd = C.fade, on = !!(ck && ck.fr === f.idx), tgt = 0, want = 0;
    st.pending = false;
    if (on) {
      var t1 = Math.min(T[1], ck.len), kin = E2.clamp((ck.t - T[0]) / Math.max(0.01, fd[0]), 0, 1), kout = E2.clamp((t1 - ck.t) / Math.max(0.01, fd[1]), 0, 1);
      tgt = E2.sstep(0, 1, Math.min(kin, kout)) * (1 - ck.kill); want = ck.t - T[0];
    }
    if (st.bad || E2.off('show')) tgt = 0;
    var mute = f.actors && st.overlap ? tgt : 0;     // герои под шоу плавно гаснут
    if (f.actors && f.actors.showMute !== mute) { f.actors.showMute = mute; f.actors.dirty = true; }
    if (tgt > 0.001 || (on && ck.t >= T[0] - 0.5)) {
      var vd = this.videoEl(st), dur = vd.duration || 0, tw = E2.clamp(want, 0, Math.max(0, dur - 0.05));
      if (E2.Clock.virtual || ck.frozen) {
        if (!vd.paused) { try { vd.pause(); } catch (e) {} }
        if (vd.readyState < 1 || !(dur > 0)) st.pending = true;
        else {
          tw = Math.round(tw * 30) / 30;
          if (tw !== st.want && !vd.seeking) { st.want = tw; st.seekDone = false; try { vd.currentTime = tw; } catch (e) {} }   // перемотка — когда прежняя закончилась
          if (vd.seeking || !st.seekDone || st.want !== tw || vd.readyState < 2) st.pending = true;
          else if (st.vT !== tw) this.grab(st, tw);
        }
      } else if (vd.readyState >= 1) {
        if (vd.paused && want < dur - 0.05) { var pr = vd.play(); if (pr && pr.catch) pr.catch(function () {}); }
        if (!vd.seeking && Math.abs(vd.currentTime - tw) > 0.35) vd.currentTime = tw;
        if (vd.readyState >= 2 && !vd.seeking && vd.currentTime !== st.vT && now - (st.vLast || -1e9) >= 40) { this.grab(st, vd.currentTime); st.vLast = now; }
      }
    } else if (st.vid && !st.vid.paused) { try { st.vid.pause(); } catch (e) {} }
    if (tgt <= 0.001 && !on) { st.vdata = st.vdata && st.vis > 0 ? st.vdata : null; st.vT = -1; st.want = -1; }
    var vis = st.vdata && st.idx ? Math.round(tgt * 50) / 50 : 0;
    if (vis !== st.vis) { st.vis = vis; st.dirty = true; }
    if (!st.dirty) return;
    st.dirty = false;
    this.compose(f, st);
  },
  grab: function (st, t) {
    try { st.cx.drawImage(st.vid, 0, 0, st.w, st.h); st.vdata = st.cx.getImageData(0, 0, st.w, st.h).data; st.vT = t; st.dirty = true; }
    catch (e) { E2.err('show кадр ролика', e); st.bad = true; }
  },
  compose: function (f, st) {   // формулы e1.62 (showvStep): diff — доля «ролик ≠ рисунок», gref — «ролик = подложка» стирает здание
    var o = st.out, vdd = st.vdata, idx = st.idx, al = st.al, rf = st.ref, gr = st.gref, vis = st.vis, k, n;
    o.set(st.base);
    var PS = st.overlap && f.actors;      // под шоу — то, что сейчас показывают герои (собака плавно ложится), а не голый рисунок
    if (PS && PS.out) {
      var ox0 = Math.max(st.x0, PS.x0), ox1 = Math.min(st.x0 + st.w, PS.x0 + PS.w), oy0 = Math.max(st.y0, PS.y0), oy1 = Math.min(st.y0 + st.h, PS.y0 + PS.h);
      for (var yy = oy0; yy < oy1; yy++) for (var xx = ox0; xx < ox1; xx++) {
        var so = ((yy - PS.y0) * PS.w + (xx - PS.x0)) * 4, dso = ((yy - st.y0) * st.w + (xx - st.x0)) * 4;
        o[dso] = PS.out[so]; o[dso + 1] = PS.out[so + 1]; o[dso + 2] = PS.out[so + 2]; o[dso + 3] = PS.out[so + 3];
      }
    }
    if (vis > 0) for (k = 0, n = idx.length; k < n; k++) {
      var p = idx[k], a = al[k] * vis, s4 = p * 4, q = p * 4;
      if (rf) { var p3 = p * 3, dv = Math.max(Math.abs(vdd[s4] - rf[p3]), Math.abs(vdd[s4 + 1] - rf[p3 + 1]), Math.abs(vdd[s4 + 2] - rf[p3 + 2])), kd = (dv - st.dlo) * st.dk; if (kd <= 0 && !gr) continue; a *= kd <= 0 ? 0 : (kd < 1 ? kd * kd * (3 - 2 * kd) : 1); }
      var b1 = 1 - a, ke = 1;
      if (gr && p < st.eraseRow * st.w) { var dg = Math.max(Math.abs(vdd[s4] - gr[p * 3]), Math.abs(vdd[s4 + 1] - gr[p * 3 + 1]), Math.abs(vdd[s4 + 2] - gr[p * 3 + 2])), kg = (dg - st.dlo) * st.dk; ke = kg <= 0 ? 0 : (kg >= 1 ? 1 : kg * kg * (3 - 2 * kg)); }
      if (ke < 1) {   // ролик здесь = подложка → здание стирается на полную силу маски
        var ae = Math.max(a, al[k] * vis * (1 - ke)), be = 1 - ae;
        o[q] = vdd[s4] * ae * ke + o[q] * be; o[q + 1] = vdd[s4 + 1] * ae * ke + o[q + 1] * be; o[q + 2] = vdd[s4 + 2] * ae * ke + o[q + 2] * be; o[q + 3] = 255 * ae * ke + o[q + 3] * be; continue;
      }
      o[q] = vdd[s4] * a + o[q] * b1; o[q + 1] = vdd[s4 + 1] * a + o[q + 1] * b1; o[q + 2] = vdd[s4 + 2] * a + o[q + 2] * b1; o[q + 3] = 255 * a + o[q + 3] * b1;
    }
    var gl = E2.GL.gl();
    gl.activeTexture(gl.TEXTURE0); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.bindTexture(gl.TEXTURE_2D, f.bld);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, st.w, st.h, gl.RGBA, gl.UNSIGNED_BYTE, o);
    // Закатный и ночной рисунок (e2.0.23, отзыв Нарека 19.11 на e2.0.20: «ночью жмёшь „Ожить“ — собака снова прозрачная и с тенью, объекты
    // будто прозрачные, не адаптировано на ночь»). В e2.0.20 ролик шоу клался в версию только ОТЛИЧИЕМ: версия + (день после ролика − день) ×
    // (версия / день). Версия держит рисунок в его позе: всё, что в ролике пришло или сдвинулось (собака, фаэтон, люди, новое здание), ночью
    // = ночной фон + разность — «прозрачное»; где ушло — разность < 0 — тёмный след («тень»). Теперь — как у героев (fx/actors.js, e2.0.20):
    // где день после ролика заметно отличается от дневного рисунка, берётся сам пиксель в тоне версии: (день после ролика) × (версия / день,
    // размыто) — слой непрозрачен ночью так же, как днём; где ролик = рисунку — прежняя формула (ошибка 0 — ровно рисунок версии: ночной штрих,
    // свет фонаря, БЕЗ дневных теней — они есть и в ролике, и в дневном рисунке и в разности сокращаются). «Отличается» — по РАЗМЫТЫМ картинкам
    // (RELIGHT_LP: размытие, порог; потом наибольшее в 3×3): ролик Veo «дрожит» штрихом по всему кадру, и попиксельное отличие (как у героев)
    // переосвещало всю стену — ночью на ней проступали дневные косые солнечные тени и пропадал свет фонаря (G17, «тёмный след» 7,5 %).
    // Новое (здание, собака, фаэтон) отличается и после размытия. Когда шоу погасло — один раз чистый кусок.
    // ?break=show-nightdiff — старое «отличие» e2.0.20 (красный случай G17: прозрачно); ?break=show-relight-px — попиксельное отличие (тени).
    var tod = E2.fxGet('tod'), D = st.D, G = st.gd, AC = E2.fxGet('actors'), px1 = E2.brk('show-relight-px'), self = this;
    var RL = px1 ? (AC ? AC.RELIGHT : [24, 64]) : this.RELIGHT_LP.lim, rk = 1 / (RL[1] - RL[0]), LPR = this.RELIGHT_LP.blur;
    var relight = !E2.brk('show-nightdiff'), dn3 = null, kd3 = null, slow = E2.brk('show-slow');
    ['sunset', 'night'].forEach(function (kv) {
      var Q = st.versions[kv], tex = kv === 'night' ? f.nb : f.sb;
      if (!Q || !tex) return;
      var seen = !!tod && (kv === 'night' ? tod.state.night : tod.state.sun * (slow ? 1 : 1 - tod.state.night)) > 0.002,     // e2.0.26: закат под полной ночью не виден — не считать
          on = vis > 0 && seen && !E2.brk('show-day-only');
      if (!on && !Q.on) return;
      var O = Q.out, B = Q.base, ch = Q.ch, R = Q.R, p, p3, c;
      O.set(B);
      // e2.0.26 (отзыв Нарека 21.11 на e2.0.25: «ночью „Ожить“ — у собаки падает FPS»): карты ниже (день после ролика, «ролик ≠ рисунку»,
      // крупная яркость, сплошность нового) зависят только от кадра ролика и доли показа — считаются раз на кадр ролика (ключ mk), а не на
      // каждый вызов (герои под шоу зовут сборку ~25 раз в секунду сами). Размытия — на сетке вдвое реже (lp2) и по одному каналу, где нужен
      // один: замер e2.0.25 — 207 мс на сборку ночью против 16 мс днём. ?break=show-slow — e2.0.25 (красный случай G19 «шоу ночью»).
      var mk = st.vT + '|' + vis + '|' + (PS ? PS.showMute : 0);
      if (on && !dn3 && !slow && st.mk === mk && st.dn3) { dn3 = st.dn3; kd3 = st.kd3; }
      if (on && !dn3) {     // день после ролика по маске шоу и доля «пиксель ролика» — один раз на обе версии
        st.mk = slow ? null : mk; st.flatK = null;
        var w = st.w, hh = st.h, nn = w * hh, dd = st.dd || (st.dd = new Uint8Array(nn)), dl = st.dl || (st.dl = new Uint8Array(nn));
        dn3 = st.dn3 || (st.dn3 = new Float32Array(nn * 3)); kd3 = st.kd3 || (st.kd3 = new Float32Array(nn));
        dd.fill(0); dl.fill(0);
        var lp = !px1 && !!AC;
        var BB = self.ib(st) && st.bb, IB = st.ibb;
        // A19 (G19 WebKit «Ожить» b ночью ×5,5): dn3 (Float32) ← D (Uint8) — РАЗНЫЕ типы, в WebKit .set идёт поэлементно (как e2.0.27, lessons);
        // D переводится в Float32 один раз на кадр (st.Df), дальше копия одного типа — память. Значения те же (байт → float точно). ?break=show-wkset — по-старому.
        var Ds = E2.brk('show-wkset') ? D : (st.Df || (st.Df = Float32Array.from(D)));
        if (lp) dn3.set(slow ? Ds : Ds.subarray(BB[1] * w * 3, BB[3] * w * 3), slow ? 0 : BB[1] * w * 3);     // вне маски шоу день после ролика = дневной рисунок (размытие у края маски не тянет чужое); e2.0.26 — только строки рамки
        for (k = 0, n = idx.length; k < n; k++) {
          p = idx[k]; p3 = p * 3; var p4 = p * 4, ia = 1 - o[p4 + 3] / 255, mx = 0;
          for (c = 0; c < 3; c++) { var v = o[p4 + c] + G[p3 + c] * ia; dn3[p3 + c] = v; mx = Math.max(mx, Math.abs(v - D[p3 + c])); }
          dd[p] = Math.min(255, mx);
        }
        if (lp && slow) {
          var bD = st.Dlp || (st.Dlp = AC.blur(D, w, hh, LPR)), bN = AC.blur(dn3, w, hh, LPR);
          for (k = 0; k < n; k++) { p = idx[k]; p3 = p * 3; dd[p] = Math.min(255, Math.max(Math.abs(bN[p3] - bD[p3]), Math.abs(bN[p3 + 1] - bD[p3 + 1]), Math.abs(bN[p3 + 2] - bD[p3 + 2]))); }
        } else if (lp) {
          var hD = st.Dlp2 || (st.Dlp2 = self.lp2(D, w, hh, 3, LPR, BB)), hN = self.lp2(dn3, w, hh, 3, LPR, BB);
          for (k = 0; k < n; k++) {
            p = idx[k]; var j3 = IB[k] * 3;
            dd[p] = Math.min(255, Math.max(Math.abs(hN.d[j3] - hD.d[j3]), Math.abs(hN.d[j3 + 1] - hD.d[j3 + 1]), Math.abs(hN.d[j3 + 2] - hD.d[j3 + 2])));
          }
        }
        if (relight) {
          for (k = 0; k < n; k++) { p = idx[k]; var x = p % w, m1 = dd[p]; if (x > 0 && dd[p - 1] > m1) m1 = dd[p - 1]; if (x < w - 1 && dd[p + 1] > m1) m1 = dd[p + 1]; dl[p] = m1; }
          for (k = 0; k < n; k++) {
            p = idx[k]; var m2 = dl[p];
            if (p >= w && dl[p - w] > m2) m2 = dl[p - w];
            if (p + w < nn && dl[p + w] > m2) m2 = dl[p + w];
            var q = E2.clamp((m2 - RL[0]) * rk, 0, 1); kd3[p] = q * q * (3 - 2 * q);
          }
        } else for (k = 0; k < n; k++) kd3[idx[k]] = 0;
      }
      // Ночь (e2.0.25, отзыв Нарека 20.11 на e2.0.23: «в „Ожить“ ночью всё ещё тень»). Пиксель ролика в тоне версии — dv × R — нёс в ночь
      // ДНЕВНОЙ свет ролика: тень портика и колонн, тёмную сторону у башни (солнце Veo), а местный тон R — фонарь и окна снесённой церкви
      // жёлтыми пятнами на колоннах нового здания. Теперь ночью новое = деталь ролика без его крупной светотени: dv × (средняя / крупная
      // яркость ролика)^k (NIGHT_FLAT, размытие blur px кадра) × тон версии, не выше медианы тона куска × cap. Закат — с солнцем, как было.
      // ?break=show-nightsun — e2.0.23 (красный случай G17 «дневная тень ночью»).
      var flat = null, Rg = Q.Rg, NF = self.NIGHT_FLAT;
      if (on && kv === 'night' && relight && !px1 && AC && Rg && !E2.brk('show-nightsun') && !slow && st.flatK === mk && st.flat) flat = st.flat;
      else if (on && kv === 'night' && relight && !px1 && AC && Rg && !E2.brk('show-nightsun') && !slow) {   // e2.0.26: то же на сетке вдвое реже, яркость — один канал
        var nq = st.w * st.h, lu = st.lu || (st.lu = new Float32Array(nq)), W2 = st.w;
        var BX = st.bb;
        for (k = BX[1] * W2; k < BX[3] * W2; k++) lu[k] = 0.299 * dn3[k * 3] + 0.587 * dn3[k * 3 + 1] + 0.114 * dn3[k * 3 + 2];
        var hL = self.lp2(lu, st.w, st.h, 1, NF.blur, BX), sL2 = 0, cL2 = 0;
        flat = st.flat || (st.flat = new Float32Array(nq));
        var I2 = self.ib(st);     // номер точки редкой сетки (в рамке маски) для каждой точки маски (один раз на кадр)
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; if (kd3[p] > 0.5) { sL2 += hL.d[I2[k]]; cL2++; } }
        var Lm2 = cL2 ? sL2 / cL2 : 0;
        var fl2 = hL.d, nh2 = fl2.length;     // «ровный свет» — на той же редкой сетке (степень k — вчетверо реже), потом ближайшей точкой
        for (k = 0; k < nh2; k++) { var qv = Lm2 > 0 ? Lm2 / Math.max(fl2[k], 4) : 1; fl2[k] = E2.clamp(NF.k === 1 ? qv : Math.pow(qv, NF.k), NF.lim[0], NF.lim[1]); }
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; flat[p] = fl2[I2[k]]; }
        var kb1 = st.kb1 || (st.kb1 = new Float32Array(nq)); kb1.fill(0, BX[1] * W2, BX[3] * W2);
        for (k = 0, n = idx.length; k < n; k++) kb1[idx[k]] = kd3[idx[k]];
        var hK = self.lp2(kb1, st.w, st.h, 1, NF.fill, BX), kn2 = st.kn || (st.kn = new Float32Array(nq));
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; var fq2 = (hK.d[I2[k]] - NF.fillLim[0]) / (NF.fillLim[1] - NF.fillLim[0]); fq2 = fq2 < 0 ? 0 : fq2 > 1 ? 1 : fq2; kn2[p] = Math.max(kd3[p], fq2 * fq2 * (3 - 2 * fq2)); }
        st.flatK = mk;
      } else if (on && kv === 'night' && relight && !px1 && AC && Rg && !E2.brk('show-nightsun')) {
        var nn2 = st.w * st.h, bL = AC.blur(dn3, st.w, st.h, NF.blur), sL = 0, cL = 0;
        flat = st.flat || (st.flat = new Float32Array(nn2));
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; if (kd3[p] > 0.5) { p3 = p * 3; sL += 0.299 * bL[p3] + 0.587 * bL[p3 + 1] + 0.114 * bL[p3 + 2]; cL++; } }
        var Lm = cL ? sL / cL : 0;
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; p3 = p * 3; var lb = 0.299 * bL[p3] + 0.587 * bL[p3 + 1] + 0.114 * bL[p3 + 2]; flat[p] = Lm > 0 ? E2.clamp(Math.pow(Lm / Math.max(lb, 4), NF.k), NF.lim[0], NF.lim[1]) : 1; }
        // новое ночью — сплошным куском: где ролик случайно похож на старый рисунок (kd ≈ 0 посреди нового здания), иначе проступала ночная
        // церковь лоскутами (контур её фонаря на колонне). Доля «нового» вокруг (размыто на fill px) ≥ fillLim — точка тоже новая.
        var kb = st.kb || (st.kb = new Float32Array(nn2 * 3)); kb.fill(0);
        for (k = 0, n = idx.length; k < n; k++) kb[idx[k] * 3] = kd3[idx[k]];
        var kbb = AC.blur(kb, st.w, st.h, NF.fill), kn = st.kn || (st.kn = new Float32Array(nn2));
        for (k = 0, n = idx.length; k < n; k++) { p = idx[k]; var fq = E2.clamp((kbb[p * 3] - NF.fillLim[0]) / (NF.fillLim[1] - NF.fillLim[0]), 0, 1); kn[p] = Math.max(kd3[p], fq * fq * (3 - 2 * fq)); }
      }
      var Ro = E2.brk('show-ghost') ? null : Q.Ro, I2o = Ro ? self.i2(st) : null;
      // запись версии: Oc — та же память, что O, с обрезкой 0..255 при записи (без Math.min/max на точку; e2.0.26)
      var Oc = Q.oc || (Q.oc = new Uint8ClampedArray(O.buffer, O.byteOffset, O.length)), KN = flat ? st.kn : kd3, cap0 = Rg[0] * NF.cap, cap1 = Rg[1] * NF.cap, cap2 = Rg[2] * NF.cap;
      if (on) for (k = 0, n = idx.length; k < n; k++) {
        p = idx[k]; p3 = p * 3; var kk = KN[p], pc = p * ch, o3 = Ro ? I2o[k] * 3 : 0;
        for (c = 0; c < 3; c++) {
          var dv = dn3[p3 + c], rq = R[p3 + c], tg = B[pc + c] + (dv - D[p3 + c]) * rq;
          if (kk > 0) {
            var rn = Ro ? Ro[o3 + c] : rq;     // rn — тон нового (e2.0.26)
            if (flat) { var cp = c === 0 ? cap0 : c === 1 ? cap1 : cap2; tg += (dv * flat[p] * (rn < cp ? rn : cp) - tg) * kk; }
            else tg += (dv * rn - tg) * kk;
          }
          Oc[pc + c] = tg;
        }
      }
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, st.w, st.h, ch === 4 ? gl.RGBA : gl.RGB, gl.UNSIGNED_BYTE, O);
      // e2.0.26: земля версии там, где шоу стёрло здание (альфа слоя ниже рисунка) — день после ролика в тоне ОКРУЖЕНИЯ (Ro), а не дневная
      // подложка одним тоном (тень снесённого на ночном небе). Шоу погасло — один раз чистая земля. ?break=show-ghost — как e2.0.25.
      var gtex = kv === 'night' ? f.ng : f.sg;
      if (Q.gbase && gtex && ((on && Ro) || Q.gon)) {
        var GO = Q.gout, gc = Q.gch;
        // e2.0.27: копия через Uint8Array-вид той же памяти. GO.set(Uint8Array) в Uint8ClampedArray — РАЗНЫЕ типы: в WebKit (Safari, iPhone)
        // это поэлементный медленный путь — 30 мс на каждую ночную сборку против 4 в Chrome (замер Playwright WebKit 24.11), «Ожить» ночью ×8 дня
        // только в Safari; один тип — копия памяти (2,7 мс). Значения те же (байт в байт). ?break=show-wkset — как e2.0.26 (для замера).
        if (E2.brk('show-wkset')) GO.set(Q.gbase); else (Q.gu8 || (Q.gu8 = new Uint8Array(GO.buffer, GO.byteOffset, GO.length))).set(Q.gbase);
        if (on && Ro) for (k = 0, n = idx.length; k < n; k++) {
          p = idx[k]; var ba = st.base[p * 4 + 3], oa = o[p * 4 + 3];
          if (ba <= oa) continue;
          var ke2 = (ba - oa) / ba, g3 = I2o[k] * 3, pg = p * gc; p3 = p * 3;
          for (c = 0; c < 3; c++) GO[pg + c] = Q.gbase[pg + c] + (dn3[p3 + c] * Ro[g3 + c] - Q.gbase[pg + c]) * ke2;
        }
        gl.bindTexture(gl.TEXTURE_2D, gtex);
        gl.texSubImage2D(gl.TEXTURE_2D, 0, st.x0, st.y0, st.w, st.h, gc === 4 ? gl.RGBA : gl.RGB, gl.UNSIGNED_BYTE, Q.gu8 || (Q.gu8 = new Uint8Array(GO.buffer, GO.byteOffset, GO.length)));
        Q.gon = !!(on && Ro);
      }
      Q.on = on;
    });
    var was = st.active; st.active = vis > 0;
    if (was && !st.active && f.actors) f.actors.dirty = true;     // шоу кончилось: герои снова пишут свой кусок
  },
  // подпись под шоу (showCaption e1.54): на пике показа (доли 0,3…0,8) — {hy, ru, en}, иначе null. Показывает интерфейс
  caption: function () {
    var ck = this.clock(E2.Clock.now());
    if (!ck || ck.fr !== E2.Stage.frame()) return null;
    var c = this.B.frames[ck.fr].effects.show.caption, p = ck.t / Math.max(0.01, ck.len);
    return c && p >= 0.3 && p <= 0.8 ? c : null;
  },
  // ---------- тип fx: слои поверх сцены (надпись, призрак) — смешиванием в той же сцене ----------
  VS: 'attribute vec2 aPos; attribute vec2 aTex; varying vec2 vT; void main() { vT = aTex; gl_Position = vec4(aPos, 0.0, 1.0); }',
  // uMA.x: 0 — картинка поверх (цвет умножен на альфу; uTint — тон ночи), 1 — «экран», 2 — multiply (белое — без изменений); uMA.y — сила слоя
  FS: 'precision mediump float; varying vec2 vT; uniform sampler2D uTex; uniform vec4 uTint; uniform vec2 uMA; void main() { vec4 t = texture2D(uTex, vT); if (uMA.x > 1.5) { float a = t.a * uMA.y; gl_FragColor = vec4(vec3(1.0 - a) + t.rgb * a, 1.0); } else gl_FragColor = vec4(mix(t.rgb, uTint.rgb * t.a, uTint.a), t.a) * uMA.y; }',
  cvs: function (w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; return { c: c, x: c.getContext('2d', { willReadFrequently: true }) }; },
  tex: function (gl, src, premul, old) {
    var t = old || E2.GL.texture();
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !!premul);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    return t;
  },
  layer: function (gl, tex, a, b, mode, A, tint) {   // a, b — углы на экране (доли 0..1, y вниз)
    if (!(A > 0.002)) return;
    var P = this.ogl, x0 = a[0] * 2 - 1, x1 = b[0] * 2 - 1, y0 = 1 - a[1] * 2, y1 = 1 - b[1] * 2;
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([x0, y0, 0, 0, x1, y0, 1, 0, x0, y1, 0, 1, x1, y1, 1, 1]), gl.DYNAMIC_DRAW);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.uniform2f(P.U.uMA, mode, E2.clamp(A, 0, 1));
    gl.uniform4f(P.U.uTint, tint ? tint[0] : 0, tint ? tint[1] : 0, tint ? tint[2] : 0, tint ? tint[3] : 0);
    if (mode === 2) gl.blendFunc(gl.DST_COLOR, gl.ZERO);
    else if (mode === 1) gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR);
    else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  },
  over: function (gl, S, view) {
    var ck = this.clock(S.t), f = S.fa, sh = f && f.cfg.effects.show, X = f && f.showFx;
    if (!ck || !X || S.fb || ck.fr !== f.idx || X.bad || E2.off('show')) return false;
    var L = sh.letters && X.L && X.L.im.time && X.L.im.groove && X.L.im.light ? this.win(sh.letters, ck, sh.dur) : null;
    var I = sh.image && X.img ? this.win(sh.image, ck, sh.dur) : null;
    if (!L && !I) return false;
    if (!this.ogl) { this.ogl = E2.GL.program(this.VS, this.FS); this.ogl.vbo = gl.createBuffer(); this.ogl.aTex = gl.getAttribLocation(this.ogl.prg, 'aTex'); }
    var P = this.ogl, self = this, drew = false;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.useProgram(P.prg); gl.uniform1i(P.U.uTex, 0);
    gl.enable(gl.BLEND);
    gl.bindBuffer(gl.ARRAY_BUFFER, P.vbo);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 16, 0);
    gl.enableVertexAttribArray(P.aTex); gl.vertexAttribPointer(P.aTex, 2, gl.FLOAT, false, 16, 8);
    if (I) E2.safe('show.image', function () { self.image(gl, f, sh.image, X, I, view); drew = true; });
    if (L) E2.safe('show.letters', function () { drew = self.letters(gl, f, sh.letters, X.L, L, view) || drew; });
    gl.disableVertexAttribArray(P.aTex);
    return true;
  },
  // призрак (fxImageDraw e1.42–e1.46): во весь кадр на дальнем плане, rise — уходит вверх; ночью — холоднее и темнее (source-atop rgba(28,38,72, 0.62·ночь))
  image: function (gl, f, it, X, w, view) {
    if (!X.tex) X.tex = this.tex(gl, X.img, true);
    var tod = E2.fxGet('tod'), nn = tod ? tod.state.night : 0, k = w.tt / w.len, dy = -(it.rise || 0) * k;
    var a0 = view.project(0, dy, 0), a1 = view.project(1, 1 + dy, 0), ae = it.ease ? w.a * w.a * (3 - 2 * w.a) : w.a;
    var tint = nn > 0.02 ? [28 / 255, 38 / 255, 72 / 255, 0.62 * nn] : null;
    this.layer(gl, X.tex, a0, a1, 0, ae * it.alpha * (it.steady ? 1 : 0.9 + 0.1 * Math.sin(w.tt * 2.1)) * (1 - 0.25 * nn), tint);
    if (it.glow) this.layer(gl, X.tex, a0, a1, 1, ae * it.glow, tint);
  },
  // надпись-резьба (fxWrite e1.52 + fxBlaze e1.53): холсты слоёв считаются на секунду показа; слои — на рамку надписи на плане здания
  letters: function (gl, f, it, L, w, view) {
    var S = L.S || (L.S = this.lettersInit(L.im)), Wr = it.write, tt = w.tt, a = w.a;
    var dur = Wr.dur, soft = Wr.soft, p = (tt - Wr.t0) / dur, pq = Math.round(p * 600) / 600;
    if (pq !== S.p && !(S.p > 1 + soft * 6 && p > 1 + soft * 6)) {   // карта открытия меняется только пока идёт письмо
      S.p = pq; var T2 = S.T, md = S.mi.data, fd = S.fi.data, sf = 1 / soft, ff = 1 / (soft * 5);
      for (var k = 0, n = T2.length; k < n; k++) {
        var tv = T2[k], r = 0, fq = 0;
        if (tv < 255) { var e = pq - tv / 254; r = e <= 0 ? 0 : (e >= soft ? 1 : e * sf); fq = e <= 0 ? 0 : Math.max(0, 1 - e * ff) * r; }
        md[k * 4 + 3] = r * 255; fd[k * 4 + 3] = fq * 255;
      }
      S.mk.x.putImageData(S.mi, 0, 0); S.fk.x.putImageData(S.fi, 0, 0);
      [[S.o1, S.gr, S.mk], [S.o2, S.li, S.mk], [S.o3, S.li, S.fk]].forEach(function (Q) {
        var o = Q[0].x; o.globalCompositeOperation = 'source-over'; o.clearRect(0, 0, S.hw, S.hh); o.drawImage(Q[1].c, 0, 0);
        o.globalCompositeOperation = 'destination-in'; o.imageSmoothingEnabled = true; o.drawImage(Q[2].c, 0, 0, S.hw, S.hh); o.globalCompositeOperation = 'source-over';
      });
      S.texM = this.tex(gl, S.o1.c, false, S.texM);
    }
    if (p <= 0) return false;
    var key = tt + ':' + a;
    if (key !== S.key) {     // слой «экран»: светлая кромка, свежий скол, огонь букв, ореол (операция lighter — как у e1.62)
      S.key = key;
      var o = S.sc.x;
      o.save(); o.globalCompositeOperation = 'source-over'; o.globalAlpha = 1; o.clearRect(0, 0, S.sc.c.width, S.sc.c.height);
      o.globalCompositeOperation = 'lighter';
      o.globalAlpha = E2.clamp(a * it.lightK, 0, 1); o.drawImage(S.o2.c, S.px, S.py);
      o.globalAlpha = E2.clamp(a * Wr.front, 0, 1); o.drawImage(S.o3.c, S.px, S.py);
      if (it.blaze) this.blaze(it.blaze, S, tt, a, o);
      o.restore();
      S.texS = this.tex(gl, S.sc.c, true, S.texS);
    }
    var R = it.rect, dB = f.kd[1], a0 = view.project(R[0], R[1], dB), a1 = view.project(R[2], R[3], dB);
    var ex = (a1[0] - a0[0]) / S.hw * S.px, ey = (a1[1] - a0[1]) / S.hh * S.py;
    this.layer(gl, S.texS, [a0[0] - ex, a0[1] - ey], [a1[0] + ex, a1[1] + ey], 1, 1);     // у e1.62 слой screen лежал под multiply
    this.layer(gl, S.texM, a0, a1, 2, a);
    return true;
  },
  lettersInit: function (im) {
    var tm = im.time, w = tm.width, h = tm.height, hw = Math.max(1, Math.round(w / 2)), hh = Math.max(1, Math.round(h / 2)), q;
    var tc = this.cvs(hw, hh); tc.x.imageSmoothingEnabled = false; tc.x.drawImage(tm, 0, 0, hw, hh);   // без сглаживания: время у края буквы не смешивается с «пусто»
    var td = tc.x.getImageData(0, 0, hw, hh).data, T = new Uint8Array(hw * hh);
    for (q = 0; q < T.length; q++) T[q] = td[q * 4];
    var S = { T: T, w: w, h: h, hw: hw, hh: hh, mk: this.cvs(hw, hh), fk: this.cvs(hw, hh), o1: this.cvs(hw, hh), o2: this.cvs(hw, hh), o3: this.cvs(hw, hh), gr: this.cvs(hw, hh), li: this.cvs(hw, hh), p: -9, key: null };
    S.gr.x.imageSmoothingEnabled = true; S.gr.x.drawImage(im.groove, 0, 0, hw, hh);
    S.li.x.imageSmoothingEnabled = true; S.li.x.drawImage(im.light, 0, 0, hw, hh);
    S.mi = S.mk.x.createImageData(hw, hh); S.fi = S.fk.x.createImageData(hw, hh);
    for (q = 0; q < T.length; q++) { S.mi.data[q * 4] = S.mi.data[q * 4 + 1] = S.mi.data[q * 4 + 2] = 255; S.fi.data[q * 4] = S.fi.data[q * 4 + 1] = S.fi.data[q * 4 + 2] = 255; }
    // ореол огня (e1.53): уменьшенная копия свечения с полем вокруг — слой «экран» шире рамки надписи на это поле
    S.hcw = Math.max(2, Math.round(w / 8)); S.hch = Math.max(2, Math.round(h / 8)); S.hp = Math.round(S.hcw * 0.12) + 2;
    S.px = Math.ceil(S.hp * hw / S.hcw); S.py = Math.ceil(S.hp * hh / S.hch);
    S.sc = this.cvs(hw + 2 * S.px, hh + 2 * S.py);
    return S;
  },
  blaze: function (Z, S, tt, a, bs) {   // fxBlaze e1.53: буквы разгораются по карте времени письма (rise с), горят (hold), гаснут (out)
    var ri = Z.rise, ho = Z.hold, ou = Z.out, e = tt - Z.t0, q;
    if (e <= 0) return;
    var bz = function (x) { x = E2.clamp(x, 0, 1); return x * x * (3 - 2 * x); };
    var lv = e > ri + ho ? 1 - bz((e - ri - ho) / ou) : 1; if (lv <= 0.002) return;
    var w = S.hw, h = S.hh;
    if (!S.bz) {
      var gc = this.cvs(w, h); gc.x.drawImage(S.gr.c, 0, 0); var gd = gc.x.getImageData(0, 0, w, h), dd = gd.data;
      for (q = 0; q < w * h; q++) {
        var Lm = (dd[q * 4] * 0.3 + dd[q * 4 + 1] * 0.59 + dd[q * 4 + 2] * 0.11) / 255, m = E2.clamp((0.94 - Lm) * 2.2, 0, 1), m2 = m * m;
        dd[q * 4] = 255 * m; dd[q * 4 + 1] = (70 + 120 * m2 * m2) * m; dd[q * 4 + 2] = (12 + 45 * m2 * m2) * m; dd[q * 4 + 3] = 255;   // глубже — желтее, края — оранжевые
      }
      gc.x.putImageData(gd, 0, 0);
      var nw = 48, nh = 36, nc = this.cvs(nw, nh), nd = nc.x.createImageData(nw, nh), sd = 1234567;   // шум с постоянным зерном (урок s27) — тот же огонь, что у e1.62
      for (q = 0; q < nw * nh; q++) { sd = (sd * 1103515245 + 12345) % 2147483648; var nv = 115 + sd / 2147483648 * 140; nd.data[q * 4] = nd.data[q * 4 + 1] = nd.data[q * 4 + 2] = nv; nd.data[q * 4 + 3] = 255; }
      nc.x.putImageData(nd, 0, 0);
      var n2 = this.cvs(nw, nh * 2); n2.x.drawImage(nc.c, 0, 0); n2.x.drawImage(nc.c, 0, nh);   // по вертикали без шва: едет вверх по кругу
      var hs = this.cvs(Math.max(2, Math.round(S.w / 48)), Math.max(2, Math.round(S.h / 48))); hs.x.imageSmoothingEnabled = true; hs.x.drawImage(gc.c, 0, 0, hs.c.width, hs.c.height);
      var hc = this.cvs(S.hcw + 2 * S.hp, S.hch + 2 * S.hp); hc.x.imageSmoothingEnabled = true; hc.x.drawImage(hs.c, S.hp, S.hp, S.hcw, S.hch);
      S.bz = { fc: gc, n2: n2, hc: hc, ig: this.cvs(w, h), o4: this.cvs(w, h), p: -9 };
      S.bz.igd = S.bz.ig.x.createImageData(w, h);
      for (q = 0; q < w * h; q++) { S.bz.igd.data[q * 4] = S.bz.igd.data[q * 4 + 1] = S.bz.igd.data[q * 4 + 2] = 255; }
    }
    var B = S.bz, fp = e / ri, fq = Math.round(fp * 240) / 240;
    if (fq !== B.p && !(B.p > 1.2 && fq > 1.2)) {   // огонь бежит по надписи в том же порядке, в каком её резали
      B.p = fq; var T = S.T, g2 = B.igd.data, wd = 0.12;
      for (var k = 0, n = T.length; k < n; k++) { var tv = T[k], rr = 0; if (tv < 255) { var ee = (fq * (1 + wd) - tv / 254) / wd; rr = ee <= 0 ? 0 : (ee >= 1 ? 1 : ee * ee * (3 - 2 * ee)); } g2[k * 4 + 3] = rr * 255; }
      B.ig.x.putImageData(B.igd, 0, 0);
    }
    var o = B.o4.x, fl = 0.84 + 0.09 * Math.sin(tt * 2.3) + 0.07 * Math.sin(tt * 3.9 + 1.3), f1 = (tt * 0.22) % 1, f2 = (tt * 0.13 + 0.5) % 1;
    o.save(); o.globalCompositeOperation = 'source-over'; o.globalAlpha = 1; o.clearRect(0, 0, w, h); o.drawImage(B.fc.c, 0, 0);
    o.imageSmoothingEnabled = true; o.globalCompositeOperation = 'multiply';
    o.globalAlpha = 0.85; o.drawImage(B.n2.c, 0, -f1 * h, w, 2 * h);
    o.globalAlpha = 0.6; o.drawImage(B.n2.c, -0.15 * w, -f2 * h * 1.3, 1.3 * w, 2.6 * h);
    o.globalCompositeOperation = 'destination-in'; o.globalAlpha = 1; o.drawImage(B.ig.c, 0, 0, w, h); o.restore();
    var sx = w / S.hcw, sy = h / S.hch, kk = a * lv * fl * Z.k, kh = a * lv * fl * Z.halo * E2.clamp(fp, 0, 1);
    for (; kk > 0.002; kk -= 1) { bs.globalAlpha = Math.min(1, kk); bs.drawImage(B.o4.c, S.px, S.py, w, h); }   // k > 1 — ярче: слой ещё раз (lighter складывает)
    for (; kh > 0.002; kh -= 1) { bs.globalAlpha = Math.min(1, kh); bs.drawImage(B.hc.c, S.px - S.hp * sx, S.py - S.hp * sy, (S.hcw + 2 * S.hp) * sx, (S.hch + 2 * S.hp) * sy); }
  },
  debug: function (f) {
    var st = f && f.show, ck = this.clock(E2.Clock.now()), X = f && f.showFx;
    return { has: !!(st || X), run: ck, vis: st ? st.vis : 0, pending: st ? !!st.pending : false, cam: +this.cam.k.toFixed(4), vT: st ? st.vT : null,
      shade: this.shade ? this.shade.v.map(function (x) { return +x.toFixed(4); }) : null, fx: X ? { loaded: X.got + '/' + X.need, bad: X.bad, pix: X.n } : null, caption: this.caption() };
  }
});
