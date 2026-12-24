// fx/wind.js — ветер: качается всё лёгкое на рисунке — кроны, кусты, трава, ткань, тенты; фон за ними стоит (docs/STANOK.md §4.3, §4.3.1; П3, e2.0.35).
// Как это устроено. Станок при сборке вынимает качающееся из рисунка (tools/stanok_masks.py: по box — одна крона, по zones — зоны пород; заливка под ним — по соседям)
// и кладёт карты: «крона» — разность D = w·(кадр − заливка) со знаком (128 = нет разности), «поле ветра» — оболочка, трепет (G), высота над корнем × размах
// породы (B; корень снизу у растений, сверху у висящего) и фаза группы; у кадра с зонами ещё «крона ночи» — та же маска, разность от ночного рисунка.
// Карты лежат этажами уже существующих текстур земли и окружения (core/prep.js; лишних сэмплеров нет — на iPhone их ровно 16). Шейдер: c += D(p − A) − D(p):
// предмет уходит с места и приходит на новое, подложка под ним — как есть. Вне оболочки A = 0 и разность равна нулю ровно, стены и небо стоят.
// Предмет в слое здания (деревца перед собором, занавес) станок считает от рисунка дня, и движок берёт его разность в координатах здания (pb), а не земли.
// Крючок tod эффекта wind идёт ПОСЛЕ крючка tod (порядок в effects.schema.json): окраска дня (небо, зелень) считается по неподвижным маскам
// окружения на месте, а сдвинутая крона кладётся поверх уже готового цвета — иначе светлый лист на чужом небе окрашивался бы как небо (искры на кромке, замер G1).
// Сдвиг A мягко упирается в maxPx пикселей кадра: A / sqrt(1 + (A / maxPx)²). Время — только E2.Clock (через S.t), порывы — от часов движка (G6).
// Порывы (e2.0.35): не ровная синусоида, а расписание от номера порыва (хэш, без Math.random): каждый порыв своей силы, нарастает 1,4–2,6 с и стихает 2,5–5,5 с,
// между ними — слабый фон; поверх — порывы помельче. В дождь сильнее (×1,45), в снег ×1,3. Лёгкое (трава, ткань) ещё и трепещет в порыв (G поля × трепет).
// Ночь (e2.0.35): у кадра с кроной ночи ветер не гаснет — дневная разность уходит вместе с днём, ночная приходит с ночным рисунком. Без кроны ночи — как было:
// ночной рисунок и закатный рисунок закрывают картинку, доля ветра гаснет вместе с переходом.
// «Оригинал» (e2.0.35): пока открыто архивное фото, время ветра стоит — рисунок держит позу, по линии шторки его можно сравнить с фото (G20); закрыли — ветер идёт дальше с той же позы, без скачка.
// Сила ветра (e2.0.42, кнопка меню «Ветер», как у e1.62: тихо → ветрено → буря по кругу): множитель порыва LEVELS, переход — LEVEL_MS по часам движка
// (без скачка позы). «Тихо» = 1 — ровно прежний ветер; потолок maxPx тот же (буря упирается в него мягко, фон по-прежнему стоит — G1).
// ?off=wind — ветер выключен (паритет сцены с e1.62 сравнивается без него); ?break=wind-smear / wind-far / wind-dead — красные случаи гейта G1.
E2.effect({
  name: 'wind',
  low: 'lite',                       // слабая ступень — как есть; минимальная — без ветра (см. step)
  frameUniforms: [['vec3', 'wind']],   // x — доля ветра дня 0…1 (0 — кадр без крон, ночь без кроны ночи, закатный рисунок, выключен); y — доля ветра ночного рисунка; z — 1: у кадра зоны (предметы и в слое здания)
  state: { t: 0, gust: 0, on: true, px: 0, wt: 0, last: null, frozen: false, level: 0, lv: { v0: 1, t0: -1e9, to: 1 }, lvK: 1 },
  LEVELS: [1, 1.7, 2.6],             // тихо / ветрено / буря (e1.62: 1 / 2,4 / 4,5 размаха; у e2 размах мягко упирается в maxPx — множители меньше)
  LEVEL_MS: 2500,
  setLevel: function (i) {
    var st = this.state, k = this.LEVELS[i], t = E2.Clock.now();
    if (k === undefined) return false;
    st.lv.v0 = this.lvAt(t); st.lv.t0 = t; st.lv.to = k; st.level = i;
    return true;
  },
  lvAt: function (t) { var q = this.state.lv; return q.v0 + (q.to - q.v0) * E2.sstep(0, this.LEVEL_MS, t - q.t0); },
  FLUTTER_PX: 1.2,                   // трепет лёгкого в полный порыв, пикселей кадра (у травы и ткани; период FLUTTER_S)
  FLUTTER_S: 1.3,
  prepCfg: function (cfg) { return { WIND_ON: cfg.frames.some(function (f) { return f.effects.wind && f.effects.wind.on; }) }; },
  frameFiles: function (f) {
    if (!(f.effects.wind && f.effects.wind.on && f.files.crown && f.files.windfield)) return {};
    var o = { crown: f.files.crown, windfield: f.files.windfield };
    if (f.files.crownN) o.crownN = f.files.crownN;
    return o;
  },
  glsl: function (cfg) {
    var glf = E2.glf;
    var brk = E2.brk('wind-smear') ? 1 : 0;        // красный случай: фон тянется за кроной (подложка не вычитается: «сдвиг картинки», а не кроны)
    return {
      uniforms: ['uniform vec4 uWind; uniform vec4 uWindK;'],      // uWind: время, порыв, размах и наклон (доли ширины кадра); uWindK: период, 1 / потолок², трепет (доля ширины), период трепета
      funcs: [
        'vec3 windD(vec3 v) { return (v * 255.0 - 128.0) / 127.0; }',
        'vec4 windF(sampler2D s, vec4 a, vec2 q) { return texture2D(s, vec2(q.x, 0.5 + 0.5 * min(q.y, 1.0 - a.w))); }',
        // этаж k текстуры земли (1 — крона дня, 2 — крона ночи); a.x = 1 / число этажей
        'vec4 crownT(sampler2D s, vec4 a, vec2 q, float k) { return texture2D(s, vec2(q.x, a.x * (k + clamp(q.y, a.y, 1.0 - a.y)))); }'
      ].join('\n'),
      tod: [
        '  if (wind.x > 0.0 || wind.y > 0.0) {',
        '    vec4 wf = windF(depth, atl, pc);',
        '    if (wf.r > 0.004 && wf.b > 0.0) {',
        '      float tt = uWind.x;',
        '      float s1 = sin(6.2831853 * (tt / uWindK.x + wf.a));',
        '      float s2 = sin(6.2831853 * (tt / (uWindK.x * 0.43) + wf.a * 2.7 + 0.31));',
        '      float s3 = sin(6.2831853 * (tt / uWindK.w + wf.a * 5.3));',
        '      float a = wf.b * uWind.y * (uWind.z * (0.7 * s1 + 0.3 * s2) + uWind.w) + wf.b * wf.g * uWindK.z * uWind.y * uWind.y * s3;',
        '      a *= max(wind.x, wind.y);',
        '      a = a / sqrt(1.0 + a * a * uWindK.y);',
        '      vec2 wq = (wind.z > 0.5 && b.a > 0.5) ? pb : pc;',      // предмет в слое здания — в координатах здания
        '      if (wind.x > 0.0) {',
        '        vec3 d0 = windD(crownT(bg, atl, wq, 1.0).rgb);',
        '        vec3 d1 = windD(crownT(bg, atl, wq - vec2(a, 0.0), 1.0).rgb);',
        brk ? '        c = clamp(c + (bgT(bg, atl, pc - vec2(a, 0.0)).rgb - bgT(bg, atl, pc).rgb) * wf.r, 0.0, 1.0);' : '        c = clamp(c + d1 - d0, 0.0, 1.0);',
        '      }',
        '      if (wind.y > 0.0 && nk > 0.001) {',                     // ночной рисунок: своя разность (крона ночи) — кладётся в ночной цвет до затемнения ночи
        '        vec3 n0 = windD(crownT(bg, atl, wq, 2.0).rgb);',
        '        vec3 n1 = windD(crownT(bg, atl, wq - vec2(a, 0.0), 2.0).rgb);',
        '        cn = clamp(cn + n1 - n0, 0.0, 1.0);',
        '      }',
        '    }',
        '  }'
      ].join('\n')
    };
  },
  // доля ветра кадра: день и дождь со снегом — 1; без кроны ночи ночной и закатный рисунок закрывают картинку — ветер уходит вместе с ними
  amount: function (f) {
    if (!f || !f.windOn || E2.off('wind') || this.state.off) return 0;
    var td = E2.fxGet('tod'), st = td ? td.state : null, k = 1;
    if (st) { if (!f.windNight) k *= 1 - st.night * td.hasN(f); if (f.sg) k *= 1 - st.sun; }
    return Math.max(0, k);
  },
  amountN: function (f) {
    if (!f || !f.windOn || !f.windNight || E2.off('wind') || this.state.off) return 0;
    var td = E2.fxGet('tod'), st = td ? td.state : null;
    return st && f.sg ? Math.max(0, 1 - st.sun) : 1;
  },
  hash: function (n) { var x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); },
  // порывы по расписанию: порыв k — в своё время внутри своего окна длиной G, своей силы, нарастание и спад — свои; берётся самый сильный из соседних
  gusts: function (t, G, salt) {
    var k0 = Math.floor(t / G), g = 0, h = this.hash;
    for (var k = k0 - 1; k <= k0 + 1; k++) {
      var n = k + salt, tc = (k + 0.15 + 0.7 * h(n)) * G, s = 0.45 + 0.55 * h(n + 71.3), rise = 1.4 + 1.2 * h(n + 13.1), fall = 2.5 + 3 * h(n + 29.7);
      g = Math.max(g, s * E2.sstep(tc - rise, tc, t) * (1 - E2.sstep(tc, tc + fall, t)));
    }
    return g;
  },
  init: function () { },
  step: function (S) {
    var W = S.cfg.effects.wind, st = this.state;
    var far = E2.brk('wind-far') ? 6 : 1;                      // красный случай: размах и потолок в 6 раз больше, порыв всегда полный (крона уходит дальше maxPx)
    st.off = S.tier === 'min' || E2.brk('wind-dead');           // wind-dead — красный случай: ветра нет совсем
    // своё время ветра: идёт по часам движка, но стоит, пока открыт «Оригинал» (поза держится — сравнение с фото по шторке)
    var dt = st.last === null ? S.t : Math.max(0, S.t - st.last);
    st.last = S.t;
    st.frozen = !!(E2.Orig && E2.Orig.on && E2.Orig.on());
    if (!st.frozen) st.wt += dt;
    var t = st.wt / 1000;
    st.t = t;
    // порыв: слабый фон (кроны почти замирают) + большие порывы раз в ~gustS + мелкие чаще; 1 — в самом сильном порыве
    // e2.0.105 (Нарек 23.12 «деревья должны двигаться»): между порывами крона не замирает — фон 0,62 (было 0,3: 1,5 px кадра ≈ 0,8 px экрана — не видно)
    var calm = (E2.brk('wind-calm-old') ? 0.3 : 0.62) + 0.06 * Math.sin(2 * Math.PI * t / 41 + 0.7);
    var g = Math.max(this.gusts(t, W.gustS, 0), 0.55 * this.gusts(t, W.gustS * 0.41, 503));
    var env = calm + (1 - calm) * g;
    // погода: в дождь и снег ветер сильнее (и фон, и порывы); доли дождя и снега — плавные (weather.fade)
    var wx = E2.fxGet('weather'), ws = wx ? wx.state : null, storm = 1 + (ws ? 0.45 * (ws.rainK || 0) + 0.3 * (ws.snowK || 0) : 0);
    st.storm = storm;
    st.lvK = this.lvAt(S.t);
    st.gust = far > 1 ? 1 : env * storm * st.lvK;
    st.px = W.maxPx;
    st.far = far;
  },
  uniforms: function (gl, U, S) {
    var W = S.cfg.effects.wind, st = this.state, FW = S.cfg.look.frameSize[0], M = W.maxPx * (st.far || 1) / FW;   // wind-far: потолок и размах в 6 раз выше (красный случай G1)
    gl.uniform4f(U.uWind, st.t, st.gust, (W.swayPx / FW) * (st.far || 1), (W.leanPx / FW) * (st.far || 1));
    gl.uniform4f(U.uWindK, W.periodS, 1 / (M * M), this.FLUTTER_PX / FW, this.FLUTTER_S);
  },
  bind: function (gl, U, f, s) { gl.uniform3f(U['uWind' + s], this.amount(f), this.amountN(f), f && f.windNight ? 1 : 0); },
  debug: function (f) { var st = this.state; return { t: st.t, gust: st.gust, amount: this.amount(f), amountN: this.amountN(f), night: !!(f && f.windNight), frozen: st.frozen, storm: st.storm, level: st.level, levelK: st.lvK, on: !!(f && f.windOn), maxPx: st.px }; }
});
