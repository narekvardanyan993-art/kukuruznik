# Звук в коротких роликах — учебник и карта звуков (A7, 11.12.2026)

> **Справочник, не закон.** Что действует для роликов сейчас — `docs/VIDEO.md`; при споре прав он. Файл не перенесён в архив, потому что на него ссылается код.

Для роликов музея chka.am (V2, Remotion + build_v2) и для шаблонов кафе. Закон сборки — `docs/VIDEO-V2.md` §12, гейт — `law_sound` в `tools/build_video.py`.
Пример «плохо / хорошо» на одном монтаже (15 с, kit-демо): `report/kit/a7-sound-bad.mp4` и `report/kit/a7-sound-good.mp4`.

## 1. Почему звук решает

Зритель TikTok/Reels сначала слышит, потом смотрит: звук говорит «что-то случилось» раньше, чем глаз понял кадр. Хороший звук не замечают — замечают, что ролик «дорогой». Плохой звук замечают сразу: шипит, свистит, одно и то же «вжух» на всё, музыка заглушает голос.
Базовые тексты: Randy Thom, «Designing a Movie for Sound» — http://filmsound.org/randythom/confess.html (звук проектируют вместе с монтажом, а не «добавляют потом»); вся библиотека статей — http://filmsound.org.

## 2. Слои (сверху вниз по важности)

| Слой | Что | Громкость к голосу (голос = 0 dB) | Наше |
|---|---|---|---|
| Голос | рассказ, смысл | 0 | ElevenLabs Roger (`tools/vo_eleven.py`) |
| Звук события | то, что ВИДНО: штамп, удар, табличка падает, перо рисует | −10 … −22 dB; удар −6 … −10 | `content/sfx/`, поле `sfx` у плана |
| Атмосфера (фон) | зал, улица, кафе — «где мы» | −24 … −30 dB, ровно | `audio.layers` (`amb_hall-1`, `cafe_room-1`) |
| Музыка | настроение и темп | −8 … −12 dB без голоса; под голосом ещё −8 dB (приглушение) | `content/music/`, Eleven Music |

Правило: **одновременно ясно слышно не больше двух слоёв** — голос + одно (событие ИЛИ музыка). Остальное тише или молчит.

## 3. Приглушение музыки под голос (ducking)

- Музыка уходит вниз, когда говорит голос, и возвращается в паузах. У нас — `sidechaincompress` в `build_v2.py` (атака 20 мс, отпускание 350 мс), в kit — `MusicBed voice=[…]`. Документация фильтра: https://ffmpeg.org/ffmpeg-filters.html#sidechaincompress
- Глубина 6–10 dB. Меньше — голос тонет; больше — музыка «качается» и это слышно.
- Отпускание 300–500 мс: музыка возвращается мягко, не прыгает между словами.
- Итог ролика: −14 LUFS с голосом (наш гейт), пик ≤ −2 dBTP. Что такое LUFS: EBU R128 — https://tech.ebu.ch/publications/r128

## 4. Тишина

- Тишина перед главным фактом (0,3–0,6 с без музыки) работает сильнее любого удара. У нас: `clock.freeze` глушит музыку на заморозке.
- Глаз, взгляд, «мысль» — без звука (иконка `eye` в kit нарочно немая).
- Финал: голос сказал последнее — музыка доигрывает 1–1,5 с и уходит в ноль (fade 1,2–1,4 с). Без «хвоста» из ударов.

## 5. Звук на склейках и «ударные» моменты

- Обычная склейка — без звука: звук на каждую склейку = шум.
- Переход-жест (мазок туши, лист архива) — свой тихий звук (−14 … −20 dB), начало звука = начало движения.
- Удар (кульминация, «снесли», «14 из 21») — **один на ролик**, низкий (impact_soft, hammer_hit), −6 … −10 dB, перед ним 0,3 с тише.
- Звук не опаздывает: пик звука в пределах 0,05 с от события (гейт: атака ≤ 0,15 с).
- Два звука не ближе 0,12 с — иначе слипаются в «шорох».

## 6. Типичные ошибки (и как гейт их ловит)

| Ошибка | Почему плохо | Гейт |
|---|---|---|
| Шипение (бумага, ручка, сковорода на весь план) | на телефоне звучит как помеха | `law_sound`: hiss > 0,5 дольше 0,3 с — красный |
| Свист / whoosh на всё | дёшево, «шаблон из CapCut» | имя whoosh/swoosh/swish/whistle — красный; нарастание > 0,15 с — красный |
| Один и тот же звук на всё | ухо перестаёт слышать, ролик «пластиковый» | один файл > половины событий — красный |
| Звук громче голоса | смысл теряется | `db` > −6 — красный |
| Музыка без приглушения | голос тонет | музыка > −8 dB при голосе — красный; приглушение в сборке всегда |
| Стоковая музыка «эпик/укулеле» без смысла | рушит музейный тон | выбор по §9 ниже (не гейт — глазами) |
| План без звука события | «просто картинка» на слух | у каждого плана `sfx` — иначе красный |

