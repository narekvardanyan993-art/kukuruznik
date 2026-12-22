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
  // Полдень = «тени от зенита» (вариант V4 из 53-noon-variants, решение Нарека 05.12; e2.0.48). Остальные варианты (V1–V3) и полдень e2.0.25 убраны.
  // Причина «оранжевого» полудня — сами дневные рисунки Gemini («золотой час»: 41–72 % цветных точек в тоне 15–50°), поэтому: свет — к белому
  // (noonW — серый мир освещённых точек кадра, доля noon.wb), солнце над головой — короткая холодная тень прямо ПОД тем, что нависает
  // (по глубине и слою здания — форма тени из уже нарисованного), нарисованная светотень резче. Пасмурно (тучи, дождь, снег) — солнца нет:
  // тени от зенита гаснут вместе с пасмурностью (wx.x погоды), баланс белого остаётся.
  // Интерьер (kind: interior, docs/STANOK.md §2.5): ни закатной окраски, ни теней от зенита; время суток читается по свету рисунка —
  // полдень поднимает яркость там, где свет уже нарисован (пятна на полу и стенах), и по маске окон рисунка (<кадр>_win2.webp, em.a)
  // со сдвигом beam (свет от окна ложится ниже и вбок); закат — тот же дневной свет, только тусклее; ночь — ночной рисунок (свечи, лампы).
  // ?break=noon-flat — полдень без теней и туши, ×1,05 (красный случай G18); ?break=inside-warm — интерьер красится закатом (красный случай G7).
  frameUniforms: [['vec2', 'skyRef'], ['float', 'crown'], ['float', 'hasS'], ['float', 'noonK'], ['float', 'hasN'], ['vec3', 'noonW'], ['float', 'inr'], ['vec2', 'beam'], ['vec4', 'hr0'], ['vec4', 'hr1'], ['vec4', 'hr2'], ['vec4', 'hr3']],
  P: { day: 0, sunset: 1, night: 2.1667 },
  // интерьер: light — подъём света в нарисованных пятнах и под окнами (множитель 1 + light, с плечом — без выбивания), shade — остальное в полдень,
  // dusk — яркость на закате (без тёплого тона), oc — доля пасмурности снаружи, которая доходит внутрь (окна тусклее)
  INSIDE: { light: 0.35, shade: 0.9, dusk: 0.8, oc: 0.35 },
  hasInside: function (cfg) { return cfg.frames.some(function (f) { return f.kind === 'interior'; }); },
  hasWx: function (cfg) { return (cfg.effectsOn || []).indexOf('weather') >= 0; },
  // полдень снаружи: на входе c (дневной цвет), на выходе cw; внутри if (nk > 0.001)
  noonOut: function (cfg) {
    var glf = E2.glf, FW = cfg.look.frameSize[0], FH = cfg.look.frameSize[1], flat = E2.brk('noon-flat');
    return [
      '      float nl = dot(c, vec3(0.299, 0.587, 0.114));',
      '      vec3 cw = c * mix(vec3(1.0), noonW, ' + glf(cfg.effects.tod.noon.wb) + ');',
      '      cw *= nl / max(dot(cw, vec3(0.299, 0.587, 0.114)), 0.001);',
      '      float nsw = smoothstep(0.35, 0.85, sky) * smoothstep(0.55, 0.85, rel) * (1.0 - smoothstep(skyRef.y - 0.03, skyRef.y + 0.01, uv.y));',
      // e2.0.92: полдень (V4, по умолчанию) второй раз перекрашивал «небо» по той же маске — светлая листва крон становилась голубо-белой
      // (отзыв 09.12 «края деревьев — бледные белые фигни»; ?off=tod — кроны чистые). Тот же вырез листвы, что и у дневной подкраски.
      E2.brk('sky-crown') ? '' : '      { vec3 nv = rgb2hsv(cOrig); nsw *= 1.0 - crown * smoothstep(0.16, 0.24, nv.y) * smoothstep(0.095, 0.115, nv.x) * (1.0 - smoothstep(0.45, 0.52, nv.x)); }',
      '      float sunK = ' + (this.hasWx(cfg) ? '1.0 - clamp(wx.x * 1.25, 0.0, 1.0)' : '1.0') + ';',     // пасмурно — солнца нет, теней от зенита тоже
      flat ? '      cw *= 1.05;' : [
        // карта полудня снята с рисунка: где герой или шоу двигаются (ролик в слое здания), тени рисунка уже не на месте —
        // в прямоугольниках героев (и шоу, пока идёт) с запасом 24 px только свет к белому
        '      vec2 hm = vec2(' + glf(24 / FW) + ', ' + glf(24 / FH) + ');',
        '      float hk = 0.0;',
        '      hk = max(hk, (1.0 - smoothstep(0.0, hm.x, max(hr0.x - uv.x, uv.x - hr0.z))) * (1.0 - smoothstep(0.0, hm.y, max(hr0.y - uv.y, uv.y - hr0.w))));',
        '      hk = max(hk, (1.0 - smoothstep(0.0, hm.x, max(hr1.x - uv.x, uv.x - hr1.z))) * (1.0 - smoothstep(0.0, hm.y, max(hr1.y - uv.y, uv.y - hr1.w))));',
        '      hk = max(hk, (1.0 - smoothstep(0.0, hm.x, max(hr2.x - uv.x, uv.x - hr2.z))) * (1.0 - smoothstep(0.0, hm.y, max(hr2.y - uv.y, uv.y - hr2.w))));',
        '      hk = max(hk, (1.0 - smoothstep(0.0, hm.x, max(hr3.x - uv.x, uv.x - hr3.z))) * (1.0 - smoothstep(0.0, hm.y, max(hr3.y - uv.y, uv.y - hr3.w))));',
        '      sunK *= 1.0 - hk;',
        // карта полудня (core/prep.js noonMap, em.a): тень от зенита и нарисованная светотень — темнее и холоднее
        '      float t = mix(eg.a, eb.a, b.a) * sunK;',
        '      cw *= 1.0 - 0.2 * t;',
        '      cw = mix(cw, cw * vec3(0.66, 0.70, 0.82), t * 0.7);',
        // тушь (e2.0.56): тёмный штрих рисунка чуть глубже — карта полудня вдвое мельче кадра и штрих не трогает, а на рисунке без
        // нависающих частей (Никольский a) полдень иначе выходит мягче заката (G18 «мыло» ×0,998); как у полудня внутри (noonIn)
        // e2.0.104 (B31, G18 «полдень мыльнее заката» ×0,94 Погос f, 15–19.12): причина — закат (post, sunsetShade.dark) темнит тёмное
        // ×0,68 (l < 0,22, до 1 у l = 0,5), а полдень — только ×0,9 (nl < 0,15): у заката штрих на треть глубже. Теперь полдню — та же
        // тушь, что закату: та же кривая и тот же sunsetShade.dark здания. Белое и светлое (l ≥ 0,5) не трогаются, только темнит (G18
        // «ярче» не растёт). Замер e2.0.104 в облаке: Погос f 0,94 → 1,04, d 1,17 → 1,25. ?break=noon-shade — как было (×0,9, e2.0.56).
        E2.brk('noon-shade') ? '      cw *= mix(0.9, 1.0, smoothstep(0.15, 0.5, nl));'
          : '      cw *= mix(' + glf(cfg.effects.tod.sunsetShade.dark) + ', 1.0, smoothstep(0.22, 0.50, nl));',
        // e2.0.100 — тушь штриха (G18 «мыло» ×0,88–0,99 на e2.0.92–0.98): глубина тона e2.0.92 (post, кривая с пиком на l = 1/3) углубляет
        // тёмный закатный рисунок сильнее светлого дневного, и тушь e2.0.56 (только тёмное, множителем) её не перекрывает — яркостные кривые
        // (шире, гамма) штрих от бумаги не отделяют и темнят кадр. Полдню — локальный контраст рисунка: точка против четырёх соседей на 1,5 px
        // кадра (слой здания поверх земли, как в основе), ×(1 + 0,5·min(L − Lсоседей, 0)/L) — только темнит штрих, бумагу у линии не светлит
        // (без белых ореолов, lessons §7). В прямоугольниках героев (hk) — нет: соседи берутся из рисунка, а в точке уже ролик героя,
        // тушь «по чужому» рисунку сдвигала героя при наклоне (G23 c-aryk 0,82 → 4,43 px). ?break=noon-ink — как было (e2.0.98).
        E2.brk('noon-ink') ? '' : [
          '      { vec2 sd = vec2(' + glf(1.5 / FW) + ', ' + glf(1.5 / FH) + ');',
          '        vec4 b1 = texture2D(bld, pb + vec2(sd.x, 0.0)), b2 = texture2D(bld, pb - vec2(sd.x, 0.0)), b3 = texture2D(bld, pb + vec2(0.0, sd.y)), b4 = texture2D(bld, pb - vec2(0.0, sd.y));',
          '        vec3 n1 = b1.rgb + bgT(bg, atl, clamp(pc + vec2(sd.x, 0.0), 0.0, 1.0)).rgb * (1.0 - b1.a);',
          '        vec3 n2 = b2.rgb + bgT(bg, atl, clamp(pc - vec2(sd.x, 0.0), 0.0, 1.0)).rgb * (1.0 - b2.a);',
          '        vec3 n3 = b3.rgb + bgT(bg, atl, clamp(pc + vec2(0.0, sd.y), 0.0, 1.0)).rgb * (1.0 - b3.a);',
          '        vec3 n4 = b4.rgb + bgT(bg, atl, clamp(pc - vec2(0.0, sd.y), 0.0, 1.0)).rgb * (1.0 - b4.a);',
          '        float nL = 0.25 * dot(n1 + n2 + n3 + n4, vec3(0.299, 0.587, 0.114)), l0 = dot(cOrig, vec3(0.299, 0.587, 0.114));',
          '        cw *= max(0.0, 1.0 + 0.5 * (1.0 - hk) * min(l0 - nL, 0.0) / max(l0, 0.02)); }'
        ].join('\n')
      ].join('\n'),
      '      cw = mix(cw, skyCol * clamp(rel, 0.0, 1.06), nsw);'
    ].join('\n');
  },
  // полдень внутри: свет из окон рисунка — яркость, не фигуры. key — где свет: нарисованные светлые пятна (карта em.b считается
  // при подготовке кадра: размытая яркость против округи, штрих не в счёт) и маска окон em.a, сдвинутая на beam (пол и стена под окном)
  noonIn: function (cfg) {
    var glf = E2.glf, I = this.INSIDE;
    return [
      '      float key = eg.b;',     // карта нарисованного света (core/prep.js insideLight): пятна на полу и стенах
      '      float wb = 0.0;',     // окна рисунка (em.a): свет ложится от окна на beam — сумма проб вдоль луча, ближние сильнее
      '      for (int i = 0; i <= 6; i++) {',
      '        float fi = float(i) / 6.0;',
      '        wb = max(wb, texture2D(em, clamp(pc + beam * fi, 0.0, 1.0)).a * (1.0 - 0.5 * fi));',
      '      }',
      '      key = max(key, wb)' + (this.hasWx(cfg) ? ' * (1.0 - clamp(wx.x * 1.25, 0.0, 1.0))' : '') + ';',     // пасмурно снаружи — пятен света нет
      // множителем, а не подъёмом к белому: штрих внутри пятна остаётся штрихом (G18 «мыло»); тёмный штрих — глубже (тушь, как у полудня снаружи);
      // светлое мягко упирается в 0,99 (плечо от 0,85) — без выбитого белого
      '      float L0 = dot(c, vec3(0.299, 0.587, 0.114));',
      '      vec3 cw = c * mix(' + glf(I.shade) + ', ' + glf(1 + I.light) + ', key) * mix(0.84, 1.0, smoothstep(0.18, 0.5, L0));',
      '      float Lc = dot(cw, vec3(0.299, 0.587, 0.114));',
      '      if (Lc > 0.85) cw *= (0.85 + (Lc - 0.85) / (1.0 + (Lc - 0.85) / 0.14)) / Lc;'
    ].join('\n');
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
    var right = cfg.look.sunSide !== 'left', inside = this.hasInside(cfg), warmIn = E2.brk('inside-warm');
    var sK = inside && !warmIn ? 'uSunset * (1.0 - inr)' : 'uSunset';     // интерьер: закатной окраски нет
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
      // e2.0.92 (отзыв 09.12 «края деревьев — бледные белые фигни»): маска неба станка (половинная сетка, блоками) заходит на светлую листву крон,
      // и подкраска неба красила верх кроны бледно-голубым. Листва — жёлто-зелёный тон с насыщенностью (бумага неба — тёплая и почти серая):
      // там неба нет. ?break=sky-crown — как было. Окно — по замеру Никольского e под маской неба: листва — тон 0,12–0,20 при насыщенности > 0,2,
      // тёплая бумага неба между листьями — тон 0,06–0,09 при насыщенности 0,08–0,2 (первое окно 0,12–0,16 пропускало ~85 % кроны).
      E2.brk('sky-crown') ? '' : '    { vec3 sv = rgb2hsv(cOrig); skyW *= 1.0 - crown * smoothstep(0.16, 0.24, sv.y) * smoothstep(0.095, 0.115, sv.x) * (1.0 - smoothstep(0.45, 0.52, sv.x)); }',
      '    c = mix(c, mix(c, tinted, smoothstep(0.55, 0.85, rel)), skyW);',
      '    vec3 hv = rgb2hsv(c);',
      '    float gw = smoothstep(0.10, 0.16, hv.x) * (1.0 - smoothstep(0.36, 0.45, hv.x)) * smoothstep(0.06, 0.16, hv.y) * smoothstep(0.18, 0.40, hv.z) * (1.0 - skyW);',
      '    hv.x = mix(hv.x, GREEN_HUE, gw * GREEN_PULL);',
      '    hv.y = clamp(hv.y * (1.0 + gw * (GREEN_SAT - 1.0)) + gw * 0.05, 0.0, 1.0);',
      '    c = mix(c, hsv2rgb(hv), step(0.001, gw));',
      '    c = mix(cOrig, c, DAY_MIX * uDayK);',
      N ? [
        '    float nk = noonK * (1.0 - uSunset) * uDayK * uNoonOn;',
        '    if (nk > 0.001) {',
        inside ? '      if (inr > 0.5) {\n' + this.noonIn(cfg) + '\n      c = mix(c, clamp(cw, 0.0, 1.0), nk);\n      } else {' : '      {',
        this.noonOut(cfg),
        '      c = mix(c, clamp(cw, 0.0, 1.0), nk);',
        '      }',
        '    }'
      ].join('\n') : '',
      '  }',
      '  float winNight = eb.r * b.a + eg.g * inv;',
      '  float winBase = max(eb.b * b.a, eg.b * inv);',     // окна обоих слоёв — в em.b (core/prep.js); em.a — карта полудня
      inside ? '  c *= mix(1.0, ' + glf(this.INSIDE.dusk) + ', uSunset * inr);' : '',     // интерьер на закате: тот же свет, только тусклее
      '  float sK = ' + sK + ';',
      '  if (sK > 0.001 && hasS < 0.5) {',
      '    vec3 warm = c * ' + v3(SP.tint) + ';',
      '    vec3 skyTint = mix(' + v3(SP.skyLow) + ', ' + v3(SP.skyHigh) + ', smoothstep(0.10, 0.62, sc.y));',
      '    warm = mix(warm, c * skyTint * 1.02 + skyTint * 0.05, sky * 0.85);',
      '    vec2 gd = (sc - vec2(' + (right ? '1.08' : '-0.08') + ', 0.52)) * vec2(uAspect * 0.9, 1.0);',
      '    warm += ' + v3(SP.glowColor) + ' * exp(-dot(gd, gd) * 5.0) * ' + glf(SP.glowStrength) + ';',
      '    warm += ' + v3(SP.windowColor) + ' * winBase * ' + glf(SP.windowStrength) + ';',
      '    c = mix(c, warm, sK);',
      '  }',
      '  if (hasS > 0.5 && uSunMix > 0.001) c = mix(c, texture2D(sb, pb).rgb * b.a + texture2D(sg, pc).rgb * inv, uSunMix' + (inside && !warmIn ? ' * (1.0 - inr)' : '') + ');',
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
      '  }',
      // e2.0.92 (отзыв Нарека 09.12 «контрастности не помешало бы везде»): глубина тона — тёмное и средние тона чуть глубже, белое бумаги не трогается
      // (кривая только темнит), цвет точки не меняется (умножение). Все состояния: день, закат, ночь, погода.
      // ?tone=0 — без неё, 1 — умеренно (по умолчанию, γ 1,15), 2 — сильнее (γ 1,30).
      // e2.0.103 (G18 «полдень мыльнее заката» ×0,91 Погос f, 15–17.12): у кривой l − k·4l(1−l)² относительный контраст штриха (d ln l′ / d ln l)
      // зависит от яркости — ×1,21 у тёмного закатного рисунка (l ≈ 0,3–0,5) и ×1,10–1,17 у светлого дневного (l ≈ 0,7–0,85): закат становился
      // чётче полудня (с ?tone=0 G18 зелёный: f 0,91 → 1,03). Теперь степень l^γ: d ln l′ / d ln l = γ при ЛЮБОЙ яркости — все состояния глубже
      // поровну, тёмное и средние темнее, белое (l = 1) на месте, цвет точки тот же (умножение). γ 1,15 / 1,30 — то же затемнение середины (l = 0,5),
      // что у k 0,10 / 0,18. ?break=tone-curve — прежняя кривая (красный случай G18).
      this.toneK() > 0 ? (E2.brk('tone-curve')
        ? '  { float tl = lum(c); float tk = ' + glf(this.toneK()) + ' * tl * (1.0 - tl) * (1.0 - tl) * 4.0; c *= (tl - tk) / max(tl, 0.001); }'
        : '  { float tl = clamp(lum(c), 0.001, 1.0); c *= pow(tl, ' + glf(this.toneG() - 1) + '); }') : ''
    ].filter(function (l) { return l !== ''; }).join('\n');
    return {
      uniforms: ['uniform float uSunset; uniform float uSunMix; uniform float uNightMix; uniform vec2 uNightGS; uniform float uDayK; uniform float uNoonOn;'],     // uDayK: 0 — ?off=daylook (проверки G18: «день» = сам рисунок)     // uNightGS: ночь земли и неба 0..1 (для погоды и теней облаков)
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
  prepCfg: function (cfg) {   // INSIDE — какие кадры интерьеры (карта нарисованного света, core/prep.js); подготовка картинок ждёт старые имена настроек дня (миниатюры); свет окон — эффект lights (П2), пока постоянные e1.62
    var D = cfg.effects.tod.day;
    return { INSIDE: cfg.frames.map(function (f) { return f.kind === 'interior'; }), NOON_MAP: !!cfg.effects.tod.noon && !E2.brk('noon-flat'), DAY: { SKY_TOP: D.skyTop, SKY_HOR: D.skyHor, MIX: D.mix, GREEN_HUE: D.greenHue, GREEN_PULL: D.greenPull, GREEN_SAT: D.greenSat,
      SKY_REF: cfg.frames.map(function (f) { return f.effects.tod.sky.ref; }), SKY_END: cfg.frames.map(function (f) { return f.effects.tod.sky.end; }) } };
  },
  upload: function (G, entry, r) {
    entry.em = G.texRGBA(r.ew, r.eh, r.emis);
    var sk = entry.cfg.effects.tod.sky;
    entry.skyRef = [sk.ref, sk.end];
    entry.crown = sk.crown == null ? 1 : sk.crown;     // e2.0.92: вырез листвы из подкраски неба (схема: tod.sky.crown)
    entry.noonK = entry.cfg.effects.tod.noonK;
    entry.noonW = this.noonGains(r);
    entry.inr = entry.cfg.kind === 'interior' ? 1 : 0;
    entry.beam = entry.cfg.effects.tod.beam || [0, 0];
    entry.sg = null; entry.sb = null; entry.ng = null; entry.nb = null; entry.nT = null;
  },
  NO_RECT: [-9, -9, -9, -9],
  // прямоугольники кадра, где полдень не кладёт тени от зенита: герои (до 3) и шоу, пока оно идёт на этом кадре
  heroRects: function (f) {
    // e2.0.101: окно героя — объединение окон ВСЕХ его вариантов (rect и imageRect в media день/дождь/снег/ночь): в дождь зонт пары f
    // шире дневного rect, и тушь полудня лезла в героя (G23 f-pair в дождь 0,14 → 1,82 px)
    var fe = f.cfg.effects, R = ((fe.actors || {}).list || []).map(function (a) {
      var u = a.rect ? a.rect.slice() : null;
      Object.keys(a.media || {}).forEach(function (k) { (Array.isArray(a.media[k]) ? a.media[k] : [a.media[k]]).forEach(function (m) {
        [m && m.rect, m && m.imageRect].forEach(function (r) { if (r) u = u ? [Math.min(u[0], r[0]), Math.min(u[1], r[1]), Math.max(u[2], r[2]), Math.max(u[3], r[3])] : r.slice(); });
      }); });
      return u;
    }).filter(Boolean).slice(0, 3);
    var sh = E2.fxGet('show');
    if (sh && sh.run && sh.run.fr === f.idx && fe.show && fe.show.video && fe.show.video.rect) R.push(fe.show.video.rect);
    return R;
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
    gl.uniform1f(U['uCrown' + s], f.crown);
    gl.uniform1f(U['uHasS' + s], f.sg ? 1 : 0);
    gl.uniform1f(U['uNoonK' + s], f.noonK);
    gl.uniform1f(U['uHasN' + s], this.hasN(f));
    gl.uniform3f(U['uNoonW' + s], f.noonW[0], f.noonW[1], f.noonW[2]);
    gl.uniform1f(U['uInr' + s], f.inr);
    gl.uniform2f(U['uBeam' + s], f.beam[0], f.beam[1]);
    var R = this.heroRects(f), self = this;
    [0, 1, 2, 3].forEach(function (k) { var r = R[k] || self.NO_RECT; gl.uniform4f(U['uHr' + k + s], r[0], r[1], r[2], r[3]); });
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
    gl.uniform1f(U.uNoonOn, E2.off('tod') ? 0 : 1);     // e2.0.48: полдень — тон времени суток; __e2.off('tod') (G16, G17, G19: «день того же мига») — без него, иначе тени от зенита попадают в эталон
  },
  // второй проход нужен только на закате у кадров без закатного рисунка; интерьер — без длинных теней заката
  postAmount: function (S) {
    var no = function (f) { return !!f && (!!f.sg || (f.inr === 1 && !E2.brk('inside-warm'))); };
    return (no(S.fa) && (!S.fb || no(S.fb))) ? 0 : this.look().s;
  },
  needsPost: function (S) { return this.postAmount(S) > 0.001; },
  toneK: function () { var q = E2.query('tone'); return q === '0' ? 0 : (q === '2' ? 0.18 : 0.10); },
  toneG: function () { return E2.query('tone') === '2' ? 1.30 : 1.15; },     // e2.0.103: степень глубины тона (l^γ), одинаковая для всех яркостей
  postUniforms: function (gl, U, S) { gl.uniform1f(U.uSunsetPost, this.postAmount(S)); }
});
