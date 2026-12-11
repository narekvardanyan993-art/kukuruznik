# kit (A6) — библиотека моушн-элементов для роликов chka.am

Код: `content/remotion/src/kit/`. Демо (15 с): `report/kit/kit-demo.mp4`, кадры — `report/kit/kit-demo-sheet.jpg`; рендер — `npx remotion render src/index.ts kit-demo …` (в content/remotion), звук сводит `tools/kit_demo_sound.py` (A7).
Стиль: тушь, бумага, музейно, не мультяшно. Это графика кодом поверх фото; фото и здания кодом не дорисовываются (CLAUDE.md §4).

## 1. Что делает короткие ролики о истории и архитектуре живыми (разбор)

Ссылки — на каналы и серии; конкретные шорты в этом заходе по одному не пересматривались (без входа в соцсети), выводы — по их узнаваемому почерку.

| # | Канал / серия | Что делает их живыми |
|---|---|---|
| 1 | [The B1M](https://www.youtube.com/@TheB1M) | факт → кадр каждые 1,5–2 с; плашка «место · год» внизу; булавки на карте; звук — тихий «вжух» на смену плана, не на всё |
| 2 | [Johnny Harris](https://www.youtube.com/@johnnyharris) | бумага и карты; круги и стрелки, которые рисуются маркером по документу; зум к строке документа |
| 3 | [Vox](https://www.youtube.com/@Vox) (Missing Chapter, Darkroom) | архивное фото «на столе» с тенью (параллакс 2 слоя); выделение слова в тексте документа; текстура бумаги |
| 4 | [City Beautiful](https://www.youtube.com/@CityBeautiful) | городская история: фото «было/стало», пометки прямо на фото, простые карты |
| 5 | [Stewart Hicks](https://www.youtube.com/@StewartHicks) | рука рисует линии поверх архитектуры — объясняет форму, а не украшает |
| 6 | [Not Just Bikes](https://www.youtube.com/@NotJustBikes) | короткие подписи-ярлыки на фото улицы, стрелка к детали, сухой юмор паузой без музыки |
| 7 | [Kings and Generals](https://www.youtube.com/@KingsandGenerals) | стрелки движения рисуются по карте; счётчики; музыка отходит под голос |
| 8 | [Atlas Pro](https://www.youtube.com/@AtlasPro) | карта как камера: проезд к точке, затем выноска; крупная типографика на ключевой цифре |
| 9 | [Wendover Productions](https://www.youtube.com/@Wendoverproductions) | иконки-пиктограммы с простым движением по смыслу; один цвет акцента |
| 10 | [Atlas Obscura](https://www.youtube.com/@atlasobscura) | крупный план детали здания, потом общий; подпись места внизу |
| 11 | [Smarthistory](https://www.youtube.com/@smarthistory) | медленная камера по фасаду, остановка на детали в такт словам |
| 12 | [BBC Reel](https://www.youtube.com/@BBCReel) | архив + субтитры в такт с выделенным словом; тишина перед главным фактом |
| 13 | [Half as Interesting](https://www.youtube.com/@halfasinteresting) | темп: новая картинка на каждую мысль; шутка — через стоп-кадр и звук-«удар» |
| 14 | [Kurzgesagt — нет](https://www.youtube.com/@kurzgesagt) (антипример для нас) | идеальная векторная графика — «мультяшно», нам не подходит; берём только ритм |

**Общие выводы для нас:** (1) картинка меняется или в ней что-то происходит каждые 1,5–2,5 с; (2) субтитры в такт голосу с одним выделенным словом; (3) пометки рисуются рукой и показывают деталь, о которой говорит голос; (4) камера медленная и направленная (к детали), не «просто зум»; (5) звук — на событие, а не на всё; тишина перед главным фактом.

## 2. Элементы

| Элемент | Файл | Параметры | Звук-событие |
|---|---|---|---|
| Субтитры в такт голосу | `subtitles.tsx` → `<Subtitles>` | `words` (из `content/vo/<имя>-words.json`), `offset`, `keywords` (охра + подчёркивание пером), `y`, `size`, `color`, `accent`, `maxChars`, `from/to` | нет: звук субтитров — сам голос |
| 13 иконок тушью | `icons.tsx` → `<InkIcon>`, данные `icons-data.ts` | `name`, `x/y`, `size`, `at`, `dur` (0,6–1,2 с, жёстко), `color`, `width`, `seed`, `out` | `iconSfx(name, at)`: перо `pen_stroke` + удар движения (молоток `hammer_hit`, печать `stamp`, камень `stone_settle` …); глаз — тишина |
| Выноска к точке | `annotate.tsx` → `<Callout>` | `point`, `label`, `text`, `at`, `out`, `size`, `color` | `calloutSfx`: `pen_dot` + `pen_stroke` |
| Стрелка пером | `annotate.tsx` → `<InkArrow>` | `from`, `to`, `bend`, `at`, `dur`, `color`, `width` | `arrowSfx`: `pen_stroke` |
| Обвод пером | `annotate.tsx` → `<InkCircle>` | `box`, `at`, `dur`, `color`, `width` | `circleSfx`: `pen_circle` |
| Камера по фото | `camera.tsx` → `<PhotoCamera>`, `camAt`, `toScreen` | `src`, `w/h`, `keys` [{t,u,v,zoom}], `grade` | `cameraSfx`: «воздух» `air_move` только на проезде ≥ 1,5 с |
| Параллакс 2 слоя | `camera.tsx` → `<Parallax>` | `back`, `front` (вырез PNG) или без него — «фото на столе», `dx/dy`, `zoom`, `dur` | как у камеры |
| 4 перехода | `transitions.tsx` → `<KitTransition kind>` | `inkWipe` (мазок кисти), `paperTurn` (лист архива), `inkBleed` (пятно туши из точки `origin`), `burnCut` (засвет бумаги — удар); `at`, `dur` | `transitionSfx`: `brush_swipe` / `paper_turn` / `ink_bleed` / `impact_soft` |
| Нижняя плашка год · место | `lowerthird.tsx` → `<LowerThird>` | `year`, `place`, `at`, `out`, `x/y`, цвета | `lowerThirdSfx`: `paper_slide` |
| Ядро | `core.tsx` | шрифты (Noto Serif Armenian var, Noto Sans Armenian), палитра INK/PAPER/ACCENT/RUST, плавности, `InkFilter` (рваный край пера), `SfxEvent` | — |

Без дрожи: положение камеры и элементов считается из времени кадра (`frame / fps`), ничего не накапливается, кривые — `easeInOut`; шум края линий детерминированный (`seed`) и не меняется от кадра к кадру.

## 3. Правило частоты «без перебора»

1. **Один главный жест на план.** На фото — максимум одна пометка (выноска ИЛИ обвод ИЛИ стрелка) + субтитры. Второй жест — только если голос называет вторую деталь.
2. **Иконка — не чаще одной на 4–5 с** и только когда слово голоса и есть иконка (кран, печать, деньги…). Никогда — как украшение. В 25-секундном ролике ≤ 4 иконки.
3. **Субтитры — всегда**, но выделенное слово ≤ 1 на фразу (ключевая цифра / имя / глагол разрушения).
4. **Плашка год · место — один раз на смену места/года**, держится ≤ 3 с. Не на каждом плане.
5. **Переходы:** склейка встык — норма. Кит-переход — не больше 2–3 на ролик, каждый по смыслу: `inkWipe` — смена места; `paperTurn` — шаг в архив/время; `inkBleed` — вход в деталь/память; `burnCut` — только на ударе (одна на ролик).
6. **Камера — на каждом фото, но одна траектория**: к детали, о которой говорит голос. Параллакс — для портретов и «документов», ≤ 2 раз на ролик.
7. **Один цвет акцента на ролик** (охра по умолчанию; киноварь — печать/тревога).
8. **Звук — только у события, которое видно**, и не два удара ближе 0,4 с (карта звуков — A7).

## 4. Иконки и лицензия

Форма из Lucide (https://lucide.dev, пакет lucide-static v1.90.0): `stone` (камень), `key` (ключ), `stamp` (печать), `file-text` (документ), `clock` (часы), `banknote` (деньги), `eye` (глаз), `heart` (сердце), `move-right` (стрелка), `map-pin` (булавка), `hammer` (молоток) — 11 иконок.
Своими в той же сетке 24×24 (в Lucide нет): `crane` (кран), `bulldozer` (бульдозер).
«Тушью»: путь рисуется пером по очереди (strokeDasharray), неровный край — `feTurbulence + feDisplacementMap`, второй сухой проход кисти, движение по смыслу (молоток бьёт с искрами, печать опускается и оставляет оттиск киноварью, булавка падает с тенью, кран опускает крюк, часы — стрелка делает оборот, сердце бьётся дважды, глаз моргает, ключ поворачивается, камень падает и оседает, бульдозер едет, купюры сдвигаются).

**ISC License — Copyright (c) 2026 Lucide Icons and Contributors.** Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies. Полный текст: `content/remotion/src/kit/LICENSE-lucide.txt`.

## 5. Фото демо

- Бюзанд, старый дом и новые высотки, 2017 — «Yerevan old & new (3)», Preacher lad, CC BY-SA 4.0, Wikimedia Commons.
- Арами 9 без крыши, 2012 — vahemart (panoramio), CC BY-SA 3.0, Wikimedia Commons «Yerevan, Arami st. 9, House of Fadey Qalantharyan».
- Окно Арами 9 с деревом, 2015 — Armineaghayan, CC BY-SA 4.0, Wikimedia Commons «Արամի փող. 9, 2015».
- Шрифты: Noto Serif Armenian, Noto Sans Armenian — SIL OFL 1.1.