## 7. Карта звуков: события нашего монтажа

| Событие (kit / build_v2) | Характер | Длина | Громкость к голосу | Файл |
|---|---|---|---|---|
| Появление текста / субтитры | нет звука — звук субтитров это голос | — | — | — |
| Плашка год · место | мягкое скольжение картона по ткани | 0,3–0,5 с | −18 dB | `paper_slide-1` |
| Иконка рисуется | тихое перо/маркер по картону | 0,2–0,4 с | −22 dB | `pen_stroke-1` |
| Иконка — движение по смыслу | предметный звук: молоток, печать, ключ, цепь крана, бульдозер, купюры, стук сердца, булавка, камень | 0,3–1,0 с | −10 … −18 dB | `hammer_hit-1`, `stamp_1`, `key_turn-1`, `crane_chain-1`, `bulldozer_rumble-1`, `banknote-1`, `heart_thump-1`, `pin_drop-1`, `stone_settle-1`, `tick_1` |
| Выноска: точка + линия | тик пера, потом линия | 0,1 + 0,3 с | −18 / −22 dB | `pen_dot-1`, `pen_stroke-1` |
| Стрелка рисуется | линия маркером | 0,3 с | −20 dB | `pen_stroke-1` |
| Обвод | круг углём | 0,3 с | −20 dB | `pen_circle-1` |
| Проезд камеры ≥ 1,5 с | «воздух» комнаты, почти не слышно; не чаще раза в 6 с | 1–1,6 с | −26 dB | `air_move-1` |
| Переход inkWipe | мазок широкой кисти | 0,4 с | −16 dB | `brush_swipe-1` |
| Переход paperTurn | лист архива | 0,5 с | −14 dB | `paper_turn-1` |
| Переход inkBleed | глухая капля туши | 0,4 с | −20 dB | `ink_bleed-1` |
| Удар / кульминация (burnCut) | низкий мягкий удар, книга о стол | 0,3 с | −8 … −10 dB | `impact_soft-1` |
| Камни, стройка, разрушение | реальный материал: туф крошится, камень поднимают | 0,5–1,4 с | −10 … −14 dB | `stone_crumble-1`, `stone_lift-1`, `chisel_tuff-1` |
| Финал (табличка/логотип) | один предметный звук + тишина | ≤ 1 с | −8 … −10 dB | `sign_clang-1`, `stamp_1` |

## 8. Карта звуков: кафе (шаблоны Duet B)

| Событие | Характер | Длина | Громкость к голосу | Файл |
|---|---|---|---|---|
| Пар кофемашины | мягкий, тёплый, без свиста | 1–1,5 с | −16 dB | `cafe_steam-1` |
| Налив кофе | тёплая струя в керамику | 1–1,4 с | −14 dB | `cafe_pour-1` |
| Чашка на блюдце | один тихий звон | 0,2 с | −14 dB | `cafe_cup-1` |
| Нож по хлебу | два хрустящих реза | 0,6–1 с | −14 dB | `cafe_knife-1` |
| Сковорода | короткое шипение масла — **только 0,5–1 с, обрезать**, иначе это «шипение» по гейту | ≤ 1 с | −18 dB | `cafe_sizzle-1` (hiss 0,94: для кафе — только короткий кусок) |
| Шум зала | тихий гул без слов, звон посуды | весь ролик | −28 dB | `cafe_room-1` |
| Цена / меню / адрес | тик карандаша, булавка | 0,1–0,3 с | −18 dB | `pen_dot-1`, `pin_drop-1` |

## 9. Музыка: где брать без проблем с правами и как выбирать

**Где (коммерческие ролики, кафе):**
- Eleven Music — наш основной (платный тариф ElevenLabs: свои ролики и посты клиентов — можно; генератор `content/remotion/music_eleven.py`). Условия: https://elevenlabs.io/terms-of-use
- YouTube Audio Library — бесплатно, часть треков требует указать автора (смотреть пометку у трека): https://www.youtube.com/audiolibrary
- Pixabay Music — бесплатно, без указания автора, коммерческое использование можно; нельзя продавать трек отдельно: https://pixabay.com/service/license-summary/
- TikTok Commercial Music Library — для рекламных/бизнес-аккаунтов кафе в TikTok: https://ads.tiktok.com/business/creativecenter/music/pc/en
- Free Music Archive — только треки с CC BY / CC0 (CC BY-NC — НЕ для кафе): https://freemusicarchive.org
- Incompetech (Kevin MacLeod) — CC BY 4.0, указать автора: https://incompetech.com
- Нельзя: «трендовые» треки из приложения в коммерческих роликах кафе, музыка с YouTube «no copyright» без лицензии, BBC Sound Effects (RemArc — только некоммерческое).

