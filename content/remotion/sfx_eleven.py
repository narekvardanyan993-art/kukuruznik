#!/usr/bin/env python3
"""Мягкие звуки для шаблона роликов v3c — ElevenLabs Sound Effects (/v1/sound-generation) на текущем тарифе.

  python3 content/remotion/sfx_eleven.py            — сделать недостающие файлы из списка SOUNDS (есть — пропустить)
  python3 content/remotion/sfx_eleven.py --dry-run  — что уйдёт в ElevenLabs, без запроса

Ключ — только _private/elevenlabs.key, читает tools/vo_eleven.read_key (не печатается, не логируется). Нет ключа — выход 2.
Лицензия: звуки ElevenLabs на платном тарифе можно ставить в свои ролики и посты (как Eleven Music) — строка в content/sfx/SOURCES.md.
После генерации: python3 content/remotion/sfx_check.py <файл> — без свиста (R23), иначе файл в content/sfx/_old/.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))
import vo_eleven as V  # noqa: E402  (read_key, api)

SFX = os.path.join(REPO, "content", "sfx")
# имя файла → (описание для генератора, длина, с). Роль по началу имени (plans.mjs SND): paper_ — движение камеры / шторка.
SOUNDS = {
    # --- M2 (11.12): мягкая «дорогая» палитра — тихие тактильные капли, щелчки, бумага; без резких ударов (docs/SOUND.md §мягкая палитра)
    # --- M5 (12.12): звуки вида C «Галерея» (решение Нарека: звуки B8-синтеза — «как 8-бит», не брать) — настоящие тихие касания:
    # дерево, стекло, бумага о стену; без синтетики, писка и whoosh. По 2 дубля, плохие — в content/sfx/_old/.
    "gal_card-1.mp3": ("a small framed photograph gently hung on a nail in a quiet museum, soft wooden frame touching a plaster wall once, muted dull knock, warm, close, no ring, no hiss, no music", 0.7),
    "gal_card-2.mp3": ("a light wooden picture frame softly placed against a painted wall, single muted wooden touch, warm, close, quiet room, no hiss, no music", 0.7),
    # "gal_out-1.mp3" — шипел (hiss 0,15/0,21), в content/sfx/_old/*_hiss.mp3; gal_out-2 — lowpass 2,6 кГц (исходник _old/gal_out-2_prelowpass.mp3)
    "gal_out-2.mp3": ("a fingertip lightly brushing once across a thick cotton paper card, very soft dry short touch, muted, close, no whoosh, no hiss, no music", 0.5),
    "gal_dot-1.mp3": ("one tiny soft tap of a fingertip on a glass display case in a quiet museum, gentle muted glass touch, short, no ring, no hiss, no music", 0.5),
    "gal_dot-2.mp3": ("a small wooden pencil tip lightly tapping a wooden table once, soft muted click, warm, close, no hiss, no music", 0.5),
    # "gal_label-1.mp3" — шипел (hiss 0,15/0,21), в content/sfx/_old/*_hiss.mp3; gal_out-2 — lowpass 2,6 кГц (исходник _old/gal_out-2_prelowpass.mp3)
    "gal_label-2.mp3": ("a thin card slipped gently into a wooden label holder, soft muted short slide and settle, warm, close, no squeak, no hiss, no music", 0.7),
    "gal_pan-1.mp3": ("slow soft footsteps of one person in soft shoes on a wooden gallery floor, two quiet steps, muted, warm, quiet room, no creak, no whoosh, no hiss, no music", 1.4),
    "gal_pan-2.mp3": ("a felt-padded wooden picture frame slid a few centimeters along a plaster wall, very soft muted brush, short, warm, close, no whoosh, no squeak, no hiss, no music", 1.0),
    "gal_accent-1.mp3": ("one single soft low note on a wooden kalimba, plucked very gently, warm, round, natural short decay, intimate, no reverb wash, no hiss", 1.4),
    "gal_accent-2.mp3": ("one soft felt piano note in a low middle register, very gentle, warm, intimate, natural decay, quiet museum room, no hiss", 1.6),
    "soft_drop-1.mp3": ("a single soft water droplet falling into a small ceramic bowl of water, gentle muted plip, warm, close, no splash, no hiss, no music", 0.6),
    "soft_drop-2.mp3": ("a single very gentle felt mallet tap on a low wooden marimba bar, soft round warm plip, short decay, close, no hiss, no music", 0.8),
    "soft_tick-1.mp3": ("one tiny soft wooden click, a small wooden bead set down on a felt cloth, muted, warm, close, no hiss, no music", 0.5),
    "soft_paper-1.mp3": ("a thin sheet of paper softly laid down flat on a felt table, barely audible warm muted touch, no crackle, no rustle, no hiss, no music", 0.6),
    "soft_tap-1.mp3": ("a fingertip gently tapping the cover of a thick cloth hardcover book once, soft muted dull tap, warm, close, no hiss, no music", 0.5),
    "soft_settle-1.mp3": ("a few small pebbles gently settling inside a thick cloth bag, muted soft low patter, warm, close, no clatter, no hiss, no music", 1.0),
    "soft_plate-1.mp3": ("a thin metal plate wrapped in cloth gently laid onto stones, dampened soft low clink, no ring, no rattle, warm, close, no hiss, no music", 0.8),
    "soft_bloom-1.mp3": ("one single soft low felt piano note, very gentle, warm, intimate, slow natural decay, no reverb wash, no hiss", 1.6),
    "amb_room-1.mp3": ("very quiet room tone of an empty stone museum hall at night, distant soft low air, no voices, no footsteps, no hiss, no music, seamless", 8.0),
    # A13 (12.12) r28 v3 «Конд»: звук места вместо тона зала (запрос из отчёта Duet A13)
    "amb_kond-1.mp3": ("Quiet courtyard in an old hillside city neighbourhood, late afternoon: distant city hum, a few pigeons cooing and flapping, light wind through a stone archway, no voices, no music, no hiss, loopable", 20.0),
    # A17 (12.12, Duet B) r28 v4 «Одно окно — 339 лет»: свой звук у каждой эпохи (1687 почти тишина, ночь 1915), карандаш по контуру окна.
    # Если pencil_line-1 шипит (как pen_draw-1) — в _old, в сцене заменить на soft_tap-1 −22.
    "amb_still-1.mp3": ("near silence on an open hillside above an old town in early morning: very faint low wind, one distant small bird far away, no voices, no city, no music, no hiss, loopable", 12.0),
    "amb_night-1.mp3": ("quiet night in an old hillside neighbourhood long ago: soft crickets, faint warm night air, a very distant dog barking once far away, no voices, no cars, no music, no hiss, loopable", 14.0),
    "era_night-1.mp3": ("a short swell of soft night crickets with one distant dog bark far away, gentle fade in, muted, warm, no voices, no music, no hiss", 1.2),
    "pencil_line-1.mp3": ("a soft graphite pencil drawing one slow short line on thick matte paper, very muted low warm scrape, close, quiet, no hiss, no squeak, no music", 1.0),
    # paper_slide-1 (лист по столу) вышел шипящим (выше 4 кГц 82 %, −42 dB) — в _old/paper_slide-1_hiss.mp3
    "paper_slide-2.mp3": ("soft light rustle of an old paper photograph moved by hand on a table, short, close, quiet, dry, no whoosh, no wind", 0.6),
    "paper_card-1.mp3": ("a thick cardboard photo card softly placed down on a cloth-covered table, muted low soft tap with a tiny paper rustle, close, dry, no whoosh, no hiss", 0.5),
    # paper_card-2 («открытку согнули») нарастает 0,25 с и шипит 49 % — похоже на свист, в _old/paper_card-2_swish.mp3
    # r26 «Звартноц» (10.12): детали номеров — зал, табло, громкоговоритель, тушь, рубильник, принтер, бумага
    "amb_hall-1.mp3": ("ambience of a large round 1980s airport departure hall with concrete walls, soft distant indistinct crowd murmur, footsteps, a suitcase rolling, gentle reverb, no music, no announcements, no intelligible words", 22.0),
    "flap_board-1.mp3": ("mechanical split-flap departure board updating, rapid dry clatter of many small plastic flaps flipping then settling row by row, close, no music", 2.2),
    "pa_chime-1.mp3": ("old airport public address two-tone chime before an announcement, soft ding-dong through a loudspeaker in a big hall, slight reverb", 1.6),
    # pen_draw-1 шипел (r26, 10.12) и лежит в _old — строка закомментирована, иначе генератор делает его заново (11.12, r27)
    # "pen_draw-1.mp3": ("technical drawing pen drawing long smooth circles on drafting paper, soft dry scratching, close and quiet", 2.0),
    "breaker_clunk-1.mp3": ("one heavy old electrical breaker switched off in an empty hall, deep metallic clunk with a short reverb tail", 0.8),
    "print_dot-1.mp3": ("old dot matrix printer printing a short ticket, buzzing needle head and paper feeding in small jerks, close, dry", 2.0),
    "paper_tear-1.mp3": ("a thick cardboard ticket slowly torn in half by hand, close, dry paper tearing, no whoosh", 1.0),
    # r27 «МИД» (11.12): резец по туфу, окна гаснут, стеклянные объёмы прилипают, резьба осыпается песком
    "chisel_tuff-1.mp3": ("a stone carver's steel chisel tapped with a wooden mallet on soft volcanic tuff stone, five slow dry taps then a pause, close, small stone grit, no music", 2.2),
    "switch_off-1.mp3": ("one old bakelite wall light switch turned off in an empty stone building, single dry click with a tiny room echo", 0.5),
    "glass_dock-1.mp3": ("a heavy thick glass panel set firmly against a stone wall, low muted glassy thud with a short dull ring, close, no shatter", 0.9),
    # sand_crumble-1 шипел (hiss 0,77) — в _old/sand_crumble-1_hiss.mp3
    "stone_settle-1.mp3": ("small pieces of soft carved stone breaking off and dropping onto a stone floor, low muffled clatter and a soft gravel rumble settling, close, warm, no hiss, no sand pouring, no wind, no whoosh", 2.2),
    # r28 «Улица Арами» (11.12): туф крошится в поле, участки отрываются от карты, табличка улицы падает на камни
    "stone_crumble-1.mp3": ("an old soft volcanic tuff stone block cracks and a corner crumbles, small pieces and grit trickle down a pile of stone blocks outdoors, close, dry, low and warm, no wind, no hiss, no music", 1.4),
    "stone_lift-1.mp3": ("a heavy stone block lifted off the ground, short low grinding scrape then a soft deep thud, close, dry, warm, no whoosh, no hiss, no music", 0.7),
    "sign_clang-1.mp3": ("a flat enamel metal street sign falls onto a pile of stone blocks, one bright metallic clang with a short rattle and a few small stones sliding, outdoors, dry, no whoosh, no music", 1.2),
    # 11.12 A6/A7 kit — звук-события элементов (карта звуков docs/VIDEO-V2.md §12)
    "pen_stroke-1.mp3": ("a soft felt-tip marker drawing one quick line on thick cardboard, low muted dry rub, warm and dull, no scratch, no hiss, no whoosh, no music", 0.5),
    "pen_dot-1.mp3": ("a dip pen nib taps once on thick paper leaving an ink dot, tiny soft tick, close, dry, no hiss, no music", 0.5),
    "pen_circle-1.mp3": ("a soft charcoal stick drawing one round circle on thick cardboard, low muted rub, warm and dull, no scratch, no hiss, no whoosh, no music", 0.7),
    "brush_swipe-1.mp3": ("one slow broad stroke of a soft wet paint roller on a wooden board, low muted smooth drag, warm and dull, no bristle noise, no hiss, no whoosh, no music", 0.6),
    "paper_turn-1.mp3": ("a single heavy old archive page turned by hand, soft low paper flap, close, dry room, no crackle, no hiss, no music", 0.7),
    "ink_bleed-1.mp3": ("a soft low muffled drop of ink falling into water, gentle deep bloom, close, warm, no splash, no hiss, no music", 0.8),
    "impact_soft-1.mp3": ("a low soft cinematic thump like a heavy book closed on a wooden table, deep and short, warm, no boom tail, no whoosh, no hiss, no music", 0.6),
    "air_move-1.mp3": ("very soft low room tone swell, a quiet warm breath of air in an empty stone room, no wind noise, no hiss, no whoosh, no music", 1.6),
    "hammer_hit-1.mp3": ("one heavy wooden mallet blow on a large stone block, deep solid low thud, close, warm low end, no ring, no debris, no hiss, no music", 0.6),
    "crane_chain-1.mp3": ("a construction crane hook chain lowering, a few heavy metal chain links clinking slowly, distant city, dry, no whoosh, no hiss, no music", 1.0),
    "bulldozer_rumble-1.mp3": ("a distant bulldozer diesel engine low rumble and tracks creaking briefly, outdoors, warm low end, no beeping, no hiss, no music", 1.2),
    "key_turn-1.mp3": ("an old iron key turned in a heavy door lock, one clear mechanical clack, close, dry, no hiss, no music", 0.5),
    "banknote-1.mp3": ("a small stack of paper banknotes flicked once by a thumb, soft crisp paper, close, dry, no hiss, no music", 0.5),
    "heart_thump-1.mp3": ("two soft deep heartbeats, muffled and warm, low frequency, close, no hiss, no music", 0.9),
    "pin_drop-1.mp3": ("a small brass map pin pressed into a cork board, one soft short tick, close, dry, no hiss, no music", 0.5),
    "paper_slide-1.mp3": ("a thick cardboard card slid briefly on a felt table cloth, low muted soft rub ending in a gentle tap, warm, no rustle, no hiss, no whoosh, no music", 0.5),
    # Конд v5 (16.12, отзыв Нарека «звуков мало»): свой звук на каждое появление/движение — влёт цифр, счётчик, окно, сплит, рамка, финал
    "num_fly-1.mp3": ("a thick paper card flicked onto a felt table, one short muted air puff ending in a soft round tap, warm, close, no whistle, no hiss, no music", 0.5),
    "counter_roll-1.mp3": ("a small mechanical number counter wheel rolling quickly, a fast run of tiny soft plastic clicks slowing down and stopping, muted, close, dry, no ring, no hiss, no music", 1.2),
    "light_click-1.mp3": ("one old bakelite rotary light switch turned on, a single soft muted mechanical click with a faint warm low hum after it, close, no buzz, no hiss, no music", 0.7),
    "split_slide-1.mp3": ("a wooden ruler slid along a felt-covered table and stopping with a soft tap, low muted smooth rub, warm, close, no squeak, no whoosh, no hiss, no music", 0.6),
    "mark_snap-1.mp3": ("two tiny soft muted plastic clicks like a camera focus ring locking, very short, close, dry, no beep, no hiss, no music", 0.5),
    # «звук как система» (16.12, tools/sound_system.py): финальный аккорд под «Չկա, բայց կա» — удар без нарастания (R23), долгий хвост до конца ролика
    "final_chord-1.mp3": ("one warm resolved major chord struck gently on a soft felt piano with a low cello note underneath, immediate soft attack, long natural decay, intimate quiet museum room, no swell, no reverb wash, no hiss, no whoosh", 3.0),
    "final_chord-2.mp3": ("one soft open fifth chord plucked on a warm kanun with a low felt piano note together, immediate gentle attack, long natural ringing decay, intimate, no swell, no hiss, no whoosh, no music after", 3.0),
    # final_bell-1 нарастает 0,26 с (R23) — в _old/final_bell-1_slow.mp3; counter_roll-1 и mark_snap-1 шипели → lowpass (SOURCES.md, 16.12)
    # "final_bell-1.mp3": ("one small brass singing bowl touched very gently with a felt mallet, soft low warm tone, natural slow decay, intimate, no reverb wash, no hiss, no music", 2.0),
    # кафе (карта звуков A7, для шаблонов кафе)
    "cafe_steam-1.mp3": ("espresso machine steam wand frothing milk briefly, soft and warm, close, cafe, no music", 1.5),
    "cafe_pour-1.mp3": ("hot coffee poured into a ceramic cup, warm liquid pour, close, quiet cafe, no music", 1.4),
    "cafe_cup-1.mp3": ("a ceramic coffee cup set on a saucer, one gentle clink, close, no music", 0.5),
    "cafe_knife-1.mp3": ("a knife cutting through a crusty bread loaf on a wooden board, two soft crunchy cuts, close, no music", 1.0),
    "cafe_sizzle-1.mp3": ("food placed into a hot pan with butter, short warm sizzle, close kitchen, no music", 1.6),
    "cafe_room-1.mp3": ("quiet cozy cafe room tone, soft distant murmur of a few people without clear words, light cup clinks, no music", 8.0),
    # g-market (17.12): номер market-break — зал трескается; market-letter — подписи под письмом; рынок — гул зала под старыми фото
    "wall_crack-1.mp3": ("a dry plaster wall cracking once, a short low crunchy crack with a few small debris bits falling after it, close, muffled, no ring, no whoosh, no hiss, no music", 1.0),
    "pen_sign-1.mp3": ("one quick fountain pen signature scribble on thick paper, soft dry scratch, close, quiet, no hiss, no music", 0.6),
    "amb_market-1.mp3": ("a large old covered market hall in the morning, soft distant murmur of vendors without clear words, light rustle of paper bags, a few far clinks of scales, high ceiling, calm, no music, no hiss, loopable", 20.0),
    # hero-sound (Нарек 17.12 04:01): звук по смыслу иконки-героя, под рисование линии (≈1 с); 2 варианта на смысл, лучший — по прослушке.
    # Таблица смысл → файлы — tools/layouts.py ICON_SOUND, описание — docs/STUDIO.md «Звук иконок-героев».
    "hero_family-1.mp3": ("far away muffled warm voices of a family in the next room and one soft child laugh, no intelligible words, distant, quiet, cozy, no hiss, no music", 1.2),
    "hero_family-2.mp3": ("a faint distant giggle of a small child behind a wall with soft low murmur of a mother, muffled, warm, no clear words, quiet, no hiss, no music", 1.2),
    "hero_house-1.mp3": ("an old wooden house door opened gently with one soft latch click, then two quiet footsteps on a stone threshold, close, dry, warm, no hiss, no music", 1.2),
    "hero_house-2.mp3": ("two slow soft footsteps on old wooden floorboards then a heavy wooden door closing softly, close, muted, warm, no creak, no hiss, no music", 1.2),
    "hero_build-1.mp3": ("one far wooden mallet blow on a stone block with a soft low thud, then a few slow heavy chain links of a crane swaying, distant construction site, dry, no hiss, no music", 1.2),
    "hero_build-2.mp3": ("a slow low hammer strike on a wooden beam, deep muted knock, followed by a faint crane chain clink, distant, dry, no ring, no hiss, no music", 1.2),
    "hero_question-1.mp3": ("one short soft rising two-note questioning tone on a warm felt piano, gentle, quiet, intimate, quick natural decay, no reverb wash, no hiss", 1.0),
    "hero_question-2.mp3": ("a single soft wooden marimba glide up a minor third that sounds like a quiet question, gentle, warm, short decay, no hiss, no music bed", 1.0),
    "hero_time-1.mp3": ("a slow soft ticking of an old pocket watch, five muted mechanical ticks at an even pace, close, dry, warm, no chime, no hiss, no music", 1.2),
    "hero_time-2.mp3": ("an old wooden mantel clock ticking softly four slow tocks, muted, warm, close, quiet room, no chime, no hiss, no music", 1.2),
    "hero_loss-1.mp3": ("one very quiet low soft thump like a muffled heartbeat that stops, deep warm, felt, short decay, no boom, no hiss, no music", 1.0),
    "hero_loss-2.mp3": ("a soft deep muted knock on a wooden door from far inside a house, single low thud, warm, no echo wash, no hiss, no music", 1.0),
    "hero_photo-1.mp3": ("an old film camera shutter clicking once, a soft crisp mechanical click clack, close, dry, muted, no beep, no hiss, no music", 0.6),
    "hero_photo-2.mp3": ("a vintage rangefinder camera shutter release, one quiet metallic click with a tiny wind-on after it, close, dry, no hiss, no music", 0.8),
    "hero_place-1.mp3": ("a small brass map pin pressed firmly into a cork board, one soft solid tick-thunk, close, dry, muted, no hiss, no music", 0.6),
    "hero_place-2.mp3": ("a wooden peg pushed into a soft wooden map board, one short low tap with a tiny settle, close, dry, no hiss, no music", 0.6),
    "hero_year-1.mp3": ("pages of a thick wall calendar flipped quickly by a thumb, a soft run of paper flaps, close, dry, no crackle, no hiss, no music", 1.0),
    "hero_year-2.mp3": ("a heavy old book pages riffled slowly with one thumb, soft low paper flutter, close, dry, muted, no crackle, no hiss, no music", 1.0),
    "hero_attention-1.mp3": ("one short soft clear felt piano note struck gently as an accent, warm, round, quick natural decay, intimate, no reverb wash, no hiss", 0.8),
    "hero_attention-2.mp3": ("a single soft small bell tap on a brass bowl wrapped in cloth, short warm tone, quick decay, intimate, no hiss, no music", 0.8),
    # --- krepost-hook-4 (23.12): сценка «три бумажных театра» (content/remotion/teatr/) — занавес, глухой удар штампа о картон
    "curtain_rise-1.mp3": ("a small heavy velvet theatre curtain being pulled up slowly on a cord, soft continuous cloth rustle and gentle fabric folds brushing, close, warm, muted, no squeak, no hiss, no music", 1.4),
    "curtain_drop-1.mp3": ("a small heavy velvet curtain suddenly dropping down and landing on a wooden floor, quick soft cloth whoosh then one muffled fabric flop, close, warm, no hiss, no music", 0.8),
    "box_thud-1.mp3": ("a heavy wooden rubber stamp slammed down onto a thick cardboard box on a wooden table, one deep muffled dull thud with a short cardboard crunch, close, low, no ring, no hiss, no music", 0.7),
    # --- katogike (23.12): «Церковь внутри церкви» — зима 1936, разбор стен; снег под ногами, пыль, тёплая нота внутри
    "snow_steps-1.mp3": ("three slow heavy footsteps of one worker in boots on fresh crunchy snow outdoors in cold winter air, soft dry crunch, close, quiet, no wind, no hiss, no music", 1.8),
    # dust_fall-1 — шипел (hiss 0,97, 23.12) → content/sfx/_old/dust_fall-1_hiss.mp3; пыль — stone_settle-1
    # "dust_fall-1.mp3": ("a cloud of fine stone dust and tiny grit softly settling down after a wall fell, gentle low trickle fading into silence, outdoors, warm, muffled, no wind, no hiss, no music", 2.0),
    "warm_hum-1.mp3": ("a single warm low sustained tone of a felt piano chord held softly inside a small stone church, gentle, intimate, slow natural fade, no choir, no bell, no hiss", 2.6),
}
# --soft (16.12, s23-refs): СВОИ аналоги звуков эталона t3 (report/refs/t3-sfx.md) → content/sfx/soft/. Чужие звуки в ролики не вставляем.
SOFT = {
    "soft_swish-1.mp3": ("a very soft short airy swish of a silk cloth moved through air, gentle low-passed breath, quick fade in and out, warm, dull, close, no whistle, no hiss, no sharp high end, no music", 0.5),
    "soft_swish-2.mp3": ("a slightly longer soft airy swish, a muffled cloth sliding past the microphone from left to right, round and warm, no whistle, no hiss, no sharp high end, no music", 0.7),
    "soft_dreamy-1.mp3": ("a dreamy soft airy swell, a gentle low breath of wind with a faint warm shimmer rising slowly and fading away, smooth, no whistle, no hiss, no sharp high end, no music", 1.1),
    # soft_transit-1 (hiss 0,999) и soft_type-1 (hiss 0,151) не прошли R23 (16.12) — в content/sfx/_old/*_hiss.mp3; не раскомментировать без новой формулировки
    # "soft_transit-1.mp3": ("a soft smooth UI transition sound, a quiet muffled airy slide with a tiny round tap at the end, premium app feel, warm, no whistle, no hiss, no music", 0.6),
    # "soft_type-1.mp3": ("one single tiny soft mechanical keyboard key tap, very quiet muted dull click, close, dry, no ring, no hiss, no music", 0.5),
    "soft_enter-1.mp3": ("one soft low keyboard enter key press, a muted round thock with a tiny click, close, dry, no ring, no hiss, no music", 0.5),
    "soft_pop-1.mp3": ("one small soft bubble pop with a tiny round plip, gentle, warm, very short, close, no splash, no hiss, no music", 0.5),
    "soft_land-1.mp3": ("a thick soft card gently landing flat on a padded surface, one quiet muffled low thud, warm, close, no rustle, no hiss, no music", 0.5),
    "soft_glow-1.mp3": ("a gentle warm glow, a soft low airy chime-like shimmer blooming and fading, one quiet felt-piano harmonic, intimate, no reverb wash, no hiss, no music", 1.4),
}
PEAK_DB = -6.0  # файлы выравниваются по пику, как остальные звуки content/sfx/ (−0 … −9 dB): тише делает SND_GAIN


def normalize(src, dst):
    ff = os.path.join(REPO, "_bin", "ffmpeg")
    ff = ff if os.path.exists(ff) else "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-i", src, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    peak = float(re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))
    subprocess.run([ff, "-v", "error", "-y", "-i", src, "-af", f"volume={PEAK_DB - peak:.2f}dB", "-c:a", "libmp3lame", "-b:a", "128k", dst], check=True)


def main():
    dry = "--dry-run" in sys.argv
    out_dir, pool = (os.path.join(SFX, "soft"), SOFT) if "--soft" in sys.argv else (SFX, SOUNDS)
    os.makedirs(out_dir, exist_ok=True)
    todo = {k: v for k, v in pool.items() if not os.path.exists(os.path.join(out_dir, k))}
    if not todo:
        print("все звуки уже есть")
        return
    for name, (text, dur) in todo.items():
        body = {"text": text, "duration_seconds": dur, "prompt_influence": 0.6}
        if dry:
            print(f"{name}: {json.dumps(body, ensure_ascii=False)}")
            continue
        key = V.read_key()
        if not key:
            V.no_key()
        data = V.api("POST", "/v1/sound-generation?output_format=mp3_44100_128", key, body)
        raw = os.path.join(SFX, "_old", f"raw-{name}")
        os.makedirs(os.path.dirname(raw), exist_ok=True)
        with open(raw, "wb") as f:
            f.write(data)
        normalize(raw, os.path.join(out_dir, name))
        print(f"{name}: {len(data)} байт (сырой — content/sfx/_old/raw-{name})")


if __name__ == "__main__":
    main()
