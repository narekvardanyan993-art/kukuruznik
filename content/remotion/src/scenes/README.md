# Монтажёр — грамматика сцен (шаг 2, Duet A, 19.12)

Одна доска `content/studio/ИМЯ/board.json` → кадры. Ничего «под ролик» в коде: всё, что отличает ролики, — в board.json.

- `scenes.tsx` — 4 рисованных типа + финал: `map` (улицы чертятся, точка обводится от руки, подпись пишется), `timeline` (линия, годы, маркер-отрезок, счётчик лет, зачёркивание), `photo` (фото целиком, камера к детали не дальше, чем предмет в окне; овал от руки, стрелка, подпись, автор), `document` (рваная полоса, маркер по словам, остальное гаснет), `final` («Չկա, բայց կա» + chka.am).
- `draw.ts` — «рука»: evolvePath (@remotion/paths), roughjs 4.6.6 (генератор без DOM — тот же, что внутри @remotion/rough-notation), рисованное «на двойках» (12 поз/с), камера плавно. Временные токены `TOK` — до файла стиля Duet B.
- `grammar.mjs` — общие числа и геометрия для сцен, листа и гейтов.
- `Studio.tsx` + композиция `studio` в `Root.tsx` — рендер Remotion: `props.board` = содержимое board.json.
- `board_check.mjs` — гейты G1–G16 до рендера (тип, подряд, фото ≤ 25 %, длина сцены 2–6 с, первое событие ≤ 0,3 с, автор фото, предмет в окне, карта OSM с подписью, годы и счётчик только из facts.json, документ с источником и маркером, финал ≤ 5 слов, все фразы story.json по порядку). Красное — код 1.
- `preview.mjs` — лист 12 точек и немой черновик БЕЗ браузера (react-dom/server → cairosvg → ffmpeg), ≈ 1 мин на 23 с в облаке.
- `osm_streets.mjs` — ответ Overpass (`out geom`) → улицы сцены map (`--board … --scene s2`).
- `test_scenes.mjs` — самопроверка (гейты, геометрия, OSM, SVG всех сцен).

```
node content/remotion/src/scenes/board_check.mjs content/studio/kukuruznik-test/board.json
node content/remotion/src/scenes/preview.mjs content/studio/kukuruznik-test/board.json --sheet --mp4
node content/remotion/src/scenes/test_scenes.mjs
npx remotion render src/index.ts studio out.mp4 --props='{"board": …}'   # на Маке, из content/remotion
```

## Приёмы из эталонов Нарека (A-РЕФ, 19.12)
- `fx.tsx` — слои поверх любой сцены по `scene.fx` в board.json: `grid`, `tone: dark`, `gobo`, `bokeh`, `select`, `ortho`, `crack`, `snap`, `jcut`. Фото: `p.mark: "select"` (рамка с ручками + Г-выноска вместо овала). Финал: `p.stack: true` (3 шрифта, слова из размытия). Без SVG-фильтров — лист и Remotion одинаковы.
- Гейты FX1–FX9 (`grammar.mjs checkFx`, вызываются из board_check) и план звука `fxCues` (J-cut за 0,12 с до склейки, вакуум перед финалом).
- Демо: `content/studio/kukuruznik-test/board-refs.json` (A/B с board.json). Карточки: `library/cards/ref-*.json`. Тест: `node content/remotion/src/scenes/test_fx.mjs`.
- Голос студии: Roger (`tools/vo_whole.py` STUDIO_PROFILE, `studio_voice()`, casting.json → studio_default); карточки `library/cards/voice-*.json`.

## Шаг 3 (Duet A, 19.12)
- Токены — из `style/tokens.ts` (Duet B): `draw.ts` больше не держит своих цветов. Времена событий — `timing.mjs` (`sound/events.json` B + `events_a.json` для новых типов); сцена двигает событие под слово голоса через `scene.at`.
- Переходы по парам: `timing.mjs planCuts` (то же правило, что `transitions/pairs.mjs`, тест сверяет) + `pairs_a.json`; `ink` рисуется в `BoardFrame` (`transitions/ink.mjs` B, линии `exitD/entryD` в `scenes3.tsx`), `cut` — прямой рез без наплыва.
- Новые типы (`scenes3.tsx`): number, wasis, detail, scheme, type, grid; гейты G17–G24 — `check3.mjs`.
- Раскадровка по голосу: `node storyboard.mjs content/studio/ИМЯ/shots.json` → `board.json` (склейка за 0,1 с до слова, события на словах, голос не режется).
- Звук: `node mix.mjs content/studio/ИМЯ/board.json --video …-draft.mp4` → `ИМЯ-mix.wav` + `ИМЯ.mp4` (план B + scene.at, −14 LUFS, пик −1).
- Нужны файлы Duet B (B-СТ2): `src/sound/`, `src/style/`, `src/transitions/`. Тесты: `test_step3.mjs` 110/110.