**Как выбирать:**
- Музей: медленно (60–80 BPM), фортепиано/струнные/дудук-подобные тембры, без барабанов и «эпика»; в миноре или модально. Темп монтажа ≈ доли такта (план 1,5–2,5 с = 2–3 доли при 72 BPM).
- Кафе-уют: 85–100 BPM, акустическая гитара/лёгкий джаз; кафе-бранч/энергия: 100–115 BPM; ресторан-вечер: 70–85, тёплый джаз/лаунж.
- Музыка не должна иметь слов (поверх голоса) и не должна начинаться с громкого вступления.

## 10. Источники звуков: наша библиотека (`content/sfx/`, 50+ файлов, лицензия каждого — `content/sfx/SOURCES.md`)

- Pixabay (Pixabay Content License: бесплатно, коммерческое использование можно, без указания автора; нельзя распространять звук отдельно): `stamp_1` (81635), `tick_1` (517465), `tick_2` (608625), `key_1` (393908), `key_enter` (546557), `key_soft` (80731), `click_tap` (547872), `pop_soft-ui` (348820), `pop_drop-1` (131023), `pop_drop-2` (85731), `out_pop` (423717), `out_pop-2` (91931), `scroll_watch-1` (411509), `scroll_watch-2` (72055), `whoosh_page` (336933); whoosh_thin/whoosh_simple — в V2 запрещены. Страницы: `https://pixabay.com/sound-effects/<id>/` (поиск по номеру).
- Freesound — для новых звуков брать только с фильтром CC0 (https://freesound.org/search/?f=license:%22Creative+Commons+0%22); CC BY — с указанием автора в SOURCES.md; CC BY-NC — нельзя.
- Sonniss GDC Game Audio Bundle — бесплатно, коммерческое использование без указания автора (https://sonniss.com/gameaudiogdc); ставится архивом в десятки ГБ — на Мак не качали (лимит «модели/файлы > 1 ГБ»), брать по одному файлу при нужде.
- ElevenLabs Sound Effects (наш тариф; `content/remotion/sfx_eleven.py`, после каждого — `sfx_check.py`): `paper_slide-1/2`, `paper_card-1`, `paper_turn-1`, `pen_stroke-1`, `pen_dot-1`, `pen_circle-1`, `brush_swipe-1`, `ink_bleed-1`, `impact_soft-1`, `air_move-1`, `hammer_hit-1`, `crane_chain-1`, `bulldozer_rumble-1`, `key_turn-1`, `banknote-1`, `heart_thump-1`, `pin_drop-1`, `stone_crumble-1`, `stone_lift-1`, `stone_settle-1`, `chisel_tuff-1`, `sign_clang-1`, `amb_hall-1`, `flap_board-1`, `pa_chime-1`, `breaker_clunk-1`, `print_dot-1`, `paper_tear-1`, `glass_dock-1`, `switch_off-1`, `cafe_steam-1`, `cafe_pour-1`, `cafe_cup-1`, `cafe_knife-1`, `cafe_sizzle-1`, `cafe_room-1`.

## 11. 10 запросов для ElevenLabs Sound Effects (проверены 11.12: после sfx_check без шипения)

Секрет запроса: материал + действие + «close, dry, warm» + запреты «no whoosh, no hiss, no music». Бумага и ручка шипят — просить «felt-tip / charcoal on cardboard, low muted».
1. `a soft felt-tip marker drawing one quick line on thick cardboard, low muted dry rub, warm and dull, no scratch, no hiss, no whoosh, no music` — 0,5 с (перо/стрелка)
2. `a soft charcoal stick drawing one round circle on thick cardboard, low muted rub, warm and dull, no scratch, no hiss, no whoosh, no music` — 0,7 с (обвод)
3. `one slow broad stroke of a soft wet paint roller on a wooden board, low muted smooth drag, warm and dull, no bristle noise, no hiss, no whoosh, no music` — 0,6 с (мазок-переход)
4. `a single heavy old archive page turned by hand, soft low paper flap, close, dry room, no crackle, no hiss, no music` — 0,7 с
5. `a low soft cinematic thump like a heavy book closed on a wooden table, deep and short, warm, no boom tail, no whoosh, no hiss, no music` — 0,6 с (удар)
6. `one heavy wooden mallet blow on a large stone block, deep solid low thud, close, warm low end, no ring, no debris, no hiss, no music` — 0,6 с
7. `an old soft volcanic tuff stone block cracks and a corner crumbles, small pieces and grit trickle down a pile of stone blocks outdoors, close, dry, low and warm, no wind, no hiss, no music` — 1,4 с
8. `a construction crane hook chain lowering, a few heavy metal chain links clinking slowly, distant city, dry, no whoosh, no hiss, no music` — 1,0 с
9. `hot coffee poured into a ceramic cup, warm liquid pour, close, quiet cafe, no music` — 1,4 с (кафе)
10. `quiet cozy cafe room tone, soft distant murmur of a few people without clear words, light cup clinks, no music` — 8 с (кафе, фон)

Брак первого захода (шипели или «нарастали»): перо «dip pen on textured paper», «pencil circles», «wet ink brush on watercolor paper», «paper label slid across a table», «hammer on stone wall with chips» — лежат в `content/sfx/_old/*_hiss.mp3`.

## 12. Пример «плохо / хорошо» (kit-демо, 15 с)

- Плохо (`a7-sound-bad.mp4`): на каждое событие один и тот же whoosh на −3 dB, музыка −4 dB без приглушения. Замер: огибающая не падает 10,5 с из 15 — «стена», атака 0,45 с (свист).
- Хорошо (`a7-sound-good.mp4`): каждое событие — свой звук по карте §7 (−10 … −26 dB), музыка −20 dB и уходит ещё на −8 dB под фразы, удар burnCut один. Замер: −16,5 LUFS, шипения нет (0,003), звук «дышит» (громко 3,3 с из 15).

## 13. Мягкая палитра (M2, 11.12 — отзыв Нарека «звуки примитивные, нужны мягкие»)
Тихие тактильные звуки вместо ударов. Все — Eleven Sound Effects (`sfx_eleven.py`), прошли `sfx_check` (paper, settle — обрезаны до пика; plate — lowpass 2,6 кГц; исходники в `_old/`).

| Событие | Файл | Громкость к голосу |
|---|---|---|
| начало ролика, открытие темы | `soft_bloom-1` (одна мягкая нота фортепиано) | −18 |
| точка, счётчик, «щелчок» мысли | `soft_tick-1`, `soft_drop-1`, `soft_drop-2` (капли, маримба) | −14 … −18 |
| плашка, подпись, лист | `soft_paper-1` | −16 … −20 |
| стрелка, касание фото | `soft_tap-1` | −16 |
| камни, обвал (вместо стука) | `soft_settle-1` (камешки в ткани) | −14 … −20 |
| предмет ложится (табличка) — один акцент | `soft_plate-1` | −10 |
| атмосфера всего ролика | `amb_room-1` (ночной пустой зал, 8 с, по кругу) | `audio.amb`, −30 |

Правила: события всегда ниже голоса; одновременно ясно слышны голос + один слой; громкий удар — не больше одного на ролик и только если история про удар. Сборка: `audio.amb` + `amb_db` (build_v2 кладёт атмосферу по кругу на весь ролик с мягким входом/выходом).

## 14. Звуки вида «Галерея» (M5, 12.12)
Решение Нарека: звуки B8 (синтез numpy) не брать — «странные, как 8-бит». Шесть событий вида C — настоящие тихие касания, `content/remotion/sfx_eleven.py` (по 2 дубля; шипящие — в `content/sfx/_old/*_hiss.mp3`, бумага смягчена lowpass 2,6 кГц):

| Событие | Файлы | Что звучит | Обычно, dB |
|---|---|---|---|
| появление отпечатка | `gal_card-1`, `gal_card-2` | деревянная рамка касается стены | −16 |
| уход / лист | `gal_out-2` | палец по плотной бумаге (lowpass) | −16…−20 |
| метка / точка | `gal_dot-1`, `gal_dot-2` | касание стекла витрины / кончик карандаша по дереву | −20 |
| этикетка | `gal_label-2` | карточка в деревянный держатель | −18…−20 |
| переход по стене | `gal_pan-2` (`gal_pan-1` — шаги по деревянному полу) | рамка в войлоке скользит по стене | −18 |
| акцент | `gal_accent-1` (калимба), `gal_accent-2` (войлочное фортепиано) | одна низкая нота | −14…−18 |

Вместе с мягкой палитрой §13 (капли огней `soft_drop`, `soft_tick`, бумага `soft_paper`) и тоном зала `amb_room-1` (−30). Без whoosh, писка и синтетики.
