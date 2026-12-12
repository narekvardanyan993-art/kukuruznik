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
    # кафе (карта звуков A7, для шаблонов кафе)
    "cafe_steam-1.mp3": ("espresso machine steam wand frothing milk briefly, soft and warm, close, cafe, no music", 1.5),
    "cafe_pour-1.mp3": ("hot coffee poured into a ceramic cup, warm liquid pour, close, quiet cafe, no music", 1.4),
    "cafe_cup-1.mp3": ("a ceramic coffee cup set on a saucer, one gentle clink, close, no music", 0.5),
    "cafe_knife-1.mp3": ("a knife cutting through a crusty bread loaf on a wooden board, two soft crunchy cuts, close, no music", 1.0),
    "cafe_sizzle-1.mp3": ("food placed into a hot pan with butter, short warm sizzle, close kitchen, no music", 1.6),
    "cafe_room-1.mp3": ("quiet cozy cafe room tone, soft distant murmur of a few people without clear words, light cup clinks, no music", 8.0),
}
PEAK_DB = -6.0   # файлы выравниваются по пику, как остальные звуки content/sfx/ (−0 … −9 dB): тише делает SND_GAIN


def normalize(src, dst):
    ff = os.path.join(REPO, "_bin", "ffmpeg")
    ff = ff if os.path.exists(ff) else "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-i", src, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    peak = float(re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))
    subprocess.run([ff, "-v", "error", "-y", "-i", src, "-af", f"volume={PEAK_DB - peak:.2f}dB", "-c:a", "libmp3lame", "-b:a", "128k", dst], check=True)


def main():
    dry = "--dry-run" in sys.argv
    todo = {k: v for k, v in SOUNDS.items() if not os.path.exists(os.path.join(SFX, k))}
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
        normalize(raw, os.path.join(SFX, name))
        print(f"{name}: {len(data)} байт (сырой — content/sfx/_old/raw-{name})")


if __name__ == "__main__":
    main()
