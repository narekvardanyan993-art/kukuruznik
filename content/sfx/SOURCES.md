# Звуки — Pixabay (Pixabay Content License: бесплатно, без указания автора; нельзя распространять звук отдельно)
- pop_soft-ui.mp3 — abhicreates «soft subtle ui pop sfx» 348820
- pop_drop-1.mp3 — Universfield «Water Drop» 131023
- pop_drop-2.mp3 — freesound_community «water drop» 85731
- whoosh_thin.mp3 — Universfield «Thin Swoosh» 352756
- whoosh_simple.mp3 — DRAGON-STUDIO «Simple Whoosh» 631457
- whoosh_page.mp3 — creatorshome «turn a page» 336933
- click_tap.mp3 — vadim_makes_sound «soft app button tap 2» 547872
- stamp_1.mp3 — freesound_community «stamp» 81635
Типы для шаблона: pop_* (появление), whoosh_* (уход/карточка), click_* (тап), stamp_* (штамп).
- key_1.mp3 — DRAGON-STUDIO «single key press» 393908
- key_enter.mp3 — vadim_makes_sound «mechanical keyboard enter» 546557
- scroll_fast.mp3 / scroll_slow.mp3 — soundshelfstudio «ui scroll fast/slow» 521940 / 522213
- tick_1.mp3 — soundshelfstudio «ui checkbox tick» 517465; tick_2.mp3 — turning_pages «soft ui hover tick» 608625
- out_pop.mp3 — soundreality «pop» 423717
Новые типы: key_* (буква), scroll_* (прокрутка), tick_* (линейка/точки/микро-ритм), out_* (исчезновение).
- scroll_watch-1.mp3 — spinopel «wind a mechanical watch» 411509; scroll_watch-2.mp3 — freesound_community «analog stopwatch winding» 72055 (звук прокрутки = завод механических часов; старые scroll_fast/slow убраны в _old/)
- out_pop-2.mp3 — freesound_community «pop» 91931; key_soft.mp3 — freesound_community «mechanical key soft» 80731

# 18.11 v3c — ElevenLabs Sound Effects (платный тариф ElevenLabs: свои ролики и посты можно, как Eleven Music; генератор — content/remotion/sfx_eleven.py, пик выровнен до −6 dB)
- paper_slide-2.mp3 — «soft light rustle of an old paper photograph moved by hand on a table» 0,6 с
- paper_card-1.mp3 — «a thick cardboard photo card softly placed down on a cloth-covered table» 0,5 с
- брак (в _old/): paper_slide-1_hiss.mp3 (шипит 82 % выше 4 кГц), paper_card-2_swish.mp3 (нарастает 0,25 с — как свист); сырые ответы — _old/raw-*.mp3
Тип paper_* — движение камеры / шторка (v3c). whoosh_* в роликах v3c запрещены (R23), файлы оставлены для старых сценариев.

# 10.12 r26 «Звартноц» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), детали номеров
- amb_hall-1.mp3 — гул круглого зала аэропорта 80-х, неразборчивая толпа, без объявлений и слов (22 с)
- flap_board-1.mp3 — треск перекидного табло; pa_chime-1.mp3 — двухтоновый сигнал громкоговорителя
- breaker_clunk-1.mp3 — рубильник в пустом зале; print_dot-1.mp3 — матричный принтер с рывками бумаги
- paper_tear-1.mp3 — разрыв плотного талона (hiss 0,74 по sfx_check: шорох разрыва и есть звук; тихо и только в номере талона)
- брак: _old/pen_draw-1_hiss.mp3 (скрип рапидографа, hiss 0,89 — как свист)
Голос диктора объявления — content/vo/g-r26-ann.mp3: синтез ElevenLabs (премейд-голос Sarah), не чужая запись.

