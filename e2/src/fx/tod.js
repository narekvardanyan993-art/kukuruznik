// fx/tod.js — время суток: день (небо и зелень), полдень (снять «золотой час» рисунка), закат, ночь (docs/STANOK.md §2.2, §4.1).
// Ночь (П2) — только рисунком Gemini (<кадр>_night.webp, обязателен): день или закат растворяется в ночной рисунок за sunsetNightS с;
// тёмное рисунка ещё темнее (night.dim), свет — как нарисован. Ночи «фильтром», звёзд и фонарей кодом в e2 нет. Окна гаснут, зажигаются
// и мерцают в эффекте lights: tod готовит ночной цвет (cn) и долю ночи (nk), крючок lights меняет cn, крючок night кладёт его.
// Закат: если у кадра есть закатный рисунок (<кадр>_sunset.webp) — он проявляется поверх дня; нет — тёплый тон считает шейдер
// и второй проход кладёт тени. Оба пути перенесены из e1.62 для паритета; цель станка — закатный рисунок пишет шаг S3 (ответ Нарека 1Б).
// Математика шейдера — из e1.62 без изменений (проверка: python3 tools/stanok.py parity).
E2.effect({
  name: 'tod',
  low: 'on',
  frameSamplers: ['em', 'sg', 'sb', 'ng', 'nb'],     // окна (маски), закат: земля и вся картинка, ночь: земля и вся картинка
  // ?noon=V1..V4 — варианты полудня на выбор Нарека (e2.0.40, отзыв 02.12: «полдень тупо оранжевый»); без параметра — полдень e2.0.25 побайтно.
  // Причина оранжевого: сами дневные рисунки Gemini — «золотой час» (41–72 % цветных точек в тоне 15–50°, R−B +0,07…+0,19),
  // а полдень e2.0.25 их почти не трогает (wb 0,97/1,03, sat 1 — с e1.48 после «белой плёнки»). Варианты: noonW — серый мир
  // освещённых точек кадра (во сколько раз поднять каналы, чтобы свет стал белым), считается при загрузке кадра (upload).
  NOONV: /^V[1-4]$/.test(E2.query('noon') || '') ? E2.query('noon') : null,
  frameUniforms: [['vec2', 'skyRef'], ['float', 'hasS'], ['float', 'noonK'], ['float', 'hasN']].concat(/^V[1-4]$/.test(E2.query('noon') || '') ? [['vec3', 'noonW']] : []),
  P: { day: 0, sunset: 1, night: 2.1667 },
  // тушь полудня (e2.0.25): тёмное (яркость < inkLo) ×ink, к inkHi — без изменений; trim — общий множитель (снимает noon.bright 1,04)
  NOON: { ink: 0.72, inkLo: 0.22, inkHi: 0.58, trim: 0.96 },
  // доля поправки баланса белого (1 — свет кадра в чистый белый) по вариантам
  NOON_WB: { V1: 0.9, V2: 0.6, V3: 0.75, V4: 0.85 },
  // кусок шейдера варианта: на входе c (дневной цвет), nl (яркость), на выходе cw; внутри if (nk > 0.001)
  noonVariant: function (V, cfg) {
    var glf = E2.glf, FW = cfg.look.frameSize[0], FH = cfg.look.frameSize[1], EH = (FH + 1) >> 1;
    var wb = [
      '      vec3 cw = c * mix(vec3(1.0), noonW, ' + glf(this.NOON_WB[V]) + ');',
      '      cw *= nl / max(dot(cw, vec3(0.299, 0.587, 0.114)), 0.001);',
      '      float nsw = smoothstep(0.35, 0.85, sky) * smoothstep(0.55, 0.85, rel) * (1.0 - smoothstep(skyRef.y - 0.03, skyRef.y + 0.01, uv.y));'
    ];
    var L = '      float L = dot(cw, vec3(0.299, 0.587, 0.114));';
    var body = {
      // V1 «белое солнце»: свет — белый (баланс почти полный), в ярком цвет выгорает (насыщенность ×0,55 к белому), светлое чуть светлее,
      // тени глубже (×0,8), небо — чистое голубое по всей полосе. Подход: цвет света.
      V1: [
        L,
        '      vec3 h1 = rgb2hsv(clamp(cw, 0.0, 1.0));',
        '      h1.y *= 1.0 - 0.45 * smoothstep(0.50, 0.90, h1.z);',
        '      cw = hsv2rgb(h1);',
        '      float L1 = dot(cw, vec3(0.299, 0.587, 0.114));',
        '      float Lt = L1 + 0.10 * smoothstep(0.55, 0.95, L1) * (1.0 - L1);',
        '      Lt *= mix(0.80, 1.0, smoothstep(0.12, 0.50, L1));',
        '      cw *= Lt / max(L1, 0.001);',
        '      cw = mix(cw, skyCol * clamp(rel, 0.0, 1.06), nsw);'
      ],
      // V2 «жар и марево»: баланс наполовину, цвет выгорает весь (×0,7), даль тонет в светлой дымке (по глубине), светлое — блик к белому,
      // в дали дрожит воздух (крючок uv: сдвиг выборки ≤ 1 px по часам движка). Подход: воздух и атмосфера.
      V2: [
        L,
        '      vec3 h2 = rgb2hsv(clamp(cw, 0.0, 1.0));',
        '      h2.y *= 0.70;',
        '      cw = hsv2rgb(h2);',
        '      float far = (1.0 - smoothstep(0.18, 0.55, env.r)) * (1.0 - sky);',
        '      cw = mix(cw, vec3(0.94, 0.94, 0.92), far * 0.22);',
        '      float L2 = dot(cw, vec3(0.299, 0.587, 0.114));',
        '      cw = mix(cw, vec3(1.0), 0.35 * smoothstep(0.72, 0.97, L2));',
        '      cw *= mix(0.86, 1.0, smoothstep(0.10, 0.45, L2));',
        '      cw = mix(cw, mix(skyCol, vec3(0.93, 0.95, 0.97), smoothstep(0.0, skyRef.y + 0.001, uv.y) * 0.6) * clamp(rel, 0.0, 1.06), nsw);'
      ],
      // V3 «холодная светотень»: тени берут холодный свет неба (синеют), свет — нейтральный, кривая контраста (S), оранжевое ×0,65,
      // небо — густая синева у зенита. Подход: светотень и контраст.
      V3: [
        L,
        '      vec3 h3 = rgb2hsv(clamp(cw, 0.0, 1.0));',
        '      h3.y *= 1.0 - 0.35 * smoothstep(0.0, 0.03, h3.x) * (1.0 - smoothstep(0.13, 0.18, h3.x));',
        '      cw = hsv2rgb(h3);',
        '      float L3 = dot(cw, vec3(0.299, 0.587, 0.114));',
        '      float Ls = clamp(mix(L3, L3 * L3 * (3.0 - 2.0 * L3), 0.45), 0.0, 1.0);',
        '      cw *= Ls / max(L3, 0.001);',
        '      cw *= mix(vec3(0.86, 0.94, 1.10), vec3(1.0), smoothstep(0.18, 0.55, Ls));',
        '      vec3 skyDeep = mix(mix(vec3(0.44, 0.66, 0.93), skyCol, 0.25), skyCol, smoothstep(0.0, skyRef.y + 0.001, uv.y));',
        '      cw = mix(cw, skyDeep * clamp(rel, 0.0, 1.06), nsw);'
      ],
      // V4 «тени от зенита»: солнце над головой — короткая тень прямо ПОД тем, что нависает (карниз, крона, низ здания на земле):
      // точка в тени, если выше неё (до 12 px кадра) карта глубины ближе к нам или стоит слой здания; тень холодная и плотная.
      // Свет — нейтральный, контраст чуть выше. Подход: форма тени по уже нарисованному (глубина), а не цвет.
      V4: [
        L,
        '      float shd = 0.0;',
        '      for (int i = 1; i <= 6; i++) {',
        '        float fi = float(i);',
        '        float dU = envT(depth, atl, p - vec2(0.0, fi * 2.0 / ' + EH.toFixed(1) + ')).r;',
        '        shd = max(shd, smoothstep(0.008, 0.045, dU - env.r) * (1.0 - fi / 8.0));',
        '        float bU = texture2D(bld, pb - vec2(0.0, fi * 2.5 / ' + FH.toFixed(1) + ')).a;',
        '        shd = max(shd, max(bU - b.a, 0.0) * (1.0 - fi / 7.0));',
        '      }',
        '      shd *= (1.0 - smoothstep(0.2, 0.6, sky));',
        // нарисованная светотень резче: место темнее своей округи (22 px кадра) — ещё темнее и холоднее; светлое не трогается (без ореолов у штриха)
        '      float la = 0.0, lw = 0.0;',
        '      for (int j = 0; j < 4; j++) {',
        '        vec2 o = vec2(j == 0 ? 22.0 : (j == 1 ? -22.0 : 0.0), j == 2 ? 22.0 : (j == 3 ? -22.0 : 0.0)) / vec2(' + FW.toFixed(1) + ', ' + FH.toFixed(1) + ');',
        '        vec4 bb = texture2D(bld, pb + o);',
        '        float ws = 1.0 - smoothstep(0.2, 0.6, envT(depth, atl, p + o).g * (1.0 - bb.a));',     // небо в округу не берётся — без каймы по силуэту
        '        la += dot(bb.rgb + bgT(bg, atl, clamp(pc + o, 0.0, 1.0)).rgb * (1.0 - bb.a), vec3(0.299, 0.587, 0.114)) * ws; lw += ws;',
        '      }',
        '      la = lw > 0.5 ? la / lw : L;',
        '      float dl = clamp((L - la) * 1.4, -0.25, 0.0) * (1.0 - smoothstep(0.3, 0.7, sky));',
        '      shd = max(shd, smoothstep(0.02, 0.15, -dl) * 0.8);',
        '      cw *= max(0.0, 1.0 + dl);',
        '      cw = mix(cw, cw * vec3(0.66, 0.70, 0.82), shd * 0.7);',
        '      cw = mix(cw, skyCol * clamp(rel, 0.0, 1.06), nsw);'
      ]
    }[V];
    return wb.concat(body).join('\n');
  },
  // серый мир освещённых точек кадра (земля + слой здания): множители каналов, при которых средний свет — белый
  noonGains: function (r) {
    var n = r.w * r.h, sr = 0, sg = 0, sb = 0, k = 0, q, i, R, Gc, B, L, st = r.ground4 ? 4 : 3, src = r.ground4 || r.ground, bp = r.bldPm;
    for (q = 0; q < n; q += 5) {
      if (bp && bp[q * 4 + 3] > 200) { i = q * 4; R = bp[i] * 255 / bp[i + 3]; Gc = bp[i + 1] * 255 / bp[i + 3]; B = bp[i + 2] * 255 / bp[i + 3]; }
      else { i = q * st; R = src[i]; Gc = src[i + 1]; B = src[i + 2]; }
      L = 0.299 * R + 0.587 * Gc + 0.114 * B;
      if (L > 130 && L < 250 && B <= R + 4) { sr += R; sg += Gc; sb += B; k++; }
    }
    if (k < 100) return [1, 1, 1];
    var m = (sr + sg + sb) / 3;
    return [m / sr, m / sg, m / sb].map(function (g) { return E2.clamp(g, 0.8, 1.3); });
  },
  state: { p: 0, s: 0, sun: 0, night: 0, sky: 0, gnd: 0, name: 'day', anim: null },
  glsl: function (cfg) {
    var T = cfg.effects.tod, D = T.day, N = T.noon, SP = T.sunsetProc, SH = T.sunsetShade, glf = E2.glf, v3 = E2.v3;
    var FW = cfg.look.frameSize[0], FH = cfg.look.frameSize[1], EW = (FW + 1) >> 1, EH = (FH + 1) >> 1;
    var right = cfg.look.sunSide !== 'left';
    var tod = [
      '  vec4 eg = texture2D(em, pc);',
      '  vec4 eb = texture2D(em, pb);',
      '  {',
      '    vec3 cOrig = c;',
      '    float lum0 = dot(c, vec3(0.299, 0.587, 0.114));',
      '    float rel = lum0 / skyRef.x;',
      '    vec3 skyCol = mix(DAY_SKY_TOP, DAY_SKY_HOR, smoothstep(0.02, 0.42, uv.y));',
      '    vec3 tinted = skyCol * clamp(rel, 0.0, 1.06);',
      '    tinted = mix(tinted, vec3(min(1.0, lum0 * 1.05 + 0.02)), smoothstep(1.03, 1.12, rel) * 0.75);',
      '    float haloW = 0.0;',
      '    if (b.a > 0.05 && b.a < 0.999 || (b.a >= 0.999 && rel > 0.90)) {',
      '      vec2 hd = vec2(4.5 / ' + FW.toFixed(1) + ', 4.5 / ' + FH.toFixed(1) + ');',
      '      float mn = min(min(texture2D(bld, pb + vec2(hd.x, 0.0)).a, texture2D(bld, pb - vec2(hd.x, 0.0)).a), min(texture2D(bld, pb + vec2(0.0, hd.y)).a, texture2D(bld, pb - vec2(0.0, hd.y)).a));',
      '      haloW = (1.0 - smoothstep(0.3, 0.95, mn)) * smoothstep(0.90, 1.02, rel);',
      '    }',
      '    float ringW = 0.0;',
      '    if (sky < 0.5 && rel > 0.92) {',
      '      vec2 e1 = vec2(2.0 / ' + EW.toFixed(1) + ', 2.0 / ' + EH.toFixed(1) + '), e2 = e1 * 2.0;',
      '      float sn = max(max(envT(depth, atl, p + vec2(e1.x, 0.0)).g, envT(depth, atl, p - vec2(e1.x, 0.0)).g), max(envT(depth, atl, p + vec2(0.0, e1.y)).g, envT(depth, atl, p - vec2(0.0, e1.y)).g));',
      '      sn = max(sn, max(max(envT(depth, atl, p + vec2(e2.x, 0.0)).g, envT(depth, atl, p - vec2(e2.x, 0.0)).g), max(envT(depth, atl, p + vec2(0.0, e2.y)).g, envT(depth, atl, p - vec2(0.0, e2.y)).g)));',
      '      ringW = smoothstep(0.3, 0.8, sn) * smoothstep(0.92, 1.0, rel);',
      '    }',
      '    float skyW = max(max(smoothstep(0.35, 0.85, sky), haloW), ringW);',
      '    skyW *= (1.0 - smoothstep(0.10, 0.19, c.r - c.b)) * (1.0 - smoothstep(skyRef.y - 0.03, skyRef.y + 0.01, uv.y)) * (1.0 - smoothstep(0.12, 0.28, env.r));',
      '    c = mix(c, mix(c, tinted, smoothstep(0.55, 0.85, rel)), skyW);',
      '    vec3 hv = rgb2hsv(c);',
      '    float gw = smoothstep(0.10, 0.16, hv.x) * (1.0 - smoothstep(0.36, 0.45, hv.x)) * smoothstep(0.06, 0.16, hv.y) * smoothstep(0.18, 0.40, hv.z) * (1.0 - skyW);',
      '    hv.x = mix(hv.x, GREEN_HUE, gw * GREEN_PULL);',
      '    hv.y = clamp(hv.y * (1.0 + gw * (GREEN_SAT - 1.0)) + gw * 0.05, 0.0, 1.0);',
      '    c = mix(c, hsv2rgb(hv), step(0.001, gw));',
      '    c = mix(cOrig, c, DAY_MIX * uDayK);',
      N && this.NOONV ? [
        '    float nk = noonK * (1.0 - uSunset) * uDayK;',
        '    if (nk > 0.001) {',
        '      float nl = dot(c, vec3(0.299, 0.587, 0.114));',
        this.noonVariant(this.NOONV, cfg),
        '      c = mix(c, clamp(cw, 0.0, 1.0), nk);',
        '    }'
      ].join('\n') : N ? [
        '    float nk = noonK * (1.0 - uSunset) * uDayK;',
        '    if (nk > 0.001) {',
        '      float nl = dot(c, vec3(0.299, 0.587, 0.114));',
        '      vec3 cw = c * ' + v3(N.wb) + ';',
        '      cw *= nl / max(dot(cw, vec3(0.299, 0.587, 0.114)), 0.001);',
        '      vec3 nh = rgb2hsv(clamp(cw, 0.0, 1.0));',
        '      nh.y *= 1.0 - ' + glf(1 - N.sat) + ' * smoothstep(0.0, 0.025, nh.x) * (1.0 - smoothstep(0.12, 0.17, nh.x));',
        '      cw = hsv2rgb(nh);',
        '      float nl2 = dot(cw, vec3(0.299, 0.587, 0.114));',
        '      cw += ' + glf(N.lift) + ' * (1.0 - cw) * smoothstep(0.10, 0.28, nl2) * (1.0 - smoothstep(0.45, 0.80, nl2));',
        '      cw = clamp(cw * ' + glf(N.bright) + ', 0.0, 1.0);',
        '      float nsw = smoothstep(0.35, 0.85, sky) * smoothstep(0.55, 0.85, rel) * (1.0 - smoothstep(skyRef.y - 0.03, skyRef.y + 0.01, uv.y)) * ' + glf(N.sky) + ';',
        '      cw = mix(cw, skyCol * clamp(rel, 0.0, 1.06), nsw);',
        // тушь полудня (e2.0.25, отзыв Нарека 20.11 на e2.0.23: «полдень слишком ярко и размазано, глаз режет; тон — как у других времён»):
        // закат кладёт поверх рисунка углубление тёмного (второй проход, sunsetShade.dark), ночь — свой рисунок; день оставался голой светлой
        // акварелью ×1,04 — рядом с ними бледно и «мыльно». Теперь полдень тоже углубляет штрих (тёмное ×ink, плавно по яркости) и не светлее
        // рисунка (trim снимает подъём bright). ?break=noon-old — день e2.0.23 (красный случай G18).
        E2.brk('noon-old') ? '' : [
          '      float nl3 = dot(cw, vec3(0.299, 0.587, 0.114));',
          '      cw *= mix(' + glf(this.NOON.ink) + ', 1.0, smoothstep(' + glf(this.NOON.inkLo) + ', ' + glf(this.NOON.inkHi) + ', nl3)) * ' + glf(this.NOON.trim) + ';'
        ].join('\n'),
        '      c = mix(c, cw, nk);',
        '    }'
      ].join('\n') : '',
      '  }',
      '  float winNight = eb.r * b.a + eg.g * inv;',
      '  float winBase = max(eb.b * b.a, eg.a * inv);',
      '  if (uSunset > 0.001 && hasS < 0.5) {',
      '    vec3 warm = c * ' + v3(SP.tint) + ';',
      '    vec3 skyTint = mix(' + v3(SP.skyLow) + ', ' + v3(SP.skyHigh) + ', smoothstep(0.10, 0.62, sc.y));',
      '    warm = mix(warm, c * skyTint * 1.02 + skyTint * 0.05, sky * 0.85);',
      '    vec2 gd = (sc - vec2(' + (right ? '1.08' : '-0.08') + ', 0.52)) * vec2(uAspect * 0.9, 1.0);',
      '    warm += ' + v3(SP.glowColor) + ' * exp(-dot(gd, gd) * 5.0) * ' + glf(SP.glowStrength) + ';',
      '    warm += ' + v3(SP.windowColor) + ' * winBase * ' + glf(SP.windowStrength) + ';',
      '    c = mix(c, warm, uSunset);',
      '  }',
      '  if (hasS > 0.5 && uSunMix > 0.001) c = mix(c, texture2D(sb, pb).rgb * b.a + texture2D(sg, pc).rgb * inv, uSunMix);',
      // ночной рисунок: земля — в координатах фона, главное здание — в своих; у мягкого края вырезки — сам ночной рисунок (как nightEdge solid e1.62)
      '  vec3 cn = c;',
      '  float nk = uNightMix * hasN;',
      '  float bn = 0.0;',
      '  float lk = 1.0;',     // множитель яркости ночного рисунка в точке (мерцание огней — эффект lights); кладётся ПОСЛЕ затемнения ночи
      '  if (nk > 0.001) {',
      '    bn = smoothstep(0.0, 0.3, b.a);',
      '    cn = texture2D(nb, pb).rgb * bn + texture2D(ng, pc).rgb * (1.0 - bn);',
      '  }'
    ].filter(function (l) { return l !== ''; }).join('\n');
    var night = [
      '  if (nk > 0.001) {',
      '    cn *= mix(' + glf(T.night.dim) + ', 1.0, smoothstep(0.30, 0.60, dot(cn, vec3(0.299, 0.587, 0.114))));',   // тёмное темнее, свет — как нарисован
      '    c = mix(c, cn * lk, nk);',
      '  }'
    ].join('\n');
    var post = [
      '  if (uSunsetPost > 0.001) {',
      SH.strength > 0 ? [
        '    vec2 dir = vec2(' + (right ? '1.0' : '-1.0') + ', -0.28) * ' + glf(SH.length) + ';',
        '    float smear = 0.0;',
        '    for (int i = 1; i <= 10; i++) {',
        '      vec3 tap = texture2D(uScene, vTc - dir * float(i)).rgb;',
        '      smear += smoothstep(0.62, 0.30, lum(tap)) * (1.0 - float(i) / 11.0);',
        '    }',
        '    smear = clamp(smear / 4.0, 0.0, 1.0);'
      ].join('\n') : '    float smear = 0.0;',
      '    float l = lum(c);',
      '    vec3 dk = c * (1.0 - ' + glf(SH.strength) + ' * smear) * mix(1.0, ' + glf(SH.dark) + ', smoothstep(0.50, 0.22, l));',
      '    c = mix(c, dk, uSunsetPost);',
      '  }'
    ].join('\n');
    var haze = this.NOONV === 'V2' ? [     // V2: марево — воздух дрожит над далью (глубина < 0,55, не небо); сдвиг выборки ≤ 1 px кадра, часы движка
      '  {',
      '    float hz = (1.0 - smoothstep(0.18, 0.55, env.r)) * (1.0 - smoothstep(0.3, 0.7, env.g)) * noonK * (1.0 - uSunset) * (1.0 - uNightMix) * uDayK;',
      '    float ox = (0.6 * sin(uv.y * 420.0 + uNoonT * 5.3) + 0.4 * sin(uv.y * 977.0 - uNoonT * 7.1 + uv.x * 31.0)) * ' + glf(1.0 / FW) + ' * hz;',
      '    p.x += ox; pc = clamp(p, 0.0, 1.0); pb.x += ox;',
      '  }'
    ].join('\n') : '';
    return {
      uv: haze || undefined,
      uniforms: ['uniform float uSunset; uniform float uSunMix; uniform float uNightMix; uniform vec2 uNightGS; uniform float uDayK;' + (haze ? ' uniform float uNoonT;' : '')],     // uDayK: 0 — ?off=daylook (проверки G18: «день» = сам рисунок)     // uNightGS: ночь земли и неба 0..1 (для погоды и теней облаков)
      funcs: [
        'const vec3 DAY_SKY_TOP = ' + v3(D.skyTop) + ';',
        'const vec3 DAY_SKY_HOR = ' + v3(D.skyHor) + ';',
        'const float GREEN_HUE = ' + glf(D.greenHue) + ';',
        'const float GREEN_PULL = ' + glf(D.greenPull) + ';',
        'const float GREEN_SAT = ' + glf(D.greenSat) + ';',
        'const float DAY_MIX = ' + glf(D.mix) + ';',
        'vec3 rgb2hsv(vec3 c) {',
        '  vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);',
        '  vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));',
        '  vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));',
        '  float d = q.x - min(q.w, q.y);',
        '  return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);',
        '}',
        'vec3 hsv2rgb(vec3 c) {',
        '  vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);',
        '  vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);',
        '  return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);',
        '}'
      ].join('\n'),
      tod: tod,
      night: night,
      post: post,
      postUniforms: ['uniform float uSunsetPost;']
    };
  },
  prepCfg: function (cfg) {   // подготовка картинок ждёт старые имена настроек дня (миниатюры); свет окон — эффект lights (П2), пока постоянные e1.62
    var D = cfg.effects.tod.day;
    return { DAY: { SKY_TOP: D.skyTop, SKY_HOR: D.skyHor, MIX: D.mix, GREEN_HUE: D.greenHue, GREEN_PULL: D.greenPull, GREEN_SAT: D.greenSat,
      SKY_REF: cfg.frames.map(function (f) { return f.effects.tod.sky.ref; }), SKY_END: cfg.frames.map(function (f) { return f.effects.tod.sky.end; }) } };
  },
  upload: function (G, entry, r) {
    entry.em = G.texRGBA(r.ew, r.eh, r.emis);
    var sk = entry.cfg.effects.tod.sky;
    entry.skyRef = [sk.ref, sk.end];
    entry.noonK = entry.cfg.effects.tod.noonK;
    if (this.NOONV) entry.noonW = this.noonGains(r);
    entry.sg = null; entry.sb = null; entry.ng = null; entry.nb = null; entry.nT = null;
  },
  // ночная картинка несёт в альфе карты погоды кадра (маска снега <кадр>_snow.webp и порядок <кадр>_wx.webp): см. договор в core/gl.js
  states: function (f) { return (f.files.sunset ? [['sunset', f.files.sunset]] : []).concat([['night', f.files.night, f.files.snow ? { alpha: f.files.snow, alpha2: f.files.wx } : null]]); },
  uploadState: function (G, entry, kind, r) {
    if (kind === 'sunset') { entry.sg = G.texRGB(r.w, r.h, r.ground); entry.sb = G.texRGB(r.w, r.h, r.full); }
    if (kind === 'night') {   // альфа ночных текстур — карты погоды кадра (их кладёт подготовка, если у кадра есть <кадр>_wx.webp): см. core/gl.js
      entry.ng = r.ground4 ? G.texRGBA(r.w, r.h, r.ground4) : G.texRGB(r.w, r.h, r.ground);
      entry.nb = r.full4 ? G.texRGBA(r.w, r.h, r.full4) : G.texRGB(r.w, r.h, r.full);
      entry.nT = E2.Clock.now();
    }
  },
  textures: function (f) { return [f.em, f.sg || f.bg, f.sb || f.bg, f.ng || f.bg, f.nb || f.bg]; },   // картинки ещё нет — заглушка (шейдер её не читает: hasS = 0, hasN = 0)
  bind: function (gl, U, f, s) {
    gl.uniform2f(U['uSkyRef' + s], f.skyRef[0], f.skyRef[1]);
    gl.uniform1f(U['uHasS' + s], f.sg ? 1 : 0);
    gl.uniform1f(U['uNoonK' + s], f.noonK);
    gl.uniform1f(U['uHasN' + s], this.hasN(f));
    if (this.NOONV) gl.uniform3f(U['uNoonW' + s], f.noonW[0], f.noonW[1], f.noonW[2]);
  },
  // ночной рисунок кадра догрузился позже нажатия «Ночь» — проявляется за 0,6 с, без скачка
  hasN: function (f) { return f.ng ? E2.sstep(0, 600, E2.Clock.now() - f.nT) : 0; },
  set: function (name, S) {          // «День» / «Закат» / «Ночь»: переход по часам движка
    var st = this.state, T = S.cfg.effects.tod, p1 = this.P[name];
    if (p1 === undefined) return false;
    var toT = function (p) { return p <= 1 ? T.daySunsetS * p : T.daySunsetS + T.sunsetNightS * (p - 1); };
    st.anim = { t0: null, T0: toT(st.p), T1: toT(p1), p1: p1 };
    st.name = name;
    return true;
  },
  apply: function (p) {
    var st = this.state, q = p - 1;
    st.p = p;
    st.s = p <= 1 ? p : 1 - E2.sstep(0.3, 0.9, q);            // тёплый тон заката держится, пока темнеет
    st.sun = E2.clamp(p, 0, 1);                               // закатный рисунок проявляется весь переход день → закат
    st.night = q > 0 ? E2.sstep(0.0, 1.1667, q) : 0;          // ночной рисунок проявляется весь переход закат → ночь
    st.sky = q > 0 ? E2.sstep(0.0, 0.55, q) : 0;              // небо темнеет первым, земля — потом: по ним погода гасит свой свет ночью
    st.gnd = q > 0 ? E2.sstep(0.3, 0.9, q) : 0;
  },
  step: function (S) {
    var st = this.state, a = st.anim, T = S.cfg.effects.tod;
    if (!a) return;
    if (a.t0 === null) a.t0 = S.t;
    var dur = Math.max(1, Math.abs(a.T1 - a.T0) * 1000), tf = E2.clamp((S.t - a.t0) / dur, 0, 1), tfe = 0.5 * tf + 0.5 * tf * tf * (3 - 2 * tf);
    var Tn = a.T0 + (a.T1 - a.T0) * tfe;
    this.apply(Tn <= T.daySunsetS ? Tn / T.daySunsetS : 1 + (Tn - T.daySunsetS) / T.sunsetNightS);
    if (tf >= 1) { this.apply(a.p1); st.anim = null; }
  },
  busy: function () { return !!this.state.anim; },
  // __e2.off('tod', true) — только проверки (G17): шейдер показывает ДНЕВНЫЕ текстуры того же мига (тот же ролик героя и шоу, тот же его кадр),
  // а состояние времени суток (слот героя, версии) не меняется — так снимок «днём» и снимок «ночью» одного мига сравнимы по непрозрачности слоя
  look: function () { var st = this.state; return E2.off('tod') ? { s: 0, sun: 0, night: 0, gnd: 0, sky: 0 } : st; },
  uniforms: function (gl, U, S) {
    var st = this.look(); gl.uniform1f(U.uSunset, st.s); gl.uniform1f(U.uSunMix, st.sun); gl.uniform1f(U.uNightMix, st.night); gl.uniform2f(U.uNightGS, st.gnd, st.sky); gl.uniform1f(U.uDayK, E2.off('daylook') ? 0 : 1);
    if (this.NOONV === 'V2') { if (!S.still || this.hazeT === undefined) this.hazeT = (S.t / 1000) % 600; gl.uniform1f(U.uNoonT, this.hazeT); }     // марево стоит в стоп-кадре
  },
  // второй проход нужен только на закате у кадров без закатного рисунка
  postAmount: function (S) { return (S.fa && S.fa.sg && (!S.fb || S.fb.sg)) ? 0 : this.look().s; },
  needsPost: function (S) { return this.postAmount(S) > 0.001; },
  postUniforms: function (gl, U, S) { gl.uniform1f(U.uSunsetPost, this.postAmount(S)); }
});
