# Никольский собор — страница без рисунков (17.11.2026)

Что заполнено без Gemini/Veo, где стоят заглушки и что нужно от советника. Тексты hy — черновик, ждут вычитки Нарека.

## 1. Готово
- `tests/surb-nikolay/building.e2.json` — meta, app, links, text (title, pageTitle, plaque, panelTitle, welcome), подписи всех 5 кадров на hy/ru/en, facts (9 текстов точек), aboutFacts, открытка (`postcard`: имя, годы, chka.am/surb-nikolay, экспонат № 4, факт оборота; `postcardFile`), карточка главной (`card`), блок `live`. `stanok config tests/surb-nikolay check` — схема черновика зелёная; осталось 9 замечаний, все ждут рисунков (небо, кроны, герои).
- `tests/surb-nikolay/about.html` (архив + хроника) и `history.html` (5 глав + источники) — по образцу Погоса, ru/hy/en. Снимки 390×844: `report/nikolay-page/`.
- Не заведено сознательно: `sale` (продавать ли места надписей у собора — решение Нарека), `inscriptions`.

## 2. Точки (effects.hotspots) — расставить после рисунков дня
Тексты уже в `facts`. Места (u, v) — по готовому рисунку, `stanok config tests/surb-nikolay set nikolay_a.effects.hotspots.list '[…]'`.

| Кадр | key | На чём точка | layer |
|---|---|---|---|
| a | domes | центральная глава | building |
| a | place | крыльцо / низ фасада | building |
| a | tiflis | фаэтон (как на открытке) | bg |
| b | military | собор в глубине улицы | building |
| b | square | мостовая первого плана | bg |
| c | tuff | кладка стены у портала (два цвета) | building |
| c | building | дверь портала | building |
| d | builders | барабан главы | building |
| e | demolished | ворота сада (вид на площадь) | bg |

Правило: без цифр и обводок, как у Кукурузника (`lessons.md` §10); 2–3 точки на кадр.

## 3. Заглушки (ждут рисунка)
| Что | Чем станет | Откуда |
|---|---|---|
| frames/ (пусто) | 5 кадров | S2–S4: `prompts.md` §1–§4 → `stanok intake tests/surb-nikolay nikolay_<a…e> day|night|bg|snow <файл>` (папка мастера = имя кадра `nikolay_a`, не `a`) → `stanok layers` |
| `card.webp` | обложка карточки главной | вырезка из рисунка кадра a (после S4) |
| `og.jpg`, `meta.ogImage` | картинка ссылки | `tools/make_og.py tests/surb-nikolay/frames/nikolay_a.webp --out tests/surb-nikolay/og.jpg` (после S4) |
| лицо открытки | движок снимает текущий кадр | само, после S4 |
| шоу кадра a | `effects.show` | `prompts.md` §5 (рисунок «стало») + §8 (Veo) → `stanok show` |
| герои (≥ 2 с эмоцией) | `effects.actors` | `prompts.md` §6–§7 → `stanok actor` |
| фото архива на about/history | `tests/surb-nikolay/gallery/*.webp` | §4 ниже; сейчас вместо них ссылки на страницы снимков |

## 4. Фото архива (скачать советнику, только после «да» на скачивание; все PD по страницам Commons)
| Файл | Страница |
|---|---|
| gallery/building-1899.webp | commons: Достраивающийся_Никольский_собор_в_Эривани.jpg |
| gallery/street-1900.webp | commons: 1900._Крепостная_улица_и_православный_Никольский_собор.jpg |
| gallery/postcard-1906.webp | commons: Собор_Николая_Чудотворца_на_Соборной_площади,_Ереван.jpg |
| gallery/soldiers-1919.webp | commons: Yerevan_soldliers_1919.jpg (PD в США; «может не быть PD вне США») |
После скачивания — заменить списки-ссылки на галерею как у `tests/pogos-petros/about.html` и вставить фото в главы 1–3 `history.html`.

## 5. Очередь для советника (Gemini/Veo, по порядку)
Точный порядок по шагам — файлы-вложения, аккаунт, команда intake/crop/actor/show на каждую картинку и ролик: **`order.md`**. Ниже — коротко.
1. Окно 1, аккаунт 1: `prompts.md` §1 — день a, b, c, d, e → лист пяти кадров Нареку.
2. Окно 2: §2 ночь ×5, §3 подложка a, b, d, e.
3. Окно 3: §4 зима ×5, §5 «стало», §6 состояния героев ★.
4. Veo: §7 фаэтонщик, фотограф, караван (день/дождь/снег); §8 шоу кадра a.
Перед заходом — `stanok channel` (обе стороны), правка — новый чат с точным файлом.