# 11.12 r27 «МИД» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), детали номеров и слоя деталей фото
- chisel_tuff-1.mp3 — резец с киянкой по туфу (hiss 0,00); switch_off-1.mp3 — щелчок старого выключателя (окна гаснут)
- glass_dock-1.mp3 — тяжёлое стекло глухо встаёт к камню (объёмы прилипают); stone_settle-1.mp3 — камешки осыпаются на камень (hiss 0,35)
- брак: _old/sand_crumble-1_hiss.mp3 (песок, hiss 0,77 — шипит); _old/pen_draw-1_regen-1112.mp3 и _regen2 — генератор сделал забракованный pen_draw-1 заново, строка в SOUNDS закомментирована
# 11.12 r28 «Улица Арами» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), события номеров
- stone_crumble-1.mp3 — туфовый блок трескается и осыпается крошкой (hiss 0,11); stone_lift-1.mp3 — тяжёлый камень отрывают от земли: скрежет и глухой удар (hiss 0,00)
- sign_clang-1.mp3 — эмалированная табличка улицы падает на груду камней: металлический удар, дребезг, камешки (hiss 0,08)

# 11.12 A6/A7 kit и кафе — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф; карта — docs/SOUND.md §7–8)
- pen_stroke-1, pen_circle-1 — перо/обвод (felt-tip / charcoal on cardboard), начало обрезано до пика и lowpass 2,8 кГц (ffmpeg; исходники — _old/*_prelp.mp3)
- pen_dot-1, brush_swipe-1, paper_turn-1, ink_bleed-1, impact_soft-1, air_move-1, hammer_hit-1, crane_chain-1, bulldozer_rumble-1, key_turn-1, banknote-1, heart_thump-1, pin_drop-1, paper_slide-1 — события kit (иконки, выноски, переходы, плашка, камера)
- cafe_steam-1, cafe_pour-1, cafe_cup-1, cafe_knife-1, cafe_sizzle-1 (шипит по природе: hiss 0,94 — в роликах только короткий кусок ≤ 1 с), cafe_room-1 — шаблоны кафе
- брак (в _old/): pen_stroke-1_hiss, pen_circle-1_hiss, brush_swipe-1_hiss, paper_slide-1_hiss (11.12 — затёр одноимённый брак 18.11, см. lessons), hammer_hit-1_hiss (шипели > 0,5 энергии выше 4 кГц или нарастали > 0,15 с)
# 12.12 A13 r28 v3 «Конд» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), звук места
- amb_kond-1.mp3 — тихий двор старого квартала на холме: далёкий город, голуби, ветер в арке, без голосов и музыки (20 с, hiss 0,00)
# 15.12 r28 v4 «Конд — одно окно» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), атмосфера эпох (запросы A17)
- amb_still-1.mp3 — почти тишина на холме утром: слабый ветер, одна далёкая птица (12 с, hiss 0,00) — эпоха 1687 и финал
- amb_night-1.mp3 — ночь старого квартала: сверчки, далёкая собака (14 с; hiss 0,99 — сверчки выше 4 кГц по природе: только слоем атмосферы −28 dB, не событием)
- era_night-1.mp3, pencil_line-1.mp3 — сгенерированы, в ролик НЕ взяты: era_night шипит как событие (hiss 0,98), pencil_line нарастает 0,79 с (R23)

# Свои мягкие звуки (ElevenLabs Sound Effects, платный тариф, 16.12 s23-refs) — content/sfx/soft/: soft_swish-1/2, soft_dreamy-1, soft_enter-1, soft_pop-1, soft_land-1, soft_glow-1 (аналоги типов звука эталона t3, см. report/refs/t3-sfx.md); soft_transit-1 и soft_type-1 не прошли R23 (hiss) -> _old/

# 16.12 r28 v5 «Конд — Կմնա՞» — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф), звук на каждое появление/движение (отзыв Нарека «звуков мало»)
- num_fly-1.mp3 — карточка щелчком на сукно (влёт слова/цифры; hiss 0,01) · light_click-1.mp3 — бакелитовый выключатель, тёплый щелчок (свет окна; hiss 0,07) · split_slide-1.mp3 — линейка по сукну (сплит; hiss 0,00)
- counter_roll-1.mp3, mark_snap-1.mp3 — колёсико счётчика и щелчок фокуса: сырые шипели (hiss 0,89) → lowpass 2,6 кГц ×2 + подъём до пика −8,5/−13 dB (hiss 0,00/0,02); исходники — _old/*_prelowpass.mp3
- final_bell-1.mp3 — поющая чаша: нарастание 0,26 с > 0,15 (R23) → _old/final_bell-1_slow.mp3; финал — soft/soft_glow-1
# 16.12 «звук как система» (tools/sound_system.py) — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф): финальный аккорд под «Չկա, բայց կա»
- final_chord-1.mp3 — аккорд мягкого фортепиано с виолончелью (attack 0,02, hiss 0,00) · final_chord-2.mp3 — квинта канона с фортепиано (attack 0,00, hiss 0,00); сырые — _old/raw-final_chord-*.mp3
- музыка content/music/kond-bed-88.mp3 — Eleven Music (music_eleven.py, промпт там же), подложка r28 v5b; не прослушана человеком
# 17.12 g-market (r31) — ElevenLabs Sound Effects (sfx_eleven.py, тот же тариф)
- wall_crack-1.mp3 — сухой треск штукатурки (номер market-break): сырой шипел (hiss 0,17) → lowpass 2,6 кГц ×2 +6 dB (hiss 0,00); исходник — _old/wall_crack-1_prelowpass.mp3 · pen_sign-1.mp3 — росчерк пера (подписи market-letter; hiss 0,08) · amb_market-1.mp3 — гул крытого рынка: сырой шипел (hiss 0,50) → lowpass 2,6 кГц ×2 +4 dB (hiss 0,00); исходник — _old/amb_market-1_prelowpass.mp3

# 17.12 hero-sound — звуки иконок-героев (ElevenLabs Sound Effects, sfx_eleven.py, тот же тариф), по 2 варианта: hero_<смысл>-1|2.mp3
- смыслы: family, house, build, question, time, loss, photo, place, year, attention; таблица — docs/STUDIO.md §13, код — tools/layouts.py ICON_SOUND
- hero_photo-1/2, hero_time-1/2, hero_year-2 шипели (hiss 0,15–0,99) → lowpass 2,6 кГц ×2, +9 dB, лимитер; исходники — _old/hero_*_prelowpass.mp3; hero_time-1 после lowpass тихий (пик −30 dB) — запасной

# 20.12 библиотека готового — SFX Kit (Wyzowl), CC0: любое использование, без указания автора
Исходники FLAC: library/ready/sfx-wyzowl (SOURCE.md, LICENSE). mp3 собирает tools/sfx_import_ready.py (пик −6 dB). Тип по категории events.json.
- pen: lib_writing_pen_write-1.mp3 ← writing-pen-write; lib_writing_pen_draw-1.mp3 ← writing-pen-draw; lib_writing_pen_tick-1.mp3 ← writing-pen-tick; lib_writing_pencil_write-1.mp3 ← writing-pencil-write; lib_writing_pencil_draw-1.mp3 ← writing-pencil-draw; lib_writing_scribble-1.mp3 ← writing-scribble; lib_writing_highlighter-1.mp3 ← writing-highlighter; lib_writing_eraser-1.mp3 ← writing-eraser
- paper: lib_foley_paper_slide-1.mp3 ← foley-paper-slide; lib_foley_paper_touch-1.mp3 ← foley-paper-touch; lib_props_page_turn-1.mp3 ← props-page-turn; lib_props_book_close-1.mp3 ← props-book-close; lib_props_tape-1.mp3 ← props-tape; lib_click_clip_soft-1.mp3 ← click-clip-soft
- swish: lib_swish_soft-1.mp3 ← swish-soft; lib_swish_medium-1.mp3 ← swish-medium; lib_whoosh_fast_soft-1.mp3 ← whoosh-fast-soft; lib_whoosh_medium_soft-1.mp3 ← whoosh-medium-soft; lib_whoosh_slow_soft-1.mp3 ← whoosh-slow-soft; lib_reverse_whoosh_short_soft-1.mp3 ← reverse-whoosh-short-soft
- rise: lib_riser_short_soft-1.mp3 ← riser-1s-soft; lib_riser_long_soft-1.mp3 ← riser-2s-soft
- count: lib_data_countup_short-1.mp3 ← data-countup-short; lib_data_countup_medium-1.mp3 ← data-countup-medium; lib_data_decrease_short-1.mp3 ← data-decrease-short; lib_data_tick-1.mp3 ← data-tick
- hit: lib_impact_light_soft-1.mp3 ← impact-light-soft; lib_impact_medium_soft-1.mp3 ← impact-medium-soft; lib_impact_heavy_soft-1.mp3 ← impact-heavy-soft; lib_boom_hit_soft-1.mp3 ← boom-hit-soft
- final: lib_sting_warm_short-1.mp3 ← sting-warm-short; lib_sting_minimal_long-1.mp3 ← sting-minimal-long; lib_sting_airy_short-1.mp3 ← sting-airy-short
- archive: lib_mechanical_shutter_heavy-1.mp3 ← mechanical-shutter-heavy; lib_mechanical_shutter_light-1.mp3 ← mechanical-shutter-light; lib_keyboard_typing_steady_short-1.mp3 ← keyboard-typing-steady-short; lib_time_clock-1.mp3 ← time-clock; lib_money_notes-1.mp3 ← money-notes; lib_money_coin_drop-1.mp3 ← money-coin-drop; lib_props_shop_bell-1.mp3 ← props-shop-bell

# 20.12 B-ПОВТОР «Гефсимания» — ElevenLabs Sound Effects (сгенерировал советник, платный тариф ElevenLabs: свои ролики и посты можно; пик выровнен до −6 dB)
- crack_stone-1.mp3 — старая каменная плита трескается, сухой хруст и мелкая осыпь (0,6 с)
- stones_scatter-1.mp3 — десятки туфовых камней раскатываются по камню и затихают (1,4 с)
- film_projector-1.mp3 — тихий стрекот старого кинопроектора, петля (2,0 с)
- map_pin-1.mp3 — булавка с мягким щелчком входит в пробковую доску (0,5 с)
- Музыка: content/music/bed_archive-1.mp3 — Eleven Music, фортепиано и низкие струнные ≈70 уд/мин, 22 с (максимум генератора), хвост зацикливает tools/b_povtor_geth_mix.py

## ElevenLabs Sound Effects — крючок «Крепость» 4 «Три театра» (23.12, content/remotion/sfx_eleven.py)
- curtain_rise-1.mp3 — бархатный занавес тянут вверх на шнуре, мягкий шорох ткани (1,4 с; шип 0,27 по sfx_check — в миксе срез верха 3,2–3,6 кГц)
- curtain_drop-1.mp3 — тяжёлый занавес падает и мягко ложится на пол (0,8 с; шип 0,24 — срез 2,6–3,0 кГц)
- box_thud-1.mp3 — тяжёлый деревянный штамп бьёт по картонной коробке, глухой удар (0,7 с)

## ElevenLabs Sound Effects — «Церковь внутри церкви» (Катогике, 23.12, content/remotion/sfx_eleven.py)
- snow_steps-1.mp3 — три тяжёлых шага рабочего по свежему снегу (1,8 с; hiss 0,04)
- warm_hum-1.mp3 — тёплый низкий долгий аккорд фетрового пианино в маленькой каменной церкви (2,6 с; hiss 0,00)
- брак: _old/dust_fall-1_hiss.mp3 (пыль оседает, hiss 0,97) — пыль в ролике — stone_settle-1
